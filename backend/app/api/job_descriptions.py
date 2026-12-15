"""Job-descriptions endpoints: create, read, extract requirements, compare, read gaps.

Routes stay thin: they call requirement_service/comparison_service, which are unchanged
by this file, and commit after a successful write (services flush but never commit).
Domain errors (e.g. RequirementsAlreadyExistError) are never caught here — they flow to
the app-wide handler in errors.py, already mapped to HTTP statuses.

Ownership check (404, never 403): whether a job description exists AND belongs to the
current user is checked once per route, via _get_owned_job_description. A wrong owner
and a missing id return the exact same 404, so a caller can never use the response to
learn whether some other user's job description id exists. This is an HTTP-layer
concern about what a response may reveal, not a domain rule, so it lives here rather
than in a service — requirement_service and comparison_service take a JobDescription
object already, so they never need to know about ownership at all.

Every route resolves user: User = Depends(get_current_user); no route or schema here
takes a user_id.
"""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.client import RequirementExtractor
from app.core.models import (
    ApplicationUpdate,
    JobMatchResponse,
    ComparisonResultResponse,
    ExtractionResponse,
    ExtractorInfo,
    GapResponse,
    JobGapsResponse,
    InterviewPrepItemResponse,
    InterviewPrepResponse,
    JobDescriptionCreate,
    JobDescriptionListItemResponse,
    JobDescriptionResponse,
    RejectedRequirementResponse,
    SkillResponse,
    SkillSuggestionResponse,
)
from app.core.services import (
    application_service,
    comparison_service,
    interview_prep_service,
    job_description_service,
    match_service,
    requirement_service,
    suggestion_service,
)
from app.db.models import JobDescription, JobRequirement, Skill, User
from app.dependencies import (
    active_extractor_is_paid,
    active_extractor_name,
    get_current_user,
    get_db,
    get_requirement_extractor,
    ollama_model,
)

router = APIRouter(prefix="/job-descriptions", tags=["job-descriptions"])


def _get_owned_job_description(db: Session, job_description_id: int, user: User) -> JobDescription:
    """Load a job description the current user owns, or raise 404 (never 403)."""
    job_description = db.get(JobDescription, job_description_id)
    if job_description is None or job_description.user_id != user.id:
        raise HTTPException(status_code=404, detail=f"Job description {job_description_id} not found.")
    return job_description


