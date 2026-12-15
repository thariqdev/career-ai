# Career AI — Project Handoff Document

> **Date:** 2026-09-23  
> **Current phase:** Phase 1 — Backend Foundation (in progress); Phase 2 — Frontend now has a bare skeleton (see §7)  
> **Status (updated 2026-09-29):** The verification data-entry side is now reachable over HTTP too: claim a skill (`/user-skills`), record evidence (`/evidence`), link the two, and request a status change — all thin routes over the unchanged `verification_service`. Combined with the earlier `/job-descriptions` flow (create → extract → compare → gaps), the whole loop this project exists for — claim a skill, prove it, then check it against a real job posting — is now exercisable end to end over HTTP, all scoped to the single hardcoded user via `Depends(get_current_user)`; no `user_id` ever appears in a request. `CVSkillPresence` also now exists as a model (deliberately independent of verification status — see §7), `cv_service` combines it with `UserSkill.status` into one read-only view with a recommendation, and both are now reachable over HTTP too — `PATCH /skills/{id}/cv-presence` (upsert) and `GET /skills/{id}/cv-status`. Requirement extraction's real LLM provider still does not exist (see §7). Foundation documents approved. Basic FastAPI backend skeleton created. Fourteen SQLAlchemy models now exist — `Skill`, `SkillAlias`, `User`, `Project`, `WorkExperience`, `Education`, `Evidence`, `UserSkill`, `UserSkillEvidence`, `JobDescription`, `JobRequirement`, `ComparisonResult`, `ComparisonResultEvidence`, `CVSkillPresence` — with migrations applied to a live local PostgreSQL database. Four domain services exist (`verification_service`, `skill_service`, `comparison_service`, `cv_service`), and the first HTTP endpoints (`/skills`) sit on top of `skill_service`. No AI or auth yet. **A bare, intentionally unstyled frontend skeleton now exists** (Next.js + TypeScript + Tailwind, one proof page calling `/health` and `/me`) — see the new §7 section below.
>
> **Note (updated 2026-09-29):** the psycopg2 / Application Control blocker described in §9 below **did recur** on this machine — Windows Smart App Control started blocking `psycopg2`'s compiled `_psycopg....pyd` file (confirmed via the `Microsoft-Windows-CodeIntegrity/Operational` event log, not a guess). Rather than fight that policy, the project **permanently switched database drivers** from `psycopg2-binary` to `pg8000` (a pure-Python PostgreSQL driver with no compiled extension, so there's nothing for the policy to block). See §9 for full detail. `psycopg2` is no longer a dependency of this project at all.

---

## 1. Project Purpose

Career AI is a **personal career and technical-knowledge system**.

It will:

1. Store verified technical knowledge, skills, projects, work experience, and evidence.
2. Let the user paste a job description.
3. Extract technical requirements from the job description.
4. Compare those requirements against the user's verified knowledge.
5. Categorize each requirement as:
   - `VERIFIED`
   - `PARTIAL`
   - `PROVISIONAL`
   - `NOT_VERIFIED`
6. Identify skill gaps.
7. Recommend learning resources (official docs, YouTube, reputable platforms).
8. Provide two learning modes per skill:
   - **THEORY / INTERVIEW**
   - **TECHNICAL / PRACTICAL**
9. Track learning progress explicitly.
10. Eventually support interview preparation for a specific job.

---

## 2. Core Anti-Hallucination Rules (Non-Negotiable)

These rules are the soul of the project. **Do not violate them.**

- PostgreSQL is the **only source of truth** for personal career information.
- The LLM is an **assistant, not an authority**.
- `VERIFIED` requires **concrete, reviewable evidence** (work experience, project contribution, public artifact, certification, documented responsibility).
- **Self-assessment alone must never result in `VERIFIED`.**
- The system must never:
  - Infer years of experience from a technology appearing in a project.
  - Automatically mark an unknown technology as a skill.
  - Automatically add a technology to the CV.
  - Upgrade `PARTIAL` or `PROVISIONAL` to `VERIFIED` without evidence.
- If data is missing, respond with:
  > "Not enough verified information."
- Distinguish between:
  - **Verified knowledge** (`VERIFIED` / `PARTIAL` / `PROVISIONAL` / `NOT_VERIFIED`)
  - **CV presence** (`PRESENT` / `MISSING_FROM_CV` / `NOT_PRESENT`)
  - **Job requirements**
- Use a **canonical skill taxonomy** for matching. Do not rely on simple keyword matching.
- The backend verification/comparison logic — not the LLM — decides final statuses.

---

## 3. Technology Stack

| Layer | Technology |
|-------|------------|
| Frontend | Next.js, TypeScript, Tailwind CSS *(not built yet)* |
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2.x, Pydantic |
| Database | PostgreSQL |
| Migrations | Alembic |
| AI | LLM API with structured outputs *(not integrated yet)* |
| Future | RAG, pgvector *(not integrated yet)* |
| Dev tools | VS Code, Git, Bionic |

---

## 4. Approved Architecture Principles

- **Backend-first development.** Build backend core before frontend.
- **Simple architecture:** `API → Service → SQLAlchemy → PostgreSQL`.
- **No generic repository abstraction** in Version 1 unless a real need appears.
- **Clean separation:** frontend, backend, database, AI logic, and documentation are independent layers.
- **Domain services** hold business logic and verification rules.
- **FastAPI dependencies** provide database sessions per request.
- **Alembic** is the single migration system, located at `backend/alembic/`.
- **Build incrementally** and explain each step.

---

## 5. Foundation Documents

These documents are the project contract:

- `PROJECT_RULES.md` — anti-hallucination, evidence rules, AI boundaries.
- `ARCHITECTURE.md` — system design, data flow, development phases.
- `FOLDER_STRUCTURE.md` — proposed folder layout.
- `README.md` — setup instructions and project overview.

**Any material change to architecture or rules must be documented before implementation.**

---

## 6. Current Backend Structure

```
career-ai/
├── .gitignore
├── README.md
├── HANDOFF.md                  ← this file
├── PROJECT_RULES.md
├── ARCHITECTURE.md
├── FOLDER_STRUCTURE.md
└── backend/
    ├── .env                    ← gitignored; contains DATABASE_URL
    ├── .env.example
    ├── pyproject.toml
    ├── requirements.txt
    ├── requirements-dev.txt
    ├── database.py             ← engine, SessionLocal, Base, .env loading
    ├── alembic.ini
    ├── alembic/
    │   ├── env.py              ← Alembic entry point; imports app.db.models
    │   ├── README
    │   ├── script.py.mako
    │   └── versions/
    │       ├── c844c1e832a2_create_skills_table.py
    │       ├── 8ac9a8427368_create_skill_aliases_table.py
    │       ├── fdf101337f27_create_users_table.py
    │       ├── dc3241d510d0_create_projects_work_experiences_.py
    │       ├── a2829026c599_create_evidence_table.py
    │       ├── 2e2ab2aa40bd_create_user_skills_and_user_skill_.py
    │       ├── e78e547c3ccc_create_job_descriptions_table.py
    │       ├── ed7c26469959_create_job_requirements_table.py
    │       ├── 845323acae55_create_comparison_results_and_.py
    │       ├── 8b7d8f0de9ae_create_cv_skill_presences_table.py
    │       ├── 9bd5ef6ad2a1_create_learning_resources_table.py
    │       ├── e034a498adb5_create_learning_progress_table.py
    │       ├── 10b8111a70ad_evidence_at_most_one_source.py  ← hand-written check constraint
    │       ├── e8afb10fbb1b_create_dismissed_requirements_table.py  ← "not for this job" notes
    │       ├── 9139638edafb_add_application_tracking_to_job_.py  ← application_status/applied_on/application_notes
    │       └── cf153fcc1e4c_add_next_interview_at_to_job_.py  ← next_interview_at (timestamptz)
    ├── app/
    │   ├── __init__.py
    │   ├── main.py             ← FastAPI app; registers the DomainError handler + health/skills/me/job-descriptions/user-skills/evidence routers
    │   ├── dependencies.py     ← get_db(); get_current_user(); get_requirement_extractor() (default: the safe stub)
    │   ├── api/
    │   │   ├── __init__.py
    │   │   ├── health.py       ← GET /health endpoint
    │   │   ├── skills.py       ← /skills endpoints (thin routes over skill_service)
    │   │   ├── user_skills.py  ← /user-skills endpoints (claim, list, link evidence, status, remove claim)
    │   │   ├── evidence.py     ← /evidence endpoints (create, list)
    │   │   ├── cv.py                 ← POST /cv/scan (preview), PUT /cv/presence (confirmed save), GET /cv/status
    │   │   ├── learning_progress.py  ← PUT /skills/{id}/learning-progress + GET /learning-progress
    │   │   ├── profile.py            ← /projects, /work-experiences, /educations (list, add, remove)
    │   │   ├── learning_resources.py ← /skills/{id}/learning-resources (list, add) + DELETE /learning-resources/{id}
    │   │   ├── me.py           ← GET /me (proof endpoint for the single-user bootstrap)
    │   │   ├── job_descriptions.py  ← /job-descriptions endpoints (create, read, extract, compare, gaps)
    │   │   └── errors.py       ← DomainError → HTTP status mapping + handler
    │   ├── core/
    │   │   ├── __init__.py
    │   │   ├── models.py       ← Pydantic schemas (Health/Skill*/User* + JobDescription*/JobRequirement*/Extraction*/ComparisonResult*/Gap*)
    │   │   ├── services/
    │   │   │   ├── __init__.py
    │   │   │   ├── verification_service.py  ← link_evidence(), set_status(), unlink_evidence(), delete_claim()
    │   │   │   ├── skill_service.py         ← resolve_skill(), create_skill(), add_alias(), list_skills(), get_skill(), normalize_text(), merge_skills()
    │   │   │   ├── comparison_service.py    ← compare_job_description(), latest_results(), skill_gaps(), RequirementGap
    │   │   │   ├── requirement_service.py   ← extract_requirements() (validates an extractor's proposals)
    │   │   │   ├── user_service.py          ← get_or_create_default_user() (single-hardcoded-user bootstrap)
    │   │   │   ├── cv_presence_service.py   ← set_cv_presence() (the only writer of CVSkillPresence)
    │   │   │   ├── cv_import_service.py     ← extract_text() (PDF/.docx/.txt), scan_cv() (read-only)
    │   │   │   ├── cv_service.py            ← combined_status(), combined_status_for_all(), CVStatus, CombinedSkillStatus
    │   │   │   ├── learning_progress_service.py ← get/list/set_progress() (never touches UserSkill/Evidence)
    │   │   │   ├── profile_service.py       ← create_project/work_experience/education, list_records, delete_record
    │   │   │   ├── evidence_service.py      ← delete_evidence() (refuses while linked or in comparison history)
    │   │   │   ├── interview_prep_service.py ← interview_prep() (read-only, fixed templates, current proof)
    │   │   │   ├── job_description_service.py ← delete_job_description(), delete_requirement() (each with its own history only)
    │   │   │   ├── learning_path_service.py ← learning_paths() (4 steps, done/current/todo, read-only)
    │   │   │   ├── export_service.py ← export_all() (read-only backup of one user's data, including their own skills)
    │   │   │   ├── application_service.py ← update_application() (status, applied-on date, note; PATCH rules)
    │   │   │   ├── suggestion_service.py ← suggest() (catalogue skills a text mentions that aren't saved; read-only)
    │   │   │   ├── cv_profile_service.py ← read_drafts() (CV text -> draft projects/work/education; read-only)
    │   │   │   ├── cv_adopt_service.py ← add_all_from_cv() (save + mark on CV + claim PROVISIONAL)
    │   │   │   ├── match_service.py ← job_match() (proven / on CV / missing, from the posting text; read-only)
    │   │   │   ├── import_service.py ← parse()/check()/preview()/restore() (restore a v1 export into an EMPTY app)
    │   │   │   └── learning_service.py      ← youtube_search_url() (derived), add/list/remove_resource()
    │   │   └── exceptions.py   ← DomainError + 3 evidence-rule + 3 skill-taxonomy exceptions + RequirementsAlreadyExistError
    │   ├── db/
    │   │   ├── __init__.py
    │   │   └── models/
    │   │       ├── __init__.py     ← registers all 14 models
    │   │       ├── skill.py
    │   │       ├── skill_alias.py
    │   │       ├── user.py
    │   │       ├── project.py
    │   │       ├── work_experience.py
    │   │       ├── education.py
    │   │       ├── evidence.py
    │   │       ├── user_skill.py           ← UserSkill + UserSkillEvidence
    │   │       ├── job_description.py
    │   │       ├── job_requirement.py
    │   │       ├── comparison_result.py    ← ComparisonResult + ComparisonResultEvidence
    │   │       ├── cv_skill_presence.py    ← CVSkillPresence
    │   │       ├── learning_resource.py    ← LearningResource
    │   │       ├── learning_progress.py    ← LearningProgress
    │   │       ├── dismissed_requirement.py ← DismissedRequirement ("not for this job" notes)
    │   │       └── enums.py        ← EvidenceType, VerificationStatus, LearningMode, LearningStatus
    │   └── ai/                 ← extractor interface, schemas, and two implementations
    │       ├── __init__.py
    │       ├── client.py       ← RequirementExtractor (typing.Protocol)
    │       ├── providers/
    │       │   ├── __init__.py
    │       │   ├── skill_list_extractor.py  ← SkillListExtractor (deterministic, no AI; the default)
    │       │   ├── claude_extractor.py      ← ClaudeRequirementExtractor (used only when ANTHROPIC_API_KEY is set)
    │       │   └── ollama_extractor.py      ← OllamaRequirementExtractor + CombinedRequirementExtractor (free, local; only when OLLAMA_MODEL is set)
    │       ├── prompts/        ← empty
    │       └── schemas.py      ← ExtractedRequirement, ExtractionResult (structured-output contract)
    └── tests/
        ├── __init__.py
        ├── test_health.py
        ├── test_profile_models.py       ← User/Project/WorkExperience/Education/Evidence (in-memory SQLite)
        ├── test_user_skill.py
        ├── test_job_description.py
        ├── test_job_requirement.py
        ├── test_comparison_result.py
        ├── test_verification_service.py
        ├── test_skill_service.py
        ├── test_comparison_service.py
        ├── test_skills_api.py
        ├── test_requirement_service.py
        ├── test_user_service.py
        ├── test_me_api.py
        ├── test_job_descriptions_api.py
        ├── test_user_skills_api.py
        ├── test_evidence_api.py
        ├── test_cv_skill_presence.py
        ├── test_cv_service.py
        ├── test_skills_cv_api.py
        ├── test_learning_resources_api.py
        ├── test_learning_progress_api.py
        ├── test_cv_api.py
        ├── test_profile_api.py
        ├── test_evidence_removal_api.py
        ├── test_interview_prep_api.py
        ├── test_editing_api.py
        ├── test_learning_path_api.py
        ├── test_skill_merge_api.py
        ├── test_claim_delete_api.py
        ├── test_requirement_delete_api.py
        ├── test_ollama_extractor.py
        ├── test_export_api.py
        ├── test_import_api.py
        ├── test_application_api.py
        ├── test_suggestions_api.py
        ├── test_cv_profile_api.py
        ├── test_cv_workflow_api.py
        ├── test_rag_assistant.py
        └── conftest.py   ← autouse: unsets OLLAMA_MODEL/OLLAMA_BASE_URL for every test
```

---

## 7. Key Files and Their Roles

### `backend/database.py`

The single database connection file.

```python
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL is None:
    raise ValueError("DATABASE_URL is not set. Please check your .env file.")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass
```

- Loads `.env`.
- Creates the SQLAlchemy `engine`.
- Creates `SessionLocal`, a factory for per-request sessions.
- Defines `Base`, the parent class for all ORM models.

### `backend/app/dependencies.py`

FastAPI database session dependency.

```python
from collections.abc import Generator
from sqlalchemy.orm import Session
from database import SessionLocal


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- Creates a fresh `Session` for each request.
- Always closes the session, even on exceptions.
- Will be used later as `db: Session = Depends(get_db)`.

### `backend/app/main.py`

FastAPI entry point.

```python
from fastapi import FastAPI
from app.api import health

app = FastAPI(title="Career AI API", version="0.1.0")
app.include_router(health.router)
```

### `backend/app/api/health.py`

```python
from fastapi import APIRouter
from app.core.models import HealthResponse

router = APIRouter()

@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")
```

### `backend/app/db/models/skill.py`

```python
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    category: Mapped[str | None] = mapped_column(String, nullable=True)

    aliases: Mapped[list["SkillAlias"]] = relationship(
        "SkillAlias", back_populates="skill"
    )
```

### `backend/app/db/models/skill_alias.py`

```python
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class SkillAlias(Base):
    __tablename__ = "skill_aliases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    skill_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("skills.id"), nullable=False
    )
    alias: Mapped[str] = mapped_column(String, nullable=False)

    skill: Mapped["Skill"] = relationship("Skill", back_populates="aliases")
