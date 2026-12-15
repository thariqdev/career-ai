"""Maps domain errors (plain Python, raised by services) to HTTP responses.

Registered once on the app in main.py, so routes never need try/except for DomainError.
The body matches FastAPI's own error shape: {"detail": "<message>"}.
"""

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError

from app.core.exceptions import (
    AccountLockedError,
    AliasNotFoundError,
    EmailTakenError,
    InvalidEmailError,
    InvalidResetLinkError,
    WrongCurrentPasswordError,
    InvalidCredentialsError,
    SkillSharedError,
    TooEasyPasswordError,
    WeakPasswordError,
    AmbiguousSkillMatchError,
    AppNotEmptyError,
    ApplicationDateError,
    ClaimInUseError,
    CVFileTooLargeError,
    NoCVTextError,
    UnsupportedCVFileError,
    DomainError,
    DismissalNotFoundError,
    DuplicateJobDescriptionError,
    DuplicateLearningResourceError,
    DuplicateProfileRecordError,
    ImplausibleDateError,
    SamePasswordError,
    EmptyJobDescriptionError,
    EmptyQuestionError,
    NotACatalogueSkillError,
    EmptyProfileFieldError,
    EmptyResourceTitleError,
    EmptySkillTextError,
    EvidenceAlreadyLinkedError,
    EvidenceInUseError,
    EvidenceNotLinkedError,
    EvidenceOwnershipError,
    ImportFileError,
    InsufficientEvidenceError,
    InvalidDateRangeError,
    InvalidResourceUrlError,
    LastEvidenceError,
    ProfileRecordInUseError,
    RequirementsAlreadyExistError,
    SkillInUseError,
    SkillMergeConflictError,
    SkillMergeIntoItselfError,
    SkillNameCollisionError,
    TooManyEvidenceSourcesError,
)

_STATUS_BY_ERROR: dict[type[DomainError], int] = {
    EmptySkillTextError: 422,
    EmptyResourceTitleError: 422,
    InvalidResourceUrlError: 422,
    DuplicateLearningResourceError: 409,
    AliasNotFoundError: 404,
    ImportFileError: 422,
    AppNotEmptyError: 409,
    ApplicationDateError: 422,
    DismissalNotFoundError: 404,
    DuplicateJobDescriptionError: 409,
    EmptyQuestionError: 422,
    EmptyJobDescriptionError: 422,
    NotACatalogueSkillError: 404,
    SkillInUseError: 409,
    SkillMergeIntoItselfError: 422,
    SkillMergeConflictError: 409,
    EmptyProfileFieldError: 422,
    InvalidDateRangeError: 422,
    ProfileRecordInUseError: 409,
    EvidenceNotLinkedError: 404,
    LastEvidenceError: 409,
    EvidenceInUseError: 409,
    ClaimInUseError: 409,
    TooManyEvidenceSourcesError: 422,
    UnsupportedCVFileError: 415,
    CVFileTooLargeError: 413,
    NoCVTextError: 422,
    SkillNameCollisionError: 409,
    AmbiguousSkillMatchError: 409,
    EvidenceOwnershipError: 409,
    EvidenceAlreadyLinkedError: 409,
    InsufficientEvidenceError: 409,
    RequirementsAlreadyExistError: 409,
    InvalidCredentialsError: 401,
    EmailTakenError: 409,
    InvalidEmailError: 422,
    InvalidResetLinkError: 400,
    WrongCurrentPasswordError: 422,
    WeakPasswordError: 422,
    TooEasyPasswordError: 422,
    SamePasswordError: 422,
    ImplausibleDateError: 422,
    DuplicateProfileRecordError: 409,
    AccountLockedError: 429,
    SkillSharedError: 409,
}
_DEFAULT_STATUS = 400  # any other DomainError subclass


def _status_for(error: DomainError) -> int:
    # Walk the class hierarchy so a future subclass of a mapped error inherits its status.
    for error_class in type(error).__mro__:
        if error_class in _STATUS_BY_ERROR:
            return _STATUS_BY_ERROR[error_class]
    return _DEFAULT_STATUS


async def domain_error_handler(request: Request, error: DomainError) -> JSONResponse:
    return JSONResponse(status_code=_status_for(error), content={"detail": str(error)})


# --- bad values the database itself refuses ---------------------------------------------
# A number too big for a database integer (a made-up id like 3000000000) or a NUL character
# in text makes PostgreSQL refuse the statement. That is the caller's mistake, not a server
# fault, so it is a 422 instead of a 500. Matched by PostgreSQL's own error codes; anything
# else is re-raised and stays a 500.

_POSTGRES_CODE_MESSAGES = {
    "22003": "A number in your request is too large.",  # numeric_value_out_of_range
    "22021": "Text can't contain null (0x00) characters.",  # character_not_in_repertoire
}


def _postgres_code(error: DBAPIError) -> str | None:
    details = error.orig.args[0] if getattr(error.orig, "args", None) else None
    return details.get("C") if isinstance(details, dict) else None  # pg8000: a dict of fields


async def database_value_error_handler(request: Request, error: DBAPIError) -> JSONResponse:
    message = _POSTGRES_CODE_MESSAGES.get(_postgres_code(error) or "")
    if message is None:
        raise error
    return JSONResponse(status_code=422, content={"detail": message})


async def overflow_error_handler(request: Request, error: OverflowError) -> JSONResponse:
    # SQLite (used by the tests) raises this one for an id past 64 bits.
    if "too large" not in str(error).lower():
        raise error
    return JSONResponse(status_code=422, content={"detail": _POSTGRES_CODE_MESSAGES["22003"]})