@router.post("", response_model=JobDescriptionResponse, status_code=201)
def create_job_description(
    payload: JobDescriptionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobDescription:
    # 409 if you already added the same posting text (see job_description_service).
    job_description = job_description_service.create_job_description(
        db,
        user,
        raw_text=payload.raw_text,
        title=payload.title,
        company=payload.company,
        source_url=payload.source_url,
    )
    db.commit()
    return job_description


@router.get("", response_model=list[JobDescriptionListItemResponse])
def list_job_descriptions(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[JobDescriptionListItemResponse]:
    """Your jobs, newest first, each with its current match (so the list can show and
    filter by it without one request per job)."""
    # Read-only: no commit needed beyond what get_current_user already did.
    # id.desc() breaks ties when created_at is identical (e.g. two inserts within the
    # same clock tick — SQLite's CURRENT_TIMESTAMP only has second resolution), so
    # "most recent first" stays deterministic even then.
    jobs = db.scalars(
        select(JobDescription)
        .where(JobDescription.user_id == user.id)
        .order_by(JobDescription.created_at.desc(), JobDescription.id.desc())
    )
    items = []
    context = match_service.match_context(db, user)  # shared by every job (stage 102)
    for job in jobs:
        match = match_service.job_match(db, user, job, context)
        comparable = match.has_cv and match.total > 0
        items.append(
            JobDescriptionListItemResponse(
                **JobDescriptionResponse.model_validate(job).model_dump(),
                match_percent=match.percent if comparable else None,
                match_total=match.total,
            )
        )
    return items


# Declared before "/{job_description_id}" so "gaps" is never parsed as an id.
@router.get("/gaps", response_model=list[JobGapsResponse])
def read_all_gaps(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[JobGapsResponse]:
    """Every job's gaps in ONE request (newest job first), so the dashboard doesn't make one
    call per job. Same answers as GET /job-descriptions/{id}/gaps; read-only."""
    jobs = db.scalars(
        select(JobDescription)
        .where(JobDescription.user_id == user.id)
        .order_by(JobDescription.created_at.desc(), JobDescription.id.desc())
    )
    context = match_service.match_context(db, user)  # read once, shared by every job
    return [
        JobGapsResponse(
            job_description_id=job.id,
            gaps=[GapResponse.from_gap(g) for g in interview_prep_service.job_gaps(db, user, job, context)],
        )
        for job in jobs
    ]


# Declared before "/{job_description_id}" so "extractor" is never parsed as an id.
@router.get("/extractor", response_model=ExtractorInfo)
def read_extractor_info() -> ExtractorInfo:
    """Which requirement reader is active, so the UI can warn before a paid call."""
    name = active_extractor_name()
    return ExtractorInfo(
        name=name, paid=active_extractor_is_paid(), model=ollama_model() if name == "ollama" else None
    )


@router.get("/{job_description_id}", response_model=JobDescriptionResponse)
def read_job_description(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobDescription:
    return _get_owned_job_description(db, job_description_id, user)


@router.delete("/{job_description_id}", status_code=204)
def delete_job_description(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    # Removes the job with its own requirements and comparison history; nothing else
    # (skills, claims, evidence, CV marks) is touched. See job_description_service.
    job_description = _get_owned_job_description(db, job_description_id, user)
    job_description_service.delete_job_description(db, job_description)
    db.commit()
    return Response(status_code=204)


@router.patch("/{job_description_id}/application", response_model=JobDescriptionResponse)
def update_application(
    job_description_id: int,
    payload: ApplicationUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobDescription:
    """Your application status, applied-on date and note. 422 for an impossible date."""
    job_description = _get_owned_job_description(db, job_description_id, user)
    application_service.update_application(db, job_description, payload.model_dump(exclude_unset=True))
    db.commit()
    return job_description


@router.delete("/{job_description_id}/requirements/{requirement_id}", status_code=204)
def delete_requirement(
    job_description_id: int,
    requirement_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    # Removes one requirement with its own comparison results, and notes its skill as
    # "not for this job"; the job's other requirements, and everything outside the job,
    # are untouched.
    job_description = _get_owned_job_description(db, job_description_id, user)
    requirement = db.get(JobRequirement, requirement_id)
    if requirement is None or requirement.job_description_id != job_description.id:
        raise HTTPException(status_code=404, detail=f"Requirement {requirement_id} not found.")
    job_description_service.delete_requirement(db, requirement)
    db.commit()
    return Response(status_code=204)


@router.get("/{job_description_id}/match", response_model=JobMatchResponse)
def read_match(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobMatchResponse:
    """How much of this job you have: proven, on your CV, missing. Read-only, always current."""
    job_description = _get_owned_job_description(db, job_description_id, user)
    return JobMatchResponse.from_match(match_service.job_match(db, user, job_description))


@router.get("/{job_description_id}/suggestions", response_model=list[SkillSuggestionResponse])
def list_suggestions(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SkillSuggestionResponse]:
    """Common skills this posting mentions that you haven't saved yet. Read-only, never adds."""
    job_description = _get_owned_job_description(db, job_description_id, user)
    return [
        SkillSuggestionResponse.from_suggestion(s)
        for s in suggestion_service.suggest(db, user, job_description.raw_text)
    ]


@router.get("/{job_description_id}/dismissed", response_model=list[SkillResponse])
def list_dismissed(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Skill]:
    """Skills removed from this job; re-reading the posting skips them. Read-only."""
    job_description = _get_owned_job_description(db, job_description_id, user)
    return job_description_service.dismissed_skills(db, job_description)


@router.delete("/{job_description_id}/dismissed/{skill_id}", status_code=204)
def allow_again(
    job_description_id: int,
    skill_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    # Deletes only the note (404 if there's none); a later "Look for new skills" may then
    # find the skill again. Nothing is re-added here.
    job_description = _get_owned_job_description(db, job_description_id, user)
    job_description_service.allow_again(db, job_description, skill_id)
    db.commit()
    return Response(status_code=204)


@router.post("/{job_description_id}/extract", response_model=ExtractionResponse)
def extract_requirements(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    extractor: RequirementExtractor = Depends(get_requirement_extractor),
) -> ExtractionResponse:
    job_description = _get_owned_job_description(db, job_description_id, user)
    outcome = requirement_service.extract_requirements(db, job_description, extractor)
    db.commit()
    return _extraction_response(outcome, extractor)


@router.post("/{job_description_id}/extract-new", response_model=ExtractionResponse)
def extract_new_requirements(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    extractor: RequirementExtractor = Depends(get_requirement_extractor),
) -> ExtractionResponse:
    # "Look again": adds only requirements this job doesn't already have, and links an
    # existing skill-less requirement to a skill saved since (requirement_service).
    job_description = _get_owned_job_description(db, job_description_id, user)
    outcome = requirement_service.extract_new_requirements(db, job_description, extractor)
    db.commit()
    return _extraction_response(outcome, extractor)


def _extraction_response(
    outcome: requirement_service.ExtractionOutcome, extractor: RequirementExtractor
) -> ExtractionResponse:
    return ExtractionResponse(
        accepted=outcome.accepted,
        rejected=[RejectedRequirementResponse.from_rejection(r) for r in outcome.rejected],
        linked=outcome.linked,
        # Only the combined Ollama reader sets a note (when it had to fall back).
        note=getattr(extractor, "note", None),
    )


@router.post("/{job_description_id}/compare", response_model=list[ComparisonResultResponse])
def compare_job_description(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list:
    job_description = _get_owned_job_description(db, job_description_id, user)
    results = comparison_service.compare_job_description(db, job_description)
    db.commit()
    return results


@router.get("/{job_description_id}/results", response_model=list[ComparisonResultResponse])
def read_latest_results(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list:
    # Read-only: the latest result per requirement, INCLUDING verified ones (gaps leaves
    # those out). A requirement never compared has no result and is simply absent.
    # Older results stay stored; comparisons append, they never overwrite.
    job_description = _get_owned_job_description(db, job_description_id, user)
    return comparison_service.latest_results(db, job_description)


@router.get("/{job_description_id}/interview-prep", response_model=InterviewPrepResponse)
def read_interview_prep(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewPrepResponse:
    # Read-only. Fixed templates filled only with the user's own data (see
    # interview_prep_service); uses current claims, not the last comparison snapshot.
    job_description = _get_owned_job_description(db, job_description_id, user)
    items = interview_prep_service.interview_prep(db, user, job_description)
    return InterviewPrepResponse(
        job_description_id=job_description.id,
        title=job_description.title,
        company=job_description.company,
        items=[InterviewPrepItemResponse.from_item(item) for item in items],
    )


@router.get("/{job_description_id}/gaps", response_model=list[GapResponse])
def read_skill_gaps(
    job_description_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[GapResponse]:
    # Read-only: no commit. skill_gaps only reads (see comparison_service), and
    # get_current_user already committed the one write this request could ever need
    # (creating the bootstrap user, if it didn't already exist).
    job_description = _get_owned_job_description(db, job_description_id, user)
    gaps = interview_prep_service.job_gaps(db, user, job_description)  # live (stage 89)
    return [GapResponse.from_gap(gap) for gap in gaps]