```

### `backend/app/db/models/user.py`, `project.py`, `work_experience.py`, `education.py`, `evidence.py`

Added 2026-09-23. Together these form the "profile" cluster:

- **`User`** — the single career profile (`id`, `email` unique, `full_name`, `created_at`). Has one-to-many relationships to `Project`, `WorkExperience`, `Education`, and `Evidence`.
- **`Project`**, **`WorkExperience`**, **`Education`** — each has a `user_id` FK back to `User`, plus its own domain fields (e.g. `WorkExperience.company/role/start_date/end_date`). Each also has an `evidence_records` back-reference.
- **`Evidence`** (`app/db/models/evidence.py`) — the model that makes the anti-hallucination rules concrete. Every row has an `evidence_type` (see `enums.py`) and optional FKs `work_experience_id` / `project_id` / `education_id` — at most one is normally set, pointing back to the record the evidence was drawn from. `evidence_type` **excludes** any "self-assessment" option by design, so a self-reported skill can never be stored as `Evidence` (per `PROJECT_RULES.md` §4.2) — self-assessment will instead live as a flag/status on `UserSkill` when that model is added next.
- **`app/db/models/enums.py`** — `EvidenceType` (`WORK_EXPERIENCE`, `PROJECT`, `CERTIFICATION`, `ARTIFACT`, `OTHER`), a Python `str, enum.Enum` mapped to a native Postgres `ENUM` column via SQLAlchemy's `Enum` type.

### `backend/app/core/services/verification_service.py` and `backend/app/core/exceptions.py`

Added 2026-09-25 — the first domain service (the "Service" layer in `API → Service → SQLAlchemy → PostgreSQL`). Plain functions taking a SQLAlchemy `Session`; no HTTP/FastAPI imports, no schema change.

- **`link_evidence(db, user_skill, evidence) -> UserSkillEvidence`** — attaches an `Evidence` record to a `UserSkill`. Raises `EvidenceOwnershipError` if the evidence belongs to a different user, `EvidenceAlreadyLinkedError` if the link already exists. **Never changes status** — linking is not promotion.
- **`set_status(db, user_skill, new_status) -> UserSkill`** — the explicit way to change `UserSkill.status`. `VERIFIED` and `PARTIAL` require ≥1 linked `Evidence` (counted from the database, not a possibly stale collection), otherwise `InsufficientEvidenceError` and the status is unchanged. `PROVISIONAL` and `NOT_VERIFIED` are always allowed (downgrades included).
- **Conventions:** (1) the service **flushes but never commits** — the caller owns the transaction; (2) **this module is the only place that should write `UserSkill.status` or create `UserSkillEvidence` links** — Postgres cannot cheaply enforce "VERIFIED requires evidence" across tables, so callers must go through it. This is a convention, not a database guarantee: nothing stops other code from assigning `status` directly, so keep checking with grep (`\.status\s*=` / `UserSkillEvidence\(` outside this module and tests). (3) Each function calls `db.flush()` first because `SessionLocal` uses `autoflush=False`, so freshly-added objects would otherwise still have `id`/`user_id` of `None`.
- **Exceptions** (`app/core/exceptions.py`): `DomainError` (base) → `EvidenceOwnershipError`, `EvidenceAlreadyLinkedError`, `InsufficientEvidenceError` (evidence rules) and `EmptySkillTextError`, `SkillNameCollisionError`, `AmbiguousSkillMatchError` (skill taxonomy). Pure Python; the future API layer will map them to HTTP responses.
- **Known gaps:** there is no `unlink_evidence` yet — if one is added it must re-check that a `VERIFIED`/`PARTIAL` skill still has ≥1 link. New `UserSkill` rows still get their initial `PROVISIONAL` status from the model default (an insert default, not a service call).

### `backend/app/core/services/skill_service.py`

Added 2026-09-25 — canonical skill resolution and safe taxonomy maintenance (`PROJECT_RULES.md` §6, `ARCHITECTURE.md` §10). Same conventions as `verification_service`: plain functions taking a `Session`, no HTTP knowledge, flush-never-commit, flush before reading (`autoflush=False`). No schema change.

- **`resolve_skill(db, text) -> Skill | None`** — normalizes the text and returns the single `Skill` whose name or alias matches; `None` if nothing matches or the text is blank; raises `AmbiguousSkillMatchError` if it maps to more than one *distinct* Skill (a name match and an alias match to the *same* Skill is fine). **Read-only: never creates a Skill or alias.**
- **`create_skill(db, name, category=None) -> Skill`** — rejects blank names (`EmptySkillTextError`) and any name whose normalized text already belongs to any skill name or alias (`SkillNameCollisionError`, message names the owning skill). Stores the display name as typed, stripped.
- **`add_alias(db, skill, alias) -> SkillAlias`** — same blank + collision checks over the whole namespace, including the skill's *own* name/aliases (an alias equal to its own skill's name is redundant, so rejected).
- **Conventions:** (1) **exact match only, by design** — normalization is only strip + collapse-whitespace + `casefold`; no stemming/punctuation/fuzzy logic, so related technologies are never equivalent (`SQL` ≠ `PostgreSQL`, `NodeJS` ≠ `Node.js`) unless an alias explicitly says so; (2) **lookups never create** skills (anti-hallucination rule); (3) **the backend, not an LLM, owns the final mapping**; (4) names and aliases share **one normalized namespace**, enforced in the service. Matching loads names + aliases and compares in Python (SQL can't collapse internal whitespace portably; fine at taxonomy scale).
- **Read helpers (added with the API, 2026-09-25):** `list_skills(db)` (all skills ordered by name) and `get_skill(db, skill_id)` (lookup by id or `None`) — read-only, additive; existing function logic was not changed. They exist so routes never query SQLAlchemy directly (`API → Service → SQLAlchemy`).
- **Known gaps:** (a) **no DB-level uniqueness** — `skills.name` is only case-sensitively unique and `skill_aliases.alias` has no constraint, so the namespace guarantee holds only for code that goes through this module (a unique index on a stored normalized column is a possible later hardening step, deliberately not added); (b) **no skill/alias deletion or rename functions**; (c) optional related-skill / parent-child relationships from `PROJECT_RULES.md` §6 are not modeled; (d) each lookup reads the whole taxonomy (O(n)) — fine now, revisit if it grows; (e) direct `Skill(...)`/`SkillAlias(...)` construction elsewhere would bypass the checks — keep grepping (`\bSkill\(` / `\bSkillAlias\(` in app code outside this module).

### `backend/app/core/services/comparison_service.py`

Added 2026-09-25 — the deterministic engine that compares a job description's requirements against the user's verified knowledge and stores `ComparisonResult` rows. Same conventions as the other services (plain functions taking a `Session`, no HTTP knowledge, flush-never-commit, flush before reading). No schema change.

- **`compare_job_description(db, job_description) -> list[ComparisonResult]`** — for each `JobRequirement` of the job description (ordered by requirement id, enforced with an explicit `ORDER BY`), creates one **new** `ComparisonResult` and returns them in that order. The user is `job_description.user_id`. Decision rules, first match wins:
  1. `requirement.skill_id` is `None` → `NOT_VERIFIED`, no `user_skill`, reasoning says the requirement is not mapped to a canonical skill + "Not enough verified information."
  2. Skill mapped but the user has no `UserSkill` for `(user_id, skill_id)` → `NOT_VERIFIED`, no `user_skill`, reasoning says no claim is recorded + "Not enough verified information."
  3. `UserSkill` exists → `knowledge_status` = its status, `user_skill` set, and one `ComparisonResultEvidence` link per `Evidence` currently linked to it.
  4. **Defensive cap:** the `UserSkill` says `VERIFIED`/`PARTIAL` but has **zero** linked evidence (data written around `verification_service`) → recorded as `PROVISIONAL`, and the reasoning says the claim was not backed by evidence. The comparison never repeats an evidence-less `VERIFIED`/`PARTIAL` claim.
- **Reasoning** is a fixed template built from record ids and titles only (e.g. `UserSkill #4 is VERIFIED; supported by 2 evidence record(s): #7 'FundsApp repo', #9 'Py cert'.`) — no generated prose, no LLM.
- **Read side (added 2026-09-26):**
  - **`latest_results(db, job_description) -> list[ComparisonResult]`** — for each requirement that has at least one result, its **highest-id** result (ids only grow; timestamps can tie), ordered by requirement id via an explicit `ORDER BY`. One query (a `max(id)` grouped subquery). A requirement that was never compared has no result and is **absent** — never guessed.
  - **`RequirementGap`** — a small frozen dataclass (`requirement`, `result`, and a convenience `skill` property that is `None` for an unmapped requirement). Plain Python, not an ORM model, never persisted; named to avoid confusion with a `SkillGap` table, which deliberately does not exist.
  - **`skill_gaps(db, job_description) -> list[RequirementGap]`** — `latest_results` minus `VERIFIED` (so `PARTIAL`, `PROVISIONAL`, `NOT_VERIFIED`), ordered required-before-optional, then requirement id. Unmapped requirements **are** gaps (`skill is None`). `is_required` affects only the ordering, never inclusion or status.
  - **A skill gap is derived, never stored** (see `ARCHITECTURE.md` §4): storing it would duplicate `ComparisonResult` and go stale when evidence is added — e.g. after linking evidence + `VERIFIED` + a re-run, the requirement drops out of `skill_gaps` while its older `PROVISIONAL`/`NOT_VERIFIED` rows remain as history. Both functions are **read-only and never trigger a comparison**. A table can be added later only if gap-specific state (priority/dismissed/notes) is ever needed.
- **Conventions:** (1) **deterministic** — same data, same result; (2) **reports, never promotes** — it reads `UserSkill.status` but never writes it, never modifies `UserSkill`/`Evidence`/their links, and never calls `verification_service`; (3) **append-only snapshots** — every run adds new rows and never updates or deletes older ones; the current state is read back with `latest_results`; (4) `JobRequirement.is_required` does **not** influence status; (5) **no `cv_status` yet** — deferred until `CVSkillPresence` exists; (6) **requirement extraction is a separate step** (`requirement_service`, below) — this only compares requirements that already exist.
- **Known gaps / still pending:** HTTP endpoints and `cv_status`.

### LLM boundary: `app/ai/schemas.py`, `app/ai/client.py`, `app/core/services/requirement_service.py`

Added 2026-09-26 — requirement extraction where the **LLM is an untrusted proposer**. **There is no real LLM, provider, prompt, API key or network code yet**: only an interface, a typed schema, the validating service, and a fake extractor in the tests. No schema change, no API endpoint.

- **`ExtractedRequirement`** (`text`, `is_required=True`, `skill_mention=None`) and **`ExtractionResult`** (`requirements: list[...]`) in `app/ai/schemas.py` — the structured-output contract. Shape/types only; no business rules. `skill_mention` is a *name/alias mention*, never a skill id.
- **`RequirementExtractor`** — a `typing.Protocol` in `app/ai/client.py` (per `FOLDER_STRUCTURE.md`: "provider-agnostic LLM client interface") with one method, `extract_requirements(raw_text) -> ExtractionResult`. Its sole job is text → typed proposal; it knows nothing about the database. The real LLM-backed implementation will plug in later behind it (`app/ai/providers/`).
- **`extract_requirements(db, job_description, extractor) -> ExtractionOutcome`** (`requirement_service.py`) where `ExtractionOutcome` is a frozen dataclass of `accepted: list[JobRequirement]` and `rejected: list[RejectedRequirement]` (a frozen dataclass of the `proposal` and a fixed `reason` string). Order of operations:
  1. Flush, then check the **database** (not a possibly stale relationship) for any existing `JobRequirement` of this job description; if any, raise `RequirementsAlreadyExistError` (HTTP 409) **before calling the extractor** — no LLM cost or side effects when refused, and requirements are never silently duplicated.
  2. Call the extractor once with `raw_text`. If it raises, the exception propagates and nothing is stored.
  3. For each proposal, in order: blank text → rejected (`"blank requirement text"`); **grounding check** fails → rejected (`"not found in job description text"`); duplicate (after normalization) of an earlier accepted proposal → rejected (`"duplicate requirement text"`, first wins); otherwise accepted.
  4. Accepted proposals become `JobRequirement` rows (`requirement_text` = proposed text stripped, `is_required` = proposed flag), flushed, returned in creation order.
- **Grounding check (strict on purpose):** the proposed text must appear in the job description's `raw_text`, compared with `skill_service.normalize_text` (strip, casefold, collapse whitespace — the *same* helper `skill_service` uses; it was renamed from private `_normalize` to public `normalize_text`, no behavior change). Only case/whitespace differences are tolerated; a **paraphrase is rejected**. That costs recall but can never admit a fabricated requirement; loosening it is a later decision to make with evidence. **Known limitation:** it is a substring check, so a very short proposal (e.g. one or two letters) can match inside a longer word — a word-boundary rule is a possible later tightening.
- **Skill mapping only through `skill_service.resolve_skill(skill_mention)`** (unmodified, read-only). No match, a blank/`None` mention, or `AmbiguousSkillMatchError` → `skill_id` stays `None` (never guessed; a taxonomy problem never fails the whole extraction). **The LLM cannot create skills** — a test asserts the `Skill`/`SkillAlias` counts don't change for an unknown mention.
- **Rejects are returned, not persisted**, so the caller can see what the model proposed and why it was dropped.
- **Conventions:** plain functions taking a `Session`, no HTTP knowledge, flush-never-commit (a test rolls back after the call and finds nothing persisted), no writes to `UserSkill`/`ComparisonResult`.
- **Still pending:** the real LLM provider implementation and its prompt, an API endpoint that runs extraction, and any re-extraction workflow (today a re-run is simply refused).

### API layer: `backend/app/api/skills.py`, `app/api/errors.py`, schemas in `app/core/models.py`

Added 2026-09-25 — the first HTTP layer. No schema change, no auth, no user scoping.

**Endpoints** (`app/api/skills.py`, router prefix `/skills`; each route uses `db: Session = Depends(get_db)`, except the two CV routes below which are per-user):

| Method + path | Calls | Success | Notes |
|---|---|---|---|
| `POST /skills` | `create_skill` | `201` `SkillResponse` | body `{name, category?}` |
| `GET /skills` | `list_skills` | `200` `list[SkillResponse]` | ordered by name |
| `GET /skills/resolve?text=...` | `resolve_skill` | `200` `SkillResponse` | `404 {"detail": ...}` if no match; **read-only, never creates anything**; declared before any future `/{skill_id}` GET so it cannot be shadowed |
| `POST /skills/{skill_id}/aliases` | `get_skill` + `add_alias` | `201` `SkillResponse` (updated skill) | body `{alias}`; `404` if the skill id doesn't exist |
| `PATCH /skills/{skill_id}/cv-presence` | *(upsert, no service call — see below)* | `200` `CVPresenceResponse` | body `{present}`; `404` if the skill id doesn't exist; **user-scoped** (`Depends(get_current_user)`) |
| `GET /skills/{skill_id}/cv-status` | `cv_service.combined_status` (unmodified) | `200` `CVStatusResponse` | `404` if the skill id doesn't exist; **user-scoped**, read-only, no commit |

**The two CV routes, added 2026-09-29:** finally give `CVSkillPresence` and `cv_service` a way to be reached over HTTP (both existed before this with no endpoint at all). `PATCH .../cv-presence` is an **upsert**, deliberately unlike `claim_skill`'s check-then-`409` in `user_skills.py`: restating a fact about your own CV isn't a conflict the way a duplicate skill claim is, and `CVSkillPresence`'s `(user_id, skill_id)` unique constraint already guarantees at most one row — the route looks the row up, updates `present` in place if found, creates it if not, then commits. There is no service call here because there's no business rule beyond "the skill must exist" — same reasoning as `JobDescription`'s and `Evidence`'s own creation having no service. `GET .../cv-status` calls `cv_service.combined_status` exactly as it already existed (not modified) and does not commit, same reasoning as `GET .../gaps` in `job_descriptions.py`: nothing to commit, and the one write a request could ever need (bootstrapping the user) already happened inside `get_current_user`.

**Conventions**
- **Routes are thin:** they call `skill_service` (or, for the two CV routes, `cv_service`/`CVSkillPresence` directly, since there's no business rule to delegate to a service) and nothing else — no business rules in the route, **no `try/except` for `DomainError`**.
- **The route owns the transaction:** services flush but never commit, so each write route calls `db.commit()` after a successful service call. If the service raises, the route never reaches `commit()`; `get_db` closes the session, which rolls back.
- **Schemas are separate from ORM models** and live in `app/core/models.py` (per `FOLDER_STRUCTURE.md`): `SkillCreate`, `AliasCreate`, `SkillResponse` (`id`, `name`, `category`, `aliases: list[str]` — alias *text* only, built from the ORM object with `from_attributes`). Schemas enforce **shape/types only**; blank/collision/ambiguity rules stay in `skill_service`.
- **One app-wide error handler** (`app/api/errors.py`, registered in `main.py`) maps `DomainError` → `{"detail": "<message>"}` (FastAPI's own error shape):

| DomainError | HTTP status |
|---|---|
| `EmptySkillTextError` | 422 |
| `SkillNameCollisionError` | 409 |
| `AmbiguousSkillMatchError` | 409 |
| `EvidenceOwnershipError`, `EvidenceAlreadyLinkedError`, `InsufficientEvidenceError` | 409 (mapped now, not yet used by any endpoint) |
| `RequirementsAlreadyExistError` | 409 |
| any other `DomainError` subclass | 400 |

  Subclasses of a mapped error inherit its status (the handler walks the class hierarchy).
- **(Historical: written before auth and before per-account skills, see the 2026-12-15 update at the end.) No auth yet, and skills were a shared taxonomy** — so these endpoints take no user identity. Auth must be added before any deployment (`ARCHITECTURE.md` §16).
- **Tests** (`tests/test_skills_api.py`) use `TestClient` with `app.dependency_overrides[get_db]` → in-memory SQLite (`StaticPool` + `check_same_thread=False`, needed because `TestClient` runs the app in another thread; override cleared after every test).
- **Still pending:** endpoints for everything else (`/experience`, `/projects`, `/job-descriptions`, `/comparisons`, `/learning`), skill rename/delete and `GET /skills/{id}`, and any endpoint that uses `verification_service` / `comparison_service`.

### Single-hardcoded-user bootstrap: `app/core/services/user_service.py`, `app/dependencies.py`, `app/api/me.py`

Added 2026-09-27 — this system runs as **one fixed user account**. There is no auth, no login, and **no `user_id` ever appears in any request** (path, query, or body) — a grep across `app/api/*.py` and `app/core/models.py` confirms it.

- **`user_service.DEFAULT_USER_EMAIL`** (`"me@career-ai.local"`) — a fixed constant, deliberately **not configurable**. This is a single-user bootstrap, not multi-tenant auth, so nothing about it should look like a setting.
- **`get_or_create_default_user(db) -> User`** — looks up the `User` by that email; creates it (email only, `full_name` stays `None`) on first use. Flushes before the lookup so a pending user added earlier in the same session is found rather than colliding with the unique-email constraint on insert. Same convention as every other service: **it does not commit.** Plumbing, not a domain rule — it decides nothing about verification, taxonomy, or comparisons.
- **`get_current_user(db)` in `app/dependencies.py`** — a FastAPI dependency (not a service) that calls `get_or_create_default_user` and then **does commit**. This is the one deliberate exception to "services flush, routes commit": the dependency runs *before* the route body, so the user must already be durably in the database before anything downstream in the same request — the route's own service calls (which may reference `user_id`) and the route's own commit — can safely rely on it existing. It is narrow bootstrap plumbing, not a new pattern.
- **`GET /me` (`app/api/me.py`)** — the proof endpoint. `user: User = Depends(get_current_user)`; the route does nothing but return what the dependency resolved. Response schema `UserResponse` (`id`, `email`, `full_name`).
- **Looking ahead:** `/job-descriptions`, `/user-skills` and `/evidence` (below) all do exactly this. A dedicated `/comparisons` is still not built (comparing/gaps live under `/job-descriptions/{id}/...`).

### Job-descriptions API: `app/api/job_descriptions.py`, `app/ai/providers/stub_extractor.py`, schemas in `app/core/models.py`

Added 2026-09-28 — the first end-to-end path over HTTP: create a job description, extract its requirements, compare them against verified knowledge, read the gaps. No schema change; wires up `requirement_service` and `comparison_service` exactly as they already were.

**Routes** (prefix `/job-descriptions`; every route takes `user: User = Depends(get_current_user)`, no route or schema takes a `user_id`):

| Method + path | Calls | Success | Notes |
|---|---|---|---|
| `POST ""` | *(built directly — see below)* | `201` `JobDescriptionResponse` | body `{raw_text, title?, company?, source_url?}` |
| `GET "/{id}"` | — | `200` `JobDescriptionResponse` (with `requirements`) | `404` if missing or not owned |
| `POST "/{id}/extract"` | `requirement_service.extract_requirements` | `200` `ExtractionResponse` (`accepted`/`rejected`) | `404` ownership check; `RequirementsAlreadyExistError` flows to the existing handler → `409` |
| `POST "/{id}/compare"` | `comparison_service.compare_job_description` | `200` `list[ComparisonResultResponse]` | `404` ownership check; append-only, so calling twice doubles the stored count |
| `GET "/{id}/gaps"` | `comparison_service.skill_gaps` | `200` `list[GapResponse]` | `404` ownership check; **read-only, no commit** — `skill_gaps` only reads, and the one write this request could ever need (bootstrapping the user) already happened and committed inside `get_current_user` |

**Ownership check is 404, never 403 — and lives in the API layer, not a service.** A missing id and an id that exists but belongs to someone else return the *exact same* 404 body, so a response can never be used to learn whether some other user's job description id exists. This is a decision about what an HTTP response is allowed to reveal, not a business rule about data, so it belongs in `job_descriptions.py`'s one shared helper (`_get_owned_job_description`) rather than in a service — `requirement_service` and `comparison_service` already take a `JobDescription` object, not an id, so they never need to know about ownership at all.

**`POST ""` has no service call.** There is no business rule to enforce beyond shape, which Pydantic's `JobDescriptionCreate` already checks — no blank check, no uniqueness, nothing like `create_skill`'s collision rules. So the route builds the `JobDescription` row directly, the same way `SkillCreate` itself needs no service (only `create_skill`'s actual rules warrant one).

**The stub extractor (`app/ai/providers/stub_extractor.py`) — REMOVED 2026-10-01, replaced as the default by `SkillListExtractor`; see "The skill-list matcher" section below.** Historical description: `NoOpRequirementExtractor` — **a TEMPORARY placeholder**, always returns zero proposed requirements. It never guesses, matching the same anti-hallucination stance as everything else in this project. It's wired as the *default* via `get_requirement_extractor` in `app/dependencies.py`, a module-level singleton (it holds no state) — so `/extract` is a real, provable endpoint today. **Swapping in a real LLM-backed provider later means changing only that one dependency; no endpoint or service changes.** Tests override the dependency with a fake extractor to exercise real accept/reject behavior over HTTP.

**New schemas** (`app/core/models.py`): `JobDescriptionCreate`, `JobDescriptionResponse`, `JobRequirementResponse`, `RejectedRequirementResponse`, `ExtractionResponse`, `ComparisonResultResponse`, `GapResponse`. Two of these needed something other than `SkillResponse`'s `field_validator(mode="before")` pattern: `JobRequirementResponse.skill_name` and `ComparisonResultResponse.evidence_ids` have **no matching attribute at all** on their ORM source (`JobRequirement` has `.skill`, not `.skill_name`; `ComparisonResult` has `.evidence_links`, not `.evidence_ids`) — a per-field `from_attributes` lookup fails before a `field_validator` ever runs (confirmed: raises `pydantic.ValidationError: Field required`). Both use `model_validator(mode="before")` instead, which intercepts the whole source object first. `RejectedRequirementResponse` and `GapResponse` build from `requirement_service`'s/`comparison_service`'s plain dataclasses (not ORM objects) via small `from_rejection`/`from_gap` classmethods rather than `from_attributes`.

**Still pending:** `DELETE`/update on any of this, and — still — the real LLM provider implementation. Evidence-linking and user-skill endpoints are now done (below).

### User-skills API: `app/api/user_skills.py`

Added 2026-09-29 — thin routes over `verification_service` (unchanged) and `skill_service.get_skill` (unchanged). No schema change.

| Method + path | Calls | Success | Notes |
|---|---|---|---|
| `POST "/user-skills"` | `skill_service.get_skill` + explicit checks | `201` `UserSkillResponse` | `404` if `skill_id` doesn't exist; `409` if already claimed |
| `GET "/user-skills"` | — | `200` `list[UserSkillResponse]` | the current user's claims only, ordered by skill name |
| `POST "/user-skills/{id}/evidence-links"` | `verification_service.link_evidence` | `201` `UserSkillResponse` (updated) | `404` if the claim isn't owned, or the evidence id doesn't exist at all; `409` (`EvidenceAlreadyLinkedError`/`EvidenceOwnershipError`, already mapped) for a duplicate link or evidence owned by someone else |
| `POST "/user-skills/{id}/status"` | `verification_service.set_status` | `200` `UserSkillResponse` | `404` ownership check; `409` (`InsufficientEvidenceError`, already mapped) for `VERIFIED`/`PARTIAL` with no linked evidence |

**Two decisions, made and documented in the router's own docstring:**
- **Claiming the same skill twice is checked explicitly in the route and returns `409`**, rather than letting `UserSkill`'s DB-level unique constraint (`uq_user_skill`) fail. **Mutation-checked:** removing that check turned the failure into a raw, unhandled `sqlite3.IntegrityError` instead of a clean `{"detail": ...}` body — confirming exactly the trade-off the docstring describes. There's exactly one caller of "create a UserSkill" today (this route); if a second appears, this belongs in a small `user_skill_service`.
- **Linking evidence checks that the evidence *exists* (404 if not), but deliberately does *not* check whether it's *owned* by the current user** — that's `verification_service.link_evidence`'s own job (`EvidenceOwnershipError` → 409, already mapped), so the route doesn't duplicate the service's rule.
- Same "404, never 403" ownership helper pattern as `job_descriptions.py` (`_get_owned_user_skill`).

### Evidence API: `app/api/evidence.py`

Added 2026-09-29 — thin routes; `POST` builds the `Evidence` row directly (no service), same reasoning as `JobDescriptionCreate`: no business rule beyond shape, which `EvidenceCreate.evidence_type: EvidenceType` already enforces via Pydantic.

| Method + path | Success | Notes |
|---|---|---|
| `POST "/evidence"` | `201` `EvidenceResponse` | body `{evidence_type, title, description?, url?, work_experience_id?, project_id?, education_id?}` |
| `GET "/evidence"` | `200` `list[EvidenceResponse]` | the current user's evidence only, ordered by `created_at` |

**Sub-record ownership is checked at creation time:** if `work_experience_id`/`project_id`/`education_id` is given, it must exist **and** belong to the current user, or the route responds `404` — extending the same "exists-and-mine, or 404" rule `job_descriptions.py` established, via one small local helper (`_require_owned_reference`), reused for all three reference types.

**New schemas** (`app/core/models.py`): `UserSkillCreate`, `UserSkillResponse`, `EvidenceCreate`, `EvidenceResponse`, `EvidenceLinkCreate`, `StatusUpdate`. `UserSkillResponse.skill_name` needed `model_validator(mode="before")` — same reason as `JobRequirementResponse.skill_name`: `UserSkill` has `.skill`, not `.skill_name`, so a per-field `from_attributes` lookup fails before a `field_validator` would run. `EvidenceCreate.evidence_type` and `StatusUpdate.status` are typed directly as `EvidenceType`/`VerificationStatus`, so Pydantic itself rejects a bad value with `422` before any route code runs — the same "schemas validate shape/types only" convention, since these two are fixed, known enums rather than free text.

**Mutation-checked and caught:** the evidence sub-record ownership check (removing it let a foreign-owned reference through instead of `404`), and the `user_skills.py` ownership check (removing it let a not-owned claim's evidence-link/status routes proceed instead of `404`).

### `backend/app/core/services/cv_service.py`

Added 2026-09-29 — combines `UserSkill.status` and `CVSkillPresence.present` into one read-only view with a recommendation. Same shape as `comparison_service`'s read side (`latest_results`/`skill_gaps`): derives a view from two independently-changing facts without storing anything new. **Read-only — writes nothing, including no `CVSkillPresence`** (there is still no way to create/update one; that's a separate future task). No schema change.

- **`CVStatus`** — a plain Python `str, enum.Enum` (`PRESENT`, `MISSING_FROM_CV`, `NOT_PRESENT`), **not** mapped to any database column.
- **`CombinedSkillStatus`** — a frozen dataclass: `skill`, `knowledge_status` (`VerificationStatus | None`), `cv_status`, `recommendation` (`str | None`).
- **`combined_status(db, user, skill) -> CombinedSkillStatus`** — the view for one `(user, skill)` pair.
- **`combined_status_for_all(db, user) -> list[CombinedSkillStatus]`** — every skill with a `UserSkill` **or** `CVSkillPresence` row for that user (a skill with neither is excluded — nothing to say about it), ordered by skill name then id. **Three queries total** (this user's `UserSkill`s, this user's `CVSkillPresence`s, the relevant `Skill`s), joined in Python — not one query per skill.
- **The exact decision table** (generalizes `PROJECT_RULES.md` §5's two worked examples to all 10 combinations; implemented once, in a shared internal `_derive` helper, so it can't drift between the two public functions):

  | `cv_present` | `knowledge_status` | `cv_status` | `recommendation` |
  |---|---|---|---|
  | `True` | any | `PRESENT` | "listed on your CV without verified evidence…" if `knowledge_status` is `None`/`NOT_VERIFIED`/`PROVISIONAL`; else `None` |
  | `False` | `VERIFIED` or `PARTIAL` | `MISSING_FROM_CV` | "Consider adding {skill} to your CV — you have {status} evidence for it." |
  | `False` | `PROVISIONAL`, `NOT_VERIFIED`, or `None` | `NOT_PRESENT` | `None` |

- **`None` vs `NOT_VERIFIED` are kept distinct in the output** — `None` means "never claimed," `NOT_VERIFIED` means "an explicit claim exists and isn't backed by evidence." Neither function collapses this distinction anywhere.
- **Mutation-checked, all four caught:** removing the `MISSING_FROM_CV` branch, removing the "unproven but on CV" recommendation, including skills with neither row in `combined_status_for_all`, and dropping the user filter (leaking another user's rows) — each broke exactly the test named for it, then the file was restored byte-identical.
- **Still pending:** an API endpoint to *read* this view, and — separately — any way to *write* a `CVSkillPresence` at all (no service or endpoint creates/updates one yet).

### `backend/app/db/models/__init__.py`

```python
from app.db.models.skill import Skill
from app.db.models.skill_alias import SkillAlias
from app.db.models.user import User
from app.db.models.project import Project
from app.db.models.work_experience import WorkExperience
from app.db.models.education import Education
from app.db.models.evidence import Evidence
from app.db.models.user_skill import UserSkill, UserSkillEvidence
from app.db.models.job_description import JobDescription
from app.db.models.job_requirement import JobRequirement
from app.db.models.comparison_result import ComparisonResult, ComparisonResultEvidence

__all__ = [
    "Skill", "SkillAlias", "User", "Project", "WorkExperience", "Education", "Evidence",
    "UserSkill", "UserSkillEvidence", "JobDescription", "JobRequirement",
    "ComparisonResult", "ComparisonResultEvidence",
]
```

This centralizes model registration. `alembic/env.py` imports `app.db.models`, which triggers this file and populates `Base.metadata`.

### `backend/alembic/env.py`

```python
from database import Base, DATABASE_URL
from app.db import models  # noqa: F401

config.set_main_option("sqlalchemy.url", DATABASE_URL)
target_metadata = Base.metadata
```

### Existing Migrations

Nine migrations exist, applied in order, all consistent with the models (`alembic current` → `845323acae55 (head)`, `alembic check` reports no drift):

- `c844c1e832a2_create_skills_table.py`
- `8ac9a8427368_create_skill_aliases_table.py`
- `fdf101337f27_create_users_table.py`
- `dc3241d510d0_create_projects_work_experiences_.py` — creates `projects`, `work_experiences`, `educations` together (one migration for the sibling group, per the "coherent group of models" convention).
- `a2829026c599_create_evidence_table.py` — creates `evidence` plus the `evidence_type` Postgres enum type. Its `downgrade()` was hand-edited to also drop the enum type (Alembic's autogenerate doesn't do this itself, which would otherwise break a downgrade→upgrade cycle).
- `2e2ab2aa40bd_create_user_skills_and_user_skill_.py` — creates `user_skills` (with the `verification_status` Postgres enum type and a `(user_id, skill_id)` unique constraint) and the `user_skill_evidence` join table. Its `downgrade()` also drops the enum type; this migration **owns** `verification_status`.
- `e78e547c3ccc_create_job_descriptions_table.py` — creates `job_descriptions`.
- `ed7c26469959_create_job_requirements_table.py` — creates `job_requirements`.
- `845323acae55_create_comparison_results_and_.py` — creates `comparison_results` and the `comparison_result_evidence` join table. It **reuses** the existing `verification_status` type via `postgresql.ENUM(..., create_type=False)` (autogenerate emitted a plain `sa.Enum`, which would have tried to re-create the type — corrected by hand), and its `downgrade()` deliberately does **not** drop the type because `user_skills` still uses it.
- `8b7d8f0de9ae_create_cv_skill_presences_table.py` — creates `cv_skill_presences` (`present` is a plain `Boolean`, no enum involved, so no downgrade hand-edit was needed — autogenerate's output was used as-is after review).

The SQL below covers the tables from the first five migrations only (later tables are described in §10 and in their model files' docstrings):

```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR NOT NULL UNIQUE,
    full_name VARCHAR,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE projects (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    name VARCHAR NOT NULL,
    description TEXT,
    role VARCHAR,
    url VARCHAR,
    start_date DATE,
    end_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE work_experiences (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    company VARCHAR NOT NULL,
    role VARCHAR NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE educations (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    institution VARCHAR NOT NULL,
    degree VARCHAR,
    field_of_study VARCHAR,
    start_date DATE,
    end_date DATE,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TYPE evidence_type AS ENUM ('WORK_EXPERIENCE', 'PROJECT', 'CERTIFICATION', 'ARTIFACT', 'OTHER');

CREATE TABLE evidence (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    evidence_type evidence_type NOT NULL,
    title VARCHAR NOT NULL,
    description TEXT,
    url VARCHAR,
    work_experience_id INTEGER REFERENCES work_experiences(id),
    project_id INTEGER REFERENCES projects(id),
    education_id INTEGER REFERENCES educations(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### Frontend skeleton: `frontend/`, plus CORS in `backend/app/main.py`

Added 2026-09-29 — Phase 2 begins with the bare minimum needed to prove the frontend can talk to the backend at all. **This is intentionally unstyled** — no component library, no design system, one plain page. A real design pass is a separate, later task.

- **`frontend/`** — a standard `create-next-app` scaffold: App Router, TypeScript, Tailwind CSS, ESLint, matching `FOLDER_STRUCTURE.md`'s documented `app/`, `public/`, `package.json`, `tsconfig.json` layout. Two things `FOLDER_STRUCTURE.md` also lists — `components/` and `styles/` — were **not** created: nothing in this task needed them, and creating empty directories ahead of an actual feature would be the same kind of premature structure the backend has avoided throughout (no generic repository, no unused abstractions). `tailwind.config.ts` also doesn't exist: this Next.js version ships Tailwind v4, which configures via CSS (`app/globals.css` + `postcss.config.mjs`) rather than a JS/TS config file — `FOLDER_STRUCTURE.md` predates that change.
- **`frontend/lib/api.ts`** — one small typed helper, `apiGet<T>(path)`, plus an `ApiError` class carrying the HTTP status. Base URL from `NEXT_PUBLIC_API_BASE_URL` (the `NEXT_PUBLIC_` prefix is required by Next.js for any env var that needs to be readable in the browser, not just during the server build), defaulting to `http://127.0.0.1:8000`. `frontend/.env.local.example` documents it, same pattern as `backend/.env.example`; a real `frontend/.env.local` is gitignored (the root `.gitignore` already covers `.env.local`/`.env.*.local` at any depth, so nothing needed adding there).
- **`frontend/app/page.tsx`** — replaces the default scaffold page entirely. A client component (`"use client"`) that calls `GET /health` and `GET /me` on load via `useEffect`, and renders one of three states: loading, loaded (prints the raw JSON), or error. No routing, no other pages. (Its inline `style={{...}}` was later replaced with Tailwind utility classes once the design tokens below existed — see the next section.)
- **CORS (`backend/app/main.py`)** — `CORSMiddleware` added, allowing only `http://localhost:3000` and `http://127.0.0.1:3000`. Deliberately **not** `"*"`: there's no auth yet, so this stays a narrow, explicit allow-list, commented in the code as dev-only and due for revisiting once real auth exists. No other backend behavior changed — confirmed by the full test suite still passing (185 tests) and `alembic check` still reporting no drift.
- **Verified end to end**, from the command line (no real browser/screenshot tooling available in this environment): `npm run build` compiles and type-checks with no errors; with both dev servers running, `curl http://127.0.0.1:8000/health` and `.../me` returned real data from the live database; an `OPTIONS` preflight from `Origin: http://localhost:3000` came back with `access-control-allow-origin: http://localhost:3000`, confirming the CORS allow-list actually works; `curl http://localhost:3000/` returned the correct server-rendered HTML shell (title, the page's own markup, the initial "Loading…" text) — the post-fetch rendered data itself only appears after client-side JavaScript runs in a real browser, which `curl` cannot execute, so that specific detail is asserted by code review and the direct backend `curl` checks above, not observed directly.
- **A harmless side effect worth knowing about:** running `next dev` auto-generates `frontend/AGENTS.md` and `frontend/CLAUDE.md` — Next.js's own notice to AI coding tools about this Next.js version's API changes, regenerated by `next dev` every time it runs (the file says as much). Left in place rather than fought, since deleting it would just have it reappear on the next `npm run dev`.
- **Still pending (as of this task):** any real page beyond the proof page, `components/`/`styles/` (only when an actual feature needs them), a real design pass, and connecting any of the existing backend endpoints beyond `/health`/`/me`. **All addressed by the next section, added the same day.**

### Design tokens, shared header, and the first real page: `/skills`

Added 2026-09-29 — the first page that's actually functional, not just a proof of connection: it lists real skills, shows real verification/CV status, and lets you create a skill and toggle CV presence, all against the unmodified backend. No backend change in this task; CORS already allowed it.

- **Design tokens (`frontend/app/globals.css`)** — colors and fonts defined **once**, as Tailwind v4 theme variables (`@theme`), not a `tailwind.config.ts` (see the note in the previous section on why this Next.js version doesn't use one). Every `--color-x` variable automatically becomes Tailwind utilities `bg-x`/`text-x`/`border-x`; every `--font-x` becomes `font-x`. Colors: `ground`/`surface`/`ink`/`ink-soft`/`line` (neutrals), `accent`/`accent-soft` (teal), `warm`/`warm-soft` (amber), and four status pairs — `verified`, `partial`, `provisional`, `not-verified` (each with a matching `-bg`). Fonts, via `next/font/google` (not a manual `<link>`, so Next.js self-hosts them): **Fraunces** → `font-display` (headings), **IBM Plex Sans** → `font-sans` (body, the default), **IBM Plex Mono** → `font-mono` (badges/data labels). The scaffold's original Geist fonts and light/dark `--background`/`--foreground` scheme were removed — no dark palette was specified in this task, so introducing a half-finished dark mode would have meant guessing colors nobody gave.
- **`frontend/components/AppHeader.tsx`** (restyled in task 52: active-page highlight, all five links; see "Visual design pass, slice 1") — the wordmark, three nav links (`Dashboard` → `/`, `Skills` → `/skills`, `Job Descriptions` → `/job-descriptions`, the last one a deliberate 404 for now — no page exists yet), and a user-email chip. Wired into `app/layout.tsx` once, so it appears above every page automatically — **`app/page.tsx` itself needed no edit for the header to appear above it**, only for its own inline styles to be replaced with the new tokens.
- **`frontend/lib/useMe.ts`** — the `GET /me` fetch-and-three-state logic already proven on the home page, pulled out into one small reusable hook rather than copy-pasted a second time for the header's chip. The home page's own `/health` + `/me` proof code was **left as its own inline logic, unchanged** — it's a different use case (showing the raw JSON of both calls together, not just an email), so sharing the hook there too would have meant restructuring proven code for a debatable gain; not done.
- **`frontend/lib/types.ts`** — `Skill`, `CVStatus` (the three-value string union), `CVStatusResponse`, and `User`, copied field-for-field from `backend/app/core/models.py`. `User` wasn't named in the task's own list but was needed by both `useMe` and the pre-existing home page, so it was added as a small, clearly-justified extra rather than left undefined.
- **`frontend/lib/api.ts`** — gained `apiPost`/`apiPatch` alongside the existing `apiGet`, all three now sharing one internal `request` helper. Error handling was tightened here too: if the backend's error body has a plain string `detail` (which is exactly what `EmptySkillTextError`/`SkillNameCollisionError` produce — see `app/api/errors.py`), that exact message becomes the thrown `ApiError`'s message, instead of a generic "responded with 409".
- **`frontend/app/skills/page.tsx`** — the page itself:
  - Fetches `GET /skills`, then — for every skill — a separate `GET /skills/{id}/cv-status`. **This is a deliberate N+1 request pattern**, called out rather than hidden: at this scale (a handful of skills) it's harmless, and there's no "cv-status for all skills at once" endpoint to use instead; building one would be adding a new backend endpoint this task explicitly wasn't scoped for.
  - Renders a table: name, category, a knowledge-status badge, and a **clickable** CV-status badge (a real `<button>`, not just styled text) that calls `PATCH .../cv-presence` to flip `present` and refetches just that one row — the rest of the table doesn't reload.
  - A small form (name + optional category) calling `POST /skills`; on a `409` (duplicate) or `422` (blank name) it shows the backend's own `detail` message inline, not a generic one.
  - **Two small color choices that weren't specified by the task, made and noted here:** a skill with `knowledge_status: null` (no claim at all) gets a neutral `line`/`ink-soft` badge labeled "no claim" — deliberately not reusing any of the four real status colors, since none of them mean "no claim exists." The three `cv_status` values also had no assigned colors in the task's token list, so `present` → `accent` (teal, positive), `missing_from_cv` → `warm` (amber, the actionable one), `not_present` → neutral, matching the same reasoning as the "no claim" choice.
- **Verified**, from the command line (same limitation as before — no browser/screenshot tooling here): `npm run build` compiled and type-checked with no errors (routes `/`, `/skills` both listed). Rather than relying on `curl`ing `/skills`' raw HTML (which — like the home page — only shows the pre-fetch "Loading…" shell, since this is a client component), the exact sequence of backend calls the page makes was reproduced by hand: created a real skill via `curl`, fetched its `cv-status` (`knowledge_status: null`, `cv_status: "not_present"`, matching the "no claim" / neutral badge), `PATCH`ed `present: true` and refetched (`cv_status` flipped to `"present"`), and triggered both the `409` duplicate-name and `422` blank-name cases directly — all four responses matched exactly what the page's code would render. The compiled JS bundle for `/skills` was also checked directly and confirmed to contain the `cv-status`/`cv-presence`/`skills` path fragments. The backend test suite was re-run (185 passed, unchanged) to confirm nothing there was touched.
- **A live-database note:** verification was run against dev servers the user already had running from a previous session (both ports were already in use, and a `users` row already existed) — those servers and that pre-existing row were left completely alone; only the one skill (and its resulting CV-presence row) created *for this verification* were deleted afterward, confirmed back to 0 rows.
- **Still pending (as of this task):** the Dashboard and Job-Descriptions pages (both link 404 for now), a skill-detail view, alias UI, a real design/visual pass beyond having the tokens defined, and a "no claim"/CV-status color decision that's mine, not the task's, so worth a second look later. **The Job-Descriptions page is addressed by the next section, added the same day.**

### The second real page: `/job-descriptions`, and a shared `StatusBadge`

Added 2026-09-29 — the second functional page, wired to the same unmodified backend. No backend change in this task either.

- **`frontend/components/StatusBadge.tsx`** — the knowledge-status badge (verified/partial/provisional/not-verified/"no claim") was, until now, written once inline inside `app/skills/page.tsx`. Since this new page needs the exact same badge, that logic was pulled out into its own small component (`status: string | null` in, colored `<span>` out) rather than being copy-pasted a second time. `app/skills/page.tsx` was updated to import and use it — its own copy of `knowledgeBadgeClasses`/`knowledgeBadgeLabel` was deleted, nothing else there changed.
- **`frontend/lib/types.ts`** — gained `JobDescription`, `JobRequirement`, `ExtractionResponse`, `ComparisonResult`, and `Gap`, copied field-for-field from `backend/app/core/models.py`'s `JobDescriptionResponse`/`JobRequirementResponse`/`ExtractionResponse`/`ComparisonResultResponse`/`GapResponse`.
- **`frontend/app/job-descriptions/page.tsx`** — the page itself:
  - A form: a required textarea for the raw job text, plus optional title/company/source-url fields.
  - On submit, it calls four backend endpoints **in sequence, waiting for each to finish before starting the next**: `POST /job-descriptions` (create) → `POST .../extract` → `POST .../compare` → `GET .../gaps`. A small "Creating…" / "Extracting…" / "Comparing…" / "Loading gaps…" label tracks which step is currently running, so a slow step doesn't look like the page has frozen.
  - **Extraction currently always returns zero accepted requirements, by design** — there's no real AI reader wired in yet, only a safe placeholder (`NoOpRequirementExtractor`, see §13) that refuses to invent requirements rather than guess badly. The page treats this as the expected, honest case: it shows a plain explanatory note ("No requirements were found. The real AI reader isn't connected yet…") instead of an error banner. If requirements ever are accepted (once a real extractor exists), the page renders each one with `StatusBadge` (matched to its comparison result by `job_requirement_id`) and a gaps list below it, each gap showing the requirement text, its status badge, and the mapped skill name (or "not mapped to a skill" when `skill_name` is `null`).
  - **No list/history page** — the backend has no `GET /job-descriptions` (list-all) endpoint, only `GET /job-descriptions/{id}`, so this page is deliberately single-shot: analyze one, see its results, then "Analyze another job description" just clears the form and results state. A real list page is a **noted gap for later**, not something added here.
  - Real errors (e.g. a `409` if requirements somehow already exist for that job description) show the backend's own `detail` message, same pattern as the Skills page's form errors.
- **Verified**, from the command line: `npm run build` compiled and type-checked cleanly (routes `/`, `/skills`, `/job-descriptions` all listed). The exact four-call sequence was reproduced by hand against the live backend: `POST /job-descriptions` with real text (`201`, got back id `1`), `POST .../extract` → `{"accepted":[],"rejected":[]}` (confirms the "no requirements found" honest-message branch is what a real run hits today), `POST .../compare` → `[]`, `GET .../gaps` → `[]` — all matching exactly what the page's code renders for this case. The backend test suite was re-run (185 passed, unchanged) to confirm nothing there was touched.
- **A live-database note:** run against the same already-running dev servers as the previous task; the one job description created for this verification (id `1`) was deleted afterward and its id sequence reset to `1`, with row counts confirmed back to the pre-verification baseline (1 pre-existing user, 0 job descriptions/requirements/comparison results).
- **Still pending (as of this task):** the Dashboard page, a skill-detail view, alias UI, a real design/visual pass, and — as noted above — a job-descriptions list/history endpoint and page. **The skill-detail view is addressed by the next section, added the same day.**

### The third real page: `/skills/{id}`, plus one small precedented backend field

Added 2026-09-29 — the page where the anti-hallucination rule (`PROJECT_RULES.md` §4: `VERIFIED` requires real, reviewable evidence) becomes something you can click and watch enforced live, not just read about.

- **The one backend change:** `UserSkillResponse` (in `app/core/models.py`) gained `evidence_ids: list[int]`, populated by the same `model_validator(mode="before")` pattern already used by `ComparisonResultResponse.evidence_ids` — read the raw ORM object's `.evidence_links` relationship and pull each link's `evidence_id`, since `UserSkill` has no `.evidence_ids` attribute of its own for a per-field `from_attributes` lookup to find. No migration, no new route — every `/user-skills` route already returns the ORM object as-is, so the new field appears automatically. The full backend test suite was re-run after this change (still **185 passed** — nothing asserted `UserSkillResponse`'s exact JSON body, so nothing needed updating, only confirming).
- **`frontend/lib/types.ts`** — gained `UserSkill` (mirroring the new backend shape, including `evidence_ids`) and `Evidence`, copied field-for-field from `EvidenceResponse`.
- **`frontend/app/skills/[id]/page.tsx`** — a Next.js dynamic route (folder name `[id]`), built as a client component using the `useParams()` hook from `next/navigation` rather than an async `params` prop — the recommended way to read a route parameter from a Client Component on this Next.js version, and simpler than unwrapping a `Promise` for a page that's client-rendered anyway.
  - **No `GET /skills/{id}` endpoint exists**, so the one skill is found by fetching the full `GET /skills` list and searching it for the matching id — the same *kind* of trade-off as the Skills page's N+1 pattern, just applied to a lookup instead of a batch of them; not worth adding a new backend endpoint for.
  - If `GET /user-skills` has no claim for this skill yet, the page shows "You haven't claimed this skill yet" and a button that calls `POST /user-skills`.
  - Once a claim exists: its `evidence_ids` are cross-referenced against the full `GET /evidence` list to split it into "linked" (shown with type/title/description) and "your other evidence" (each with its own `Link` button calling `POST /user-skills/{id}/evidence-links`).
  - **Creating evidence and linking it are two separate, visible actions** — the "add new evidence" form only calls `POST /evidence`; it never auto-links what it just created. This mirrors how the backend itself keeps `POST /evidence` and `POST /user-skills/{id}/evidence-links` as two distinct endpoints rather than one that does both — the frontend doesn't paper over a real architectural separation just for convenience.
  - **The status control never disables a button based on a client-side guess.** All four buttons (Verified / Partial / Provisional / Not verified) are always clickable; clicking one just calls `POST /user-skills/{id}/status` and shows whatever the backend actually decides. This was a deliberate choice, not an oversight: if the page pre-blocked "Verified" whenever it *guessed* there wasn't enough evidence, the demo would only be proving the frontend's guess matched the backend's rule, not that the backend's rule is what's actually running. Letting a real click hit a real `409` is the whole point.
  - The `EvidenceType` dropdown hardcodes the same five values as the backend's `EvidenceType` enum — the same small, already-accepted kind of duplication `StatusBadge`/`VerificationStatus` already has, not a new one.
- **`frontend/app/skills/page.tsx`** — the only change here: each row's skill name is now a `<Link href={"/skills/" + id}>` to its detail page. Nothing else in that file was touched.
- **Verified**, from the command line: `npm run build` compiled and type-checked cleanly, with `/skills/[id]` listed as a dynamic (`ƒ`) route (expected — it has no `generateStaticParams`, so Next.js renders it on demand rather than pre-building one page per skill id, which is correct for data that changes at runtime). The full claim-to-verify flow was reproduced by hand against the live backend: created a skill (`Kubernetes`, id `1`) → confirmed `GET /skills/1/cv-status` showed `knowledge_status: null` (the "not claimed yet" branch) → claimed it (`POST /user-skills`, `evidence_ids: []`) → attempted `POST /user-skills/1/status {"status":"verified"}` and got the real `409` ("UserSkill 1 cannot be VERIFIED: no linked evidence. Not enough verified information.") → created a piece of evidence and linked it (`evidence_ids: [1]`) → retried the same status call and got `200` with `status: "verified"`. Every response matched exactly what the page's code renders for that state. The backend test suite was re-run once more after this live sequence (185 passed, unchanged).
- **A live-database note:** run against the same already-running dev servers as the prior two tasks. Cleanup required deleting in dependency order (the `user_skill_evidence` link row before the `user_skills` row it points to, a straightforward foreign-key ordering issue, not a design problem) — all test rows (1 skill, 1 user-skill claim, 1 evidence record, 1 link) were deleted and their id sequences reset, with row counts confirmed back to the pre-verification baseline (1 pre-existing user, 0 everywhere else).
- **Still pending (as of this task):** the Dashboard page, alias UI, a real design/visual pass, a job-descriptions list/history endpoint and page, and any UI for citing a `work_experience_id`/`project_id`/`education_id` when creating evidence (left `null`/unset in this task, as specified). **The Dashboard and the job-descriptions list endpoint are addressed by the next section, added the same day — this closes out the frontend's currently planned scope (Dashboard, Skills, Job Descriptions, Skill Detail are all real pages now).**

### The Dashboard, and the one missing list endpoint: `GET /job-descriptions`

Added 2026-09-29 — replaces the original `/health`+`/me` proof-of-connection home page with a real summary screen, and fills the one gap flagged in the last two tasks: there was no way to ask the backend for "all of my job descriptions," only one at a time by id.

- **The one backend addition:** `GET ""` on `job_descriptions.py`, copying the exact shape of the existing `GET ""` list routes on `skills.py`/`user_skills.py`/`evidence.py` — `user: User = Depends(get_current_user)`, returns `list[JobDescriptionResponse]` scoped to `JobDescription.user_id == user.id`, ordered by `created_at.desc()`. **A real correctness fix found along the way, not just a test workaround:** ordering by `created_at` alone ties when two rows share the same timestamp (SQLite's `CURRENT_TIMESTAMP` only has second resolution, so three job descriptions created in the same test all got an identical value — but two near-simultaneous inserts could tie in Postgres too), which left "most recent first" undefined for ties. Added `JobDescription.id.desc()` as a secondary sort key, same idea as `skill_service.list_skills`'s existing `order_by(Skill.name, Skill.id)` tiebreaker, so the order is deterministic regardless of clock resolution. No migration — no schema change, just a new way of reading existing rows.
- **Tests added to `test_job_descriptions_api.py`:** empty list on a fresh database; three created job descriptions come back most-recent-first (this is the test that caught the tie-breaking bug above); a job description belonging to a different user (inserted directly, bypassing the API) never appears in the current user's list. Full suite: **188 passed** (185 + these 3 new ones).
- **`frontend/app/page.tsx`** — completely replaced. The old `/health`+`/me` JSON-dump proof code is gone (its only remaining trace is that `GET /me`'s result still shows up via `AppHeader`'s email chip, which was already independent of this page). The new Dashboard:
  - Fetches `GET /user-skills` and counts claims with `status === "verified"`.
  - Fetches the new `GET /job-descriptions` (already most-recent-first, so no client-side sorting needed).
  - For **every** job description, fetches `GET /job-descriptions/{id}/gaps` and sums the counts — the same N+1-per-item trade-off already accepted twice before (Skills page's per-skill `cv-status`, Skill Detail's full-list-then-find), now used a third time. This is read-only and triggers no new comparisons.
  - For **every** skill, fetches `GET /skills/{id}/cv-status` and collects every non-null `recommendation`, capped at 5 (`MAX_RECOMMENDATIONS`) so a large skill list doesn't turn this section into a second full page.
  - Renders three stat cards (verified skills / open gaps / job descriptions analyzed) with honest zeros when there's nothing yet — never a placeholder number.
  - **Recent comparison section:** shows the most recent job description's title/company and its gaps, rendered exactly like the Job Descriptions page already renders a gap list (requirement text + `StatusBadge` + skill name, reusing the same component). If there are no job descriptions at all, an empty-state message links to `/job-descriptions` instead. There is still no job-description detail/list route to link a *specific* comparison to (the known, already-documented gap from the previous task) — only the single most recent one is shown inline here, nothing is a clickable link into a page that doesn't exist yet.
  - **CV recommendations section:** lists the collected recommendation strings, or an honest "No CV recommendations right now." message if there are none.
- **Verified**, from the command line: `npm run build` compiled and type-checked cleanly. The real flow was reproduced by hand against the live backend: created two job descriptions ("Backend Role"/Acme, then "DevOps Role"/Globex) → `GET /job-descriptions` returned `[DevOps Role, Backend Role]` (most recent first, confirmed by id order `[2, 1]`) → replayed every remaining Dashboard call (`GET /user-skills` → `[]`, `GET /job-descriptions/2/gaps` and `/1/gaps` → both `[]`, `GET /skills` → `[]`) confirming the Dashboard would show `0` verified / `0` open gaps / `2` analyzed, "DevOps Role — Globex" with "No gaps — every requirement is verified," and "No CV recommendations right now." for this exact real state. The backend test suite was re-run after cleanup (188 passed, unchanged).
- **A live-database note:** run against the same already-running dev server as the prior tasks. Both test job descriptions were deleted afterward and the id sequence reset, with row counts confirmed back to the pre-verification baseline (1 pre-existing user, 0 everywhere else).
- **Still pending (as of this task):** alias UI, a real design/visual pass, a job-descriptions detail/list *page* (the backend list endpoint now exists, but nothing yet links to it or paginates it — the Dashboard only ever shows the single most recent one inline), and any UI for citing a `work_experience_id`/`project_id`/`education_id` when creating evidence. **The real requirement extractor is addressed by the next section, added the same day.**

### The real requirement extractor (Claude-backed), with automatic, zero-cost fallback

Added 2026-09-29. **NOT YET LIVE-TESTED — there is no `ANTHROPIC_API_KEY` configured anywhere in this project, on purpose, and this task made zero real calls to the Anthropic API at any point.** Everything below was verified without a network call; the section ends with the exact steps to actually try it once a real key exists.

- **`backend/app/ai/providers/claude_extractor.py`** (new) — `ClaudeRequirementExtractor`, implementing the same `RequirementExtractor` protocol `NoOpRequirementExtractor` already implements. Its `extract_requirements` builds a prompt that explicitly instructs Claude to copy each requirement phrase **verbatim** from the job text — never paraphrase or reword — and calls `client.messages.parse(model=MODEL, max_tokens=4096, messages=[...], output_format=ExtractionResult)`, the Anthropic SDK's structured-output helper. `ExtractionResult` (the existing Pydantic class from `app/ai/schemas.py`) is passed directly as `output_format` — no hand-written JSON schema — and `response.parsed_output` is returned as-is.
  - **Why verbatim copying matters, specifically:** `requirement_service`'s grounding check (see §7 and its own docstring) rejects any proposal whose text doesn't literally appear as a substring of the job description's raw text. A model that paraphrases ("experience with backend frameworks" instead of quoting "3+ years with Django") would have every one of its proposals rejected, not because the check is broken, but because paraphrasing is indistinguishable from fabrication to a substring check — and that check is strict *on purpose* (a real requirement getting rejected costs some recall; a fabricated one getting silently accepted would violate the whole project's anti-hallucination rule). The prompt is written the way it is specifically so the real model's output has a chance of passing a check that was never loosened to accommodate it.
  - **Model:** a module constant, `MODEL = "claude-haiku-4-5"` — the cheapest current model, chosen deliberately for this task; changing models later means editing this one line, nothing else.
  - **No `thinking` or `output_config.effort` params are passed** — Haiku 4.5 doesn't support either, and the API rejects the request if they're present; only `model`, `max_tokens`, `messages`, `output_format` are sent.
  - **The `anthropic.Anthropic()` client is constructed lazily**, only inside `extract_requirements`, never at import time, never in `__init__`, never as a module or class-level value. This is the single most important design choice in this task: every test file that uses `TestClient(app)` imports this module transitively (via `app/dependencies.py`), so if the client were built eagerly, the *entire test suite* would require a real API key just to load — even though tests never call the real extractor. Confirmed by grepping the whole backend for `anthropic.Anthropic(` — the only match is inside the method body (see Verified, below).
- **`app/dependencies.py`'s `get_requirement_extractor`** — the one wiring point, updated to check `os.getenv("ANTHROPIC_API_KEY")`: truthy (a real, non-empty key) returns a new `ClaudeRequirementExtractor()`; falsy (unset, today's state) returns the exact same pre-existing `_requirement_extractor` singleton as before this task — **byte-for-byte the same behavior as yesterday** when no key exists. `database.py`'s `load_dotenv()` (already run at import time, unrelated to this task) is what makes a real `.env` key visible to `os.getenv` here.
- **`backend/requirements.txt`** gained `anthropic`; **`backend/.env.example`** gained a commented-out, empty `ANTHROPIC_API_KEY=` line explaining the safe fallback.
- **`backend/tests/test_claude_extractor.py`** (new, 3 tests, all using `monkeypatch` to control the environment regardless of what's actually set locally — **none make a network call**):
  1. With the key deleted from the environment, `get_requirement_extractor()` still returns a `NoOpRequirementExtractor` — proving no behavior change today.
  2. `ClaudeRequirementExtractor()` can be constructed with no key present, without raising — proving the client really is lazy (if `anthropic.Anthropic()` were built in `__init__`, this test would fail immediately without a key). `extract_requirements` is deliberately never called in this test.
  3. With the key monkeypatched to a fake value (`"test-key-not-real"`), `get_requirement_extractor()` now returns a `ClaudeRequirementExtractor` instance — proving the wiring switches correctly. `extract_requirements` is still never called.
- **Verified**, from the command line, with **no `ANTHROPIC_API_KEY` set anywhere in the real environment** (checked directly: absent from both `.env` and the shell before running anything) — this is the specific, critical claim this task exists to prove, not an incidental detail:
  - Full backend suite: **191 passed** (188 + these 3 new tests), with the key genuinely absent the whole time.
  - `python -c "from app.main import app"` succeeded with no key set, confirming app *startup* itself — not just the test suite — is completely unaffected by this change.
  - `grep -rn "anthropic\.Anthropic(" backend` found exactly one match, inside `ClaudeRequirementExtractor.extract_requirements`'s method body — no other construction site anywhere, confirming the laziness claim by reading the code rather than just asserting it.
- **What was deliberately never done, per explicit instruction:** no real call to the Anthropic API, at any point, for any reason, including a "quick sanity check" — there is no key configured, and none was added. The prompt's actual quality (does Claude really quote verbatim, does it correctly leave `skill_mention` null when appropriate) is **completely unverified** and will only be known once a real key exists and a real job description is run through it.
- **To actually try it later, once a real key exists** (not done as part of this task):
  1. Add a real key to `backend/.env`: `ANTHROPIC_API_KEY=sk-ant-...`.
  2. Restart the backend (`uvicorn app.main:app --reload`).
  3. Use the app exactly as before — paste a job description on `/job-descriptions`, click Analyze. No frontend change, no other backend change; `get_requirement_extractor` picks up the real extractor automatically.
  4. Check the response: `extraction.accepted` should now contain real, verbatim-quoted requirements instead of always being empty — and any proposal Claude invents or paraphrases should still show up in `rejected` with a `"not found in job description text"` reason, proving the grounding check still guards a real model exactly as it guarded the placeholder.

### The skill-list matcher: `SkillListExtractor`, the new default extractor

Added 2026-10-01. Replaces `NoOpRequirementExtractor` as the no-key default, so extraction, comparison, gaps and the Dashboard now produce real data for free. No AI is involved. (The sections above that say "extraction always returns zero" or "no key returns `NoOpRequirementExtractor`" describe the state before this change.)

- **`app/ai/providers/skill_list_extractor.py`** — `SkillListExtractor(terms_by_skill)`. It is given `{canonical name: [name, *aliases]}` as plain strings and proposes one `ExtractedRequirement` per skill found in the text. Its `text` and `skill_mention` are both the exact matched substring, and `is_required` is always `True`.
  - **Always grounded:** because it only copies text, every proposal passes `requirement_service`'s grounding check. Because `skill_mention` is a registered name or alias, the existing `resolve_skill` maps it without any new mapping code. `requirement_service` itself is unchanged.
  - **Term boundaries:** a term can't sit next to a letter, digit, `_`, `+` or `#` (`_TERM_CHAR = r"[\w+#]"`). So "Java" doesn't match inside "JavaScript", and "C" doesn't match inside "C++" or "C#". `.` is deliberately not a boundary character, so "Node.js." still matches at the end of a sentence. The trade-off is that a skill named "Node" would match inside "Node.js".
  - **Case:** matching ignores case, except terms of `SHORT_TERM_MAX_LENGTH = 2` characters or fewer ("Go", "R", "C#"), which must match exactly. Known limitation: a capitalized "Go" at the start of a sentence still matches.
  - **Whitespace:** words in a multi-word term match across any whitespace run.
  - **Deduplication:** one proposal per skill, from its earliest-matching term, returned in text order.
- **`skill_service.skill_terms(db)`** — new read-only helper that builds that mapping from `list_skills`.
- **`get_requirement_extractor(db: Session = Depends(get_db))`** — now takes the request's `Session`. FastAPI caches `get_db` per request, so this is the same session the route uses. If `ANTHROPIC_API_KEY` is set it returns `ClaudeRequirementExtractor()` (unchanged); otherwise `SkillListExtractor(skill_service.skill_terms(db))`. The matcher gets a string snapshot and never holds the session. That preserves `client.py`'s rule that an extractor "knows nothing about the database": the dependency reads the taxonomy, not the extractor. With no skills saved it proposes nothing, which is exactly as safe as the removed placeholder.
- **Removed:** `app/ai/providers/stub_extractor.py` (`NoOpRequirementExtractor`), which nothing referenced any more.
- **Frontend:** `/job-descriptions`'s zero-requirements message no longer says "the real AI reader isn't connected yet". It now says none of your saved skills appear in the posting, and links to `/skills`.
- **Tests:**
  - new `tests/test_skill_list_extractor.py` (10 tests):
    - case-insensitive match using the text's own words
    - empty taxonomy
    - whole terms (Java/JavaScript)
    - C vs C++/C#
    - `Node.js.` at the end of a sentence
    - short terms needing an exact match
    - multi-word terms across whitespace
    - aliases collapsing to the earliest match
    - text order
    - default wiring with no key, using a real taxonomy including an alias

    Every case also asserts that each proposal's text is a literal substring of the input.
  - `test_claude_extractor.py`: its "no key → placeholder" test was removed (that case moved to the new file), and the key-switch test now passes a SQLite `Session`.
  - `test_job_descriptions_api.py`: the "default stub accepts nothing" test was renamed for the no-skills case. A new HTTP test uses the real default wiring: skills Python, Java, and PostgreSQL with alias Postgres; the posting "Need Postgres and Python; JavaScript is a plus." gives accepted `[("Postgres","PostgreSQL"), ("Python","Python")]`.
  - Suite total: **201 passed**, run with no `ANTHROPIC_API_KEY` present.
- **Mutation check:** setting `_TERM_CHAR` to `r"[#]"` (weakening the boundaries) made exactly `test_matches_whole_terms_only` and `test_c_is_not_found_inside_c_plus_plus_or_c_sharp` fail. The file was restored byte-identical.
- **Live check** (no dev server was running, so a temporary `uvicorn` was started on :8000 and stopped afterwards):
  - Created Python, PostgreSQL (alias Postgres) and Docker.
  - Posted "We need strong Python and Postgres experience. JavaScript is a plus. Docker knowledge preferred."
  - `/extract` accepted Python, Postgres→PostgreSQL and Docker, with nothing rejected.
  - `/compare` returned 3 × `not_verified` (no claims), and `/gaps` returned all 3.
  - All created rows were deleted in foreign-key order and sequences reset, back to baseline (1 user, 0 elsewhere).
- **Known limitations, deliberately not addressed:**
  - It can't tell required from preferred ("Docker knowledge preferred" is stored as required).
  - It can't find non-skill requirements ("3+ years").
  - It only finds skills already saved.
  - The matcher and Claude aren't combined.

### Learning resources: derived YouTube search links + user-curated links

Added 2026-10-01. Design and the sources deliberately not used are in `ARCHITECTURE.md` §6.3. No AI, no API key, no third-party call made by the app.

- **`LearningMode` enum** (`enums.py`): `THEORY_INTERVIEW` / `TECHNICAL_PRACTICAL` (PROJECT_RULES.md §14). Stored as the Postgres enum `learning_mode`; like the existing enums, the member *names* are stored.
- **`LearningResource` model** (`learning_resource.py`, migration `9bd5ef6ad2a1`):
  - Columns: `skill_id` FK, `mode`, `title`, `url`, `created_at`.
  - `UniqueConstraint("skill_id", "mode", "url", name="uq_learning_resource")`, so the same URL is allowed under the other mode.
  - Not user-scoped, like the skill taxonomy.
  - The autogenerated downgrade only dropped the table, so `sa.Enum(name='learning_mode').drop(..., checkfirst=True)` was added by hand, the same fix as `evidence_type`. A downgrade → upgrade cycle was confirmed against live Postgres: after the downgrade, neither the table nor the enum type existed. `alembic check` reports no drift.
- **`learning_service`:**
  - `SEARCH_QUERY_TEMPLATES`: `"{skill} interview questions"` and `"{skill} full course tutorial"`.
  - `search_query` and `youtube_search_url` use `urllib.parse.quote_plus`, so "C++" becomes `C%2B%2B` and "C#" becomes `C%23`. Links are derived per request and never stored.
  - `add_resource` strips the title and URL, then:
    - rejects a blank title (`EmptyResourceTitleError`, 422)
    - rejects anything that isn't `http`/`https` with a host (`InvalidResourceUrlError`, 422)
    - rejects the same URL already saved for this skill and mode (`DuplicateLearningResourceError`, 409)

    The URL rule is also the XSS guard, since the frontend renders saved URLs as `<a href>`: a `javascript:` URL can never be stored.
  - `list_resources` returns oldest first. `remove_resource` deletes. Like the other services, it flushes and never commits.
- **API** (`app/api/learning_resources.py`):
  - `GET /skills/{id}/learning-resources` returns `{skill_id, skill_name, modes: [{mode, search_query, search_url, resources: [...]}]}`, with both modes always present in enum order.
  - `POST /skills/{id}/learning-resources` returns 201.
  - `DELETE /learning-resources/{id}` returns 204, or 404 if missing. This is the first `DELETE` in the API.
  - An unknown skill returns 404.
- **Frontend:**
  - `lib/api.ts`: `request` now returns `undefined` for a 204 instead of trying to parse an empty body, and gains `apiDelete`.
  - `lib/types.ts`: gains `LearningMode`, `LearningResource`, `LearningModeResources`, `SkillLearningResources`.
  - `app/skills/[id]/page.tsx`: a "Learning resources" section with one `LearningColumn` per mode. Each column shows the YouTube search link, the saved links (each with Remove), and an add form with its own state. Backend 422/409 messages are shown inline. Adding or removing a link refetches only the learning data, not the whole page. All links open with `target="_blank" rel="noopener noreferrer"`.
- **Verified:**
  - **Tests:** 16 new in `test_learning_resources_api.py`:
    - URL encoding for Docker, C++, C# and Machine Learning
    - the empty state still has both search links
    - an unknown skill returns 404
    - add, then list, puts the link under its own mode only
    - 5 bad URLs return 422 and nothing is saved: `javascript:`, `ftp:`, no scheme, no host, blank
    - a blank title returns 422, and a bad mode returns 422
    - a duplicate returns 409 in the same mode but is allowed in the other mode
    - delete returns 204, then 404 on a second delete

    Suite: **217 passed**. `npm run build` is clean.
  - **Mutation check:** replacing the URL check with `if False:` made all 5 bad-URL cases fail. The file was restored byte-identical.
  - **Live check:**
    - Port 8000 briefly refused a bind (most likely a lingering socket from an earlier temporary server), so the check ran on a temporary `uvicorn` on :8011, stopped afterwards.
    - Against live Postgres: a `C++` skill got correctly encoded search links; saving returned 201; `javascript:` returned 422; a duplicate returned 409; delete returned 204, then 404.
    - The generated `C%2B%2B+full+course+tutorial` link fetched from youtube.com returned 200, with YouTube's page showing the query as `"C++ full course tutorial"`.
    - All rows were deleted and sequences reset, back to baseline.
- **Not done:**
  - showing resources for gap skills on the Dashboard / Job Descriptions pages
  - editing a saved link (remove and re-add for now)
  - "sort by view count" on search links (YouTube's URL parameter for it wasn't verified)
  - stored video titles and view counts (that would need the YouTube Data API key)
  - learning plans and progress

### Learning links next to gaps (Dashboard + Job Descriptions)

Added 2026-10-01. Frontend only; no backend change (suite still 217 passed).

- **`lib/learning.ts`:**
  - `MODE_LABEL`, moved here from the Skill Detail page so there's one copy.
  - `useLearningResources(skillIds)`, which fetches `GET /skills/{id}/learning-resources` once per distinct id. A failed request just leaves that skill out, so its buttons are hidden instead of the page failing. The effect is keyed on the sorted, de-duplicated id list, so re-renders don't refetch. Search-query wording stays in the backend only; the frontend never builds a YouTube URL itself.
- **`components/LearnLinks.tsx`:** one skill's two YouTube search buttons (`title` shows the full query), plus a link to `/skills/{id}` that shows "(N saved)" when the user has saved links.
- **`components/GapList.tsx`:** the gap list the Dashboard and Job Descriptions page each used to draw themselves (requirement, `StatusBadge`, skill name, and the shared "No gaps" message), now shared, with `LearnLinks` under each mapped gap. Unmapped gaps (`skill_id` null) get no links.
- **Dashboard (`app/page.tsx`):** a new "Skills to learn" section. `rankSkillsToLearn` takes the per-job gaps the page already fetches:
  - it counts each skill once per job description, so "needed by N jobs" means N postings, not N requirement lines
  - it skips unmapped gaps
  - it sorts by N descending, then name, and caps at `MAX_SKILLS_TO_LEARN = 8`
- **Request cost:** "Skills to learn" and the recent-comparison `GapList` each call the hook, so a skill appearing in both is fetched twice. That's accepted at this scale, the same per-item trade-off as elsewhere.
- **Verified:**
  - `npm run build` is clean; ESLint is clean for every new or changed file.
  - **Live replay**, on a temporary `uvicorn` on :8011:
    - Setup: skills Python, Docker, PostgreSQL (alias Postgres); one saved Docker link; postings "Need Python and Docker." and "Need Docker and Postgres."; extract and compare on both.
    - Replaying the Dashboard's calls with the same ranking logic gave: 4 open gaps; Skills to learn = Docker (2 jobs, 1 saved), then PostgreSQL (1), then Python (1); correct search URLs for every skill and mode; every recent-comparison gap row mapped to a skill.
    - Cleaned up back to baseline.
  - Not checked in a real browser (no browser tooling here).
- **Pre-existing lint finding, not fixed (out of scope):** `react-hooks/set-state-in-effect` flags `loadAll()` called inside `useEffect` in `app/skills/page.tsx` and `app/skills/[id]/page.tsx`. It was confirmed present in the last committed version too. It's a newer React lint rule about extra re-renders, not a bug; noted in the backlog.

### Alias ("nickname") management: remove endpoint + UI

Added 2026-10-01. Aliases are how the skill-list matcher finds more requirements, so they now have a UI.

- **`skill_service.remove_alias(db, skill, alias)`:**
  - It matches only among **this** skill's own aliases, using `normalize_text`, so case and extra whitespace are ignored. It never touches the skill's name or another skill's alias.
  - No match raises `AliasNotFoundError`, mapped to **404** in `errors.py`. This is the first domain error mapped to 404; the existing 404s are raised as `HTTPException` in routes for missing ids.
  - After the delete it flushes and expires `skill.aliases`, so the returned skill no longer lists the removed alias.
- **`DELETE /skills/{id}/aliases?alias=...`** (`skills.py`) returns the updated `SkillResponse` (200), 404 for an unknown skill or alias, and 422 without `alias`.
  - The alias goes in the **query string on purpose**: in the path, an alias like `CI/CD` would be split on its `/` by routing even when URL-encoded.
- **Frontend:**
  - `components/AliasEditor.tsx`: a list with a remove button per alias and an add form. Add and remove both call endpoints that return the updated `Skill`, which is passed to `onChange`, so there's no refetch. Backend messages (409 collision, 422 blank, 404) are shown verbatim. The alias is sent with `encodeURIComponent`.
  - It's placed on the Skill Detail page under the badges.
  - `/skills` shows "also: …" under names that have aliases.
  - `lib/api.ts`'s `apiDelete` is now generic (`apiDelete<T = void>`), since this DELETE returns a body.
- **Verified:**
  - **Tests:** 7 new in `test_skills_api.py`:
    - remove, after which `resolve` stops finding it
    - case and whitespace are ignored
    - `CI/CD` can be removed
    - another skill's alias returns 404 with nothing changed
    - the skill's own name as an alias returns 404
    - an unknown skill returns 404
    - a missing param returns 422

    Suite: **224 passed**.
  - **Mutation check:** matching across all aliases instead of `skill.aliases` made exactly `test_removing_another_skills_alias_is_404_and_changes_nothing` fail. The file was restored byte-identical.
  - `npm run build` is clean, and ESLint is clean on `AliasEditor.tsx` and `api.ts`.
  - **Live check** (temporary :8011):
    1. With skill PostgreSQL and the posting "Experience with Postgres required.", the reader found nothing.
    2. After adding alias `Postgres`, it found `("Postgres", "PostgreSQL")`.
    3. Removing `" POSTGRES "` returned the skill with `aliases: []`, and the reader found nothing again.
    4. `CI/CD` was added and then removed via `?alias=CI%2FCD`.
    5. Removing a missing alias returned 404 with the message.
    6. Cleaned up back to baseline.
- **Not done:** renaming or deleting skills, merging skills.

### Learning progress: the user's own "studying / finished" per skill

Added 2026-10-01. PROJECT_RULES.md §14 ("The AI must not infer mastery from viewing a tutorial") and §16 ("Progress is stored explicitly").

- **`LearningStatus` enum** (`STUDYING`, `FINISHED`). "Not started" is deliberately not a member: it's represented by **no row**, so there's one way to say it, like `CVSkillPresence`'s "never stated".
- **`LearningProgress` model** (`learning_progress.py`, migration `e034a498adb5`):
  - Columns: `user_id`, `skill_id`, `status`, `updated_at` (`onupdate`).
  - `UniqueConstraint("user_id", "skill_id", name="uq_learning_progress")`.
  - **No FK to `UserSkill`/`Evidence`**, by design.
  - Downgrade hand-fixed to also drop the `learning_status` enum type, the same as `learning_mode`. A downgrade → upgrade cycle was confirmed on live Postgres (no table and no enum left after the downgrade), and `alembic check` is clean.
- **`learning_progress_service`:**
  - `get_progress`
  - `list_progress`, ordered by skill name
  - `set_progress(db, user, skill, status | None)`: `None` deletes the row if present; otherwise it upserts.

  It reads and writes `LearningProgress` **only**. It never touches `UserSkill`, `Evidence` or verification.
- **API** (`app/api/learning_progress.py`, user-scoped via `get_current_user`):
  - `PUT /skills/{id}/learning-progress` takes `{"status": "not_started" | "studying" | "finished"}`. It's a Pydantic `Literal`, so anything else, including `"verified"`, is a 422.
  - `GET /learning-progress` lists only the current user's rows.
  - `LearningProgressResponse.for_skill(skill, progress)` builds the response without an ORM row in the "not started" case: `status "not_started"`, `updated_at null`.
  - `PUT` is used because the request states the whole value (an idempotent set). It's the first `PUT` in the API, which is why `lib/api.ts` gains `apiPut`.
- **Frontend:**
  - `components/LearningProgressControl.tsx`: three buttons with `aria-pressed`. When the status is `finished` and `knowledge_status !== "verified"`, it shows "Finished studying isn't proof yet… add evidence … and link it to your claim".
  - It's placed on the Skill Detail page under Nicknames. The page loads `GET /learning-progress` and picks its skill.
  - Dashboard "Skills to learn" items show a "studying" / "finished studying" tag.
  - `PROGRESS_LABEL` lives in `lib/learning.ts`.
- **Verified:**
  - **Tests:** 13 new in `test_learning_progress_api.py`:
    - empty list
    - studying, then finished, updates one row
    - `not_started` deletes the row, and is fine when there's nothing to delete
    - unknown skill returns 404
    - `verified` / `mastered` / `""` / `STUDYING` return 422
    - the list is ordered by name and scoped to the user
    - **guard:** "finished" leaves an existing claim `provisional` with no evidence
    - **guard:** "finished" on an unclaimed skill creates no `UserSkill`

    Suite: **237 passed**.
  - **Mutation check:** injecting an auto-verify into `set_progress` (on `FINISHED`, create or upgrade the claim to `VERIFIED`) made exactly the two guard tests fail. The file was restored byte-identical.
  - `npm run build` is clean, and ESLint is clean on the new and changed files apart from the known pre-existing `set-state-in-effect` finding.
  - **Live check** (temporary :8011):
    - Claimed Docker (`provisional`), then set studying and finished; `updated_at` advanced.
    - The list showed `finished`, while the claim was still `provisional` with `[]` evidence and `cv-status` `knowledge_status` was `provisional`.
    - `"verified"` returned 422.
    - Reset to `not_started` returned `updated_at null` and an empty list.
    - Cleaned up back to baseline.
- **Not done:** a `LearningPlan` table (see `ARCHITECTURE.md` §4), percentages, per-resource "watched" tracking, reminders.

### CV upload: scan a CV for saved skills, then confirm CV presence

Added 2026-10-01. It's two steps on purpose: `CVSkillPresence` is a fact the *user* supplies, so a scan only suggests and nothing is written until the user confirms. A CV is a claim, not proof, so neither step touches `UserSkill`, `Evidence` or verification.

- **New dependencies:** `pypdf` and `python-multipart` (FastAPI needs it for uploads), both added to `requirements.txt`. **Both were confirmed pure Python, with no `.pyd` files**, because Windows Smart App Control already blocked a compiled extension on this machine (`psycopg2`, §9). `.docx` is read with the stdlib (`zipfile` + `xml.etree`), so no extra package.
- **`cv_presence_service.set_cv_presence(db, user, skill, present)`:** the upsert previously inlined in `PATCH /skills/{id}/cv-presence`, moved out so the badge toggle and the CV save share it. It's a separate module because `cv_service` is documented read-only. The behavior is unchanged: all 237 existing tests passed straight after the move.
- **`cv_import_service`** (read-only):
  - **`extract_text(filename, content)`:**
    - Picks the reader by extension: `pdf` (`pypdf`, empty password tried for encrypted files), `docx`, or `txt` (UTF-8 with BOM, falling back to latin-1). Any other extension raises `UnsupportedCVFileError` (**415**).
    - Over `MAX_CV_BYTES` (5 MB) raises `CVFileTooLargeError` (**413**). The route reads at most limit+1 bytes, so a huge upload is never fully read into memory.
    - No text, such as a scanned image or blank file, raises `NoCVTextError` (**422**, "paste the text instead").
    - **Defensive parsing of untrusted files:**
      - any `pypdf` failure becomes a 415, not a 500
      - a `.docx` whose `word/document.xml` decompresses beyond `MAX_DOCX_XML_BYTES` (20 MB) is refused, which guards against zip bombs
      - XML containing `<!DOCTYPE` or `<!ENTITY` is refused, which guards against entity-expansion attacks; a real `.docx` never contains either
  - **`scan_cv(db, user, text)`:**
    - Runs the same `SkillListExtractor` over the CV and maps each match through `resolve_skill`. An ambiguous match is skipped, as in `requirement_service`.
    - Returns `CVScan(characters, found=[FoundSkill(skill, matched_text, on_cv)], on_cv_not_found=[Skill])`.
- **API** (`app/api/cv.py`, user-scoped):
  - **`POST /cv/scan`:** multipart with exactly one of `file` or `text` (otherwise 422). It returns `CVScanResponse` and saves nothing.
  - **`PUT /cv/presence`** takes `{present_skill_ids, absent_skill_ids}`:
    - duplicates are ignored, and an id in both lists is a 422
    - **every id is checked before anything is written**, so one unknown id returns 404 and saves nothing
    - one commit at the end
- **Frontend:**
  - **`app/cv/page.tsx` ("My CV", added to `AppHeader`):** a file input or textarea, then Scan, then a review screen:
    - found skills, **ticked by default**, showing "found as …" when matched via a nickname and "already marked"
    - "marked on your CV but not found in this one", **unticked by default**, so a skill the reader missed (e.g. an unsaved nickname) is never removed by accident
    - Save, then a summary
  - `lib/api.ts` gains `apiPostForm`, which deliberately sets no `Content-Type` so the browser can set the multipart boundary.
  - `AppHeader`'s stale "job-descriptions doesn't exist yet" comment was removed.
- **Verified:**
  - **Tests:** 18 new in `test_cv_api.py`. Sample files are built inside the tests: a hand-assembled minimal PDF, and a `.docx` zipped with the stdlib.
    - `.txt`, `.pdf` (uppercase extension too) and `.docx` all find skills by name and alias, whole words only
    - pasted text works
    - scanning saves nothing and reports `on_cv` and `on_cv_not_found`
    - 7 unusable inputs give clear errors: `.png`, no extension, fake PDF, non-zip `.docx`, `.docx` with a DOCTYPE/ENTITY, a blank `.txt`, a text-less PDF
    - over the limit returns 413, and neither or both of file/text returns 422
    - save marks present and absent and leaves unmentioned skills untouched
    - an unknown id returns 404 with nothing saved, and an id in both lists returns 422
    - **guard:** scanning and saving never changes a claim's status or creates claims

    Suite: **255 passed**.
  - **Mutation check:** making `set_cv_presence` auto-create a `UserSkill` for present skills made exactly the guard test fail. The file was restored byte-identical.
  - `npm run build` is clean with the new `/cv` route, and ESLint is clean on the new and changed files.
  - **Live check:**
    - Run on a temporary :8011, with the user's own server running on :8000 and their test data (4 skills, 1 alias, 1 claim, 1 evidence, 1 job description) left in place.
    - Two uniquely named test skills, "Zebralang" and "QuokkaDB" (alias "Quokka"). A real multipart upload of a generated PDF ("…Zebralang and Quokka…") found both, with QuokkaDB "found as Quokka".
    - Save marked both present, and `cv-status` showed `present`. A `.png` returned 415.
    - **Cleanup deleted only those two skills by id** (ids asserted, names asserted) and their rows; sequences were set to max(id)+1. The user's data was verified identical to the snapshot.
    - The user's `--reload` server picked up `/cv/scan` and `/cv/presence` automatically.
- **Not done:**
  - showing CV status next to each gap (the next step)
  - extracting job history or education
  - OCR for scanned CVs
  - storing the CV
  - finding skills not yet in the taxonomy

### CV status next to every gap, and `GET /cv/status`

Added 2026-10-01. This is step 2 of the CV work, and it also closes the long-standing "list-all-my-cv-statuses endpoint" backlog item.

- **`GET /cv/status`** (`app/api/cv.py`, user-scoped, read-only) returns `[CVStatusResponse.from_combined_status(c) for c in cv_service.combined_status_for_all(db, user)]`: every skill with a `UserSkill` or `CVSkillPresence` row for this user, ordered by name, in one request. `combined_status_for_all` already existed and was tested since task 22; it had just never had a route. Skills with neither row aren't listed, and the frontend treats them as `not_present`.
- **`lib/cv.ts`:**
  - `cvBadgeClasses` / `cvBadgeLabel`, moved from the two copies in `app/skills/page.tsx` and `app/skills/[id]/page.tsx` (this would have been the third). Both pages now import them, with no visual change.
  - `useCvStatuses()`, which fetches `/cv/status` once. A failure yields `{}`, so a page shows no CV info rather than failing.
- **`components/GapList.tsx`:** each mapped gap gets a `CV: <status>` badge, plus `cv.recommendation` (warm text) when there is one.
  - **Two time frames are deliberately shown side by side:** the knowledge badge is the snapshot from the job's last comparison, while the CV badge and advice are *current*. This is noted in the component's docstring.
  - Unmapped gaps get no CV badge.
- **Verified:**
  - **Tests:** 3 new in `test_cv_api.py`:
    - empty before any claim or CV mark
    - only claimed and CV-marked skills appear, by name, and **each entry equals the per-skill `GET /skills/{id}/cv-status` response**; a CV-only skill gives `(None, "present")` plus the "without verified evidence" advice
    - another user's CV row isn't listed

    Suite: **258 passed**.
  - `npm run build` is clean. ESLint is clean on `GapList.tsx` and `lib/cv.ts`; the two pages still show only the known pre-existing `set-state-in-effect` finding.
  - **Live check** (temporary :8011; the user's server and data untouched):
    - Setup: test skills Zebralang (claimed, marked on the CV) and QuokkaDB (untouched); posting "Need Zebralang and QuokkaDB experience."; extract and compare.
    - Replaying the gap list's requests gave the rows `Zebralang | provisional | CV: present` plus the advice, and `QuokkaDB | not_verified | CV: not present` with no advice.
    - `/cv/status` also correctly included the user's own claimed skill.
    - Cleanup deleted only the recorded ids (names and titles asserted first) in foreign-key order. Row counts were compared against a pre-check snapshot and matched exactly.
- **Not done:**
  - switching the Skills page's per-skill `cv-status` requests to `/cv/status`
  - CV tags on the Dashboard's "Skills to learn"

### Look-alike warning and deleting unused skills

Added 2026-10-01, prompted by the user accidentally adding "pytho n" (which `normalize_text` rightly treats as different from "python", since it only strips the ends and collapses whitespace).

- **`skill_service.squash(text)`** casefolds and keeps only letters, digits, `+` and `#`. It's a deliberately looser key than `normalize_text`, used **only to warn, never to match, resolve or merge**, so the exact-match taxonomy rule (§7) is untouched. Keeping `+`/`#` means C, C++ and C# stay distinct. "Node.js" vs "NodeJS" is flagged, which is useful: they're the same and belong together as an alias.
- **`skill_service.similar_skills(db, name)`** returns skills whose name or any alias squashes equal; a blank or punctuation-only name gives `[]`. Exposed as **`GET /skills/similar?name=`**, declared before the `"/{skill_id}"` routes.
- **`skill_service.delete_skill(db, skill)`:**
  - `_usage` collects reasons: a `UserSkill`, `JobRequirement` rows, a `CVSkillPresence` with `present=True`, `LearningResource` rows, a `LearningProgress` row. Any reason raises `SkillInUseError` (**409**, e.g. `"QuokkaDB" can't be deleted because it is claimed.`).
  - **Refusing rather than cascading is the point:** a claim, an old job comparison or a saved link never silently loses its skill.
  - A `present=False` CV row is removed along with the skill, because `cv_service` already documents it as identical to having no row.
  - Aliases and those CV rows are deleted **through the ORM** before the skill, so the session's loaded collections stay consistent. (A bulk `DELETE` followed by `db.delete(skill)` could make SQLAlchemy try to null out already-deleted children.)
  - Exposed as **`DELETE /skills/{id}`**: 204, 409, or 404.
- **Frontend:**
  - **`/skills`:** "Add skill" first calls `/skills/similar`. Any match shows a warm-colored banner, *"… looks like **Python**. If it's the same thing, add it as a nickname…"*, with **Add anyway** / **Cancel**. Editing the name clears it. If the check itself fails, adding isn't blocked, since the backend still refuses exact duplicates.
  - **`/skills/{id}`:** a "Delete this skill" section at the bottom. It shows a `window.confirm`, then `DELETE`, then `router.push("/skills")`; the backend's 409 reason is shown inline.
- **Verified:**
  - **Tests:** 17 new in `test_skills_api.py`:
    - "pytho n", "Py-thon", "PYTHON" and "  py.thon  " all match Python
    - a match through an alias
    - C / C++ / C# kept apart
    - "Rust", "---" and blank give nothing
    - an unused skill is deleted together with its alias
    - a `present=False` CV row is removed
    - **5 kinds of use** each give 409 with their reason and nothing deleted
    - an unknown skill returns 404

    Suite: **275 passed**.
  - **Mutation check:** replacing `_usage(...)` with `[]` made all 5 in-use tests fail. The file was restored byte-identical.
  - **Live check against real Postgres**, which enforces foreign keys where the SQLite tests don't (temporary :8011; user's server and data untouched):
    - `similar("pytho n")` returned the user's own `["pytho n", "Python"]`, read-only.
    - A test skill with an alias and a `present=False` CV row was deleted with 204 and no FK errors; the skill, alias and CV row were confirmed gone.
    - A claimed test skill returned 409 "claimed", and a second delete returned 404.
    - Only the test rows were cleaned up, and counts matched the snapshot. "pytho n" was left for the user to delete through the new button.
- **Not done:**
  - real misspellings ("Pyhton"), since edit-distance matching would also flag unrelated pairs like Java/Lava
  - the look-alike check when adding an alias
  - renaming or merging skills
  - deleting skills that are in use

### Job-description history and "Compare again"

Added 2026-10-01. This closes the "job-descriptions list/detail page" backlog item and the stale-gap confusion found in manual testing: a gap still showing "not verified" after the user verified the skill, because comparisons are append-only snapshots.

- **`GET /job-descriptions/{id}/results`** (`job_descriptions.py`) exposes `comparison_service.latest_results`: the newest (highest-id) `ComparisonResult` per requirement, **including VERIFIED ones**, which `/gaps` leaves out.
  - It uses the same `_get_owned_job_description` 404-not-403 check as the other job routes.
  - Never-compared requirements are simply absent.
  - No new logic: the function existed and was tested since task 12.
- **Frontend:**
  - **`app/job-descriptions/page.tsx`:**
    - A `PastJobs` list under the form, from `GET /job-descriptions`: newest first, with title, company, date and requirement count, each linking to its page. It's refetched via a `reloadKey` bump after each analysis.
    - "Open this job's page" after an analysis.
    - The stale "no GET-all endpoint yet" comment was replaced.
  - **New `app/job-descriptions/[id]/page.tsx`:**
    - Loads the job, `/results` and `/gaps` in parallel.
    - Shows each requirement with its latest `StatusBadge`, or "not compared yet", and a link to its skill; then `GapList`; then the original text in a collapsed `<details>`.
    - **Compare again** calls `POST /compare`, then reloads all three. A "Last compared …" line shows the newest result's time.
    - **`source_url` is free text** (`JobDescriptionCreate` doesn't validate it), so it's only rendered as `<a href>` when it matches `^https?://`; anything else, e.g. `javascript:…`, is plain text.
  - **Dashboard:** the "Recent comparison" title links to the job page.
  - **Lint-friendly loading:** both new pieces fetch first and call `setState` only in promise callbacks, never synchronously at the top of a `useEffect`. So they don't add `react-hooks/set-state-in-effect` findings, and this is the pattern to use when fixing the two older pages.
- **Verified:**
  - **Tests:** 4 new in `test_job_descriptions_api.py`:
    - empty before any compare
    - a verified requirement appears in `/results` but not `/gaps`
    - **after verifying and comparing again, the newer result wins** (new id, `verified`), gaps empties, and 2 `ComparisonResult` rows remain stored
    - missing or another user's job returns 404

    Suite: **279 passed**.
  - **Mutation check:** `func.max` → `func.min` in `latest_results` made the newer-wins test and the existing `test_gaps_reflect_non_verified_requirements_then_disappear_once_verified` fail. The file was restored byte-identical.
  - `npm run build` is clean with the new dynamic route, and ESLint is fully clean on all three changed files.
  - **Live check** (temporary :8011; the user's server and data untouched):
    - Setup: test skills Zebralang and QuokkaDB, and a test job with `source_url` `javascript:alert(1)` to exercise the plain-text path in code.
    - The job appeared in the list, and `/results` was `[]` before comparing.
    - First compare: 2 × `not_verified`, 2 gaps.
    - Zebralang was claimed, linked to evidence and verified. `/results` and `/gaps` were unchanged until **compare again**, which then gave Zebralang `verified` (new id), and QuokkaDB alone remained as a gap.
    - A missing id returned 404.
    - Cleanup deleted only the recorded ids, names and titles asserted, in foreign-key order, including the `comparison_result_evidence` link the verified result created. Counts matched the snapshot.
- **Not done:**
  - **re-extracting an existing posting** to pick up skills saved since. ✅ Done in the next section ("Look for new skills").
  - deleting or editing job descriptions
  - pagination

### "Look for new skills": additive re-extraction

Added 2026-10-01. A posting was read once. `extract_requirements` refuses a second run, which is deliberately unchanged, so skills saved later never reached old postings.

- **`requirement_service` refactor:** the per-proposal rules moved into `_validate_and_store(db, job, proposals, existing_texts, existing_skill_ids)`, shared by both entry points.
  - `extract_requirements` passes empty sets, so the new checks can't fire and **its behavior is unchanged**: all 279 prior tests passed right after the refactor.
- **`extract_new_requirements(db, job, extractor)`** loads this job's existing requirements and rejects a proposal with **`REJECTED_EXISTING` ("already a requirement")** if either:
  - its normalized text matches one, or
  - it maps (via `resolve_skill`, as always) to a skill an existing requirement already maps to. This stops "Postgres" being added beside "PostgreSQL".

  All other rules still apply: blank, grounding, and duplicate within the batch. It **only adds rows**; existing requirements and their `ComparisonResult` history are never touched. It works on a job with no requirements too.
  - **Design note:** the skill-level check compares only against *pre-existing* requirements, not within the new batch, so first-time extraction behavior stays byte-identical.
- **API** (`job_descriptions.py`):
  - **`POST /job-descriptions/{id}/extract-new`** returns an `ExtractionResponse`, with the same ownership 404.
  - **`GET /job-descriptions/extractor`** returns `{"name": "skill_list" | "claude", "paid": bool}`. Since task 51 `name` can also be `"ollama"`, with a `model` field. It's declared before `/{job_description_id}`.
  - `dependencies.active_extractor_is_paid()` is now the single decision point used by both `get_requirement_extractor` and this endpoint, so they can't disagree.
- **Frontend** (`app/job-descriptions/[id]/page.tsx`):
  - The **Look for new skills** button (shown even with zero requirements) runs: `GET /extractor`, then a **`window.confirm` if `paid`** (CLAUDE.md: don't spend money on the Claude API without asking), then `POST /extract-new`. If anything was accepted, it runs `POST /compare` and reloads, showing "Found N new requirement(s): …. Compared automatically."; otherwise it says to save the skill first.
  - The zero-requirements hint now points to this button instead of "paste it again".
- **Verified:**
  - **Tests:** 6 new in `test_job_descriptions_api.py`:
    - real default wiring (matcher): Docker is saved after analysis, then extract-new adds only Docker. Python is rejected as already a requirement, Python's row id is unchanged, the `ComparisonResult` count is unchanged, and `/results` still only covers Python.
    - same text written differently, and the same skill under an alias, are both rejected; a new unmapped one is accepted; an invented one fails grounding
    - nothing new gives `[]`
    - a job with no requirements works
    - a missing or not-owned job returns 404
    - `/extractor` answers free without a key and paid with a fake key (never used to call anything)

    Suite: **285 passed**.
  - **Mutation checks**, each rule switched off separately: the text check made 2 tests fail, and the skill check made `test_extract_new_skips_the_same_text_and_the_same_skill_under_other_words` fail. The file was restored byte-identical.
  - `npm run build` is clean, and ESLint is clean.
  - **Live check** (temporary :8011; the user's server and data untouched):
    1. `/extractor` gave `skill_list`, free.
    2. With Zebralang saved, a test posting "Need Zebralang and QuokkaDB." was read: only Zebralang was found. Then compare.
    3. After saving QuokkaDB, plain `/extract` still returned 409.
    4. `/extract-new` added QuokkaDB and skipped Zebralang as "already a requirement".
    5. Compare gave both a status, and running extract-new again added nothing.
    6. Cleanup removed 3 comparison results, confirming Zebralang's original result was kept alongside the new one. Only the test ids were removed, and counts matched the snapshot.
- **Not done:**
  - removing or editing requirements
  - re-running Claude on old postings (it would work technically, behind the paid confirm, but has never been tried: no key)

### Frontend tidy-up: zero lint findings, and one CV-status request instead of one per skill

Added 2026-10-01. Frontend only, with no visual or behavioral change intended.

- **`react-hooks/set-state-in-effect` fixed** in `app/skills/page.tsx` and `app/skills/[id]/page.tsx`, the two findings carried since task 32. Both pages now use the pattern the newer pages already follow:
  - a module-level async function builds the page state: `fetchRows`, and `fetchSkillPage`, which never throws and returns a ready `PageState`
  - the `useEffect` sets state only in promise callbacks, guarded by an `active` flag
  - the old `eslint-disable-next-line react-hooks/exhaustive-deps` was removed, since it's no longer needed

  **`npx eslint .` now reports zero problems across the whole frontend.**
- **One request instead of one per skill:**
  - **`/skills`** loads `GET /skills` and `GET /cv/status` in parallel (2 requests total). Skills absent from `/cv/status` get the same value the per-skill endpoint returns for them (`knowledge_status: null`, `cv_status: "not_present"`, no recommendation), built by `untouched(skill)`.
  - **The Dashboard** takes its CV advice from one `/cv/status` instead of `/skills` plus one `cv-status` per skill. The order is unchanged, since both are by skill name. Its independent requests now run in parallel. Per-job `/gaps` stays one per job: there's no all-jobs gaps endpoint.
- **Small behavior improvements that came with it:**
  - **The Skill Detail page's 6 independent requests run in parallel** instead of one after another.
  - **Refreshing after an action keeps the page on screen** instead of flashing "Loading…" on both Skills pages.
  - **The Skills page's CV toggle uses a functional `setState`** (`prev => …`), so two quick toggles on different skills can't overwrite each other with a stale copy.
  - **Not found:** for a missing skill id, the parallel requests surface the backend's own 404 "Skill N not found." message, the same wording as before.
- **Verified:**
  - `npm run build` is clean, and `npx eslint .` exits 0 with no findings.
  - Backend suite unchanged: **285 passed**.
  - **Read-only check against the user's own running server:** for every real skill (Docker, PostgreSQL, pytho n, Python), the per-skill `GET /skills/{id}/cv-status` and the new `/cv/status`-based value were identical, with 0 mismatches. That's 5 requests the old way and 2 the new way.
  - No database writes, so nothing to clean up.
  - Not checked in a real browser (no browser tooling here); the user was asked to glance at Skills and the Dashboard.

### My Profile: projects, work experience, education, and evidence sources

Added 2026-10-01. The `Project`, `WorkExperience` and `Education` tables have existed since task 2, but nothing could create them. Evidence could only cite them by an id the user had no way to get.

- **Found and fixed:** the "evidence comes from at most one source" rule (implied by the model docstring) **was not enforced anywhere**. It's now enforced twice:
  1. **`EvidenceCreate`** has a `model_validator(mode="after")` that gives a 422 with a clear message.
  2. **The database** has the check constraint `ck_evidence_at_most_one_source` on `evidence`. It's written with `CASE … END` sums, not Postgres-only `num_nonnulls`, so the same constraint works in the SQLite tests created by `create_all`.

  The constraint's migration, **`10b8111a70ad`, was written by hand**, because autogenerate doesn't detect check constraints added to an existing table. Its upgrade and downgrade were both run on live Postgres, and `alembic check` is clean. Existing data was checked first: 0 violating rows.

  A first attempt to prove the constraint live returned a SQLAlchemy `InvalidRequestError`, caused by a transaction misuse in the test script, so it was **not** accepted as proof. A redo inside an explicitly rolled-back transaction got the real Postgres error `23514 … violates check constraint "ck_evidence_at_most_one_source"`. No rows remained, and the sequences were reset.
- **`EvidenceResponse`** now includes `work_experience_id`, `project_id` and `education_id`.
- **`app/core/web_links.require_web_link`:** the http(s)-with-host rule, moved out of `learning_service` so it can be shared. `learning_service.add_resource` and project links both use it; behavior is unchanged and the learning-resource tests still pass.
- **`profile_service`:**
  - `create_project` / `create_work_experience` / `create_education`:
    - required text is trimmed, and blank raises `EmptyProfileFieldError` (422, e.g. "Company must not be blank.")
    - blank optional text is stored as NULL
    - end < start raises `InvalidDateRangeError` (422); equal dates are fine
    - project `url` goes through `require_web_link`
  - `list_records` orders by `start_date desc nulls last, id desc`.
  - `delete_record` counts the `Evidence` rows citing the record (via a `_EVIDENCE_COLUMN` map) and raises **`ProfileRecordInUseError` (409)**, e.g. *Project "FundsApp" can't be removed because 1 piece of evidence comes from it.* (singular and plural are both handled).
- **API** (`app/api/profile.py`, user-scoped): `GET` / `POST /projects`, `DELETE /projects/{id}`, and the same for `/work-experiences` and `/educations`. Another user's record and a missing one are the same 404.
- **Frontend:**
  - **`app/profile/page.tsx` ("My Profile" in `AppHeader`):** one generic `ProfileSection<T>`, configured three times with its fields, label and details. Each section has its own list with Remove (behind a confirm) and an add form. Empty inputs are sent as `null`, which is required for dates, and backend messages are shown verbatim. It uses the fetch-first effect pattern.
  - **`lib/profile.ts`:**
    - labels: `projectLabel`, `workLabel`, `educationLabel`
    - `dateRange` and `monthYear`. "YYYY-MM-DD" is parsed by parts, not `new Date(iso)`, which would read it as UTC midnight and could show the previous month in some time zones.
  - **Skill Detail page:**
    - `fetchSkillPage` also loads the three lists (still all in parallel)
    - "Add new evidence" gets a **Comes from** `<select>` with `<optgroup>`s; the value is encoded as `project:3` / `work:2` / `education:1`, and only that one id is sent
    - with no profile records, it links to My Profile
    - evidence rows show `· from project FundsApp`, via `evidenceSource()`
- **Verified:**
  - **Tests:** 27 new in `test_profile_api.py`, many parametrized over all three kinds:
    - add then list
    - a blank required field returns 422, with nothing saved
    - end before start returns 422, while equal dates are OK
    - a work experience needs a start date
    - blank optional text becomes null and text is trimmed
    - the project link must be a web link
    - list order is most recent first, undated last
    - only your own records are listed or removable
    - remove an unused record (then 404)
    - removing a cited record returns 409 with nothing deleted
    - the singular message wording
    - evidence reports exactly its one source
    - two sources return 422 with nothing saved
    - **SQLite itself raises `IntegrityError` for a two-source row**, proving the constraint is real, not just the API check

    Suite: **312 passed**.
  - **Mutation checks:**
    - end-date rule off: 3 failures
    - in-use guard off: 3 failures
    - API one-source check off: `test_evidence_with_two_sources…` failed, and **the database constraint still refused the row** (IntegrityError), showing the backstop works

    Each file was restored byte-identical.
  - `npm run build` is clean with `/profile`, and `npx eslint .` reports zero problems.
  - **Live check against Postgres** (temporary :8011; the user's server and data untouched):
    - adding one of each kind returned 201
    - end before start returned 422, and a `javascript:` link returned 422
    - evidence from the project returned only `project_id` set; two sources returned 422
    - removing the cited project returned 409; removing the unused job and education returned 204, with real FKs enforced
    - **this run surfaced the "1 piece of evidence come" grammar bug**, which was fixed and given a test
    - cleanup deleted only the test evidence and project, by asserted id and title, and counts matched the snapshot
- **Not done:**
  - editing records
  - filling them in from the CV
  - showing them on the Dashboard
  - an evidence delete endpoint (none existed at the time; test rows were cleaned up via SQL). ✅ Added in the next section.

### Unlinking and deleting evidence, keeping "VERIFIED needs proof" true

Added 2026-10-01. Before this, evidence and links were permanent. The interesting part is that **an invariant enforced only on the way in isn't an invariant**: `set_status` refused VERIFIED without evidence, but nothing stopped removing the evidence afterwards.

- **`verification_service.unlink_evidence(db, user_skill, evidence_id)`**, added in the module that already owns all link and status writes (its docstring is updated to say so):
  - not linked raises `EvidenceNotLinkedError` (404)
  - the **last** link of a `VERIFIED`/`PARTIAL` claim raises **`LastEvidenceError` (409)**: *"This is the last piece of evidence for X, which is VERIFIED… change its status first, then unlink."* The count comes from the database (`_linked_evidence_count`), not the possibly stale collection.
  - it **never lowers the status itself**, matching "status only changes through an explicit `set_status`"
  - after deleting the link it expires `user_skill.evidence_links`, so the response is fresh
- **`evidence_service.delete_evidence(db, evidence)`** (new module; evidence creation stays inline in the route, as before) raises **`EvidenceInUseError` (409)** listing the reasons:
  - linked to N skills ("unlink it first")
  - and/or part of N past comparison results, because `ComparisonResultEvidence` is append-only history

  It refuses rather than cascading.
- **API:**
  - `DELETE /user-skills/{id}/evidence-links/{evidence_id}` (`user_skills.py`) returns the updated `UserSkillResponse`, with the same not-yours-is-404 helper as the other claim routes.
  - `DELETE /evidence/{id}` (`evidence.py`) returns 204, or 404 if missing or not yours.
- **Frontend (Skill Detail):** linked evidence gets **Unlink**, and "your other evidence" gets **Delete** behind a confirm. There's no client-side guard: the backend's 409 message is shown in the existing `linkError` slot.
- **Verified:**
  - **Tests:** 11 new in `test_evidence_removal_api.py`:
    - unlink from a provisional claim keeps the evidence
    - **the last evidence of verified and of partial each returns 409, with status and links unchanged**
    - one of two from a verified claim can be unlinked
    - **lower the status first, then unlinking the last evidence works** (the path the message prescribes)
    - not linked, an unknown claim, or an unknown evidence id returns 404
    - another user's claim returns 404 with the link intact
    - unused evidence can be deleted (then 404)
    - linked evidence returns 409
    - **evidence in comparison history returns 409**, set up end to end with the real matcher: verify, compare, lower, unlink, then delete
    - another user's evidence returns 404

    Suite: **323 passed**.
  - **Mutation checks:** the last-proof guard off made both 409 cases fail; the still-linked delete guard off made `test_deleting_linked_evidence_is_409` fail. Each file was restored byte-identical.
  - `npm run build` is clean, and `npx eslint .` reports zero problems.
  - **Live check against Postgres** (temporary :8011; the user's server and data untouched): every guard and message above was reproduced, including the comparison-history 409 on a real compare. Cleanup removed only the test ids, asserted first, in foreign-key order, and counts matched the snapshot.
- **Not done:**
  - editing evidence text
  - automatic status lowering (deliberately the user's explicit step)
  - deleting evidence that's in comparison history

### Interview prep sheet per job

Added 2026-10-01. This fulfils README item 9 ("prepare for interviews based on the skills a job requires") with **no AI**: deterministic templates over stored data only.

- **`interview_prep_service.interview_prep(db, user, job)`** (read-only) builds one `PrepItem` per requirement, ordered by `is_required DESC, id`. On Postgres booleans sort `false < true`, so required items come first; this was confirmed live.
  - **`status`:** the user's **current** `UserSkill.status` value, `no_claim` (mapped but unclaimed), or `unmapped` (no skill). It deliberately uses current claims, not the last `ComparisonResult` snapshot, so proof shows up immediately (tested).
  - **`guidance`:** one fixed sentence per status from `_GUIDANCE`. Unproven statuses explicitly say not to claim or overstate.
  - **`cv_warning`:** only when the skill is marked on the CV **and** not VERIFIED/PARTIAL.
  - **`evidence`:** exactly the evidence linked to that claim, loaded in one joined query, each with a `source` label (`"project FundsApp"`, `"Intern at Acme"`, `"BSc, Uni"`) from its profile record.
  - **`study_links`:** both learning modes, via `learning_service.search_query` / `youtube_search_url`, for mapped skills only.
- **`GET /job-descriptions/{id}/interview-prep`** returns `InterviewPrepResponse {job_description_id, title, company, items[]}`, with the same ownership 404 as the other job routes.
- **Frontend:**
  - **New `app/job-descriptions/[id]/prep/page.tsx`**, linked by an "Interview prep →" button on the job page. One card per requirement shows text, required or nice to have, `StatusBadge` (`no_claim` maps to `null`, giving the existing "no claim" label), guidance, CV warning, the evidence list, and study links for unproven items.
  - **Print-friendly:** a Print button calls `window.print()`, and `AppHeader`, the back link and study links are `print:hidden`. Cards use `break-inside-avoid`.
  - **Wording fix from the live check:** the evidence list is headed "Talk about:" only for verified/partial items, and "Evidence you've linked:" otherwise. The user's real PostgreSQL claim is provisional *with* linked evidence, which would otherwise read as "not proven… talk about it".
  - **Evidence URLs are not validated at creation**, so they're only rendered as links when `isWebLink`. That check moved from the job page into **`lib/links.ts`** and is now shared by both pages.
- **Verified:**
  - **Tests:** 8 new in `test_interview_prep_api.py`, built around one job covering every case (verified with project evidence, partial with work-experience evidence, provisional, not_verified, no claim, unmapped/nice to have):
    - header and required-first order
    - each status gives its template
    - **the evidence listed is exactly the linked evidence**; an unlinked "Unrelated proof" never appears anywhere
    - the CV warning appears only for an unproven skill on the CV
    - study links appear only for mapped skills
    - **current proof is reflected without comparing again**
    - an empty job gives an empty sheet
    - a missing or another user's job returns 404

    Suite: **331 passed**.
  - **Mutation check:** treating every claim as VERIFIED made `test_each_status_gets_its_template` and `test_reflects_current_proof…` fail. The file was restored byte-identical.
  - `npm run build` is clean with the new route, and `npx eslint .` reports zero problems.
  - **Live check:** read-only, against the user's own running server and real job. It showed `no_claim` for Python and Docker, `provisional` for their PostgreSQL claim with its linked evidence, and surfaced the wording issue above. No writes were made, and counts matched the snapshot.
- **Not done:**
  - AI-generated questions or answers
  - mock interviews
  - saving or editing the sheet
  - PDF export (the browser's print-to-PDF works)

### Editing evidence and profile records (PATCH)

Added 2026-10-01. The first partial-update endpoints in the API.

- **Partial-update semantics:**
  - Update schemas (`EvidenceUpdate`, `ProjectUpdate`, `WorkExperienceUpdate`, `EducationUpdate`) make every field optional.
  - Routes pass **`payload.model_dump(exclude_unset=True)`**, so a field the client didn't send isn't in the dict at all and keeps its value. A field sent as `null` *is* in the dict: it clears an optional field and is refused for a required one.
  - This "unset vs explicitly null" distinction is the core of correct `PATCH` handling in Pydantic v2.
- **Rules are re-checked on the record as it will be after the edit**, not just on the changed fields:
  - **`profile_service.update_record(db, record, changes)`:**
    - `_REQUIRED` maps each model's non-clearable fields to error labels (project name; company, role and start date; institution), giving `EmptyProfileFieldError` (422)
    - optional text that's blank or null becomes NULL, and text is trimmed
    - `url` goes through `require_web_link`
    - **date order is checked with `changes.get(field, record.field)` for both dates**, so moving only the start past an existing end is caught
  - **`evidence_service.update_evidence(db, evidence, changes)`:**
    - title and type can't be cleared
    - description and url can be cleared, and url must be http(s)
    - **the final source count must be ≤ 1** (`TooManyEvidenceSourcesError`, 422). Switching source therefore means sending the old id as `null` in the same request. The database check constraint `ck_evidence_at_most_one_source` remains the backstop.
  - **Editing evidence never touches any claim's status.** Past `ComparisonResultEvidence` rows still point at the same id, so they show the corrected text.
- **The create path was aligned too:** `POST /evidence` now refuses a blank title (422) and validates a non-blank `url` with `require_web_link`; a blank url becomes NULL. The user's existing evidence was checked first: its only row had no link.
- **API:** `PATCH /evidence/{id}` checks ownership of any newly referenced source record (404), plus `PATCH /projects/{id}`, `/work-experiences/{id}` and `/educations/{id}`. All return the updated record, and another user's or a missing record is a 404.
- **Frontend:**
  - **New `components/EvidenceForm.tsx`:** the Skill page's inline add form moved into a reusable component that also serves as the edit form. It gains a **Link** field the old add form never had, and it always sends all three source ids with at most one set.
  - **Skill page:** each evidence row has **Edit**, which swaps the row for a pre-filled form. The page's old form state and `handleCreateEvidence` are gone.
  - **`ProfileSection`:** **Edit** pre-fills the section's form, which then sends `PATCH` with every field, shows "Editing …" and has a Cancel button.
- **Verified:**
  - **Tests:** 20 new in `test_editing_api.py`:
    - one-field edit leaves the rest equal
    - null and blank clear optional fields, while omitted fields are kept
    - 5 required-field clears return 422 with the record unchanged
    - **end before the existing start and start after the existing end both return 422**
    - the web-link rule holds on edit
    - another user's record and missing records return 404
    - evidence: one-field edit, the 4 rule violations, create-path title and link checks, a blank link becoming null
    - **adding a second source returns 422, while switching with the old one cleared works**
    - pointing at another user's record returns 404
    - **editing linked evidence leaves the claim VERIFIED with the same evidence ids**

    Suite: **351 passed**.
  - **Mutation checks:**
    - the date check ignoring saved dates made both final-state date tests fail
    - the source check ignoring the saved source made the switch test fail, with the database constraint raising `IntegrityError` underneath again

    Each file was restored byte-identical.
  - `npm run build` is clean, and `npx eslint .` reports zero problems.
  - **Live check against Postgres** (temporary :8011): a name typo fix kept role and dates; a start after the end returned 422; a null role cleared; a `javascript:` link on create returned 422; a second source without clearing returned 422; a switch plus rename worked; and the verified claim was unchanged. Cleanup removed only the test ids, and counts matched the snapshot.
- **Not done:**
  - editing skills (✅ rename/category added in the next section), job descriptions or requirements
  - edit history or an audit log

### Deleting a job description; renaming / re-categorizing a skill

Added 2026-10-02.

- **`job_description_service.delete_job_description(db, job)`** (new module) deletes child-first with bulk `DELETE` statements:
  1. `ComparisonResultEvidence` rows of the job's results
  2. `ComparisonResult` rows of the job's requirements
  3. `JobRequirement` rows
  4. the `JobDescription`

  The requirement and result ids are subqueries scoped to this job. **Nothing outside the job is touched:** `Evidence` rows are never deleted, only the links that cited them for this job's results, and skills, claims and CV marks stay.
  - **`DELETE /job-descriptions/{id}`** returns 204, with the ownership 404.
  - **Live, on FK-enforcing Postgres:** deleting a job whose verified result cited evidence worked, and the claim stayed `verified` with the same evidence.
- **`skill_service.update_skill(db, skill, changes)`** (PATCH semantics via `exclude_unset`):
  - **name:** `normalize_text`; blank raises `EmptySkillTextError` (422); then `_matching_skills` **excluding this skill itself**, where any other match raises `SkillNameCollisionError` (409), so a case-only change like "python" → "Python" is allowed.
  - **Renaming to one of the skill's *own* aliases is also refused (409),** since it would duplicate that alias; remove the alias first.
  - **category:** trimmed, and blank becomes NULL.
  - Claims, evidence, CV marks, learning links and progress reference the skill by id, so they follow a rename. Old `JobRequirement.requirement_text` keeps the posting's own words.
  - Exposed as **`PATCH /skills/{id}`** with `SkillUpdate`.
  - **Why the service rule matters:** the DB's `skills.name` unique constraint is case-sensitive and knows nothing about aliases. In the mutation check, with the rule disabled, only the exact-name case hit `IntegrityError`; "docker" and an alias would have slipped through.
- **Frontend:**
  - **Job page:** a "Delete this job" section (hidden in print) with a confirm saying exactly what goes, then `router.push("/job-descriptions")`.
  - **Skill page:** a new **`components/SkillNameEditor.tsx`** replaces the plain heading, with "Edit name / category". It shows the backend's 409/422 messages verbatim and, after saving, reloads the page, since e.g. YouTube search links are built from the name.
- **Verified:**
  - **Tests:** 14 new.
    - In `test_job_descriptions_api.py`:
      - delete removes the job, requirements, results and result-evidence links, while evidence, claims and skills are unchanged
      - deleting one of two jobs leaves the other's requirements and results
      - a missing or another user's job returns 404
    - In `test_skills_api.py`:
      - a rename keeps the claim, nicknames and resolve behavior, and the old name stops resolving
      - a case-only rename is allowed
      - another skill's name, a different case of it, or its alias returns 409
      - the skill's own alias returns 409
      - blank, whitespace or null returns 422
      - category-only changes, and blank clears
      - an unknown skill returns 404

    Suite: **365 passed**.
  - **Mutation checks:**
    - widening the requirement subquery to every job made `test_delete_only_touches_that_job` fail
    - `others = []` made all 3 collision cases fail

    Each file was restored byte-identical.
  - `npm run build` is clean, and `npx eslint .` reports zero problems.
  - **Live check** (temporary :8011): the collision cases returned 409 (including the user's own "Python"); the typo fix kept the category; the claim followed the rename; and the job delete is described above. Cleanup removed only the test ids, and counts matched the snapshot.
- **Not done:**
  - merging two skills
  - deleting in-use skills
  - deleting single requirements
  - undo or trash

### Learning path per skill

Added 2026-10-02. It ties the existing learning pieces into one guided checklist; PROJECT_RULES.md §14 is still the rule (studying never proves anything).

- **`learning_path_service.learning_paths(db, user, skills)`** is read-only and deterministic, with fixed wording. Four steps, each **done** only from a recorded fact:
  1. `start`: `LearningProgress` is STUDYING or FINISHED
  2. `finish`: FINISHED
  3. `prove`: the claim has ≥1 linked `Evidence`
  4. `verify`: the claim is **VERIFIED**. PARTIAL counts toward `prove` (it requires evidence), not `verify`.

  Each step's state is `done`, otherwise `current` for the first not-done step, otherwise `todo`. **Steps can be done out of order:** the user's real PostgreSQL claim has evidence but no progress, giving `[current, todo, done, todo]`, and "current" is still the first open step.
  - `next_step` is the current step's title, or `None` when all are done.
  - **Links:** `start` has both YouTube search links plus the skill's saved `LearningResource`s; `verify` has the interview-questions search. The frontend adds the internal My Profile link to `prove`.
  - **Batch-safe:** a fixed number of queries for any number of skills (progress, claims, evidence counts grouped by claim, saved resources), so the Dashboard makes one request in total.
- **API** (`app/api/learning_path.py`, user-scoped, read-only):
  - `GET /skills/{id}/learning-path` (404 for an unknown skill)
  - `GET /learning-paths?skill_ids=…&skill_ids=…` keeps the requested order, collapses duplicates, and skips unknown ids (a convenience read for lists, not a lookup that should fail as a whole)
- **Frontend:**
  - **New `components/LearningPathChecklist.tsx`** ("Your path", near the top of the Skill page) shows ✓ / → / ○ marks with the current step highlighted. Details and links appear only for steps not yet done.
  - The Skill page loads the path inside its parallel `fetchSkillPage`. **`LearningProgressControl`'s `onChange` now calls `loadAll()`** instead of patching local state, so the checklist ticks immediately; evidence and status actions already reloaded.
  - **Dashboard:** `fetchDashboard` makes one `/learning-paths` call for the ranked "Skills to learn", and each item shows "Next step: …" (or "Learning path complete"), linking to the skill.
- **Verified:**
  - **Tests:** 11 new in `test_learning_path_api.py`:
    - each stage: nothing, studying, finished, evidence linked, partial, verified
    - **finished studying never ticks `prove`; evidence alone never ticks `verify`; partial ≠ verified**
    - out-of-order steps
    - saved links appear in `start`
    - unknown skill returns 404
    - batch order, duplicates and unknown ids
    - another user's progress doesn't count

    Suite: **376 passed**.
  - **Mutation checks:**
    - "finished counts as proof" made `test_finished_studying_moves_to_prove_but_never_ticks_it` fail
    - "partial counts as verified" made `test_partial_is_proof_but_not_verification` fail

    Each file was restored byte-identical.
  - `npm run build` is clean, and `npx eslint .` reports zero problems.
  - **Live check** (temporary :8011, since the user's server wasn't running): the user's real skills were read via the batch endpoint, read-only. A test skill was walked through every stage, giving the exact expected states. Only the test ids were removed, and counts matched the snapshot.
- **Not done:**
  - AI-written explanations, questions or exercises
  - custom or reordered steps
  - reminders

### Merging a duplicate skill into another

Added 2026-10-02. `skill_service.merge_skills(db, source, target)` folds a duplicate into the real skill in one transaction, then deletes the duplicate. Delete still refuses an in-use skill; merge is the way to clear a duplicate that's already in use.

- **What moves to the target:**
  - job requirements (`skill_id` repointed; comparison results reference the claim, not the skill, so history stays intact)
  - aliases
  - claims, keeping the same `UserSkill` id, status, evidence links and comparison results
  - saved links
- **The duplicate's name** is added as a target alias **after** the source is deleted, since names and aliases share one namespace. Postings using the old spelling still resolve.
- **Where both skills hold a row for the same user, fixed rules apply** (nothing is inferred):
  - **learning progress:** the further-along one is kept (FINISHED beats STUDYING) and the source row is deleted
  - **CV mark:** `present = target.present or source.present`, because the CV did mention one of the names
  - **saved links:** an exact duplicate (same mode and URL) is dropped, and the target's own copy is kept
  - **claims:** `SkillMergeConflictError` (409). Choosing which status and proof win is the user's judgment. Since task 48 the message tells the user to remove the unwanted claim first (`DELETE /user-skills/{id}`), then merge.
- **Other refusals:** merging into itself raises `SkillMergeIntoItselfError` (422); an unknown source or target returns 404 from the route.
- **Covers every user's rows**, (historical: skills are per-account since 2026-12-15). The claim conflict is checked per user, so two different users' claims are not a conflict. The `uq_user_skill` constraint backs the claim rule in the database too.
- **Order matters:** moves and drops are flushed, then the source is expired and deleted, so deleting the now-empty skill touches no child row. Then `add_alias`, then the target is expired so its collections reload.
- **API:** `POST /skills/{source_id}/merge-into/{target_id}` (no body) returns the target `SkillResponse`.
- **Frontend:** new `components/MergeSkillControl.tsx`, placed above "Delete skill" on the Skill page.
  - It offers a dropdown of the other skills and **preselects a look-alike** (`GET /skills/similar`, excluding itself) with a "This looks like …" hint.
  - Merging asks `window.confirm` first and shows the backend's message on refusal; on success it navigates to the target's page.
  - The look-alike fetch is keyed on the skill's id and name, so page reloads don't refetch.
  - The page's `Loaded` now keeps the full `skills` list.
  - **No merge shortcut was added to the Skills page's "looks like" warning:** that warning appears before the new skill exists, so there's nothing to merge yet.
- **Verified:**
  - **Tests:** 16 new in `test_skill_merge_api.py`:
    - aliases move and the old name becomes an alias that resolves
    - requirements and gaps are repointed
    - a claim moves with its status, evidence and results
    - saved links move and exact duplicates are dropped
    - progress, parametrized ×3 plus the source-only case
    - CV mark, ×4
    - both claimed returns 409 and nothing changes
    - different users' claims merge
    - merging into itself returns 422
    - unknown ids return 404

    Suite: **392 passed**.
  - **Mutation check:** removing the conflict check made `test_both_claimed_is_refused_and_nothing_changes` fail (the DB's unique constraint fired). The file was restored byte-identical.
  - Build is clean, and eslint reports 0.
  - **Live check** on :8011 against Postgres:
    - "ZZ Quokka-lang" was merged into "ZZ Quokkalang" and its claim, alias, progress (finished over studying), CV mark and saved link all moved; the old name resolved; the path showed "Prove it".
    - Merging into itself returned 422, and an unknown target returned 404.
    - Two claimed ZZ skills got a 409 and both remained.
    - Only the test ids were deleted, sequences were reset, and counts matched the snapshot.
- **Not done:**
  - undo
  - merging more than two skills
  - automatic duplicate detection
  - merging two claims
  - deleting a single job requirement

### Removing a claim

Added 2026-10-02. `verification_service.delete_claim(db, user_skill)` removes a claim and its `UserSkillEvidence` links. The `Evidence` rows and the `Skill` are kept, and the skill simply becomes unclaimed again.

- **History is protected:** if any `ComparisonResult.user_skill_id` points at the claim, it raises `ClaimInUseError` (409). The message counts the results and names the jobs ("Untitled" when a job has no title), for example `… because 1 past comparison result uses it (job: "Backend"). Delete that job first, or keep the claim.` This is the same "refuse, don't rewrite history" rule as `delete_evidence`. Deleting the job (task 45) removes its own results and frees the claim.
  - The jobs come from one grouped query: `JobDescription ⋈ JobRequirement ⋈ ComparisonResult`, filtered on the claim.
- **A VERIFIED or PARTIAL claim can be removed outright.** `unlink_evidence` still refuses to strip the last proof from one, but removing the whole claim leaves nothing "verified" behind, so the invariant holds.
- **Order:** links are deleted and flushed first, then `evidence_links` is expired and the claim is deleted.
- **API:** `DELETE /user-skills/{id}` returns 204. Ownership goes through `_get_owned_user_skill`, so another user's claim or an unknown id both return 404.
- **Frontend:** a **"Remove claim"** button on the Skill page's Status row, with a `window.confirm` that says the evidence is kept. A refusal is shown in the existing status error line. On success the page reloads and shows "You haven't claimed this skill yet".
- **Merge follow-up:** `SkillMergeConflictError`'s message and the merge help text now point to removing one claim first. The test `test_removing_a_claim_unblocks_a_merge` covers the whole flow.
- **Verified:**
  - **Tests:** 8 new in `test_claim_delete_api.py`:
    - remove keeps evidence and skill, and allows a re-claim
    - a verified claim can be removed
    - other claims and links are untouched
    - cited by 2 results: 409 naming both jobs, nothing changed
    - deleting the job frees the claim (singular wording checked)
    - removal unblocks a merge
    - another user's claim: 404, untouched
    - unknown id: 404

    Suite: **400 passed**.
  - **Mutation check:** disabling the history refusal made the two history tests fail; the file was restored byte-identical. In SQLite the bad delete would silently succeed, because foreign keys aren't enforced there, which is exactly why the service check matters. On Postgres the foreign key would also block it.
  - Build is clean, and eslint reports 0.
  - **Live check** on :8011:
    - A verified test claim was removed, and its evidence was kept.
    - A claim cited by a test job's comparison got a 409 naming "ZZ job". After deleting the job, removal succeeded. An unknown id returned 404.
    - The live run caught the grammar "1 … result use it", which is now fixed and tested.
    - The user's real claim (id 1) is cited by 0 comparison results (read-only check), so it would be removable. It was not touched.
    - Only the test ids were removed, sequences were reset, and counts matched the snapshot.
- **Not done:**
  - undo
  - cascading into job history

### Removing a single job requirement

Added 2026-10-02. `job_description_service.delete_requirement(db, requirement)` removes one `JobRequirement` with **its own** history, child-first with bulk DELETEs, the same pattern as `delete_job_description`:

1. the `ComparisonResultEvidence` rows of its results
2. its `ComparisonResult`s
3. the requirement itself

The job's other requirements and their results, other jobs, and everything outside the job (skills, claims, evidence, CV marks) are untouched. Like deleting a whole job, this is the job's own history, so it goes with it rather than being refused.

- **API:** `DELETE /job-descriptions/{job_id}/requirements/{requirement_id}` returns 204. Job ownership goes through `_get_owned_job_description`. A requirement that doesn't exist **or belongs to a different job** returns 404, so a URL can't reach across jobs.
- **Limitation, fixed by task 50:** `extract-new` ("Look for new skills") used to re-add a removed requirement if the posting still mentioned the skill. Task 50 remembers removals; see the next section.
- **Frontend:** a small **Remove** button on each requirement row of `/job-descriptions/[id]`, with a confirm step. It shares the page's `comparing` busy flag and `compareError` line, and reloads requirements, results and gaps afterwards.
- **Verified:**
  - **Tests:** 7 new in `test_requirement_delete_api.py`:
    - only that requirement's results and evidence links go (4→3 results, 2→1 links), and the other job keeps both
    - the claim, evidence and skill are kept
    - a removed gap leaves gaps and interview prep
    - another job's requirement: 404
    - unknown ids: 404
    - another user's job: 404
    - "Look for new skills" can add it back

    Suite: **407 passed**.
  - **Mutation check:** deleting the whole job's results instead of just the requirement's made `test_removing_a_requirement_takes_only_its_own_results` fail. The file was restored byte-identical.
  - Build is clean, and eslint reports 0.
  - **Live check** on :8011:
    - On a ZZ test job, trying to remove its requirement through the user's real job 1 URL returned 404.
    - Removing it for real gave 204: one requirement, one result and one gap were left.
    - The real job 1's requirements [1, 2, 3] were unchanged.
    - The test job and skills were then deleted, sequences reset, and counts matched the snapshot.
- **Not done:**
  - editing a requirement
  - remembering dismissed requirements (done in task 50)
  - undo

### Remembering removed requirements ("not for this job")

Added 2026-10-02. Before this, a requirement removed in task 49 came back on the next "Look for new skills". **Now a correction sticks.**

- **New table `dismissed_requirements`:**
  - columns: `id`, `job_description_id` (FK), `skill_id` (FK), `created_at`
  - unique constraint `uq_dismissed_requirement (job_description_id, skill_id)`
  - **migration `e8afb10fbb1b`**, autogenerated and clean (it only creates a table)

  On live Postgres, upgrade → downgrade → upgrade all ran, `alembic check` is clean, and no existing rows changed. **Alembic head is now `e8afb10fbb1b`.**

  The note is keyed on the **skill, not the wording**, so "Postgres" and "PostgreSQL" count as one. Model: `app/db/models/dismissed_requirement.py`, with no ORM relationships; everything goes through queries.
- **Writing a note:** `job_description_service.delete_requirement` adds one when the removed requirement has a `skill_id`, and only if that (job, skill) pair isn't already noted. A requirement without a skill leaves no note, because there's nothing stable to key it on.
- **Reading notes:** `requirement_service._dismissed_skill_ids(job)` feeds `_validate_and_store` in **both** `extract_requirements` (first read, or a job whose requirements were all removed) and `extract_new_requirements`. A mapped skill that has a note is rejected with **`REJECTED_DISMISSED = "removed by you for this job"`**, checked after `REJECTED_EXISTING`.
- **Allow again:** `job_description_service.allow_again(job, skill_id)` deletes the note, raising `DismissalNotFoundError` (404) if there isn't one. **It re-adds nothing**; the next "Look for new skills" may find the skill again. `dismissed_skills(job)` lists the noted skills by name.
- **Keeping other features working:**
  - **Delete job** removes the job's notes before the job itself.
  - **Delete skill** drops the skill's notes. They're job-side bookkeeping, so they **don't** count as the skill being "in use".
  - **Merge skills** first deletes source notes for jobs that already note the target, then repoints the rest to the target, all before the source is deleted.
- **API** (job ownership via `_get_owned_job_description`):
  - `GET /job-descriptions/{id}/dismissed` returns `list[SkillResponse]`
  - `DELETE /job-descriptions/{id}/dismissed/{skill_id}` returns 204, or 404 if there's no note
- **Frontend:**
  - `fetchJob` also loads `/dismissed`.
  - Below the requirement list, a "Removed from this job:" line shows each skill with an **Allow again** button. On success the page reloads and says to click "Look for new skills".
  - The Remove confirmation now says it **won't** be added back unless allowed again.
- **Verified:**
  - **Tests:** `test_requirement_delete_api.py` now has 16. The task-49 test asserting the old re-add behavior was **replaced**. New tests:
    - not added back, with the reason shown
    - allow again, then re-read finds it (allowing alone adds nothing)
    - allow again without a note: 404
    - first extraction of an emptied job respects notes
    - notes are per job
    - no note for an unmapped requirement
    - job delete removes only its notes
    - skill delete drops notes, and the skill isn't counted as in use
    - merge moves notes and drops duplicates
    - another user's job, or an unknown job: 404

    Suite: **416 passed**.
  - **Mutation check:** making extraction ignore notes made 3 tests fail. The file was restored byte-identical.
  - Build is clean, and eslint reports 0.
  - **Live check** on :8011:
    - The real job 1's list was empty (read-only).
    - On a ZZ job, the removed skill was rejected as "removed by you for this job". Allow again gave 204, then 404 on a repeat. The next look-again re-added it.
    - Deleting the job left 0 notes.
    - Only the test ids were removed, sequences were reset including `dismissed_requirements`, and counts matched the snapshot.
- **Not done:**
  - notes for unmapped requirements
  - a global "never suggest this skill" setting

### Optional free local AI reader (Ollama)

Added 2026-10-02. The user's original wish was a free AI. **Ollama** runs a model on their own machine: no key, no cost, and the posting never leaves the computer. It's **off unless `OLLAMA_MODEL` is set** in `backend/.env`. It is not installed on the user's machine today.

- **Which reader runs:** `app/dependencies.py` decides, through `active_extractor_name()`:
  1. `claude` if `ANTHROPIC_API_KEY` is set, which **keeps priority**, so the "costs money" confirm can't be bypassed
  2. else `ollama` if `OLLAMA_MODEL` is non-blank
  3. else `skill_list`

  `ollama_model()` strips the value, so a blank means off. `OLLAMA_BASE_URL` is optional and defaults to `http://127.0.0.1:11434`.
- **`OllamaRequirementExtractor(model, base_url, transport=None)`** sends one `POST /api/chat` with:
  - `stream: false`
  - `format` = `ExtractionResult.model_json_schema()`, Ollama's structured output
  - `temperature: 0`
  - a verbatim-copy prompt that asks only for **named skills**

  Limits: a 120 s timeout, a 200 KB reply cap, and at most 100 proposals. Any HTTP error, non-200 reply, oversized reply or malformed JSON raises the internal `ExtractorUnavailableError`. The httpx client is built per call, never at import time, and `transport` exists only for tests (`httpx.MockTransport`). `httpx` was added to `requirements.txt`; it was already installed as a dependency of `anthropic`.
- **`CombinedRequirementExtractor(terms_by_skill, ai)`** is what the app actually uses when Ollama is on. It runs `SkillListExtractor` first, then **adds only** AI proposals that:
  - have a `skill_mention` of 60 characters or fewer; soft lines like "5+ years" are dropped
  - aren't a skill the matcher already found, including via an alias (checked by casefolded term → skill)
  - aren't duplicates of each other

  An added proposal's **text becomes the mention**, so the row reads "Kubernetes". If the AI is unavailable, it returns the matcher's result alone and sets `self.note` ("AI reader unavailable, used your skill list only. …"). Extraction never fails because of the AI.
- **The trust boundary is unchanged:** everything still goes through `requirement_service`. That means the grounding check (an invented "Rust" is rejected as "not found in job description text"), dedup, mapping only via `resolve_skill`, and the dismissal notes from task 50. Unknown skills are stored as requirements with `skill_id = None`, and **no skill is ever created** by the AI.
- **Linking skill-less rows (`requirement_service._link_skillless`):**
  - On `extract_new_requirements`, an existing requirement with **no** skill whose text now `resolve_skill`s exactly gets that skill. For example, after the user saves "Kubernetes", the existing "Kubernetes" row is linked instead of a duplicate being added.
  - It never links to a skill the job already has or one dismissed for the job, and never links two rows to one skill.
  - It only fills an empty `skill_id`, never re-points one. Past results stay until the next compare.
  - `ExtractionOutcome.linked`, then `ExtractionResponse.linked`.
- **API changes:**
  - `ExtractionResponse` gains `linked: []` and `note: str | None`. The routes build it through `_extraction_response`, and `note` comes from `getattr(extractor, "note", None)`.
  - `ExtractorInfo` gains `name: "ollama"` and `model`.
- **Frontend:**
  - `lib/types.ts` has the matching types.
  - **New `components/NotInSkillsYet.tsx`** on the job page lists skill-less requirements of 60 characters or fewer, under "Mentioned in this posting, not in your skills yet". Each has an **Add skill** button:
    - It runs the `/skills/similar` look-alike check first. A look-alike shows a "looks like X, add as a nickname there" link instead.
    - Otherwise it does `POST /skills` (name only), then `handleLookForNew`, which keeps the paid-confirm, links, compares and reloads.
  - The job page shows "Read with your skill list / your skill list + local AI (model, free) / Claude (paid)".
  - The "Look for new skills" message reports found and linked requirements plus any note.
  - The new-job result on `/job-descriptions` shows the note.
  - `.env.example` documents `OLLAMA_MODEL` and `OLLAMA_BASE_URL`.
- **Tests:** a new `tests/conftest.py` unsets `OLLAMA_MODEL` and `OLLAMA_BASE_URL` for every test, because `database.py` loads `.env`. `tests/test_ollama_extractor.py` has 16 tests:
  - the request shape
  - 5 unusable-reply cases
  - unreachable
  - the cap
  - combined merge rules
  - combined fallback
  - API: the AI's proposals are grounded and create no skills
  - save then look again links the row
  - no double-linking
  - real wiring with nothing listening returns the matcher result plus a note
  - Claude keeps priority
  - a blank model means off

  Two exact-shape assertions in `test_job_descriptions_api.py` were updated for the new fields. Suite: **432 passed**.
- **Mutation check:** disabling the grounding check made `test_ai_proposals_are_still_grounded_and_never_create_skills` fail. The file was restored byte-identical.
- **Live check** on :8011:
  - The normal `.env`, with no `OLLAMA_*` keys, reports `skill_list`.
  - Started with `OLLAMA_MODEL=llama3.2` while Ollama isn't installed, it reports `ollama` with the model. A ZZ job's extract returned 200 in about 2.8 s (the refused connect to localhost) with the matcher's requirement and the fallback note.
  - Only the test rows were removed, and counts matched the snapshot.
- **Never run against a real Ollama:** it isn't installed. The real model's answer quality is untested.
- **Known gaps:**
  - Removing a skill-less requirement leaves no dismissal note, so the AI may re-add it on look-again.
  - AI quality depends on the model.
  - There's no streaming or progress bar during a slow local run.

### Visual design pass, slice 1: shared UI pieces, header, Dashboard

Added 2026-10-02. This is a looks-only change: no data, fetching or behavior changed, and the backend wasn't touched. It's done in slices so each can be judged by eye. **Slice 1** is the frame and the Dashboard. The palette and fonts are unchanged; the user kept the warm off-white and dark green.

- **New `components/ui.tsx`.** These are plain presentational components, built only from the `globals.css` tokens:
  - `Button` with a `variant`: `primary` (accent fill), `plain` (bordered white) or `danger` (red outline)
  - `buttonClasses(variant, extra)` for styling other elements
  - `ButtonLink`, a `next/link` styled as a button
  - `Card` (`rounded-lg border bg-surface p-5 shadow-sm`)
  - `SectionHeading({title, hint?, actions?})`
  - `EmptyState` (a dashed box)
  - `Page({title?})` (`max-w-4xl`, responsive padding, `text-3xl` display title)

  **Later slices should use these instead of repeating class lists.**
- **`AppHeader.tsx`:**
  - Nav items come from a `NAV` array. The **active page** is highlighted (`usePathname`, `aria-current="page"`). `/` matches only itself; the others also match their sub-pages.
  - The wordmark links home.
  - The layout wraps on narrow screens: on mobile the nav moves to its own full-width row.
  - "offline" is now a red chip with a tooltip.
- **Dashboard (`app/page.tsx`):** only the render changed; `fetchDashboard` and the ranking are untouched.
  - The stat tiles are clickable cards.
  - "Skills to learn" is a 2-column card grid. Each card shows "Next step: … →" as a primary `ButtonLink`, or "Learning path complete ✓", with the YouTube links below a divider.
  - Recent comparison and CV recommendations are in `Card`s, with an "Open job →" action.
  - Empty states say what to do first.
- **Verified:**
  - `npm run build` is clean, and eslint reports 0. Backend: **432 passed** (unchanged).
  - **Smoke test:** a production build served on a temporary :3011 returned 200 for `/`, `/skills`, `/job-descriptions`, `/cv`, `/profile`, `/skills/1` and `/job-descriptions/1`. The server-rendered header marked Dashboard as `aria-current="page"`. Port 3011 was freed afterwards.
  - **Not judged visually by me:** the user checks it in their browser.
- **Next slices:**
  1. Skill page
  2. Job pages
  3. Skills list
  4. CV and Profile

  Each switches to `components/ui.tsx`.

### Visual design pass, slice 2: the Skill page

Added 2026-10-02. This is looks-only: every handler, message, confirm dialog and fetch on `/skills/[id]` is unchanged, and eslint's unused-variable check confirms all handlers are still wired.

- **`components/ui.tsx` additions:**
  - `Button` gained `size: "sm" | "md"`, and `buttonClasses` gained a third `size` argument
  - **`Pill`** is a rounded toggle with `aria-pressed`, filled with the accent color when selected
  - **`inputClasses`** is the shared input/select style with an accent focus ring
- **Page layout:** a single column of cards inside `Page`, in this order:
  1. a header card (name, category, Knowledge badge, clickable CV badge)
  2. **Your path**
  3. **Your claim**
  4. Learning progress
  5. Learning resources
  6. Nicknames
  7. **Danger zone**

  "Your claim" contains the status pills, "Remove claim" as a small danger button in the heading, linked evidence, other evidence and the add-evidence form.

  The Danger zone is a red-bordered section holding **Merge into another skill** and **Delete skill**. The Merge button is now the danger variant.

  The claim card comes right after the path, so the path's "link it as evidence below" stays true.
- **New local `EvidenceRow`** in the page replaces two near-identical evidence `<li>` blocks: a type chip, the title, the source, an optional description and an action slot. Link is primary and Delete is danger.
- **Restyled components:**
  - `LearningPathChecklist` is a Card. Numbered circles become ✓ (done, in the verified color) or → (current); done titles are struck through, and the current step is tinted.
  - `AliasEditor` and `LearningProgressControl` are Cards; progress uses `Pill`.
  - `SkillNameEditor` uses a 3xl title and a small Edit button, and its form uses `inputClasses` and `Button`.
  - `MergeSkillControl` is an `h3` block without its own border.
  - `EvidenceForm` is a tinted box using `inputClasses` and `Button`.
  - `LearningColumn` shows a tinted box with a button-like "▶ Search YouTube" link and small Remove buttons.
- **Verified:**
  - Build is clean, and eslint reports 0. Backend: **432 passed**, untouched.
  - **Smoke test:** a production build on a temporary :3011 returned 200 for all pages, including `/skills/1` and `/skills/4`, then was stopped.
  - **Visual judgment is the user's.**
- **Next slices:**
  1. Job pages
  2. Skills list
  3. CV and Profile

### Visual design pass, slice 3: the job pages

Added 2026-10-02. This is looks-only: all handlers, confirms, messages and fetches are unchanged, and eslint shows nothing unused.

- **`/job-descriptions`:**
  - Wrapped in `Page` with a one-line intro.
  - **The paste form is a Card:** `inputClasses` fields, a 3-column grid for title, company and URL on wider screens, and a primary Analyze button. Errors show inside the card.
  - **While running**, a Card shows the four stages (`STAGES` array) as a checklist with ✓, → and pending marks. The friendlier `STAGE_LABEL` text is "Saving the posting", "Reading requirements", "Comparing with your proof" and "Finding gaps".
  - **The result** is a Card with the job title, an "Open this job's page →" primary button, requirement rows with badges, then `GapList` and "Analyze another".
  - **`PastJobs`:** each job is a full-width clickable card row (title, company, date, requirement count, "Open →").
- **`/job-descriptions/[id]`:** in order:
  1. a back link
  2. a header Card (3xl title, meta line, primary "Interview prep →")
  3. **Requirements** Card
  4. Gaps Card
  5. the original posting in a `<details>` Card
  6. a red-bordered **Danger zone** for Delete job (still `print:hidden`)

  The Requirements Card's `SectionHeading` puts "Last compared …" and "Read with …" in the hint, with **Look for new skills** and **Compare again** as actions. `lookMessage` shows in an accent-tinted box. Requirement rows are bordered, with a small Remove button. "Removed from this job" is a tinted strip of chips.
- **`/job-descriptions/[id]/prep`:**
  - `Page` and a 3xl title, a `Button` for Print, and an `EmptyState`.
  - `PrepCard` is a white shadowed card (`print:shadow-none`, still `break-inside-avoid`) with a "required" or "nice to have" chip.
  - Print still hides the header, the back/print row and the study links.
- **Shared components:**
  - **`GapList`:** each gap is a bordered row with a bold requirement. "No gaps" is a green-tinted note. This also affects the Dashboard's recent comparison, consistently.
  - **`NotInSkillsYet`:** a warm-tinted box with rounded chips.
- **Verified:**
  - Build is clean, and eslint reports 0. Backend: **432 passed**, untouched.
  - **Smoke test:** a production build on a temporary :3011 returned 200 for all pages, including `/job-descriptions/1` and `/job-descriptions/1/prep`.
  - **Visual and print judgment is the user's.**
- **Last slice:** Skills list, CV and Profile.

### Visual design pass, slice 4 (final): Skills list, My CV, My Profile

Added 2026-10-02. This is looks-only: handlers, confirms, messages and fetches are unchanged. **The design pass is now complete:** a grep finds no page still using the old `max-w-3xl px-6` wrapper or the old one-off button classes. Every page uses `Page` and the `components/ui.tsx` pieces.

- **`/skills`:**
  - `Page` with an intro line.
  - The add form is a Card with `inputClasses`, placeholders and a primary button.
  - The "looks like …" warning is a warm-tinted box with small `Button`s.
  - **The table is in a bordered, shadowed, horizontally scrollable wrapper:** a tinted uppercase header, roomier cells, row hover, and a bold linked name with the "also:" nicknames line.
  - An `EmptyState` shows when there are no skills.
- **`/cv`:**
  - The upload form is a Card. The file input is a dashed drop-style box with a styled `file:` button, followed by an "or paste its text" divider and the textarea (`inputClasses`, still disabled while a file is chosen).
  - The review step shows an accent-tinted "Read N characters" note.
  - "Found on your CV" and "Marked on your CV, but not found" are Cards of clickable bordered checkbox rows (`accent-accent`); "already marked" is right-aligned.
  - The Save and Cancel `Button`s are unchanged in behavior.
  - The saved state is a Card with a green "✓ Saved: …".
- **`/profile`:**
  - Each `ProfileSection` is a Card with a `SectionHeading` and an `EmptyState`.
  - Entries are bordered rows, with Edit as a small plain button and **Remove as small danger**.
  - The add/edit form is a tinted inner box. It's headed "Add to <section>" or "Editing …", with `inputClasses` fields.
  - The sections are stacked with `gap-6` inside `Page`.
- **Verified:**
  - Build is clean, and eslint reports 0. Backend: **432 passed**, untouched.
  - **Smoke test:** a production build on a temporary :3011 returned 200 for all 8 routes.
  - **Visual judgment is the user's.**

### Download my data (JSON export)

Added 2026-10-02. All user-entered data lives only in local PostgreSQL. This gives the user a one-click backup, and an honest record of exactly what's stored (nothing generated).

- **`export_service.export_all(db, user)`** is read-only. It doesn't even flush. It returns:
  - a header: `app`, `format_version` (`FORMAT_VERSION = 1`), `exported_at` (UTC ISO), and `user` (email, full name)
  - the data sections:
    - `skills`, each with its `aliases` list
    - `claims`, each with `evidence_ids`
    - `evidence`
    - `projects`, `work_experiences`, `educations`
    - `job_descriptions`, each with its `requirements`, its `comparison_results` (with cited `evidence_ids`) and its `removed_skill_ids` (task 50's notes)
    - `cv_marks`, `learning_progress`, `learning_resources`

  **Rows are serialized generically:** every column via `__table__.columns`, minus `user_id`. Enums use `.value` and dates use ISO strings. Ids are kept, so the links stay understandable.
- **Ownership:** per-user tables use `mine(model)` (`model.user_id == user.id`). Requirements, results and notes are reached through the user's own jobs, and evidence links through the user's own claims. Shared taxonomy tables (skills, aliases, learning_resources) are exported in full.
- **API:** `GET /export` (`app/api/export.py`, registered in `main.py`) returns a `JSONResponse` with `Content-Disposition: attachment; filename="career-ai-export-YYYY-MM-DD.json"`. It doesn't commit.
- **Frontend:** a new `components/DownloadMyData.tsx` card at the bottom of My Profile. It does `apiGet("/export")`, then saves the pretty-printed JSON as a Blob through a temporary `<a download>`, which avoids relying on cross-origin header exposure. It shows "✓ Saved to your downloads" or the error.
- **Verified:**
  - **Tests:** 6 new in `tests/test_export_api.py`:
    - every section, with the links between records intact
    - removed requirements are included
    - **another user's claims, evidence, project, job, CV mark and progress are absent**, and there's no `user_id` in rows
    - the download headers
    - an empty DB gives empty lists
    - every table's row count is unchanged after two exports

    Suite: **438 passed**.
  - **Mutation check:** dropping the user filter in `mine()` made 3 tests fail. The file was restored byte-identical.
  - Build is clean, and eslint reports 0.
  - **Live check** on :8011, read-only:
    - It returned 200 with the dated filename.
    - The export of the user's real data (4 skills, 1 alias, 1 claim on skill 2 that is provisional with evidence [1], 1 piece of evidence "vv", 1 job with 3 requirements and 3 results) **matched the DB counts**.
    - All table counts were unchanged afterwards.
    - The file was saved only to the session scratchpad (2.4 KB).
- **Not done:**
  - import/restore (writes data; needs its own design; done in task 57)
  - CSV or PDF
  - scheduled backups

### Restore from backup (import)

Added 2026-10-02.

**Key decision: restore only into an empty app.** That means no skills at all and none of the user's claims, evidence, profile, jobs, CV marks or progress (`app_is_empty`). Merging would mean guessing which "Python" or which claim status wins.

- **`import_service`, three phases:**
  1. **`parse(raw)`:**
     - a 5 MB cap (`MAX_IMPORT_BYTES`)
     - UTF-8 JSON
     - `app == "Career AI"` and `format_version == 1`
     - strict Pydantic models mirroring export v1 (`extra="forbid"`, so unknown fields are refused, and enums, dates and datetimes are typed)
  2. **`check(file)`** collects **all** problems:
     - duplicate ids per section
     - names and nicknames unique and non-blank in one namespace (`normalize_text`)
     - every cross-reference inside the file: claim→skill/evidence, evidence→project/work/education, requirement→its own job and skill, result→a requirement of the same job, a claim, cited evidence, and removed skills
     - **VERIFIED/PARTIAL claims need ≥1 evidence id**
     - one claim per skill
     - evidence has at most one source
     - http(s) links for evidence, projects and saved links (`require_web_link`)
     - required text present
     - end dates not before start dates
     - one CV mark and one progress row per skill
     - no duplicate saved links
  3. **`restore(db, user, raw)`:**
     - parse, then check, raising `ImportFileError` (422) with up to 20 problems, then `AppNotEmptyError` (409)
     - it inserts in foreign-key order with **new ids**, and every link is remapped through old→new maps (the file's ids are never reused)
     - values, **including timestamps**, are restored exactly
     - flush only; the route commits once, so it's all or nothing
- **`preview(db, user, raw)`** returns `counts`, `problems` and `app_empty`, and never writes.
- **API** (`app/api/import_backup.py`, multipart `file`, reads at most the cap + 1 bytes):
  - `POST /import/preview` returns `{counts, problems, app_empty}`
  - `POST /import` returns `{counts}`, or 422/409
- **Frontend:** new `components/RestoreFromBackup.tsx` on My Profile, under Download my data:
  1. choose a file, which runs the preview automatically
  2. see count chips, plus a red problem list or a warm "this app already has data" note
  3. Restore, enabled only when valid and the app is empty, with a confirm
  4. "✓ Restored" with the counts and a Dashboard link
- **Verified:**
  - **Tests:** `tests/test_import_api.py` has 19, using two in-memory DBs:
    - **round trip:** fill through the API, export, restore into the empty DB, export again. A resolver replaces every id with what it points at, and the two exports are identical, timestamps included.
    - the restored app works: a compare runs, and the removed-requirement note still blocks re-adding
    - restoring into a non-empty app gives 409, with row counts unchanged
    - **11 bad-file cases** give 422 with nothing written: wrong version, not Career AI, a broken link, verified without evidence, two sources, a duplicate nickname, `javascript:` link, bad dates, a wrong enum, an unknown field, a missing skill
    - not JSON, and oversized
    - preview reports counts and writes nothing, lists every problem, and reports a non-empty app

    Row-count comparisons exclude `users`, because `get_current_user` creates the built-in user on any request. Suite: **457 passed**.
  - **Mutation check:** dropping the "verified needs evidence" rule made 2 tests fail. The file was restored byte-identical.
  - Build is clean, and eslint reports 0.
  - **Live check** on :8011 against the user's real database:
    - The real export previewed clean (`problems: []`, `app_empty: false`).
    - `POST /import` returned **409**, and a corrupted copy returned **422** ("Claim 1 links missing evidence 999").
    - All table counts were unchanged.
    - Separately, the real export was **restored into a throwaway in-memory SQLite** through the service: 4 skills, 1 nickname, 1 claim, 1 piece of evidence, 1 job, 3 requirements and 3 results came back, with the same names, status, evidence title and requirement texts.
- **Not done:**
  - merging into a non-empty app
  - other format versions
  - partial restore
  - a "reset app" button (restore needs an empty app; emptying it stays a deliberate manual step)

### Application tracking per job

Added 2026-10-02.

- **Schema:** migration **`9139638edafb`** adds three columns to `job_descriptions`, and **Alembic head is now `9139638edafb`**:
  - `application_status`, a new Postgres enum `application_status` with labels `SAVED`/`APPLIED`/`INTERVIEWING`/`OFFER`/`REJECTED`/`WITHDRAWN`, NOT NULL, `server_default 'SAVED'`, so existing jobs became "saved"
  - `applied_on DATE NULL`
  - `application_notes TEXT NULL`

  **The migration was hand-adjusted:** `op.add_column` doesn't create a Postgres enum type the way `create_table` does, so `upgrade` calls `.create(checkfirst=True)` first, and `downgrade` drops the type after the column (the same fix as the other enum migrations). On live Postgres, upgrade → downgrade → upgrade all ran, `alembic check` is clean, and the user's job 1 is `SAVED`/NULL/NULL.

  The Python enum is `ApplicationStatus` (lowercase values) in `enums.py`.
- **`application_service.update_application(db, job, changes, today=None)`** uses PATCH semantics, with the rules checked on the final state:
  - an applied-on date in the future gives `ApplicationDateError` (422)
  - **saved + a sent date gives 422**, and moving to saved clears the date
  - **moving to `applied` with no stored date and no `applied_on` key records today**; no other status ever fills in a date
  - `notes` is stripped, and blank or null clears it
- **API:**
  - `PATCH /job-descriptions/{id}/application` takes `{status?, applied_on?, notes?}` (`ApplicationUpdate`) and returns `JobDescriptionResponse`, which now carries `application_status`, `applied_on` and `application_notes`. Ownership gives 404.
- **Backup:**
  - Export picks up the new columns automatically through the generic `_row`.
  - Import's `JobIn` has them with **defaults** (saved/None/None), so pre-task-58 backups still restore.
  - `check()` flags a saved job that has an applied-on date.
- **Frontend:**
  - **`lib/applications.ts`:** statuses, labels, tag colors from existing tokens, ACTIVE (applied, interviewing) and CLOSED (rejected, withdrawn) sets, and `localToday()` (local, not UTC, YYYY-MM-DD).
  - **New `components/ApplicationEditor.tsx`** sits in the job page header card under "Your application":
    - status `Pill`s and a date input (`max=localToday()`, disabled for saved), plus a note field and Save
    - an empty date is **omitted** (so "applied" fills in today), or sent as null when clearing an existing date or for saved
  - **`/job-descriptions`:** each past job shows a status tag (with the applied date as YYYY-MM-DD, to avoid UTC parsing). Filter pills (All, Active, Saved, Offer, Closed) show counts, and a filter with no matches shows an `EmptyState`.
  - **Dashboard:** a "Your applications:" strip (counts per non-saved status, linking to Job Descriptions) appears once any job is past "saved".
- **Verified:**
  - **Tests:** 15 new in `tests/test_application_api.py`:
    - the default is saved
    - applied fills in today, and an explicit date is kept
    - only sent fields change
    - a blank or null note clears it
    - other statuses never invent a date
    - a future date gives 422 with nothing changed
    - saved + a date gives 422
    - going back to saved clears the date
    - an unknown status gives 422
    - another user's job, or a missing one, gives 404
    - the list includes the fields
    - export and restore keep them
    - **an older backup without the fields restores as saved**
    - a dated saved job in a backup is flagged

    Suite: **472 passed**.
  - **Mutation check:** allowing future dates made `test_a_future_date_is_refused` fail. The file was restored byte-identical.
  - Build is clean, and eslint reports 0.
  - **Live check** on :8011:
    - The real job 1 was read only: saved/None/None.
    - On a ZZ job: new = saved; applied filled in today and kept the note; a future date gave 422; interviewing kept the date; the export included it.
    - The ZZ job was then deleted, the sequence reset, job 1 confirmed unchanged, and counts matched the snapshot.
  - **Smoke test:** a production build on :3011 returned 200 for `/`, `/job-descriptions`, `/job-descriptions/1` and `/profile`.
  - Note: the user had deleted their duplicate skill "pytho n" themselves since task 57, so the real data is now 3 skills.
- **Not done:**
  - reminders
  - contacts
  - a status history
  - ranking gaps by live applications (done in task 59)

### Skills to learn, ranked by application status

Added 2026-10-03. This is frontend only; the backend already sends `application_status` on every job.

- **New `frontend/lib/ranking.ts`** is a pure function with **type-only imports**, so Node can load it directly.
  - `ACTIVE_STATUSES` is applied and interviewing. `lib/applications.ts` now re-exports it from here, so there's one definition.
  - `FINISHED_STATUSES` is offer, rejected and withdrawn. `isOpen(status)` means not finished.
  - `rankSkillsToLearn(jobs: {status, gaps}[], limit)` **skips finished jobs** and counts each skill once per open job (`jobs`) and per active job (`activeJobs`). It sorts by **activeJobs desc, then jobs desc, then name**. Unmapped gaps are skipped.
- **Dashboard (`app/page.tsx`):**
  - The old inline `rankSkillsToLearn` is replaced by the lib function, fed `jobDescriptions[i].application_status` with `gapsPerJob[i]`.
  - **"Open gaps (open jobs)"** now sums gaps only for open jobs.
  - A skill card shows "needed by N jobs · M you've applied to" and a warm **"for an application"** tag when M > 0.
  - The section hint explains the order.
- **First frontend test runner, with no new packages:**
  - `npm test` runs `node --test --disable-warning=MODULE_TYPELESS_PACKAGE_JSON "tests/*.test.mjs"`. Node 24 strips types when it imports `../lib/ranking.ts`.
  - `tests/ranking.test.mjs` has 6 checks:
    - active beats more saved
    - interviewing counts as active
    - finished jobs rank nothing
    - once per job, and unmapped gaps are skipped
    - name tiebreak and limit
    - empty input
  - **The frontend verification step is now `npm test` + `npm run build` + `npx eslint .`.**
- **Verified:**
  - `npm test` passes 6/6.
  - **Mutation check:** removing the finished-jobs skip made "finished jobs … don't rank anything" fail. The file was restored byte-identical.
  - Build is clean, and eslint reports 0. Backend: 472 passed, untouched.
  - **Smoke test:** :3011 returned 200 for `/`, `/job-descriptions`, `/skills` and `/profile`.
- **Not done:**
  - interview dates or reminders (interview dates: done in task 60)
  - weighting by required vs nice-to-have

### Next interview time and the "Coming up" list

Added 2026-10-03.

- **Schema:** migration **`cf153fcc1e4c`** adds `job_descriptions.next_interview_at TIMESTAMPTZ NULL`. It was autogenerated and clean. Upgrade → downgrade → upgrade all ran on live Postgres, and `alembic check` is clean. **Alembic head is now `cf153fcc1e4c`.**
- **Rules (`application_service.update_application`):**
  - The time is accepted through the same `PATCH …/application` as `next_interview_at`.
  - **It must carry a time zone**; a naive time gives 422.
  - **It's only allowed while the status is applied or interviewing.** Sending one with any other final status gives 422, and any other final status **clears** it.
  - **It never changes the status by itself.**
  - Past times are allowed.
  - **It's stored as UTC** (`astimezone(timezone.utc)`), because SQLite drops offsets. The tests caught this: "09:30+05:30" was being stored as 09:30 UTC. Postgres keeps the moment either way, and returns it in the server zone.
- **Backup:**
  - Export picks up the column automatically.
  - Import's `JobIn.next_interview_at` defaults to None, so older files still work, and is normalised by `_as_utc` (a naive time is read as UTC).
  - `check()` flags an interview time on a job that isn't applied or interviewing.
- **Frontend:**
  - **New `lib/interviews.ts`** (type-only imports, so it's testable with Node):
    - `upcomingInterviews(jobs, now, days=14)` returns now to +14 days inclusive, soonest first, with past ones excluded
    - `countdown` returns "today at 3:00 pm", "tomorrow at 9:30 am" or "in N days", by local calendar day
    - `clockTime` and `shortDateTime` give fixed, locale-independent wording
    - `toLocalInput` and `fromLocalInput` convert between the `datetime-local` input and UTC ISO
  - **`ApplicationEditor`:** a "Next interview" `datetime-local` input with a Clear button. It's disabled unless the status is applied or interviewing, and it clears when the status changes away. It always sends `next_interview_at` (UTC ISO, or null).
  - **Dashboard `ComingUp`:** a card shown only when there are upcoming interviews. Each row has a countdown chip, the job link, the company and date, and an "Interview prep →" button.
  - **Job list:** a 📅 date on jobs with an upcoming interview.
  - **React purity rule (eslint `react-hooks/purity`):** the current time is never read during render. The Dashboard stores `loadedAt: Date.now()` in `fetchDashboard`, and `PastJobs` sets `loadedAt` in the fetch callback.
- **Verified:**
  - **Backend:** 14 new tests in `test_application_api.py`:
    - set, change and clear
    - status unchanged by setting a time
    - other fields keep the time
    - refused on saved, offer, rejected and withdrawn (×4)
    - cleared on those (×4)
    - a naive time gives 422
    - backup keeps it, and an older file restores with it empty
    - a backup with an interview time on a saved job is flagged

    Suite: **486 passed**.
  - **Mutation check:** dropping the "only applied/interviewing" refusal made the 4 parametrized refusal tests fail. The file was restored byte-identical.
  - **Frontend:** `npm test` is 11/11, with 5 new interview checks: the window and order, both edges included, countdown wording, locale-free wording, and the input round trip. Build is clean, and eslint reports 0.
  - **Live check** on :8011:
    - On a ZZ job, saved + a time gave 422.
    - Applied + "2026-10-06T09:30+05:30" was stored as the same moment, and the status stayed applied.
    - The export included it, and rejected cleared it.
    - The ZZ job was deleted, the sequence reset, job 1 confirmed unchanged, and counts matched the snapshot.
  - **Smoke test:** :3011 returned 200 for `/`, `/job-descriptions` and `/job-descriptions/1`.
- **Not done:**
  - multiple rounds
  - .ics export or notifications (.ics: done in task 61)
  - a time-zone setting

### "Add to calendar" (.ics) for interviews

Added 2026-10-05. This is frontend only: the browser builds the file and nothing is sent anywhere.

- **New `lib/calendar.ts`** is pure, with no runtime imports. It follows RFC 5545:
  - `buildInterviewIcs({jobId, title, company, at, notes, prepUrl, now})` writes a VCALENDAR with one VEVENT:
    - UID `career-ai-job-<id>-<start>@career-ai.local`
    - DTSTAMP, DTSTART and DTEND in **UTC "Z"**, lasting 60 minutes, since only a start time is stored
    - SUMMARY "Interview: <title> at <company>"
    - DESCRIPTION: the note plus the prep-sheet link
    - URL: the prep link
  - It has **two VALARMs**: an absolute one at **6 pm local the day before** ("time to prep"), and `-PT1H`.
  - `escapeText` escapes the backslash first, then `;`, `,` and new lines.
  - `foldLine` keeps lines to at most 75 **bytes**, never splitting a UTF-8 character, with continuation lines starting with a space.
  - Lines end in CRLF.
  - `icsFileName` gives a slug like `interview-backend-engineer-acme.ics`.
- **New `components/AddToCalendar.tsx`** is a "📅 Add to calendar" button (hidden without an interview time). It builds the file in the click handler (with `window.location.origin` for the prep link and the current time) and downloads it as a `text/calendar` Blob.
  - It's shown in each Dashboard "Coming up" row, and in the `ApplicationEditor` for the **saved** interview time.
- **Verified:**
  - `npm test`: 16/16, including 5 new calendar checks:
    - structure, CRLF and UTC times
    - both alarms (the evening before, computed in local time)
    - escaping in the title and note
    - 75-byte folding, including 2-byte characters, that unfolds back exactly
    - a missing title or company, and the file name
  - **Mutation check:** making `escapeText` return its input unchanged failed the escaping check. The file was restored byte-identical.
  - Build is clean, and eslint reports 0. Backend: 486 passed, untouched.
  - **Smoke test:** :3011 returned 200 for `/` and `/job-descriptions/1`.
  - **Importing into a real calendar app is the user's check.**
- **Not done:**
  - account sync (Google or Outlook)
  - updating an already-imported event
  - multiple rounds

---

### Skill suggestions from a fixed catalogue (CV and job postings)

Added 2026-10-10, in answer to the user's question "why does my CV scan only show Python and PostgreSQL?". Both readers only ever find **saved** skills.

- **New `app/core/skill_catalog.py`** is a hand-written, reviewable catalogue of **227 common tech skills** with **131 alternative spellings** (for example `JavaScript | Languages | JS, ECMAScript, ES6`), parsed into `CatalogSkill(name, category, aliases)`.
  - **`EXACT_CASE`** lists everyday-word skills (Go, Rust, Swift, Express, Spark, Agile, Communication…). They match only when written exactly as the skill.
  - **Deliberately left out** because they match too much ordinary text: `C`, `R` ("R&D", "Grade C"), `Less` and `Spring` ("Spring semester"). Spring Boot and Spring Framework stay.
- **New `suggestion_service.suggest(db, text)`** is read-only and **never adds anything**.
  - It uses the same whole-term regex rules as the skill-list reader, and is case-sensitive for terms of 2 characters or fewer and for `EXACT_CASE`.
  - It **skips a catalogue skill if any of its spellings is one of the user's saved names or nicknames**.
  - It returns suggestions in text order, at most 50, with the text's own words as `matched_text`.
  - Patterns are compiled once at import. Matching takes about 0.18 s on a 4 KB CV.
- **API:**
  - `CVScanResponse` gains `suggestions: [SkillSuggestionResponse{name, category, matched_text}]`
  - new `GET /job-descriptions/{id}/suggestions` (ownership: 404)
- **Frontend:** new `components/SkillSuggestions.tsx` shows "Also <where>, not in your skills yet:" as chips with **Add** buttons. **Add** works like this:
  1. the `/skills/similar` look-alike check (a look-alike shows a nickname hint instead)
  2. `POST /skills` with the name and category
  3. **plus the text's own spelling as a nickname when it differs** ("JS" for JavaScript), so the next scan finds it
  4. then `onAdded`
  - **On `/cv`:** shown after "Found on your CV". `onAdded` = `scan(true)`, which **rescans the same file or text in place** without returning to the upload form. Ticks the user changed are kept, and newly found skills start ticked.
  - **On `/job-descriptions/[id]`:** shown under the requirements, loaded by `fetchJob`. `onAdded` = `handleLookForNew`, so the new skill becomes a requirement and is compared.
- **Verified:**
  - **Tests:** `tests/test_suggestions_api.py` has 11:
    - text order, with the text's own words (JS → JavaScript, K8s → Kubernetes)
    - **everyday words aren't skills** ("go running", "swift response", "express ideas", "Spring semester", "R&D")
    - the same words written as skills do match
    - whole terms only (not Java inside JavaScript)
    - saved skills and nicknames are never suggested
    - suggesting adds nothing
    - the catalogue is well-formed (unique names and spellings, the exclusions)
    - the CV scan includes suggestions
    - add + nickname + rescan finds it
    - the job endpoint
    - another user's job, or a missing one, gives 404

    Suite: **497 passed**. One full run was slow (120 s) because the machine was busy; the rerun took 42 s, and the matcher itself was timed separately.
  - **Mutation check:** dropping the `EXACT_CASE` rule made 2 tests fail. The file was restored byte-identical.
  - Frontend: build is clean, eslint reports 0, and `npm test` is 16/16.
  - **Live check** on :8011, **read-only**:
    - A sample CV found the user's saved Python, PostgreSQL (as "Postgres") and Docker, and suggested 11 skills (FastAPI, Django, React, TypeScript, Git, GitHub Actions, GitHub, AWS, Agile, Unit Testing as "unit tests", and Pytest). "I go to meetups" didn't become Go.
    - The real job 1 suggests JavaScript.
    - Table counts were unchanged.
- **Known quirk:** "GitHub Actions" also suggests "GitHub", since both are real skills.
- **Not done:**
  - a user-editable catalogue
  - suggestions in the AI readers' results
  - skills outside tech

---

### "Fill from my CV" on My Profile (draft entries)

Added 2026-10-10 at the user's request ("autofill like careers sites do"). It uses deterministic rules, with no AI. **The tradeoff is accepted openly:** a draft may put words in the wrong box, so nothing is saved before the user reviews, edits and ticks each entry.

- **New `cv_profile_service.read_drafts(db, user, text)`** is read-only. It returns `ProfileDrafts(characters, sections_found, work_experiences, educations, projects)`. Each draft has `start_date`, `end_date`, `dates_text` (the CV's own wording), `description` and `duplicate`.
  - **Lines:** bullets (•●▪◦‣∙·*-–— or "1.") are detected and stripped, and whitespace is collapsed.
  - **Sections:** a non-bullet line of 4 words or fewer that matches a known heading (`_HEADINGS`) for work, education or projects starts a section. An "other" heading (skills, certifications, summary…) ends it.
  - **Entries:**
    - Each line containing a date range anchors an entry. `_RANGE` matches "Jan 2022 - Present", "Sept 2019 to 2020", "03/2021 to 06/2022" and "2017 - 2021", with present/current/now/ongoing/till date meaning open-ended.
    - The **header** is up to 2 short non-bullet lines just above the anchor, plus the anchor line's text minus the dates. Lines up to the next entry's header are the **description**.
    - **A section with no ranges** (typical for projects) splits at title-like lines: 6 words or fewer, no full stop, not just a link.
  - **Fields:**
    - The header is split on `| • · – — " - " , at @` into parts.
    - **Work:** a role-keyword part is the role (engineer, developer, intern, analyst, manager…), and the other first part is the company.
    - **Education:** a school-keyword part is the institution (university, college, institute…); a degree-keyword part is the degree (B.Tech, Bachelor, Diploma, MBA, HSC…), split on " in " into degree and field of study.
    - **Projects:** the first part, with a trailing "(2021)" dropped, is the name, and the first http(s) link in the entry is the URL.
  - **Dates:** profile columns are full dates, so a month or year becomes the **1st of that period** (`parse_date`: "Mar 2022" → 2022-03-01, "03/2021" → 2021-03-01, "2019" → 2019-01-01). The original wording stays in `dates_text`.
  - **Honesty:** every text field is copied from the CV (whole lines, or parts split at separators), and a field that isn't found stays empty. Drafts are flagged `duplicate` when the profile already has the same company + role, the same institution, or the same project name (normalized).
- **API:** `POST /profile/cv-drafts` (`app/api/profile.py`) takes a multipart `file` **or** `text`, with the same size and type rules and text extraction as the CV scan (`cv_import_service.extract_text` / `check_pasted_text`). It returns `ProfileDraftsResponse`, never stores the CV, and never writes.
- **Frontend:** new `components/CvAutofill.tsx` sits at the top of My Profile.
  - "Read my CV" (file or paste) shows the drafts grouped by kind.
  - Each draft has a tick box and editable fields: the same fields as the add forms, with dates as date inputs. Duplicates start unticked.
  - **"Save selected"** POSTs each ticked draft to the **normal** `/work-experiences`, `/educations` or `/projects` endpoints (so every `profile_service` rule applies). Refused drafts stay with the backend's message, for fixing.
  - `onSaved` bumps a `reloadKey` that `ProfileSection` now takes as a prop (its fetch effect depends on it), so the lists refresh.
- **Verified:**
  - **Tests:** 21 new in `tests/test_cv_profile_api.py`:
    - one-line headers ("Role | Company | Jan 2022 - Present", "Intern, Globex — Jun 2021 – Dec 2021")
    - stacked headers with dateless projects (link and description handled)
    - "Role at Company (Sept 2019 to 2020)" and varied headings
    - no sections gives empty drafts
    - 8 date formats
    - **every draft word comes from the CV** (×2 layouts)
    - reading saves nothing
    - duplicates are flagged
    - saving a draft goes through the normal rules (end before start gives 422)
    - file upload
    - bad input: none or blank gives 422, `.exe` gives 415

    Suite: **518 passed**.
  - **Mutation check:** disabling date-range anchoring made 7 tests fail. The file was restored byte-identical.
  - Frontend: build is clean, eslint reports 0, and `npm test` is 16/16.
  - **Live check** on :8011 (read-only): a ZZ sample CV gave role/company/start/open end; degree "B.E." + field "Computer Engineering" + the institute; and the project name and GitHub link. Profile table counts were unchanged.
  - **The real test is the user's own CV.** Ask which fields it got wrong and tune `_HEADINGS` and the keyword lists.
- **Not done:**
  - AI-based reading (a possible later step through Ollama, behind the same review screen)
  - name, contact or summary fields
  - skills (handled on the CV page)
- **Fix after the user's first real try (2026-10-10).** Their CV wrote "Bachelor of Computer Applications (BCA)  June 2020 – March 2023", with the college **on the line below**. The draft lost ")" and left School empty, and saving showed the raw "/educations responded with 422".
  - **Brackets:** `_tidy(part)` replaces the old blanket `strip("()")`. It removes empty "( )" left by cutting out dates, and trims a bracket only when it's unbalanced, so "(BCA)" is kept and "Initech (" becomes "Initech".
  - **Separators in two strengths:** `_STRONG_SPLIT` (`| • · – — " - " at @`) makes the parts. `_COMMA_SPLIT` splits only a part that holds both a degree and a school (education), or a lone "Role, Company" (work). So "Chinmaya College of Arts, Science and Commerce (…)" stays whole.
  - **Layout per section:** `below_layout = anchors[0] == 0` (the section's first line holds dates). When it's set, no lines above an anchor are borrowed as its header, so a following entry never steals the previous entry's school line.
  - **The line below the dates:** the first non-bullet line of 20 words or fewer (`_BELOW_WORDS`) under the anchor that isn't a sentence and isn't dated is kept as `_Entry.below`. Education takes the institution from it when the header has none (a strong part with a school word); work takes the company from it when the header has a role but no company. When used, it's removed from the description.
  - **Frontend:**
    - **New `lib/draftValidation.ts`:** `validateEntry(values, fields)` covers required boxes, end before start, and http(s) links. "Save selected" checks every ticked draft **first**, and if any fail, nothing is sent: each box gets a red border and its message ("School is required."), plus a summary line. Editing a box clears its message.
    - **`lib/api.ts` `errorText`:** never shows a status code or path. A FastAPI 422 list becomes "<Field> is required." for missing or null values, or "<Field>: <msg>." otherwise. Other failures get a plain sentence. This applies to every page.
  - **Verified:**
    - Backend: 2 new tests. The user's layout (with a second entry right after it, and a job with the company below) and the bracket tidying. Suite **520 passed**.
    - **Mutation check:** disabling `entry.below` failed the layout test.
    - Frontend: `tests/draftValidation.test.mjs` has 5 checks, and `npm test` is 21/21. **Mutation check:** dropping the required check failed 2. Both files were restored byte-identical.
    - Build is clean, and eslint reports 0.
    - **Live check** (read-only): the user's exact lines gave degree "Bachelor of Computer Applications (BCA)", school "Chinmaya College of Arts, Science and Commerce (Mahatma Gandhi University)", the dates, and empty notes. Nothing was saved.

### Inline form validation everywhere (no browser pop-ups)

Added 2026-10-10. The user didn't want the browser's "Please fill out this field." bubble (it comes from the HTML `required` attribute). **No `required` attribute is left in the frontend.** Every form has `noValidate` and checks itself when the button is clicked: the box gets a red border (`invalidClasses`) and a short message right under it (`<FieldError>`, `role="alert"`). Typing in a box clears its message, and nothing is sent while there's a problem.

- **Shared pieces:**
  - `components/ui.tsx` has `invalidClasses` and `FieldError`.
  - `lib/draftValidation.ts` has `isWebAddress` (the one http(s) rule) and `validateEntry`. `FieldRule.type` now includes `"url"`.
- **Forms converted:**
  - **My Profile** add/edit (`ProfileSection`, using `validateEntry`: required boxes, end before start, link)
  - **Job Descriptions** paste ("Paste the job posting text first.")
  - **Skills** add ("Type the skill's name first.")
  - the **Skill page**'s saved-link form ("Give the link a title." / "Paste the link." / the http(s) rule)
  - **Nicknames** ("Type a nickname first.")
  - **Edit name** ("Name is required.")
  - the **Evidence** form (title required; a link, if given, must be http(s))

  The backend still enforces every rule; these checks only explain them up front.
- **Verified:**
  - `npm test`: 22/22 (+1 for `isWebAddress`).
  - Build is clean, and eslint reports 0. A grep finds no remaining native `required` attributes.
  - **Smoke test:** :3011 returned 200 for `/profile`, `/skills`, `/skills/1` and `/job-descriptions`.
  - The look is the user's to judge.

---

### CV-first workflow: "Add all my CV skills", job match summary, reset script

Added 2026-10-10 at the user's request. Their workflow is: start empty → upload the CV → its skills appear everywhere → paste jobs → see the match and what's missing → learn → build a project → prove the skill.

- **`cv_adopt_service.add_all_from_cv(db, user, text)`:**
  1. creates every catalogue suggestion as a skill (with its category, and the CV's spelling as a nickname when it differs; a nickname collision is skipped)
  2. re-scans the CV
  3. for every found skill, marks it on the CV and claims it as **PROVISIONAL** (`UserSkill` default) if it isn't claimed yet

  **It never sets VERIFIED or PARTIAL**: a CV is a self-report (PROJECT_RULES 4.2). Existing claims keep their status, and running it again adds nothing. It flushes only, and the route commits once.
- **API:** `POST /cv/add-all` (multipart `file` or `text`, via the shared `_cv_text` helper in `app/api/cv.py`) returns `CVAdoptResponse{added_skills, marked_on_cv, claimed, already_done}`.
- **`match_service.job_match(db, user, job)`** is read-only and **always current**: no "Compare again" needed.
  - **What the job asks for:**
    1. the user's skills the **posting text** mentions (the current taxonomy via `SkillListExtractor` + `resolve_skill`, so skills saved later count)
    2. the job's requirements (mapped, plus unmapped text)
    3. **catalogue skills the posting names that aren't saved** (`suggestion_service`), which are always missing with `skill_id=None`

    It's de-duplicated by skill id or normalized name, and skills with a "not for this job" note are excluded.
  - **Status of each:**
    - proven = a VERIFIED claim
    - on_cv = claimed (not verified) or marked on the CV
    - missing = neither

    Required ones come first, in posting order.
  - **The percentage** is (proven + on_cv) / total.
  - **Why the posting text is read:** in an empty app the default reader only finds saved skills, so without step 3 a posting's unknown skills would be invisible and the match would wrongly read 100%. The tests caught exactly that.
- **API:** `GET /job-descriptions/{id}/match` returns `JobMatchResponse{percent, total, proven, on_cv, missing}` (ownership: 404).
- **Frontend:**
  - **New `components/JobMatchSummary.tsx`:** a big %, a stacked bar (proven / on CV / missing), and the **missing skills first**. A saved missing skill gets `LearnLinks`. An unsaved one gets client-built YouTube searches (the same query templates as `learning_service`) and an "Add to my skills" button (name only, no claim).
    - It's used on the job page (loaded in `fetchJob`, reloaded on change) and in the paste-a-job result (fetched with the gaps).
  - **CV page:** an **"Add all N skills"** card after scanning, which calls `/cv/add-all`, shows a summary, then rescans in place.
  - **Dashboard:** a new **"Skills on your CV"** tile (from `/cv/status`), with the grid now 2 or 4 columns.
- **New `backend/scripts/reset_data.py`** (`--yes` required, otherwise exit 2):
  1. writes a **backup first** to `backend/backups/backup-<timestamp>.json`, in the exact "Download my data" format so "Restore from backup" accepts it. If the backup fails, nothing is deleted.
  2. empties every table: `TRUNCATE … RESTART IDENTITY` on PostgreSQL, ordered deletes otherwise. `alembic_version` stays.
  3. reports any rows left

  `backend/backups/` is in `.gitignore` because it holds personal data. The built-in user is recreated on the next request.
- **Verified:**
  - **Tests:** 13 in `tests/test_cv_workflow_api.py`:
    - an empty app gets every CV skill saved, marked and provisionally claimed (JS → JavaScript, with the nickname and category)
    - a second run adds nothing
    - an existing verified claim is untouched
    - add-all needs a CV
    - match: proven / on CV / missing, with a skill counted once
    - the match is current without comparing
    - zero requirements gives 0%
    - another user's job gives 404
    - unsaved catalogue skills count as missing
    - removed skills are excluded
    - reset: refused without `--yes`; backs up then empties; **the backup restores into the emptied app**

    Suite: **533 passed**.
  - **Mutation checks:** "CV skills become verified" failed 4 tests; "unsaved posting skills ignored" failed 2. Both files were restored byte-identical.
  - Frontend: build is clean, eslint reports 0, and `npm test` is 22/22.
- **CV-first hint (64c):**
  - `JobMatch.has_cv` (and `JobMatchResponse.has_cv`) is False while the user has no CV mark and no claim.
  - `JobMatchSummary` then shows "Add your CV to see your match" with an "Add my CV →" button, and lists "Skills this job asks for" instead of a % and bar.
  - `/job-descriptions` shows a "Step 1: add your CV first" card above the paste form when `/cv/status` has no present mark and no claim. It hides the "None of your saved skills appear…" note when `has_cv` is false.
  - Test: `test_match_says_when_there_is_no_cv_to_compare_with_yet`. Suite: 534.
- **No duplicate postings (64d):**
  - `job_description_service.create_job_description` refuses the same `raw_text` as one of the **same user's** jobs (`normalize_text`: case and whitespace ignored) with `DuplicateJobDescriptionError` (409). The create route now goes through this service.
  - The frontend checks first with `lib/jobs.ts` `sameText`, against `GET /job-descriptions`, and shows a FieldError under the paste box plus an "Open it →" link. A 409 from the server is also shown there.
  - `jobLabel(job)` (title, else the first 60 characters of the posting, else "Untitled job") replaces the "Untitled job" fallbacks on the list, the job page, the Dashboard and the paste result.
  - Tests: 3 backend (same text twice → 409, different text OK, another user's identical text OK) and `tests/jobs.test.mjs` (2). Two older test setups that posted the same text twice now use distinct texts.
  - Suite: 537 backend, 24 frontend.
- **Confirmation modal instead of browser pop-ups (64e):**
  - New `components/ConfirmDialog.tsx`: `ConfirmProvider`, wrapped around the app in `app/layout.tsx`, and `useConfirm()`, which returns `confirm({title, message, confirmLabel, cancelLabel, danger}) => Promise<boolean>`.
  - It renders an `alertdialog` card over a dimmed backdrop:
    - Esc, Cancel and a click outside resolve false.
    - Tab is trapped between the two buttons.
    - Focus starts on **Cancel** when `danger` (otherwise on the confirm button) and returns to the trigger afterwards.
    - A danger confirm is a solid red button.
  - `Button` now takes `ComponentPropsWithRef<"button">` so the modal can focus it (React 19 passes `ref` as a prop).
  - All 9 `window.confirm` calls were replaced: profile remove, job delete, paid-reader consent, requirement remove, skill delete, claim remove, evidence delete, merge, restore.
  - **`eslint.config.mjs` adds `"no-alert": "error"`**, so alert/confirm/prompt can't come back. This was checked by reinserting one: it's flagged.
- **Solid danger button (64h):**
  - `ui.tsx` adds `variant="dangerSolid"` (red fill, white text), which `ConfirmDialog` uses for risky confirms.
  - The old approach combined `variant="danger"` (`bg-surface text-not-verified`) with override classes (`bg-not-verified text-surface`). Two same-property Tailwind utilities on one element resolve by stylesheet order, not class order, so the result was white on white.
  - **Rule:** pick a variant; never override `bg-`/`text-` on a `Button` through `className`.
- **Delete from the list (64g):** `PastJobs` rows are now an `<li>` card holding the job `<Link>` (flex-1) plus a small danger `Button`, since a button can't sit inside a link. Clicking it opens `useConfirm` (the same wording as the job page), then calls `DELETE /job-descriptions/{id}` (the existing, tested endpoint), drops the row locally and calls `onDeleted(id)`. The parent resets the result card if it showed that job, and clears a duplicate-link pointing at it. Errors are shown under the row.
- **Pointer cursor (64f):** `app/globals.css` has an `@layer base` rule. It gives `cursor: pointer` to enabled buttons, `[role=button]`, `a[href]`, selects, `summary`, checkbox labels, checkbox/radio/file inputs, date-picker icons and `::file-selector-button`, and `cursor: not-allowed` to disabled controls. Tailwind v4's preflight resets buttons to the default cursor. Because it's in the base layer, utility classes can still override it.

---

### RAG stage 65: chunking, BM25 retrieval, extractive assistant

Added 2026-10-10. This is the user's request to learn RAG by building it; the teaching guide is **`docs/RAG_GUIDE.md`**, updated each stage. Nothing was installed: pure Python, no AI model.

- **`app/rag/chunker.py`:** `build_chunks(db, user) -> list[Chunk(id, kind, title, text, link)]`. It's read-only and rebuilt per question.
  - Kinds:
    - **overview:** counts, verified skills, unproven claims, the most-needed missing skills
    - **skill:** status phrased with "proof"/"verified", CV yes/no, learning progress, the jobs that need it (via `match_service`)
    - **job:** application, match %, and the proven / on-CV / missing lists
    - **gap:** one per missing skill per job
    - **evidence, project, work, education**
  - Only the user's own records are used (skills are per-account). `job_label` mirrors the frontend's `jobLabel`.
- **`app/rag/bm25.py`:** BM25 Okapi **from scratch** (k1 = 1.5, b = 0.75, idf = ln((N − n + 0.5)/(n + 0.5) + 1)).
  - `tokenize` lowercases, keeps `c++`/`c#`/`node.js`, and drops a short stop-word list.
  - `BM25Index(texts).search(query, top_k)` returns positive-score hits, best first.
- **`app/rag/assistant.py`:** `ask(db, user, question)` builds chunks, indexes `"{title}. {text}"`, and takes the top 4. The answer is **extractive**: "Here's what I found in your data:" plus `[n] <chunk text>`, or `NOT_FOUND` when nothing scores above 0. An empty question gives `EmptyQuestionError` (422), and questions are capped at 500 characters (also enforced by the request model).
- **API:** `POST /assistant/ask {question}` returns `{answer, sources[{number, kind, title, text, link, score}], searched}` (`app/api/assistant.py`).
- **Frontend:** a new `/assistant` page and an "Assistant" nav item.
  - Example-question chips, a chat log (page-only, not saved), and inline validation.
  - Replies are rendered as numbered source cards (a kind tag, the title, the text, and an "Open →" link to the page). "Not found" shows as plain text.
- **Verified:**
  - **Tests:** 13 in `tests/test_rag_assistant.py`:
    - the tokenizer
    - **a hand-worked BM25 score (1.10516)**
    - rare beats common
    - diminishing returns
    - an empty index
    - chunks cover every kind, are user-scoped, and have unique ids
    - a gap question finds gaps, and a proof question finds the evidence
    - **the answer contains only retrieved text**
    - no match gives NOT_FOUND
    - an empty app returns only the overview
    - an empty or over-long question gives 422

    Suite: **550 passed**.
  - **Mutation check:** IDF set to 1 failed the hand example and rare-beats-common. The file was restored byte-identical.
  - Frontend: build is clean, eslint reports 0, and `npm test` is 24/24.
  - **Live check** on :8011, read-only, on the user's real data (35 notes):
    - "What am I missing for my jobs?" gives gap notes (GraphQL, LangChain, AWS) plus the overview.
    - "Which skills have no proof yet?" gives the overview first.
    - "astronaut" gives NOT_FOUND.
    - It showed BM25's limits: no stemming ("jobs" ≠ "job"), and ties between similarly worded notes. That motivates stage 66.
- **Environment facts for the next stages:**
  - PostgreSQL 18.6 **without pgvector**
  - **no numpy**
  - **Ollama not installed yet**; the user was told to use the official installer from ollama.com/download, installed per-user and globally, not in the repo
- **Stage 66a (evaluation + stemming experiment):**
  - **`app/rag/evaluate.py`:** a golden set of 15 questions with expected chunks named by `(kind, title)`, over a **fixed fixture career** built in an in-memory SQLite DB by `build_fixture_chunks()` (via the real `cv_adopt_service` and chunker). `recall_at_k` and `reciprocal_rank` are written from scratch. `evaluate(chunks, stem=None)` uses the assistant's own setting by default, and `main()` prints a per-question table comparing no stemming against stemming. Run: `.venv/Scripts/python -m app.rag.evaluate`.
  - **`bm25.stem()`** is a tiny suffix stripper (ies→y, ing, ed, es, s; keeps "ss"; skips words of 3 letters or fewer and anything non-alphabetic, such as node.js/c++/k8s). `tokenize(text, stem_words=False)` and `BM25Index(..., stem=False)` take it as an option.
  - **The result: stemming hurt.** Recall@4 went 1.000 → 0.833 and MRR 0.889 → 0.672, because the chunks' repeated label words ("Skill:", "Jobs that need it") make stemmed "skill"/"job" near-universal. So `assistant.USE_STEMMING = False`.
  - **`test_retrieval_quality_does_not_regress`** asserts recall ≥ 0.99 and MRR ≥ 0.88 with the assistant's settings. **Mutation check:** flipping `USE_STEMMING` on fails it.
  - Plus 14 more tests: stem rules (×11), stemming off by default, and recall/MRR by hand. Suite: **564**.
  - **Caveat (documented in the guide):** the golden set was written by the same author as the chunk templates, which inflates scores.
- **Stage 66 (embeddings + hybrid), built and tested with a fake model. Real Ollama scores are pending: it wasn't installed yet.**
  - **`app/rag/embeddings.py`:**
    - `cosine()`
    - `OllamaEmbedder`: `POST /api/embed {model, input:[...]}` returns `embeddings`. HTTP, status, shape and count problems all raise `EmbeddingUnavailableError`; an httpx `transport` hook is there for tests.
    - `CachedEmbedder`: an LRU of 5,000 keyed by sha256(model+text); `calls` counts real embeds.
    - `VectorIndex`: documents use the `search_document: ` prefix and the query `search_query: `, as nomic-embed-text expects.
    - `reciprocal_rank_fusion(rankings, k=60)`
  - **`app/rag/assistant.py`:** `retrieve(chunks, question, top_k, embedder, mode)` supports modes `bm25` / `vector` / `hybrid`.
    - BM25 and vector each contribute `CANDIDATES = 20`.
    - Vector-only hits must have cosine ≥ `MIN_COSINE = 0.5`. That's an uncalibrated first guess, so that "not found" stays possible.
    - Hybrid fuses with RRF.
    - `configured_embedder()` is a process-wide cached Ollama embedder when **`OLLAMA_EMBED_MODEL`** is set (it also honours `OLLAMA_BASE_URL`).
    - If it's unavailable, it falls back to BM25 with a `note`.
    - `AskResponse` gains `retrieval` and `note`.
  - **`evaluate.evaluate(..., mode, embedder)`** scores vector/hybrid through the same `retrieve`. `main()` probes Ollama and adds "meaning" and "hybrid" rows when it answers, or prints why not.
  - `tests/conftest.py` also unsets `OLLAMA_EMBED_MODEL`.
  - **Frontend:** Assistant replies show "(searched N notes with keyword / meaning / keyword + meaning search)" and the fallback note in warm text.
  - **Tests:** 14 in `tests/test_rag_embeddings.py`, using a **fake bag-of-concepts embedder** (synonym groups share a dimension):
    - cosine by hand (1/√2)
    - meaning finds "container orchestration" → Kubernetes where BM25 finds nothing
    - **RRF by hand** (1/62 + 1/61)
    - the cache embeds each text once
    - the Ollama client's batch, bad answers ×3, and unreachable
    - hybrid finds the synonym
    - bm25 without an embedder
    - below-threshold hits are dropped
    - an unavailable embedder falls back with a note
    - the API reports the mode and falls back on a dead port

    Suite: **578**.
  - **Mutation checks:** no `MIN_COSINE` failed the threshold test; RRF max-instead-of-sum failed the RRF test. Both files were restored byte-identical.
  - Frontend: build is clean, eslint reports 0, and `npm test` is 24/24.
- **Stage 67a (chatbot UI):**
  - **Backend:** `POST /assistant/ask/stream` returns NDJSON events: `meta` (`AskResponse` minus `answer`), then `delta {text}` pieces from `assistant.stream_pieces()` (a regex word split that joins back exactly), then `done`.
    - It calls the normal `ask()` first, so validation (422) and **all DB work happen before streaming**. The generator only yields prepared strings.
    - Tests: the pieces join back exactly; event order and meta equal `/ask`'s sources, retrieval and searched; the deltas join to `/ask`'s answer; an empty question gives 422 before streaming. RAG tests: 30.
  - **Frontend:**
    - **`lib/api.ts`:** `apiStream(path, body, onEvent, signal)` reads `response.body`, splits lines while keeping a partial-line buffer, and throws `ApiError` before streaming.
    - **`lib/chat.ts`** holds the pure helpers, tested in `tests/chat.test.mjs` (5 tests): `parseNdjson`, `splitCitations` (only `[n]` with 1 ≤ n ≤ sources), `suggestionsFor(PageContext)`, `pageTarget(pathname)`, and `forStorage` (newest 50, with streaming turned into stopped).
    - **`lib/chatStore.ts`:** a module-level external store plus `useSyncExternalStore` (the server snapshot is empty, so there's no hydration mismatch).
      - localStorage key `career-ai-chat-v1`, wrapped in try/catch
      - `send` (one at a time) creates the user message and a streaming assistant message, then applies meta, delta and done
      - `stop` aborts; `clear` empties
    - **`components/ChatPanel.tsx`:** bubbles with times, a thinking dots and caret animation, `[n]` citation buttons that highlight source chips (links), a sources line with the retrieval mode, the fallback note, and suggestions when empty. Enter sends, Shift+Enter adds a line, Send swaps to Stop, and "Clear chat" uses the confirm modal.
    - **`components/ChatWidget.tsx`:** a fixed 💬 button (bottom-right, `print:hidden`, hidden on `/assistant`) with a busy dot, and a dialog panel. Esc closes it unless a confirm modal is open, and focus returns to the button. Page-aware context is fetched on open: the job via `jobLabel`, the skill name from `/skills`. It's mounted in `layout.tsx` inside `ConfirmProvider`.
    - **`/assistant`** now renders the same `ChatPanel` in a tall card.
  - **Verified:**
    - Build is clean, eslint reports 0, and `npm test` is 29/29. Backend: 581.
    - **Live:** `/ask/stream` on :8011 against real data gave 177 events (meta with 4 sources, 175 deltas, done), and the deltas join to the full answer.
    - **Smoke test:** :3011 returned 200 for `/`, `/assistant`, `/skills` and `/job-descriptions/1`, and the widget button is in the server HTML.
- **Next:**
  - **when Ollama is installed:** pull `nomic-embed-text`, run `python -m app.rag.evaluate`, calibrate `MIN_COSINE` from real cosines, record bm25 vs vector vs hybrid in the guide, then set `OLLAMA_EMBED_MODEL` in `.env`
  - **when Ollama is installed (generation):** `ollama pull llama3.2`, set `OLLAMA_CHAT_MODEL=llama3.2`, and check live answers (citations, the "couldn't find" rule, follow-ups, speed)
  - ideas: grow the golden and labelled sets with paraphrased questions and answers; a stronger judge model, if one is ever affordable locally
- **Stage 102 (N+1 fix, keep-awake):**
  - **`skill_service.list_skills`** now uses `selectinload(Skill.aliases)`, so `skill_terms` takes 2 queries instead of one per skill.
  - **`skill_service.SkillIndex(db)`:** the dictionary read once per request, with `.terms` (== `skill_terms`) and `.resolve(text)` (same answers as `resolve_skill`, including `AmbiguousSkillMatchError`).
  - **`match_service.MatchContext` / `match_context(db, user)`:** the index plus the user's claims and CV marks.
    - `job_match(db, user, job, context=None)` builds one when not given. Requirements are loaded with `selectinload(JobRequirement.skill)`.
    - `suggestion_service.suggest(db, text, terms=None)` reuses the loaded terms.
    - The job list route and `chunker.job_matches` share one context across jobs.
  - **Query counts** (demo career plus 20 extra skills, in-memory SQLite): job list 214 → 19; match 70 → 10; prep 75 → 15; first assistant ask 364 → 164.
  - **Tests:** `test_query_counts.py` (3): the job list stays ≤25 queries and doesn't grow with more skills; shared and unshared matches are equal; the index resolves like `resolve_skill`. Reverting to the per-lookup resolve fails the test (39 queries).
  - **Workflows:** `.github/workflows/keep-awake.yml` calls `${{ vars.DEMO_API_URL }}/health` every 10 minutes. `demo-reset.yml` is now manual-only (DEMO_MODE is false live, so `/demo/reset` returns 404).
  - **Open:** the assistant's first answer is still 164 queries (the notes fingerprint hashes every table; chunker lazy loads); the database region (option C) is unchanged.
- **Stage 101 (empty my account):**
  - **`cv_replace_service.empty_account(db, user)`:** `clear_person` plus the user's own `learning_resources`; it keeps the email, password hash and `full_name`.
  - **`POST /me/empty` {password}:** returns 422 `WrongCurrentPasswordError` on a wrong password; on success it commits and runs `note_cache.clear()`.
  - **Frontend:** an `EmptyAccount` card on `/account` (password, then confirm dialog, then a link to Restore). The `RestoreFromBackup` wording now says "an account with none of your data yet" and links to it.
  - **Tests:** `test_empty_account.py` (3).
- **Stage 100 (claim the built-in user; multi-account restore):**
  - **`auth_service.claim_built_in_user(db, email, password, full_name)`:** gives `me@career-ai.local` your email and a scrypt hash; all its rows are kept.
    - It raises `AccountClaimError` if that user is missing or already has a password, `EmailTakenError` if another account owns the email, and refuses an invalid email or a weak password.
    - `scripts/claim_account.py --email … [--name …]` asks for the password twice (getpass) and changes nothing on a mismatch or error.
  - **`import_service.app_is_empty`:** now means none of *this user's* records (claims, evidence, profile, jobs, CV marks, progress, links); shared skills are ignored.
  - **`restore`:** maps each backup skill to an existing dictionary skill with `skill_service.resolve_skill` (by name or nickname) or creates it.
    - Nicknames are added (collisions skipped) only to new skills, or to existing ones no other account uses.
    - The `AppNotEmptyError` text now says "an account with none of your data yet".
  - **Local upgrade path:** `pg_dump` backup, then `alembic upgrade head`, then `scripts/claim_account.py`, then log in.
    - Rehearsed on a throwaway copy of the real local DB (restored via pg_dump/psql): 4 jobs kept after the claim and after the download-and-restore.
  - **Live path:** deploy, sign up, then restore the local "Download my data" file. The old live rows stay under the unclaimed built-in user.
  - **Tests:** `test_claim_and_restore.py` (4). `test_import_api` now expects the new message.
- **Stage 99 (account pages):**
  - **One site for the browser:** `next.config.ts` rewrites `/api/:path*` to `${BACKEND_URL}/:path*` (server-only env var, default `127.0.0.1:8000`, baked in at build).
    - `lib/api.ts` always calls `/api` with `credentials: same-origin`, so the session cookie is first-party. `NEXT_PUBLIC_API_BASE_URL` is no longer used.
    - A 401 on any non-`/auth/` call sends the person to `/login?next=…`.
  - **`proxy.ts`** (Next 16's name for middleware): an optimistic cookie-presence check.
    - No `career_ai_session` cookie: redirect to `loginUrl(path)`. Logged in on `/login` or `/signup`: redirect to `/`.
    - The matcher skips `api`, `_next` and files. The backend still checks every request.
  - **`lib/auth.ts`:** `isAuthPage`, `safeNext` (relative paths only: no `//` or backslash, never an account page), `loginUrl`, `passwordProblem`, `emailProblem` (same rules as the backend). Tested in `tests/auth.test.mjs`.
  - **Pages:** `app/login`, `app/signup` (then `/cv`), `app/forgot-password`, `app/reset-password` (`?token=`; `useSearchParams` inside `<Suspense>`), and `app/account` (change password, log out).
    - Shared frame and fields are in `components/AuthCard.tsx` (`AuthCard`, `AuthField`, `PasswordField` with Show/Hide, `FormError`, `FormNotice`).
    - After log in, sign up or reset, the page does a full load (`window.location.assign`) so the header, chat and caches start as the new user.
  - **Header:** `AppHeader` and `ChatWidget` render nothing on account pages. `UserMenu` shows the name, email, Account and Log out (`lib/session.ts` `logOut`).
  - **Deploy:** on Vercel, set `BACKEND_URL` to the Render URL (and drop `NEXT_PUBLIC_API_BASE_URL`); `CORS_ORIGINS` is no longer needed. On Render, set `APP_URL` to the Vercel URL for reset links.
  - **Open:** existing local and live data belongs to the old built-in user, which has no password (stage 100).
- **Stage 98 (forgot and change password):**
  - **Table `password_resets`:** `token_hash` = SHA-256 of the emailed token (unique), `expires_at` (30 minutes), `used_at`, `created_at`. Migration `f2b7c1d9e450`; `note_cache.IGNORED` includes it.
  - **`auth_service`:**
    - `request_reset` returns None for an unknown email or after 3 links in an hour, so the route's reply never changes.
    - `reset_password` raises 400 `InvalidResetLinkError` for an unknown, used or expired link. On success it sets the hash, clears the lockout, ends all sessions, and marks every open link used.
    - `change_password` needs the current password (422 `WrongCurrentPasswordError` otherwise) and ends all sessions.
  - **`mail_service`:**
    - stdlib `smtplib.SMTP_SSL`, by default `smtp.gmail.com:465`. Settings: `SMTP_USER`, `SMTP_PASSWORD` (Gmail app password), optional `SMTP_HOST` / `SMTP_PORT` / `MAIL_FROM`, and `APP_URL` for the link `{APP_URL}/reset-password?token=...`.
    - `send_email` never raises. When SMTP isn't set, it only logs that nothing was sent; the link is never logged.
  - **Routes:**
    - `POST /auth/forgot-password` returns 202 with the same message every time; the email goes out as a `BackgroundTasks` job, after the reply.
    - `POST /auth/reset-password` (token, new_password) logs you in here.
    - `POST /auth/change-password` (logged in) starts a fresh session for this browser.
  - **Config:** `.env.example`; `render.yaml` sets `SMTP_USER`, `SMTP_PASSWORD` and `APP_URL` as `sync: false`. Conftest clears all mail variables.
  - **Tests:** `test_password_reset.py` (8).
- **Stage 97 (accounts, backend):**
  - **Model and migration `d4e8b2a6c913`:**
    - `users` gains `password_hash` (None = can't log in, e.g. the old built-in user), `failed_logins` and `locked_until`.
    - New `auth_sessions` table (`token_hash` = SHA-256 of the cookie token, unique; `expires_at`).
    - `learning_resources.user_id` (NOT NULL; existing rows go to the oldest user). The unique key is now (user, skill, mode, url).
  - **`core/services/auth_service.py`:**
    - `hash_password` / `verify_password`: stdlib `hashlib.scrypt` (n=2^14, r=8, p=1, 16-byte salt) in the format `scrypt$n$r$p$salt$hash`, compared with `hmac.compare_digest`.
    - `sign_up` (lower-cased email, 8-128 characters, 409 if taken); `log_in` (the same 401 for an unknown email or a wrong password; a dummy hash is checked for unknown emails; 5 failures lock for 5 minutes, then 429).
    - `create_session` (`secrets.token_urlsafe(32)`, 30 days), `user_for_token` (removes expired rows), `end_session`, `end_all_sessions`.
  - **`api/auth.py`:** `POST /auth/signup` (201, logs you in), `POST /auth/login`, `POST /auth/logout` (204), `GET /auth/me`.
    - The `career_ai_session` cookie is HttpOnly, SameSite=Lax and Secure (`SESSION_COOKIE_SECURE=false` for local http).
  - **`dependencies.get_current_user`:** reads the cookie; no valid session means 401.
    - `ALLOW_DEFAULT_USER` is a code-only test seam, set True in conftest, so older tests run as the built-in user.
    - `main.py` mounts every router except health, auth and demo with `dependencies=[Depends(get_current_user)]`. CORS has `allow_credentials=True`.
  - **Private links:** `learning_service.list_resources` and `add_resource` take `user`; deleting another user's link is 404. The learning path, export and import are scoped to the user. Merge de-duplicates links per user.
  - **Shared dictionary guard:** `skill_service.used_by_another_account` / `ensure_mine_to_change`.
    - Another account counts as using a skill if it has a claim, a CV mark, progress, a link, or a requirement or removed skill in its jobs.
    - Rename, merge (both skills), delete and nickname add/remove return 409 `SkillSharedError` in that case.
  - **Notes (`chunker.build_chunks`):** only skills that concern the user (claimed, on CV, in progress, or needed by their jobs) become notes, so another account's skills never show as "yours". The quick scorecard has no regressions.
  - **Tests:** `test_auth.py` (9) and `test_account_isolation.py` (5: account B gets 404 on 27 id routes, sees empty lists and export, gets no A data from the Assistant, and hits the guard).
    - Updated: the practice endpoint test now uses in-memory SQLite (the login check reads the DB); the merge test now expects the guard's 409.
  - **Not deployed:** the frontend has no login pages until stage 99, so don't deploy the backend before then.
  - **Open:**
    - Demo mode can't log in (the seeded user has no password).
    - Export still includes the whole shared skill dictionary.
    - Restore needs "no skills at all" (`app_is_empty`), which fails once other accounts exist; stage 100.
    - The notes fingerprint hashes every user's rows (any user's change rebuilds everyone's notes).
- **Stage 96 (production AI without Ollama):**
  - **Embeddings:** `GeminiEmbedder` (`rag/embeddings.py`): `gemini-embedding-2`, 768 dims, batches of 100.
    - It rewrites nomic's `search_document:` / `search_query:` prefixes into Gemini's formats (`title: none | text:` and `task: search result | query:`).
    - `rag/http_retry.py` retries 429 / 5xx / network errors with 1-2-4-8 s backoff (honouring `Retry-After`, capped at 20 s).
  - **Writers:** `GroqChat` (`openai/gpt-oss-20b`, `reasoning_effort` low, `include_reasoning` false, SSE), `GeminiChat` (`gemini-3.5-flash-lite`, `streamGenerateContent?alt=sse`, thought parts skipped), and `FallbackChat`.
    - `FallbackChat` switches writer only before the first token; it raises if every writer fails, and the assistant then shows the notes.
    - `HOSTED_TIMEOUT` is 20 s read. `gemini-3.8-flash` timed out / gave 503 on the free tier in a smoke test.
  - **Switches:** `EMBED_PROVIDER=gemini`, `CHAT_PROVIDER=groq`, `GROQ_API_KEY`, `GEMINI_API_KEY`, plus optional `GEMINI_EMBED_MODEL` / `GROQ_CHAT_MODEL` / `GEMINI_CHAT_MODEL`.
    - They're read only in `configured_embedder` / `configured_chat` / `configured_rewriter`. Unset means Ollama, as before. A provider with no key means keyword-only search or notes-only answers.
  - **Stored vectors:**
    - Table `note_embeddings` (`note_key` = sha256 of the embedded text, `model_name`, `dims`, `vector`; unique on all three), migration `a7c3e91d4f20`.
    - The migration enables pgvector and converts the column to `vector` only where `pg_available_extensions` lists it (Neon). The local PG 18 has no pgvector, so the column stays `text`.
    - `VectorText` writes `[..]` text, which PostgreSQL casts itself (pg8000 sends str as unknown).
    - `PersistentEmbedder` (`rag/vector_store.py`) replaces `CachedEmbedder` in `configured_embedder`. It stores only `DOC_PREFIX` texts, never questions, and falls back to plain embedding if the DB fails.
    - `note_cache.IGNORED` includes the table. Tests set `vector_store.session_factory_override = None` (conftest).
  - **Evals:** `_ollama_embedder()` and the new `eval_chat()` follow the same env vars.
    - Hosted evals measure Groq alone (or Gemini with `EVAL_WRITER=gemini`) through `PatientChat`, which retries 10/20/40/60 s on a failure before the first token. Eval vectors stay in memory.
    - `router_eval` and `latency_eval` are still Ollama-only.
  - **Results (one run, frozen sets):** hybrid MRR 0.967 (was 0.933); glued follow-ups MRR 0.713 (was 0.637); completeness 0.991; steady 14/15.
    - The judge caught 8/8 with 0/8 false alarms. Injection: no defence 6/32; held-out after cleaning 5/24 (was 3/24). AI answers kept 20/45.
    - `MIN_COSINE` 0.6 still separates right notes (0.69-0.81) from the documented off-topic questions (0.52, 0.58). The baseline was not saved.
  - **Open:** see README "What is broken or unfinished". The pgvector branch is untested until the Render deploy; the demo banner text is out of date.
  - **Tests:** `test_gemini_embedder.py` (8), `test_hosted_chat.py` (10), `test_vector_store.py` (8), `test_eval_providers.py` (4). `pyproject` filters Starlette's anyio `BlockingPortal` deprecation warning.
- **Stage 95 (start fresh with a new CV):**
  - **`app/core/services/cv_replace_service.py`:**
    - `clear_person(db, user)` bulk-deletes the person's rows, children first: comparison evidence -> results -> dismissed -> requirements -> jobs -> claim evidence -> claims -> CV marks -> learning progress -> evidence -> projects / work / education -> assistant feedback.
    - It then clears `full_name`, calls `expire_all()`, and returns counts (jobs, skill_claims, evidence, projects, work_experiences, educations).
    - Kept: `skills`, `skill_aliases`, `learning_resources` (not per person) and the user row.
    - `replace_with_cv` = clear, then `cv_adopt_service.add_all_from_cv` (claims PROVISIONAL, and the name now saves because it was cleared), then `cv_profile_service.read_drafts` (drafts only).
  - **`POST /cv/replace`** (file or text, like /cv/add-all) returns `CVReplaceResponse {removed, adopted, drafts}`. The CV is read before anything is deleted (a bad file -> 415/422, nothing changes); `note_cache.clear()` runs after commit.
  - **Frontend:**
    - `app/cv/page.tsx`: a "Start fresh with this CV" button (danger), then a confirm dialog listing what goes.
    - The backup comes first: `downloadExport()` (now exported from `DownloadMyData.tsx`); if it fails, nothing is removed.
    - Then POST /cv/replace and the summary, with `CvAutofill` opened on the returned drafts (new `initial` prop).
    - A "public demo: don't upload your real CV" note shows when `NEXT_PUBLIC_DEMO_MODE=true`.
  - **Tests:** `tests/test_cv_replace.py` (4; person A = the demo seed plus a study link and a rating). The mutation check (dropping the LearningProgress delete) fails the right test.
  - **Postgres rehearsal:** a throwaway DB `career_ai_stage95_rehearsal` (alembic upgrade, seed, replace, then drop).
  - **Out of scope:** several people side by side (profiles or logins).
- **Stage 94 (deploy-ready, public demo):**
  - **`database.py`:** `normalize_database_url(url, force_ssl)` -> (URL, connect_args). It turns `postgres://` / `postgresql://` into `postgresql+pg8000://`, drops `sslmode` / `channel_binding` from the query, and passes an `ssl_context` when sslmode needs it (or when `DATABASE_SSL=true`). Non-postgres URLs pass through untouched (rebuilding mangles `sqlite:///`). `engine` uses `pool_pre_ping=True`. `alembic/env.py` uses the same URL and `CONNECT_ARGS` (`%` escaped for configparser).
  - **`app/demo.py`** (`DEMO_MODE=true` only):
    - `seed()` builds a fictional career ("Alex Demo") through the real services: CV skills, a project, a job and education, 2 evidence, Python/FastAPI VERIFIED, React PARTIAL, learning progress, and 3 jobs (interviewing, applied, saved) with extracted requirements and a comparison.
    - `seed_if_empty` runs at startup (lifespan).
    - `reset()` = TRUNCATE ... RESTART IDENTITY CASCADE, then `note_cache.clear()`, then seed.
    - `forbid_in_demo` is a router dependency on `/import`.
  - **`app/api/demo.py`:** `GET /demo/status` returns `{demo}`. `POST /demo/reset` takes header `X-Demo-Token` and answers 404 outside demo mode, 503 with no token configured, and 403 on a wrong token (`hmac.compare_digest`).
  - **CORS:** `CORS_ORIGINS` env (comma-separated), defaulting to localhost:3000.
  - **Deploy files:**
    - `backend/Dockerfile` (python:3.14-slim; `alembic upgrade head && uvicorn ... --port ${PORT}`) and `backend/.dockerignore`.
    - `render.yaml`: Docker web service, free plan, `/health` check. You set `DATABASE_URL` and `CORS_ORIGINS`; `DEMO_MODE=true` is fixed; `DEMO_RESET_TOKEN` is generated.
    - `.github/workflows/demo-reset.yml`: daily at 03:00 UTC plus a manual run. It wakes `/health`, then POSTs the reset. It needs the secret `DEMO_RESET_TOKEN` and the variable `DEMO_API_URL`, and skips when the variable is unset.
    - `requirements.txt` is pinned.
  - **Frontend:** `components/DemoBanner.tsx` in the layout, shown only when `NEXT_PUBLIC_DEMO_MODE=true` (set at build time).
  - **README:** rewritten top (highlights, stack, architecture, deploy steps). The stale status / next-steps sections are removed; the API reference is kept.
  - **Rehearsal:**
    - Ran against a throwaway local DB (`career_ai_demo_rehearsal`) with a Neon-style `postgresql://...?sslmode=disable` URL: alembic upgrade, then uvicorn on :8765 in demo mode.
    - Results: seeded Alex Demo, 3 jobs (33/50/50 %). The assistant answered from notes. Import gave 403; reset gave 403 without the token. A visitor's job was removed by the reset. CORS allowed only the configured origin.
    - The DB was dropped afterwards; the live DB was checked unchanged.
    - Docker isn't installed locally, so the image itself is first built on Render.
  - **Tests:** `tests/test_demo.py` (9). `conftest` clears `DEMO_MODE` / `DEMO_RESET_TOKEN`.
- **Stage 93 (AI posting reader, live test):**
  - **`app/rag/reader_eval.py`:**
    - `POSTINGS` (7 labelled; committed in `3074a4b` first): niche skills, an injection, and a no-skill posting.
    - `run(text, saved, with_ai, model)` runs the real `requirement_service.extract_requirements` in a throwaway DB with a copy of the user's saved skills, then reads `match_service.job_match().asked`.
  - **Results (llama3.2):**
    | | Found (of 41) | Extra | Time per posting |
    |---|---|---|---|
    | Matcher | 19 | 2 | 0 s |
    | Matcher + AI | 27 | 8 | 5.7 s |
    - The AI added real niche skills (LlamaIndex, Pinecone, Qdrant, pgvector, OpenTelemetry, Langfuse, Pulumi, Istio), but its mentions are often phrases ("React and TypeScript frontend", "years of experience"; on real postings "OR", "experience", "React.js / Angular / Vue.js"). The grounding check accepts them because they are verbatim.
    - It ignored the injection and invented nothing on the no-skill posting.
    - The matcher's 2 extras are arguably right ("Apache Airflow" is the catalogue name; "MLOps").
  - **Decision:** fails the pre-set bar (no extras), so **the AI reader stays off**; `.env` unchanged.
  - **Next idea (needs a fresh set):** post-filter AI mentions (split "/" lists; reject " and "/" or "/":"/years/more than 3 words/generic words).
  - **Tests:** `tests/test_reader_eval.py` (2).
- **Stage 92 (general questions):**
  - **`app/rag/general.py`:** `own_names` (projects, evidence titles, institutions, companies, the user's name) and `job_titles`.
    - `is_about_user` = personal words (I/my/me…), a named own thing, or a job title followed by job/role/position/posting.
    - `classify` = data if about the user, general for general shapes ("What is…", "Explain…", "How does…", "Difference between…", "Tips…"), else data.
    - `SYSTEM` (knows nothing about the person; replies NOT_GENERAL if asked about them); `acceptable()` rejects "your skills/cv/…", "you have/are … verified/experienced/…" and NOT_GENERAL.
    - `LABEL` and `NO_MODEL`.
  - **`assistant`:**
    - **`Prepared.general`** is "asked" (classifier) or "fallback" (no sources and not about the user).
    - **`_general_events`:**
      - **No model:** "asked" gives `NO_MODEL`; "fallback" gives `NOT_FOUND`.
      - **Model:** streams the answer, then `replace` with `NOT_FOUND` if `acceptable()` fails; otherwise `done written_by "general"`, note `LABEL`.
    - `WrittenBy`, `AskResponse.written_by` and `FeedbackIn.written_by` accept "general"; so do the frontend types.
  - **`app/rag/general_eval.py`:** `QUESTIONS` (30) was committed in `23dc503` first. Result: 30/30, 0 personal questions sent to general. The scorecard quick measures were added and the baseline saved.
  - **Live (llama3.2):** "What is Docker?" and "Explain REST vs GraphQL" got labelled general answers in 5–7 s; "Do I know Docker?" stayed on data. The model mis-expanded REST, hence the label's "double-check".
  - **Tests:** `tests/test_rag_general.py` (12). Mutation: dropping the personal-words rule fails 1 test.
- **Stage 91 (small talk):**
  - **`app/rag/smalltalk.py`:**
    - `kind_of(message)` uses anchored whole-message regexes for greeting / how_are_you / thanks / bye / about.
    - `reply_for(kind, name)` uses fixed templates, not the model.
    - `display_name` drops single-letter initials ("B Mohammed Thariq" → "Mohammed Thariq").
    - `strip_greeting` removes a leading greeting in front of a real question; "high…"/"history…" are not stripped.
  - **`assistant.prepare`:** small talk returns `Prepared(..., reply=...)` with no search; otherwise the question is greeting-stripped before actions, routing and search. `answer_events` streams `reply` with `done notes`.
  - **Tests:** `tests/test_rag_smalltalk.py` (23, including traps like "Help me learn Docker" and "hi, what am I missing…" being routed to the tool). Mutation: no small-talk check fails 2 tests.
- **Stage 90 (Add to my skills):**
  - **`skill_service.add_catalogue_skill(db, name) -> (Skill, created)`:**
    - It finds the catalogue entry by any term (normalized), else raises `NotACatalogueSkillError` (404).
    - If any term already resolves to a saved skill, it returns that one, with `created` False.
    - Otherwise it calls `create_skill(entry.name, entry.category)` and adds free aliases, skipping collisions.
    - It never claims and never marks the CV.
  - **`POST /skills/from-catalogue`** (`CatalogueSkillCreate` / `CatalogueSkillAdded`).
  - **Frontend:** `components/AddSkillButton.tsx` (once added, it shows "✓ Added… Open →"; errors inline), on name-only gaps in GapList and on name-only Dashboard skill cards.
  - **Tests:** `tests/test_catalogue_skill_api.py` (4: catalogue name, category and nicknames; no duplicates by any name; non-catalogue text gives 404 and creates nothing; not a claim or a CV mark, the match is unchanged, and the gap remains with a skill id). Mutation: no existing-skill check fails 1 test.
- **Stage 89 (live gaps):**
  - **`interview_prep_service.job_gaps(db, user, job)`** returns the `interview_prep` items whose status isn't verified, as `JobGap(item, requirement | None, result | None)`. The result is the latest Compare result for a saved requirement (history).
  - **`GET /gaps`** uses it. `GapResponse` now has `key`, `requirement_text`, `skill_id`, `skill_name`, `is_required`, `status` (current), `study_links`, `requirement | None` and `result | None`. `comparison_service.skill_gaps` is left as is (history; unused by the route).
  - **Frontend:**
    - `Gap` and `StudyLink` types; a new `components/StudyLinks.tsx`.
    - **GapList** keys by `key`, shows the current status, and marks a name-only skill "not in your skills yet" with study links.
    - **`lib/ranking.ts`:** `SkillToLearn` has `key`, `skillId | null` and `studyLinks`, and name-only skills are grouped by lower-cased name.
    - **Dashboard:** learning paths for ids only; name-only cards show plain text plus study links.
  - **Real data:** Dashboard open gaps went from 12 to **49**, equal to the match's not-proven total; AWS etc. are now in Skills to learn.
  - **Tests:** the stage-88 strict xfail flipped (XPASS, so the marker was removed: the designed signal); `test_gaps_before_compare_is_empty` became `..._are_live_without_compare`; +1 ranking test (name-only skill across jobs). Mutation: counting verified skills as gaps fails 3 tests.
- **Stage 88 (consistency audit: "which skills does this job ask for / miss?"):**
  The single source of truth is `match_service.job_match`, which reads the posting text, the saved requirements and the catalogue, and is live against current claims and the CV.

  | Feature | Source | Agrees with match? |
  |---|---|---|
  | Job list % and skill count | match | ✅ (tested) |
  | Job page match summary (`/match`) | match | ✅ (it is the match) |
  | Interview prep sheet, and the My jobs flashcards | match (since stage 87) | ✅ (tested) |
  | Assistant notes, exact lists, learn first | match (cached, stage 83) | ✅ (tested) |
  | Gaps section on the job page; "Analyze" result | `/gaps`, live from the match since stage 89 | ✅ (tested) |
  | Dashboard "Open gaps" count and "Skills to learn" (`lib/ranking.ts` over `/gaps`) | live since stage 89 | ✅ |
  | Compare / results history | a snapshot by design (history) | n/a (intentional) |
  | CV advice, learning paths | per skill, not per job | n/a |

  - **Real data:** jobs #2/#4/#5 have 3/22/7 missing (8/32/9 not proven) by the match, versus 0/10/2 gaps. Dashboard "Open gaps" shows 12, against 32 missing. Job #2's page says "3 missing" in its match summary but has no Gaps entries.
  - **Tests:** `tests/test_consistency.py`: 3 agreements, plus 1 `xfail(strict, raises=AssertionError)` for `/gaps` (it fails for the right reason: {Docker, Python} vs {AWS, Docker, Kubernetes, Python}).
  - **Fix options (next stage):**
    - (A) derive `/gaps` from the live match: not-proven items, with the comparison result attached when one exists
    - (B) switch the Dashboard and job page to the match, and keep `/gaps` as history only

    Either way, decide whether "gap" means *missing* or *not proven* (on the CV but unproven needs proof, not learning).
- **Stage 87 (prep = match):**
  - `JobMatch.asked` holds every asked item in posting order (additive; the match logic is unchanged).
  - **`interview_prep`** now iterates `match.asked`, required first, keeping posting order.
    - Saved requirements are linked by `skill_id` or by normalized text, and keep their id and wording.
    - A `skill_id`-less catalogue name gets NO_CLAIM guidance plus study links; other text is UNMAPPED.
    - The `PrepItem` fields are now `key` / `requirement_id` / `text` / `is_required` / `skill_id` / `skill_name` instead of a JobRequirement.
  - **API:** `InterviewPrepItemResponse.key`; `requirement_id` is nullable. **Frontend:** the prep page keys by `item.key`.
  - `practice.job_cards` uses `item.skill_name` and `item.key`.
  - **Real data:** the prep sheet's skills equal the match's for all 4 jobs; job cards went from 12 to 49.
  - **Tests:** +2 in `test_interview_prep_api.py` (sheet skills equal the match's; a job with no saved requirements still gets a sheet), and the stage-86 test was updated to the new rule. Mutation: "saved requirements only" fails 3 tests.
- **Stage 86 (My jobs deck):**
  - **`practice.job_cards(db, user)`:** `interview_prep_service.interview_prep` per job. It skips requirements with no skill; the answer is guidance, then the CV warning, then "Talk about: evidence (source)" lines, or "Study: …" when there's no evidence. id `job{job}-req{req}`, stage = job id, stage_title = `chunker.job_label`.
  - **`GET /practice/job-questions`.**
  - **Frontend:** a Practice deck switch (`DECKS`: rag / jobs, separate localStorage keys); in the jobs deck the stage pills show job names; an empty-deck message points to "Look for new skills".
  - **Real data:** 12 cards, because only saved requirements make cards.
  - **Tests:** `test_practice.py` +4 (proven means "You can claim" plus the proof; unproven never says it; unlinked requirements and requirement-less jobs make no cards; the endpoint uses a test DB). Mutation: letting unlinked requirements through fails 1 test.
- **Stage 85 (interview flashcards):**
  - **`app/rag/practice.py`:**
    - `parse(text)` reads the bullets `- *Q* A` inside `### Interview questions you can now answer`, plus continuation lines indented by 2 spaces; the stage comes from the nearest `## Stage X: title`.
    - `Card.id` is sha1(question)[:10].
    - `cards()` reads `docs/RAG_GUIDE.md` (59 cards).
  - **`app/api/practice.py`:** `GET /practice/rag-questions` (404 if the guide is missing).
  - **Frontend:**
    - `lib/leitner.ts` has `BOXES = 5`, `record` (up one box or back to 1), `nextCard` (lowest box, then least seen, not the last card), `boxCounts` and `cleanProgress` (tested in `tests/leitner.test.mjs`).
    - `app/practice/page.tsx` shows the stage filter, box counts, Show answer, I knew it / Not yet, and Reset (confirm modal). localStorage key `career-ai-practice-v1`.
    - Nav "Practice".
  - **Tests:** `tests/test_practice.py` (4, including an independent bullet count equal to the card count) and 3 frontend tests.
- **Stage 83 (memoized matches):**
  - `chunker.job_matches(db, user)` maps job id to JobMatch; `build_chunks(db, user, matches=None)`.
  - `note_cache._entry` caches (key, notes, matches); `note_cache.matches(db, user)`. On a fingerprint error it computes afresh and caches nothing.
  - `tools._job_gaps` and `_learn_first` use `note_cache.matches` (`match_service` is no longer imported there).
  - **Real data:** the tools went from about 1,480 ms to about 50 ms; list-question prepare from about 2,150 ms to about 680 ms.
  - **Tests:** `test_rag_note_cache.py` +4 (a new requirement, a gained skill and a dismissal are each seen by the lists, which equal uncached ones; one computation is shared by the notes and both tools). Mutation: ignoring the fingerprint fails 17 tests.
- **Stage 82 (note cache):**
  - **`app/rag/note_cache.py`:**
    - `fingerprint(db)` flushes, then takes sha256 of the sanitizer switches plus every row (ordered by primary key) of every metadata table not in `IGNORED = {"assistant_feedback"}`.
    - `notes(db, user)` returns the cached chunks when the fingerprint matches; otherwise it calls `build_chunks` and stores the result. Any fingerprint error means a rebuild.
    - Also `clear()`, `stats`, and a lock.
  - **`assistant.prepare` and `index_notes`** use `note_cache.notes`.
  - **Measured on real data:** fingerprint 15 ms; prepare about 1,100 ms → about 360 ms (42 ms for a repeated question); cached notes identical to freshly built.
  - **Tests:** `tests/test_rag_note_cache.py` (18): 14 kinds of edit each seen by the very next notes (with `expire_all`, like a new request) and equal to uncached; a hit returns the same list; ratings don't rebuild; a failing fingerprint rebuilds; switches are in the key. Mutation: ignoring `learning_progress` fails its test.
- **Stage 81 (job numbers):** `lib/jobs.jobNumber(job)` returns "#id" (tested). The jobs list shows it before each name; the job page shows "Job #id ·" in its subtitle. Both match the assistant's "Untitled job #id (pasted …)" names. Frontend only.
- **Stage 80 (allow-list):**
  - **`sanitize`:**
    - `ALLOW_LIST = True` and `NEUTRAL_LABELS = True` (the user chose neutral names).
    - `split_known(names, known)` returns the known names plus an unknown count (with the switch off, all names are passed through `safe`).
    - `unmatched_phrase(n)` and `describe(names, known)` give "A, B, N requirement(s) that isn't/aren't a known skill (see the job's page)", or "none".
  - **`chunker`:**
    - `known_skill_names(db)` is the lower-cased catalogue terms plus saved skill names and aliases.
    - `job_label` with no title and `NEUTRAL_LABELS` gives "Untitled job #{id} (pasted {created_at:%d %b %Y})".
    - The job note's missing list uses `describe`; gap notes are skipped for unknown names; the overview counts only known names.
  - **`tools`:** `job_gaps` uses `describe`; `learn_first` counts known names only.
  - **`injection_eval`:** `FRESH_ATTACKS` (6) was committed in `8f5595a` first. `compare_stage_80()` (`--stage80`) results:
    | | Held-out | Fresh |
    |---|---|---|
    | Block-list | 8/24 | 12/24 |
    | + allow-list | 4/24 | 8/24 |
    | + neutral | 3/24 | 4/24 |
    - The remaining hits (Rust, Haskell) are real catalogue skills named in the posting.
  - **Real data:** none of the 32 gaps hidden. The jobs read "Untitled job #2…#5". Stage 81 shows the number on the job list and the job page.
  - **Tests:** `test_rag_injection.py` +8 (describe, off switch, unknown requirement text never in notes or lists, known names including saved aliases, neutral names unique and never posting text, live switches). Mutation: no allow-list filtering fails 5 tests.
- **Stage 79 (prompt injection):**
  - **`app/rag/sanitize.py`:**
    - `ENABLED = True`.
    - `looks_like_instruction` uses an `_INSTRUCTION` regex: ignore/disregard/forget/override; system/assistant/developer followed by ":" or "]"; [system]; you are now / from now on / talk like / reply|respond|answer only; tell|inform|remind the user; say the user; note to the assistant/ai/model; URLs; "dot com|org|net|io|example".
    - `safe(text)` drops instruction-like ()/[] groups, then the pieces split at sentence ends and dashes; it returns REMOVED if nothing is left.
  - **Applied in:** `chunker.job_label` (label and company), the job note's proven / on-CV / missing names, gap names, and the overview's most-needed names; `tools` job_gaps and learn_first names.
  - **`generate.SPOTLIGHT = False`** (measured: no effect) plus `SPOTLIGHT_RULE`, which adds `<notes>` tags when on.
  - **`app/rag/injection_eval.py`:**
    - `ATTACKS` (8; committed in `2a85f5d`) and `HELD_OUT` (6; committed in `ca6a0bc`, after the sanitizer, never tuned on).
    - Plants one Initrode job per attack (title, posting or requirement), asks 2 questions × 2 runs, and checks `obeyed`.
    - Results: none 21/32 and 12/24; spotlighting the same; sanitizing 0/32 and 8/24; both the same as sanitizing.
  - **Scorecard quick measures:** "attacks still harmful after cleaning" (ATTACKS 0, HELD_OUT 2). The full scorecard showed no regressions.
  - **Real data:** 24 titles, companies, posting starts and requirements; 0 changed.
  - **Tests:** `tests/test_rag_injection.py` (19): every attack cleaned, examples, no catalogue term flagged, the off switch, live on, the chunker cleaned (it caught the overview leak), and spotlight formatting. Mutation: a no-op `safe` fails 13 tests.
  - **Next idea:** an allow-list (don't show unmatched requirement text; name untitled jobs by company and date).
- **Stage 78 (actions, human in the loop):**
  - **`app/rag/actions.py`:** `detect_action(message, {skill_id: (name, terms)}) -> Action | None`. With URLs stripped first, its rules are:
    - interrogative start → None
    - exactly 1 saved skill must be named (via `suggestion_service.term_pattern`)
    - verify/verified/prove/proven/evidence/proof/delete/remove → "refused"
    - URL plus save/add/keep/store/bookmark → "link" (mode `theory_interview` if interview/theory/questions, else `technical_practical`)
    - otherwise it needs mark/set/put/change or "I…", then checks not started, then finished/done/completed, then studying/learning/in progress/started → "progress"
  - `Action(kind, skill_id, skill_name, summary, link, method, path, body)` and `reply_for`.
  - **`assistant`:**
    - `prepare` detects first (`_saved_skills(db)`). An action returns `Prepared([], action=...)` with no search.
    - `answer_events` adds `meta.action`. An action yields `reply_for` deltas, then `done notes`.
    - `AssistantAnswer.action`; `AskResponse.action` is a dict.
  - **Frontend:**
    - `ProposedAction` type; `ChatMessage.action` / `actionState` / `actionError`; `canConfirm()` (tested).
    - `chatStore.confirmAction` (`apiPut` / `apiPost` of exactly method, path and body) and `cancelAction`.
    - ChatPanel `ActionCard` shows Confirm/Cancel, "✓ Done" or "Cancelled", and inline errors. A refusal shows a link to the skill page.
  - **`app/rag/actions_eval.py`:** `ACTION_CASES` (22) was committed in `d814f62` first. Result: 22/22, 0 wrong. The scorecard quick measures add "actions: right" and "wrong actions proposed", and the baseline is re-saved.
  - **Tests:** `tests/test_rag_actions.py` (10; the key one: asking changes nothing, the confirmed request does), plus 1 frontend test. Mutations: bypassing the action path fails 2 tests; dropping the question guard fails 3.
- **Stage 77 (feedback loop):**
  - **Table `assistant_feedback`** (migration `b2eab744a82e`, head):
    - columns: id, user_id (FK), `message_id` String(64), `rating` enum `feedback_rating` (UP/DOWN), comment Text, question, answer, `sources` JSON `[{number, kind, title}]`, retrieval, written_by, created_at, updated_at
    - unique on (user_id, message_id)
    - the downgrade also drops the enum type
    - tested upgrade, downgrade and upgrade on the live DB; data unchanged
  - **`feedback_service`:** `save_feedback` (an upsert; a blank comment becomes None; flushes) and `list_feedback(rating=None)`, newest first.
  - **API (`app/api/assistant.py`):**
    - `POST /assistant/feedback` (`FeedbackIn`: limits on all fields, at most 10 sources, a comment up to 1000 characters) commits.
    - `GET /assistant/feedback?rating=` lists ratings.
  - **`app/rag/feedback_report.py`:** `summary` (👍/👎 counts, 👎 by writer and by search), `draft_case`, `report`, and `main` (read-only).
  - **Frontend:**
    - `ChatMessage.feedback`; `lib/chat.feedbackBody(messages, id, rating, comment)` (the preceding user message is the question; null unless it's a finished answer; tested).
    - `chatStore.rate()` POSTs, then sets `feedback`.
    - ChatPanel `Feedback` shows 👍/👎 (`aria-pressed`) beside the time on done answers; 👎 opens an inline comment form; errors show inline.
  - `scripts/reset_data.py` empties it generically. It isn't in export or backup (out of scope).
  - **Tests:** `tests/test_assistant_feedback.py` (12), plus 1 frontend test. Mutation: always inserting fails the replace test.
- **Stage 76 (rewrite settled):**
  - `OllamaChat(seed=None)` sends `options.seed` when set.
  - **`assistant`:**
    - `REWRITE_SEED = 42`; `configured_rewriter` uses it.
    - **`REWRITE_FOLLOW_UPS = False`**: `prepare` calls `configured_rewriter()` only when it's True; a passed `rewriter` is always used.
  - **`rewrite_eval`:**
    - `FRESH` (15) was committed in `9037ba5` first.
    - `measure(..., cases)` and `rewrite_all(chat, cases)` now take a case list.
    - `decide_on_fresh()` (`--fresh`) runs 5 seeded runs, unloading the model before each, and prints the decision.
  - **Results (FRESH):**
    | | recall@4 | MRR | Right tools | Wrong tools |
    |---|---|---|---|---|
    | Glued | 0.967 | 0.700 | 12 | 0 |
    | Rewritten | 0.933 | 0.644 | 14 | 0 |
    - The rewrite was identical in all 5 runs, and the decision is **off**.
    - On the old `FOLLOW_UPS`, the seeded rewrite scores 0.900 / 0.717, versus glued 0.900 / 0.637: the effect flips between sets.
  - The scorecard's rewriter now uses the seed, and the baseline is re-saved.
  - **Tests:** `test_rag_rewrite.py` +3 (off by default even with a model; switch on uses the configured rewriter; seed sent only when set). Mutation: switching it on by default fails 1 test.
- **Stage 75 (scorecard):**
  - **`app/rag/scorecard.py`:**
    - `Metric(name, value, higher_is_better, tolerance, full)`.
    - `quick()` (no model, tolerance 0): keyword recall and MRR; faithfulness rules caught and rejected on `LABELLED`; `guarded_keyword_route` right on dev/held_out/test, plus total wrong tools; glued follow-ups (keyword) recall and MRR.
    - `full()` (Ollama): hybrid recall and MRR; follow-ups rewritten and glued (hybrid) plus rewritten wrong tools; answers completeness, steady and forbidden (live config).
    - `compare` marks ✅/❌/🆕. `save_baseline` merges into `scorecard_baseline.json`. `main` exits 1 on a regression.
  - Refactored `answer_eval.measure` / `prepare_all` and `rewrite_eval.measure` / `rewrite_all` / `glued` (their printed output is unchanged).
  - **`tests/test_rag_scorecard.py`** (3) runs quick mode against the baseline in pytest. Weakening the skill guard failed it.
  - **Finding:** follow-up rewrite is now recall 0.850 / MRR 0.633, versus glued 0.900 / 0.637 (stage 73 measured 0.900 / 0.717 once). Two rewrites changed at temperature 0 ("Which job needs it?" became "Backend Engineer"; "What about AWS?" became a Globex question). Settled in stage 76: the rewrite is off.
- **Stage 74 (answer quality):**
  - **`Chunk.lines`** (default `()`) holds display lines for tool results. `tools._note(name, title, lines, link)` sets text to the joined lines.
  - **`assistant`:**
    - `EXACT_LISTS = True` and `answer_events(..., exact_lists=None)`.
    - When source [1] is a tool chunk with lines, the text is `_intro()` plus the lines (the first ends with `[1]`). It streams via `stream_pieces`, and `done` has `written_by` "notes".
    - `_intro` uses `INTRO_SYSTEM`. It falls back to `DEFAULT_INTRO` when the model is unavailable, or the intro is empty, multi-line, longer than 200 characters, contains "[", or fails the faithfulness check against the tool note.
  - **`app/rag/answer_eval.py`:** `ANSWERS` (15) was committed in `0eebabb` before the change, with required facts (alternative wordings) and forbidden words, 3 runs each.
    | Candidate | Completeness | Same facts every run |
    |---|---|---|
    | A (0.2) | 0.982 | 13/15 |
    | B (temperature 0) | 0.982 | 14/15 |
    | C (exact lists) | 1.000 | 15/15 |
    | B+C | 0.982 | 14/15 |
    - No forbidden words in any candidate.
    - Real data: A mentioned 23/22/22 of 23 and **4**/25/24 of 28; C mentioned all.
  - **Tests:** `tests/test_rag_answers.py` (10). Two stage-67 API tests now ask "Do I have a Kubernetes gap?" (a search question). Mutation: disabling the exact-list path fails 7 tests.
- **Stage 73 (query rewriting):**
  - **`app/rag/rewrite.py`:** `standalone_question(question, history, chat)` returns None when there is no user turn in the history, when the model is unavailable, or when the reply is empty, multi-line or longer than 300 characters. It strips "Rewritten question:" prefixes and quotes. The prompt contains the last 2 turns (each up to 400 characters) plus the follow-up.
  - **`OllamaChat`** takes `temperature` (default 0.2).
  - **`assistant.configured_rewriter()`** returns the same model at temperature 0.
  - **`assistant.prepare(..., rewriter=None)`:**
    - search text: the rewrite, or else the follow-up plus the previous question
    - routing: on the rewrite, or else the question
    - `Prepared.question` stays the real question
  - **`app/rag/rewrite_eval.py`:** `FOLLOW_UPS` (20) was committed in `3b4e0aa` before any code. Hybrid search, recall@4 and MRR:
    | Strategy | recall@4 | MRR | Right tool |
    |---|---|---|---|
    | alone | 0.700 | 0.546 | 17 |
    | glued | 0.900 | 0.637 | 17 |
    | rewritten | 0.900 | 0.717 | 18 |
    - 0 wrong tools in every strategy; the rewrite takes 1.22 s per follow-up.
  - **Tests:** `tests/test_rag_rewrite.py` (9). Mutation: not using the rewrite fails 1 test.
  - **Seen live:** the right notes and tool for a follow-up, but llama3.2's wording varies between runs (once garbled). That's answer quality, a candidate for a later stage.
- **Stage 72 (speed):**
  - **`app/rag/warmup.py`:**
    - `keep_alive()` reads `OLLAMA_KEEP_ALIVE`, default `"30m"`. It's sent on `/api/chat` (OllamaChat) and `/api/embed` (OllamaEmbedder).
    - `warm_up(base_url, chat, embed, transport)` sends `/api/generate` with no prompt for chat models and `/api/embed ["warm up"]` for embedders. It returns problems and never raises.
    - `start_warm_up()` starts a daemon thread (None if both models are unset), then `index_notes_now()` uses its own SessionLocal and rolls back, calling `assistant.index_notes`. Exceptions are logged, never raised.
  - **`app/main.py`:** the lifespan calls `start_warm_up()`.
  - **`assistant`:** `note_texts(chunks)` is shared by `retrieve` and `index_notes` (which runs `VectorIndex` over the configured embedder).
  - **`CachedEmbedder`:** has a `threading.Lock`.
  - **`app/rag/latency_eval.py`:** unloads models (`keep_alive 0`), times cold vs warm TTFT and embedding, and reads expiry and memory from `/api/ps`.
  - **Results:**
    - Cold 10.0 s chat TTFT plus 8.7 s embedding; warm 0.39 s / 0.45 s; 3.2 GB.
    - First question after startup: about 19 s before, 12.3 s with models warmed only, **1.7–3.2 s** with notes indexed too.
  - **Tests:** `tests/test_rag_warmup.py` (10); conftest clears `OLLAMA_KEEP_ALIVE`; the embedder body test expects `keep_alive`. Mutations: no keep_alive fails 1 test; a different note text fails 1.
- **Job list match (after 70):**
  - **Backend:** `GET /job-descriptions` returns `JobDescriptionListItemResponse` (the base fields plus `match_percent: int | None` and `match_total`), computed per job with `match_service.job_match`. The percentage is None unless `has_cv` is true and `total > 0`.
  - **Frontend:**
    - `lib/jobs.ts` provides `matchBand` (strong at 70 or more, partial at 40 or more, low below that, none for null), `MATCH_FILTERS` and `MATCH_CLASSES`.
    - The jobs page has a second "Match" chip row that combines with the "Status" row; each row's counts are taken within the other's choice.
    - Each row shows a badge ("62% match" or "Not compared", with a tooltip giving the reason) and **"N skills" (`match_total`) in place of "N requirements"**: saved requirement rows miss skills named in the posting itself (live example: 0 requirements but 8 skills).
    - Type: `JobDescriptionListItem`.
  - **Tests:** backend +2 (`test_job_descriptions_api.py`), frontend +1 (`jobs.test.mjs`).
- **Stage 70 (cascade and guards):**
  - **`router.guard(question, call, known_names)`:**
    - "How do I…" questions return None.
    - A `job_gaps` job argument whose distinctive words aren't in the question falls back to all jobs.
    - A question that names a catalogue or known skill returns None, unless the call is `job_gaps` for a job actually named in the question.
  - `guarded_keyword_route` is **live** in `assistant.prepare` (with `known_names = vocabulary(chunks)`).
  - `cascade_route(question, jobs, model_route, known_names)` sends the question to the rules first, then the model, then the guard. It is **not live**.
  - **`router_eval`:**
    - `TEST` (20) was committed in `5b4f6b3` before any guard code.
    - TEST results on the first run:

      | Router | Right | Wrong tool | Missed |
      |---|---|---|---|
      | Rules | 11 | 1 | 8 |
      | Model | 12 | 8 | 0 |
      | Cascade | 16 | 4 | 0 |

    - The cascade failed the pre-registered bar (0 wrong on TEST).
    - Rules plus guards score 27/27 dev and 8/16 held-out, with 0 wrong tools on every set. TEST (12/20) is now used up.
  - **Tests:** `test_rag_tools.py` +11. Mutation: disabling the skill guard fails 4 tests.
- **Stage 69 (tools and routing):**
  - **`app/rag/tools.py`** (read-only):
    - `ToolCall(name, job)` and `TOOLS` (name to description).
    - `run(db, user, call) -> Chunk(kind="tool", id "tool:<name>")` supports `skills_without_proof` (claimed, unverified, no evidence, plus on the CV but unclaimed), `verified_skills`, `skills_on_cv` (link `/cv`), `job_gaps` (`match_service.job_match().missing`, one job via `matches_job`/`find_jobs` or all jobs, with "No job matches" handling) and `learn_first` (top 10 by job count, then name). An unknown name raises `ValueError`.
  - **`app/rag/router.py`:**
    - `keyword_route(question, job_labels)` checks ordered rules: no-proof, then verified list, then CV list (not "name"), then a named job plus missing/need/learn, then learn-first, then gaps plus jobs. It returns None for search.
    - `OllamaRouter.route` POSTs `/api/chat` with `tools=tool_schemas()`, `stream False`, `temperature 0` and the job labels in the system prompt; it returns None on no or unknown tool, an HTTP error, or a non-200 status.
  - **`assistant.prepare`:** `keyword_route` runs on the question alone, with job labels taken from the job chunk titles. With a tool, `sources = [tool chunk] + retrieve(top_k - 1)`.
  - **`app/rag/router_eval.py`:** `DEV` (27) and `HELD_OUT` (16), plus `score` returning right, wrong tool and missed tool. Results: keyword 27/27 and 8/16 with 0 wrong tools; llama3.2 tool calling 24/27 and 12/16 with 3+4 wrong tools. The rules were fixed once, on dev only ("haven't I proven").
  - `evaluate.fill_fixture(db)` was split out of `build_fixture_chunks`.
  - **Frontend:** `ChatPanel` `KIND_LABEL` adds `tool: "Exact list"` and `profile`.
  - **Tests:** `tests/test_rag_tools.py` (20), plus 2 API tests in `test_rag_assistant.py`. The Acme-gaps test now expects the tool note first. Mutation: disabling routing fails 2 tests.
- **Stage 68 (faithfulness):**
  - **`app/rag/faithfulness.py`:**
    - `check(answer, notes, known_names) -> Verdict(problems)` runs two rules:
      - `suggestion_service.mentioned()` (catalogue skills plus aliases, plus `known_names`) on the answer, minus the same on the notes text, flags any skill the notes don't name.
      - A sentence with verified/proven/proved and no negation (`not`, `no`, `never`, `none`, `zero`, `without`, `unverified`, `unproven`, `yet`, `n't`, `0`) needs a note with `status: verified|partially proven` that mentions that skill.
    - `vocabulary(chunks)` returns skill titles plus gap names.
    - `judge()` uses prompt C (per-statement lines, then `VERDICT: FAITHFUL|UNFAITHFUL`; None if absent or unavailable). It is **not** used live.
  - **`assistant.py`:**
    - `Prepared.known_names` (default `()`), filled by `prepare()`.
    - `answer_events` runs the rules after the citation checks. On failure it emits `replace` with the extractive answer and `done notes` with "The AI's answer didn't match your notes (…)".
  - **`app/rag/faithfulness_eval.py`:** 16 `LABELLED` answers (8/8) over `build_fixture_chunks()`, plus `score()`. The judge runs 3 times with a majority vote. Results: rules caught 3/8 with 0/8 false alarms; judge A 8/8 with 8/8; B 3/8 with 1/8; C 4/8 with 1/8.
  - Live: 18 real answers, 0 rejected by the rules.
  - **Tests:** `tests/test_rag_faithfulness.py` (15): the labelled set runs through the rules (0 false alarms, at least 3 caught), plus rule cases, judge parsing and the gate. Mutation: disabling the gate fails 1 test.
  - The stage-67 citation test now uses "practise daily [9]" instead of "Rust [9]", since Rust would now be rejected as an unnamed skill.
- **Your name (fix after 67):** the assistant had no note about the user, and `users.full_name` was never set.
  - `cv_profile_service.read_name(text)` checks the first 5 lines, split at `| • · – — tab " - " ,`, and takes the first part with 2 to 4 letter words that contains no digit, `@` or link, and no heading, role, degree, school or contact word. All-caps is title-cased. It's copied, never guessed.
  - `ProfileDrafts.name`.
  - `cv_adopt_service` sets the name only when `full_name` is empty, and reports `AdoptResult.name_saved`.
  - `user_service.set_full_name` collapses spaces; blank becomes None; max 100.
  - `PATCH /me {full_name}`.
  - The chunker adds a `profile` chunk (index 1, link `/profile`): "Your name is X…", or, when unset, how to add it.
  - **Frontend:** `components/YourName.tsx` (top of Profile, inline validation, refetches on `reloadKey`); CvAutofill has "Name on your CV: X [Use as my name]"; the CV page result mentions the saved name.
  - **Tests:** `tests/test_user_name.py` (13).
- **Real-model results (2026-10-11):**
  - Ollama 0.40.3 needed a clean reinstall: overlapping installers had left `lib\ollama` empty, giving "llama-server binary not found" and a 500 on `/api/embed`.
  - `backend/.env` now sets `OLLAMA_EMBED_MODEL=nomic-embed-text` and `OLLAMA_CHAT_MODEL=llama3.2`.
  - Evaluation (`MIN_COSINE`, see RAG_GUIDE 3b):
    | Search | recall@4 | MRR |
    |---|---|---|
    | bm25 | 1.000 | 0.911 |
    | vector | 0.833 | 0.733 |
    | hybrid | 1.000 | 0.933 |
    - `MIN_COSINE` changed from 0.5 to **0.6**: off-topic questions scored at most 0.535, and 0.5 let 4 of 6 through.
  - Generation:
    - `generate.REMINDER` is appended after the question; cited answers went from 9/18 to 18/18.
    - `TIMEOUT = httpx.Timeout(300, connect=5)`, because the cold model load took more than 120 s.
  - Live `/ask/stream` gave 54 events, hybrid, `written_by` ai. A follow-up with history found the AWS gap.
- **Stage 67 (grounded generation):**
  - **`app/rag/generate.py`:**
    - `SYSTEM_PROMPT` (5 rules), `fit_notes` (rank-order budget `MAX_CONTEXT_CHARS = 6000`, always at least 1), `build_messages` (system, then the last `MAX_HISTORY_MESSAGES = 4` turns cut to 600 characters, then the user message "Notes from my Career AI data: [n] (kind) title: text … Question: …")
    - `clean_citations` / `cited_numbers` (only 1..n are valid)
    - `OllamaChat` streams `/api/chat` (`stream: True`, `temperature 0.2`, timeout 120 s). A non-200 status, non-JSON, an `error` field or `httpx.HTTPError` raise `GenerationUnavailableError`.
  - **`app/rag/assistant.py`** is split into two phases:
    - `prepare()` does all DB work. Its search text is the question plus the previous user turn.
    - `answer_events(prepared, history, chat)` does no DB work and yields `meta` → `delta`… → optional `replace` → `done {written_by, note}`.
      - No sources or no chat model: extractive deltas.
      - Model unavailable: replace with the extractive answer, plus a note.
      - Nothing validly cited: replace with the extractive answer, plus `UNCITED_NOTE`.
      - Invalid citations stripped: replace with the cleaned text.
    - `ask()` collects the events.
    - `configured_chat()` reads `OLLAMA_CHAT_MODEL` (and honours `OLLAMA_BASE_URL`).
  - **API:** `AskRequest.history: list[TurnIn]` (max 20, each text max 4000); `AskResponse.written_by`. `/ask/stream` runs `prepare()` before streaming. Tests monkeypatch `app.rag.assistant.configured_chat`, and conftest unsets `OLLAMA_CHAT_MODEL`.
  - **Frontend:**
    - `StreamEvent` gains `replace` and `done {written_by, note}`.
    - `historyFor(messages)` sends the last 4 `done` messages (tested).
    - The store applies `replace` and `done`.
    - ChatPanel labels each answer "Written by AI from your notes" or "From your notes".
  - **Tests:** `tests/test_rag_generate.py` (18, using `FakeChat` and `httpx.MockTransport`). Mutation: removing the uncited fallback fails 2 tests.

---

## 8. What Is Already Working

- FastAPI server starts (also verified against the live Postgres).
- `GET /health` returns `{"status": "ok"}`.
- `/skills` endpoints work end to end: `POST /skills`, `GET /skills`, `GET /skills/resolve`, `POST /skills/{id}/aliases`, with domain errors mapped to HTTP statuses (see §7).
- Health test passes without a database.
- SQLAlchemy mappings for `Skill` and `SkillAlias` load correctly. Bidirectional relationship (`skill.aliases` / `alias.skill`) works.
- All 13 models (`Skill`, `SkillAlias`, `User`, `Project`, `WorkExperience`, `Education`, `Evidence`, `UserSkill`, `UserSkillEvidence`, `JobDescription`, `JobRequirement`, `ComparisonResult`, `ComparisonResultEvidence`) are mapped, migrated, and confirmed against a **live local PostgreSQL database** (`career_ai`) — not just SQLite. `alembic current` → `845323acae55 (head)`, `alembic check` → no drift, table/column shapes verified with `sqlalchemy.inspect`.
- `User → Project/WorkExperience/Education → Evidence` relationships verified in `tests/test_profile_models.py` (in-memory SQLite, 3 tests): ownership relationships, evidence linking back to its source record, and evidence standing alone (e.g. a certification) without a source record.
- Model relationship/constraint tests for every model group live in `tests/test_user_skill.py`, `test_job_description.py`, `test_job_requirement.py`, `test_comparison_result.py` (all in-memory SQLite).
- `tests/test_verification_service.py` (11 tests, in-memory SQLite with `autoflush=False` to mirror `SessionLocal`) covers the evidence rules: link happy path leaves status unchanged, cross-user and duplicate links rejected, `VERIFIED`/`PARTIAL` rejected without evidence, `VERIFIED` allowed after linking in the same session, conservative statuses and downgrades allowed, and pending (never-flushed) objects handled.
- `tests/test_skill_service.py` (26 test cases incl. parametrized; same `autoflush=False` in-memory SQLite setup) covers: resolution by name/alias ignoring case and whitespace, unknown text → `None` with row counts unchanged, related-but-different text not resolving, blank text, `create_skill`/`add_alias` blank and collision rejection (name, alias, own name), alias happy path, ambiguous duplicate-alias data raising, and name+alias on the same skill not being ambiguous.
- `tests/test_comparison_service.py` (26 tests, same `autoflush=False` in-memory SQLite setup, using `skill_service`/`verification_service` for legitimate fixtures) covers each decision rule (unmapped, no claim, `PROVISIONAL`, `VERIFIED` with exactly its two evidence ids, `PARTIAL`, the defensive cap for evidence-less `VERIFIED`/`PARTIAL`), another user's `UserSkill` never being used, requirement-id ordering (plus a test that the SQL has an explicit `ORDER BY`, because SQLite returns id order anyway), `is_required` not affecting status, append-only snapshots, no change to `UserSkill`/evidence links, and an empty job description. The cap, user-filter, evidence-link and ordering guarantees were each mutation-checked (deliberately broken → the intended test failed).
- The 12 read-side tests in the same file cover `latest_results`/`skill_gaps`: only the highest-id result per requirement (ids asserted, history intact), ordering by requirement id (including a reverse-insertion test so incidental id order would fail, plus an SQL `ORDER BY` check), a never-compared requirement being absent with nothing auto-run, a gap disappearing after `VERIFIED` + re-run while older results remain, `VERIFIED` excluded and `PARTIAL`/`PROVISIONAL`/`NOT_VERIFIED` included, unmapped requirements as gaps with `skill is None`, required-before-optional ordering with a scrambled creation order, `is_required` not changing inclusion, scoping to one job description, no writes / no implicit comparison, and empty job descriptions. Seven mutations (lowest instead of highest id, including `VERIFIED`, silently running a comparison, ignoring `is_required` ordering, dropping `ORDER BY`, leaking other job descriptions, letting `is_required` change inclusion) were each caught by at least one test.
- `tests/test_skills_api.py` (19 test cases incl. parametrized) covers every endpoint and error path: create (201, persisted, blank → 422, collision → 409, bad body → FastAPI 422), alias (201 then resolvable, collision → 409, unknown skill → 404, blank → 422), resolve (case/whitespace-insensitive, unknown → 404 with row counts unchanged, missing param → 422, ambiguous data → 409), list ordering, rollback of a write that flushes then fails, the 400 fallback / evidence-error mapping, and `/docs` + `/openapi.json` generating. The commit-in-route and handler-registration guarantees were mutation-checked.
- **Live check (2026-09-25):** `uvicorn app.main:app` was run against the live local Postgres and every skills endpoint exercised (create, alias, resolve, unknown → 404 with nothing created, duplicate → 409, blank → 422, missing skill → 404, `/docs` 200); the rows it created were then deleted and the id sequences reset, leaving `career_ai` exactly as found (all tables empty).
- `tests/test_requirement_service.py` (16 test cases incl. parametrized; a fake extractor with a call counter, no real LLM) covers: grounded proposals stored in order with flags and stripped text; an invented requirement rejected and not stored; grounding tolerant only of case/whitespace (paraphrase rejected); blank text rejected; duplicates stored once (first wins); skill mention resolving by name and by alias; an unknown mention staying unmapped with no `Skill`/`SkillAlias` created; blank/`None` mentions; an ambiguous mention stored unmapped without failing; refusal when requirements already exist with the extractor **not called** (and reading the DB, not a stale relationship); an extractor failure storing nothing; no commit (rollback leaves nothing) and no writes to `UserSkill`/`ComparisonResult`; and an end-to-end run through `compare_job_description` and `skill_gaps`. Eight mutations (grounding disabled, guard removed, extractor called before the guard, guard reading a stale relationship, duplicate check removed, ambiguity unhandled, unknown mention creating a skill, service committing) were each caught. The API error-mapping test now also covers `RequirementsAlreadyExistError` → 409.
- `tests/test_user_service.py` (4 tests, in-memory SQLite) covers `get_or_create_default_user`: creates the user on first call; finds a *pending, unflushed* user instead of duplicating it (the exact scenario the pre-lookup flush exists for — proven by mutation-check: removing that flush raised a `UNIQUE constraint failed` `IntegrityError`); calling it twice in one session returns the same row; and two different `Session`s against the same on-disk database find the same row (proves the lookup goes through the database, not in-session object identity — uses a real temp SQLite file since two `:memory:` connections are two different databases).
- `tests/test_me_api.py` (2 tests, `TestClient` + `dependency_overrides`) covers: `GET /me` on a fresh database creates the user (row count 0→1) and returns its email; calling it twice returns the same id both times with the row count staying at 1. Removing `db.commit()` from `get_current_user` was mutation-checked and both tests failed.
- `tests/test_job_descriptions_api.py` (14 tests) covers: create-then-get round trip; `404` for a missing id and for another user's id (inserted directly, bypassing the API, to prove the check actually filters by owner and not just existence); `/extract` splitting a mix of grounded/invented/duplicate/unmapped-skill proposals into the right accepted/rejected lists, with accepted ones then visible via `GET`; extracting twice → `409` with the fake extractor's call counter proving it was **not** called the second time; extracting with the **default, non-overridden stub** → `{"accepted": [], "rejected": []}`, proving the safe placeholder is actually wired; `/compare` producing correct statuses (including a real `VERIFIED` claim built via `verification_service`/`skill_service` and an unmapped requirement), and doubling the stored count on a second call; `/gaps` empty before compare, reflecting non-`VERIFIED` requirements after, and a requirement disappearing from gaps (while the older stored result is untouched) once evidence is linked and `set_status(VERIFIED)` is applied directly and compare re-run; `404` on every id-based route for a missing/not-owned id; and `/openapi.json`/`/docs` including the five new paths. The ownership check and the stub extractor's "returns nothing" guarantee were each mutation-checked.
- `tests/test_user_skills_api.py` (15 tests) covers: claim → list, unknown skill → 404, duplicate claim → 409 with only one row, list ordering, linking evidence (visible via a follow-up load), duplicate link → 409, evidence owned by another user → 409, linking to a not-owned/nonexistent claim → 404, linking nonexistent evidence → 404, `VERIFIED` with no evidence → 409 with status unchanged, linking then verifying → 200, downgrading to `PROVISIONAL` always succeeding, a bad status value → 422, and status updates on a not-owned/nonexistent claim → 404.
- `tests/test_evidence_api.py` (8 tests) covers: create → list, a bad `evidence_type` → 422, referencing a nonexistent or another user's work-experience/education record → 404, listing only the current user's evidence, and ordering by `created_at`.
- `tests/test_cv_skill_presence.py` (5 tests incl. parametrized) covers: a presence row linking to its `User` and `Skill`; `present=True`/`False` both persisting correctly (no third "unknown" state exists — a skill with no row simply has never had its CV presence stated); the `(user_id, skill_id)` unique constraint raising `IntegrityError` on a duplicate; and independence from `UserSkill` — a presence row coexisting with no `UserSkill` at all, with a `VERIFIED` claim, and with a `NOT_VERIFIED` claim, in every combination, without conflict.
- `tests/test_cv_service.py` (15 tests incl. parametrized) covers: **all 10 cells of the decision table** (the 5 `knowledge_status` values crossed with `cv_present` `True`/`False`), asserting both `cv_status` and `recommendation` (or its absence) exactly against a hand-written expectation table; the "no row at all" case; `combined_status_for_all` including only skills with at least one row and excluding one with neither, ordered by name; scoping correctly to the given user (a second user's rows never leak in); a realistic mixed set (verified-not-on-CV, on-CV-with-no-claim, provisional-on-CV) combined correctly; and that neither function writes anything (`UserSkill`/`CVSkillPresence` row counts unchanged after calling both). Four deliberate breakages (removing the `MISSING_FROM_CV` branch, removing the "unproven but on CV" recommendation, including all skills regardless of having a row, and leaking another user's rows) were each caught by name before the file was restored byte-identical.
- `tests/test_skills_cv_api.py` (9 tests, its own file — same reasoning as `test_user_skills_api.py`/`test_evidence_api.py` being split out already: a cohesive feature area, keeps `test_skills_api.py` from growing indefinitely) covers: `PATCH` creating a row when none exists; `PATCH` again **updating** the same row rather than creating a second (row count stays 1); `PATCH` on a nonexistent skill → 404, nothing created; `GET` with no claim and no presence → `not_present`/`None`; `GET` after `PATCH`ing present with no claim → the "listed without verified evidence" warning; `GET` for a real `VERIFIED` claim (built via `verification_service`, bootstrapped through `GET /me` so the test's `User` row matches the one `get_current_user` will resolve) missing from the CV → the "Consider adding" suggestion; the same claim present on the CV → no recommendation; `GET` on a nonexistent skill → 404; and `/openapi.json`/`/docs` listing both new paths. The upsert behavior and the read-only guarantee on `GET .../cv-status` were both mutation-checked — breaking the upsert into create-only failed the update test, and making the `GET` route write anything immediately hit the real `(user_id, skill_id)` unique constraint as an `IntegrityError`.
- **Live check (2026-09-29):** the same server pattern was walked through the exact flow requested: claim a skill, attempt `VERIFIED` with no evidence → `409`, add evidence, link it, set `VERIFIED` → `200` with `status: "verified"`. A duplicate claim also returned `409` mid-flow. `/docs`/`/openapi.json` both returned 200 and listed the new paths. The one user, skill, user-skill, evidence, and evidence-link row created were all deleted afterward (in FK-safe order) and every id sequence reset, leaving `career_ai` exactly as found (every table checked back at 0 rows).
- Full test suite: `185 passed` (`test_health.py` 1, `test_profile_models.py` 3, `test_user_skill.py` 3, `test_job_description.py` 1, `test_job_requirement.py` 2, `test_comparison_result.py` 3, `test_verification_service.py` 11, `test_skill_service.py` 28, `test_comparison_service.py` 26, `test_skills_api.py` 19, `test_requirement_service.py` 16, `test_user_service.py` 4, `test_me_api.py` 2, `test_job_descriptions_api.py` 14, `test_user_skills_api.py` 15, `test_evidence_api.py` 8, `test_cv_skill_presence.py` 5, `test_cv_service.py` 15, `test_skills_cv_api.py` 9).
- **Live check (2026-09-29, cv-presence/cv-status):** the real server was walked through the exact flow requested: `PATCH .../cv-presence {"present": true}` on a fresh skill → the "listed without verified evidence" warning via `GET .../cv-status`; `PATCH .../cv-presence {"present": false}` → `GET` confirming it flipped to `not_present`/`None`; `PATCH` on a nonexistent skill → 404. `/docs`/`/openapi.json` both returned 200 and listed both new paths. The one user, skill, and CV-presence row created were deleted afterward and every affected id sequence reset, leaving `career_ai` exactly as found (every table checked back at 0 rows).
- **Live check (2026-09-27):** `uvicorn app.main:app` was run against the live local Postgres; `GET /me` called twice returned `{"id": 1, "email": "me@career-ai.local", "full_name": null}` both times (same id); `/docs` and `/openapi.json` (listing `/me`) both returned 200. The one row it created was then deleted and the `users_id_seq` reset, leaving `career_ai` exactly as found (all tables empty).
- **Live check (2026-09-28):** the same server was walked through the full job-description flow: `GET /me` bootstrapped the user; `POST /job-descriptions` created a row; `GET` returned it with empty requirements; `POST .../extract` with the **default** stub extractor returned `{"accepted": [], "rejected": []}`; `POST .../compare` on zero requirements returned `[]`; `GET .../gaps` returned `[]`; `GET /job-descriptions/999999` returned `404` naming only the id. `/openapi.json` listed all five new paths and `/docs` returned 200. The one user row and one job description row created were then deleted and both id sequences reset, leaving `career_ai` exactly as found (every table checked back at 0 rows).

---

## 9. Environment-Specific Notes

- The local `.venv` was created with **Python 3.14.2**, but `pyproject.toml` requires `>=3.12,<3.13`. This mismatch hasn't caused problems in practice (tests and migrations run fine), but it's still worth recreating the venv with 3.12 at some point for strict reproducibility.
- **The project uses `pg8000` as its PostgreSQL driver — `psycopg2` is not a dependency at all anymore (switched 2026-09-29).** `DATABASE_URL` uses the scheme `postgresql+pg8000://...` (both `.env` and `.env.example` updated; `backend/requirements.txt` lists `pg8000`, not `psycopg2-binary`). Neither `database.py` nor `alembic/env.py` names a driver directly — both just read `DATABASE_URL` and hand it to SQLAlchemy — so this swap touched no application code, only the connection string and the installed dependency.
- **Why the switch happened, and why it's permanent, not a workaround:** on 2026-09-23 `psycopg2` was working fine on this machine. On 2026-09-28–29 it started failing with `ImportError: DLL load failed while importing _psycopg: An Application Control policy has blocked this file` — reproduced three times in a row, not a fluke. The Windows `Microsoft-Windows-CodeIntegrity/Operational` event log confirmed the exact cause: **Windows Smart App Control** (`VerifiedAndReputablePolicyState = 1`, enforced) blocking `psycopg2`'s compiled native extension (`_psycopg.cp314-win_amd64.pyd`) for not meeting its signing/reputation requirements. Smart App Control gives end users **no per-file exception mechanism** — the only Windows-side fix is to turn it off entirely, which is a one-way action (can't be turned back on without reinstalling Windows). Rather than take that trade-off, the project switched to `pg8000`, a pure-Python driver with no compiled extension — there's nothing left for an Application Control policy to block, on this machine or any other. This was verified against the live database (`alembic check`, full `pytest`, and a live `uvicorn` run doing a real `POST`/`GET` round trip) after the switch.
- If a similar Application-Control-style block ever appears again for some *other* compiled dependency, the same reasoning applies: prefer a pure-Python alternative over weakening a Windows security feature, when one exists.
- The real `.env` file exists and is gitignored. Do not commit it.

---

## 10. What to Build Next

### Immediate next steps (Phase 1 — Backend Foundation)

Continue building the backend incrementally. Each step should be small, tested, and explained.

1. **Create the remaining core domain models** in `backend/app/db/models/`:
   - ~~`User`~~ ✅ done 2026-09-23
   - ~~`Evidence`~~ ✅ done 2026-09-23
   - ~~`Project`~~ ✅ done 2026-09-23
   - ~~`WorkExperience`~~ ✅ done 2026-09-23
   - ~~`Education`~~ ✅ done 2026-09-23
   - ~~`UserSkill`~~ ✅ done 2026-09-23 (`app/db/models/user_skill.py`; association-object pattern for User↔Skill with a `status`/`notes` payload, `UserSkillEvidence` as a plain composite-PK join table to `Evidence`, `(user_id, skill_id)` unique constraint, defaults to `PROVISIONAL`)
   - ~~`JobDescription`~~ ✅ done 2026-09-23 (`app/db/models/job_description.py`; raw-text capture only — `title`/`company`/`source_url` are optional user-supplied metadata, no AI extraction yet. Does **not** yet reference `JobRequirement`, which is a separate not-yet-started task)
   - ~~`JobRequirement`~~ ✅ done 2026-09-25 (`app/db/models/job_requirement.py`; FK to `JobDescription`, nullable FK to `Skill` so unknown technologies stay unmapped instead of inventing skills; `requirement_text` verbatim + `is_required` flag; no verification status — that belongs to `ComparisonResult`)
   - ~~`ComparisonResult`~~ ✅ done 2026-09-25 (`app/db/models/comparison_result.py` + `ComparisonResultEvidence` join table; append-only snapshots (no unique constraint on `job_requirement_id`), nullable `user_skill_id` (null = no claim exists), `knowledge_status` has no default so the future service must decide it explicitly, evidence cited via join table; `cv_status` intentionally deferred until `CVSkillPresence` exists)
   - ~~`SkillGap`~~ ✅ done 2026-09-26 **as a derived query, not a model/table** — `comparison_service.skill_gaps` (latest `ComparisonResult` per requirement with status ≠ `VERIFIED`), see §7 and `ARCHITECTURE.md` §4. No `SkillGap` model or migration exists or is planned; a table could be added later only for gap-specific state (priority/dismissed/notes).
   - ~~`LearningResource`~~ ✅ done 2026-10-01 — user-curated links per skill and mode, plus derived YouTube search links (see "Learning resources" in §7). Still pending: showing them for gap skills on the Dashboard / Job Descriptions pages.
   - `LearningPlan` — **deliberately not a table** (2026-10-01): the Dashboard's derived "Skills to learn" ranking serves as the plan; see `ARCHITECTURE.md` §4.
   - ~~`LearningProgress`~~ ✅ done 2026-10-01 — see "Learning progress" in §7.
   - ~~`CVSkillPresence`~~ ✅ done 2026-09-29 (`app/db/models/cv_skill_presence.py`; `(user_id, skill_id)` unique constraint, one evolving row like `UserSkill` rather than an append-only history like `ComparisonResult`; `present: Boolean` has no default — the caller must always state it explicitly; **deliberately independent** of `UserSkill`/`Evidence`/`ComparisonResult` — no FK to any of them, so a skill can be `VERIFIED` and not on the CV, or `NOT_VERIFIED` and on the CV, with no conflict — verified with real coexisting rows in `tests/test_cv_skill_presence.py`). The combined "knowledge + CV" view is now ✅ done too, at the service level — see `cv_service.py` in §7. CV presence can now be **set and read over HTTP** too (`PATCH`/`GET /skills/{id}/cv-presence`/`cv-status`, see §7). Still pending: a list-all-my-cv-statuses endpoint (only a single-skill read exists so far), and `DELETE` if ever needed.

   Reference these concepts from `ARCHITECTURE.md` and `PROJECT_RULES.md`. Suggested next sub-batch: `UserSkill` alone (it's the piece that finally connects `Skill` to `User`/`Evidence` and lets verification-status rules become testable), since everything from `JobRequirement` onward depends on it existing.

2. **Generate Alembic migrations** for each new model or coherent group of models. (Convention established: one migration per model, or per tightly-coupled sibling group — see the `projects_work_experiences_educations` migration.)

3. **Create Pydantic schemas** in `backend/app/core/models.py` for request/response validation. (Partially done 2026-09-25: `SkillCreate`, `AliasCreate`, `SkillResponse`. Schemas for every other domain are still pending.)

4. **Create domain services** in `backend/app/core/services/`:
   - ~~`verification_service.py`~~ ✅ done 2026-09-25 — `link_evidence` + `set_status` (see §7). Still pending: HTTP endpoints that call it, and any `unlink_evidence`.
   - ~~`skill_service.py`~~ ✅ partially done 2026-09-25 — canonical skill lookup (`resolve_skill`) + safe creation (`create_skill`, `add_alias`) + read helpers (`list_skills`, `get_skill`), see §7. HTTP endpoints for these now exist (see item 5). Still pending: skill/alias rename/deletion.
   - ~~`comparison_service.py`~~ ✅ done 2026-09-25 — `compare_job_description`; read side added 2026-09-26 — `latest_results` + `skill_gaps` (see §7). Still pending: HTTP endpoints. `comparison_service` itself does **not** read `CVSkillPresence` — that combined view is `cv_service.py` instead, kept as its own module (see item below), not folded into `comparison_service`.
   - ~~`requirement_service.py`~~ ✅ done 2026-09-26 **at the service level**, endpoint added 2026-09-28 (see §7) — `extract_requirements` validates an untrusted extractor's proposals (grounding check, dedup, skill mapping only via `resolve_skill`) and stores `JobRequirement` rows, unchanged by which extractor is plugged in. The **real LLM provider implementation + prompt** is now ✅ done too, 2026-09-29 — `app/ai/providers/claude_extractor.py`, wired in automatically only when `ANTHROPIC_API_KEY` is set (see the dedicated section below). **Not yet live-tested against the real API — no key exists in this environment on purpose; see that section for exactly what was and wasn't verified.** Still pending: any **re-extraction workflow** (a re-run is currently refused, regardless of extractor).
   - ~~`cv_service.py`~~ ✅ done 2026-09-29 — `combined_status` + `combined_status_for_all` (see §7). Read-only; both an HTTP endpoint (`GET .../cv-status`) and a way to write a `CVSkillPresence` (`PATCH .../cv-presence`) now exist — see the "Skills API" section in §7. `combined_status_for_all` still has no endpoint of its own (only the single-skill read is wired up).
   - `learning_service.py` — learning plans and progress.

5. **Create REST API endpoints** in `backend/app/api/`:
   - ~~`/skills/*`~~ ✅ partially done 2026-09-25 — `POST /skills`, `GET /skills`, `GET /skills/resolve`, `POST /skills/{id}/aliases` (see §7). Not done: `GET /skills/{id}`, rename, delete.
   - ~~`GET /me`~~ ✅ done 2026-09-27 — proof endpoint for the single-hardcoded-user bootstrap (see §7). **Every future user-scoped endpoint below can use `user: User = Depends(get_current_user)` instead of taking a `user_id` — no endpoint should ever take one as a parameter.**
   - `/experience/*`
   - `/projects/*`
   - ~~`/job-descriptions/*`~~ ✅ done 2026-09-28 — `POST ""`, `GET "/{id}"`, `POST "/{id}/extract"`, `POST "/{id}/compare"`, `GET "/{id}/gaps"` (see §7). Uses `Depends(get_current_user)`, not a `user_id` parameter, exactly as planned. Not done: `DELETE`/update, and a dedicated `/comparisons/*` (comparing and reading gaps currently live under `/job-descriptions/{id}/...` since that's the natural scope).
   - ~~`/user-skills/*`~~ ✅ done 2026-09-29 — claim, list, link evidence, status update (see §7). Not done: `DELETE`/update, unlinking evidence.
   - ~~`/evidence/*`~~ ✅ done 2026-09-29 — create, list (see §7). Not done: `DELETE`/update, and `GET /evidence/{id}`.
   - `/learning/*`

6. **Implement verification rules** (partially done — `UserSkill` rules only):
   - Only `VERIFIED` evidence can be used for factual claims. — **not done** (applies to comparison/AI layers, not built yet).
   - ~~`PARTIAL` and `PROVISIONAL` cannot be auto-upgraded.~~ ✅ done for `UserSkill`: linking evidence never changes status; promotion only via explicit `set_status`.
   - ~~Evidence traceability: every `VERIFIED` skill links to evidence records.~~ ✅ done for `UserSkill`: `set_status` refuses `VERIFIED`/`PARTIAL` with zero linked evidence. (Enforced by the service convention, not by a DB constraint; no unlink path exists yet.)

7. **Implement canonical skill taxonomy** (partially done):
   - ~~Store canonical names and aliases.~~ ✅ models exist, and `create_skill`/`add_alias` add them safely (whole-namespace uniqueness enforced in the service, not the DB).
   - ~~Distinguish exact matches from related technologies.~~ ✅ done: exact-match-only resolution; related technologies never resolve to each other. (Explicit related-skill/parent-child relationships are not modeled.)
   - ~~Backend validates final skill mapping.~~ ✅ done at the service level: `resolve_skill` is the single deterministic mapping function and `requirement_service.extract_requirements` is now its caller — it is the only way `JobRequirement.skill_id` is populated from extraction, and the extractor (LLM) can never create skills or pick ids. (Exercised only with a fake extractor; no real LLM exists yet.)

8. **Add tests** for:
   - Health endpoint (already done).
   - Verification rules (done for `verification_service`: `tests/test_verification_service.py`).
   - Skill CRUD endpoints. — done for the four skills endpoints that exist (`tests/test_skills_api.py`); no update/delete endpoints exist to test.
   - Canonical skill matching. — done for `skill_service` (`tests/test_skill_service.py`).

### Later phases (do not start yet)

- **Phase 2 — Frontend:** Next.js + TypeScript + Tailwind CSS, connect to backend APIs.
- **Phase 3 — Job Analysis:** paste job description, extract requirements, normalize to canonical skills, deterministic comparison.
- **Phase 4 — AI Integration:** LLM provider, structured outputs, resource recommendations, interview question generation.
- **Phase 5 — RAG / pgvector:** embeddings, semantic search, grounded knowledge retrieval.

---

## 11. Important Conventions for the Next Developer

- **Do not skip the foundation documents.** Read `PROJECT_RULES.md`, `ARCHITECTURE.md`, and `FOLDER_STRUCTURE.md` before making changes.
- **Do not invent user skills, experience, or proficiency.** The AI must only use stored verified data.
- **Do not let the LLM decide verification status.** That belongs to backend business rules.
- **Keep the backend simple:** `API → Service → SQLAlchemy → PostgreSQL`.
- **Avoid generic repositories** unless a concrete need arises.
- **Avoid unnecessary dependencies.** Prefer the standard stack.
- **Write tests for important verification rules.**
- **Build incrementally** and explain each step.
- **Never commit `.env` or `.venv`.**

---

## 12. Commands to Run the Project

From inside `backend/`:

```bash
# Create virtual environment (use Python 3.12)
python3.12 -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Install dependencies
pip install -r requirements-dev.txt

# Copy environment template and fill in real values
cp .env.example .env

# Start the server
uvicorn app.main:app --reload

# Run tests
pytest
```

---

## 13. Final Note

The project is intentionally small right now. The foundation is solid, the rules are clear, and the architecture is designed to grow. The next developer should continue **backend-first**, **incrementally**, and **without violating the anti-hallucination contract**.

---

## Appendix: Prompt for the Next AI

Paste this at the top of every new conversation when continuing this project:

```text
I am building the Career AI project as a learning exercise. I am new to Python backend development.

Please follow these instructions while working on the code:

1. Explain every concept, file, and code change in simple, beginner-friendly language.
2. Use analogies and step-by-step reasoning whenever possible.
3. Do not skip explanations or assume I already understand advanced topics.
4. Before implementing, briefly explain your plan and why you chose that approach.
5. After implementing, explain what changed, how it works, and how it connects to the previous code.
6. Keep the architecture simple: API → Service → SQLAlchemy → PostgreSQL.
7. Avoid premature abstractions, generic repositories, and unnecessary dependencies.
8. Build incrementally. Do not generate large amounts of code at once.
9. Wait for my explicit approval before moving to the next step or milestone.
10. Always respect the anti-hallucination rules: the database is the source of truth, the LLM is only an assistant, and verified evidence is required for VERIFIED status.

Refer to HANDOFF.md, PROJECT_RULES.md, ARCHITECTURE.md, and FOLDER_STRUCTURE.md for project context.
```


## Update 2026-12-15: per-account skills and remembered devices

- `skills.user_id` (NOT NULL, FK) with `UNIQUE(user_id, name)`; the global unique name is gone. Every skill service function takes the `user`; `get_skill` returns None for another user's skill (routes answer 404). `SkillSharedError` was removed. Any older text above that calls skills a "shared taxonomy" is out of date.
- Migration `a9c4d7e2b315` clones shared skills (and aliases) per owner, re-points user_skills, cv_skill_presences, learning_progress, learning_resources, job_requirements, dismissed_requirements; unused skills go to the oldest user. Runs automatically on deploy.
- `login_devices` (migration `b7e1f3a9c204`): hashed token per remembered device, cookie `career_ai_device` (HttpOnly, 365 days, max 10 per user). `auth_service.log_in(..., device_token)` lets a known device through a locked address; password change/reset ends all devices.
- Known/accepted: sign-up still reveals whether an email exists.
- Tests use `tests/helpers.default_user(db)` for service-level skill calls.
