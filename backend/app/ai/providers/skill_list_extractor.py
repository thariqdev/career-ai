"""Deterministic requirement extractor: finds known skills in the text. No AI involved.

Given every skill's name and aliases, it proposes one requirement per skill that
appears in the job text, using the exact words found there. Because each proposal is
copied from the text, it always passes requirement_service's grounding check, and
skill_mention is that same matched text, so the existing resolve_skill mapping links
it to the right skill. It can only ever find skills already in the taxonomy.

Matching rules:
- Whole terms only. Letters, digits, underscore, "+" and "#" all count as part of a
  term, so "Java" is not found inside "JavaScript" and "C" is not found inside "C++".
- Case-insensitive, except terms of SHORT_TERM_MAX_LENGTH characters or fewer ("Go",
  "R", "C#"), and terms that are also everyday words ("Spring", "Swift", "Rust"...),
  which must match exactly so "go", "spring" or "swift" in a sentence aren't counted.
- A short term is refused when it is clearly part of something else: "R&D", "C$50k",
  "Go-to-market", "C-level".
- The longest name wins: "React" inside "React Native" is not a second skill (unless
  the text also mentions React on its own).
- A mention right after a negation ("no Java experience needed", "not about Java",
  "without Docker") is not a requirement. Another, positive mention still counts.
- Whitespace inside a multi-word term matches any run of whitespace in the text.
- One proposal per skill (its earliest accepted match, from any of its terms), in text order.
- Every proposal is marked required: this matcher cannot tell required from preferred.
"""

import re
from itertools import islice

from app.ai.client import RequirementExtractor
from app.ai.schemas import ExtractedRequirement, ExtractionResult

SHORT_TERM_MAX_LENGTH = 2
_MAX_MATCHES_PER_TERM = 200  # a posting repeating one word thousands of times costs no more

# Skill names that are also ordinary English words: only the exact spelling counts.
_EVERYDAY_WORDS = {
    "spring", "swift", "rust", "ruby", "excel", "express", "flask", "dart", "spark", "swing", "rails",
}

_TERM_CHAR = r"[\w+#]"
_NEGATORS = {"no", "not", "without", "never", "neither", "nor"}
_CLAUSE_END = re.compile(r"[.;:!?,\n]")
_NEGATION_WINDOW_WORDS = 4


def _case_sensitive(words: list[str]) -> bool:
    joined = "".join(words)
    return len(joined) <= SHORT_TERM_MAX_LENGTH or joined.lower() in _EVERYDAY_WORDS


def _compile(term: str) -> tuple[re.Pattern[str], bool] | None:
    """(pattern, short): short terms are matched exactly and get the look-alike guards."""
    words = term.split()
    if not words:
        return None
    body = r"\s+".join(re.escape(word) for word in words)
    exact = _case_sensitive(words)
    flags = 0 if exact else re.IGNORECASE
    return re.compile(rf"(?<!{_TERM_CHAR}){body}(?!{_TERM_CHAR})", flags), len("".join(words)) <= SHORT_TERM_MAX_LENGTH


def _part_of_something_else(text: str, start: int, end: int) -> bool:
    """"R&D", "C$50k", "Go-to-market", "C-level": a short term glued to other symbols."""
    before = text[start - 1] if start else ""
    after = text[end:end + 2]
    return (
        before in "$&@"
        or after[:1] in ("&", "$")
        or (after[:1] == "-" and after[1:2].isalpha())
    )


def _negated(text: str, start: int) -> bool:
    """True when one of the few words before `start`, in the same clause, is a negation."""
    window = text[max(0, start - 80):start]
    clause = _CLAUSE_END.split(window)[-1]
    words = re.findall(r"[A-Za-z']+", clause)[-_NEGATION_WINDOW_WORDS:]
    for i, word in enumerate(words):
        if word.lower() in _NEGATORS:
            following = words[i + 1].lower() if i + 1 < len(words) else ""
            if word.lower() == "not" and following in ("only", "just"):
                continue  # "not only Java but..." is the opposite of a negation
            return True
    return False


class SkillListExtractor(RequirementExtractor):
    """Proposes a requirement for each known skill found in the text."""

    def __init__(self, terms_by_skill: dict[str, list[str]]) -> None:
        self._patterns_by_skill = [
            [compiled for compiled in map(_compile, terms) if compiled is not None]
            for terms in terms_by_skill.values()
        ]

    def extract_requirements(self, raw_text: str) -> ExtractionResult:
        # Every acceptable match of every skill: (start, end, skill number, matched text).
        spans: list[tuple[int, int, int, str]] = []
        for number, patterns in enumerate(self._patterns_by_skill):
            for pattern, short in patterns:
                for match in islice(pattern.finditer(raw_text), _MAX_MATCHES_PER_TERM):
                    if short and _part_of_something_else(raw_text, match.start(), match.end()):
                        continue
                    if _negated(raw_text, match.start()):
                        continue
                    spans.append((match.start(), match.end(), number, match.group(0)))

        # The longest name wins: drop a match that sits inside a longer match of ANOTHER skill.
        longest = sorted(spans, key=lambda span: span[1] - span[0], reverse=True)[:500]
        spans = [
            span for span in spans
            if not any(
                other[2] != span[2] and other[0] <= span[0] and span[1] <= other[1]
                and other[1] - other[0] > span[1] - span[0]
                for other in longest
            )
        ]

        first_by_skill: dict[int, tuple[int, str]] = {}
        for start, _end, number, text in sorted(spans):
            first_by_skill.setdefault(number, (start, text))

        return ExtractionResult(
            requirements=[
                ExtractedRequirement(text=text, is_required=True, skill_mention=text)
                for _, text in sorted(first_by_skill.values())
            ]
        )
