"""Slows password guessing without letting a stranger lock the real owner out.

Wrong passwords are counted per (email, client address), not per account. After
MAX_FAILED_LOGINS wrong tries from one address, that address is refused for LOCK_MINUTES;
the owner, logging in from somewhere else, is unaffected. Unknown emails are counted the
same way as real ones, so the reply never shows which emails have an account.

Kept in memory (no schema change): a restart forgets the counts, which only gives a guesser
a fresh start, and every entry expires on its own. The table is capped so a flood of made-up
emails can't use up memory.

Limit: the address is the one the server sees. Behind a proxy that hides visitors' addresses
(everyone shows as the proxy), all visitors share one key, so a stranger could lock that
shared key. Proxy headers are deliberately NOT trusted here: a guesser could invent them.
Instead, a browser the owner has logged in from before carries a "remembered device" cookie
(LoginDevice) and may still log in with the right password during a lock (auth_service.log_in).
"""

import threading
from datetime import datetime, timedelta, timezone

from app.core.exceptions import AccountLockedError

MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 5
_FORGET_AFTER = timedelta(minutes=30)  # a count nobody has added to in this long is dropped
_MAX_ENTRIES = 10_000

_lock = threading.Lock()
_entries: dict[tuple[str, str], dict] = {}  # key -> {"count", "last", "locked_until"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _prune(now: datetime) -> None:
    for key in [k for k, e in _entries.items() if _stale(e, now)]:
        del _entries[key]
    while len(_entries) > _MAX_ENTRIES:  # still too many: drop the oldest
        del _entries[min(_entries, key=lambda k: _entries[k]["last"])]


def _stale(entry: dict, now: datetime) -> bool:
    locked = entry["locked_until"]
    return (locked is None or locked <= now) and now - entry["last"] > _FORGET_AFTER


def is_locked(email: str, client: str) -> bool:
    now = _now()
    with _lock:
        entry = _entries.get((email, client))
        return bool(entry and entry["locked_until"] and entry["locked_until"] > now)


def check(email: str, client: str) -> None:
    """Raises AccountLockedError while this email is locked for this address."""
    if is_locked(email, client):
        raise AccountLockedError(LOCK_MINUTES)


def record_failure(email: str, client: str) -> None:
    now = _now()
    with _lock:
        entry = _entries.setdefault((email, client), {"count": 0, "last": now, "locked_until": None})
        entry["count"] += 1
        entry["last"] = now
        if entry["count"] >= MAX_FAILED_LOGINS:
            entry["count"] = 0
            entry["locked_until"] = now + timedelta(minutes=LOCK_MINUTES)
        if len(_entries) > _MAX_ENTRIES:
            _prune(now)


def record_success(email: str, client: str) -> None:
    with _lock:
        _entries.pop((email, client), None)


def forget_email(email: str) -> None:
    """A password reset proves the owner: clear every address's lock for this email."""
    with _lock:
        for key in [k for k in _entries if k[0] == email]:
            del _entries[key]


def reset() -> None:  # for tests
    with _lock:
        _entries.clear()
