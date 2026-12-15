from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.db.models.enums import ApplicationStatus, EvidenceType, LearningMode, VerificationStatus


class HealthResponse(BaseModel):
    status: str


# Request/response schemas enforce shape and types only. Business rules (blank text,
# collisions, ambiguity) belong to the domain services, which raise DomainErrors.


class SkillCreate(BaseModel):
    name: str = Field(max_length=200)
    category: str | None = Field(default=None, max_length=100)


class CatalogueSkillCreate(BaseModel):
    name: str


class CatalogueSkillAdded(BaseModel):
    """POST /skills/from-catalogue: the skill, and whether it was just created."""

    skill: "SkillResponse"
    created: bool


class SkillUpdate(BaseModel):
    # PATCH: read with model_dump(exclude_unset=True), so an omitted field is kept.
    name: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=100)


class AliasCreate(BaseModel):
    alias: str = Field(max_length=200)


class SkillResponse(BaseModel):
    """Public shape of a Skill; `aliases` are the alias TEXT values only."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str | None
    aliases: list[str]

    @field_validator("aliases", mode="before")
    @classmethod
    def _alias_text_only(cls, value: Any) -> Any:
        # When built from the ORM, `aliases` is a list of SkillAlias objects.
        return [getattr(item, "alias", item) for item in value]


class UserResponse(BaseModel):
    """Public shape of the (single, hardcoded) User."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str | None


class JobDescriptionCreate(BaseModel):
    raw_text: str = Field(max_length=100000)
    title: str | None = Field(default=None, max_length=300)
    company: str | None = Field(default=None, max_length=300)
    source_url: str | None = Field(default=None, max_length=2000)


class ApplicationUpdate(BaseModel):
    """PATCH body for a job's application tracking: only the fields sent change."""

    status: ApplicationStatus | None = None
    applied_on: date | None = None
    notes: str | None = Field(default=None, max_length=10000)
    # Must include a time zone (e.g. "2026-10-05T09:30:00Z"); null clears it.
    next_interview_at: datetime | None = None


class JobRequirementResponse(BaseModel):
    """Public shape of a JobRequirement; `skill_name` is pulled from the relationship."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    requirement_text: str
    is_required: bool
    skill_id: int | None
    skill_name: str | None
    created_at: datetime

    @model_validator(mode="before")
    @classmethod
    def _skill_name_from_relationship(cls, data: Any) -> Any:
        # Unlike SkillResponse.aliases, `skill_name` has no ORM attribute counterpart
        # at all (JobRequirement has `.skill`, not `.skill_name`), so a per-field
        # from_attributes lookup would fail before any field_validator could run.
        # This model-level validator intercepts the raw ORM object first instead.
        if isinstance(data, dict):
            return data
        return {
            "id": data.id,
            "requirement_text": data.requirement_text,
            "is_required": data.is_required,
            "skill_id": data.skill_id,
            "skill_name": data.skill.name if data.skill is not None else None,
            "created_at": data.created_at,
        }


class JobDescriptionResponse(BaseModel):
    """Public shape of a JobDescription, with its requirements."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str | None
    company: str | None
    source_url: str | None
    raw_text: str
    created_at: datetime
    application_status: ApplicationStatus
    applied_on: date | None
    application_notes: str | None
    next_interview_at: datetime | None
    requirements: list[JobRequirementResponse]


class JobDescriptionListItemResponse(JobDescriptionResponse):
    """A job in the list, with how well you match it right now (see match_service).

    match_percent is None when there's nothing to compare yet: no requirements, or no CV
    and no claimed skill (the job's page then asks for the CV first).
    """

    match_percent: int | None
    match_total: int  # skills the job asks for


class RejectedRequirementResponse(BaseModel):
    """A proposal requirement_service dropped, and why."""

    text: str
    reason: str

    @classmethod
    def from_rejection(cls, rejection: Any) -> "RejectedRequirementResponse":
        # requirement_service.RejectedRequirement is a plain dataclass, not an ORM
        # model, so there is no relationship shape to flatten here (unlike the other
        # from_attributes schemas) — just its proposal's text and the reason.
        return cls(text=rejection.proposal.text, reason=rejection.reason)


class PrepEvidenceResponse(BaseModel):
    id: int
    title: str
    url: str | None
    source: str | None


class StudyLinkResponse(BaseModel):
    mode: str
    query: str
    url: str


class InterviewPrepItemResponse(BaseModel):
    key: str  # stable per item (stage 87: not every item is a saved requirement)
    requirement_id: int | None  # None: found in the posting text, not a saved requirement
    requirement_text: str
    is_required: bool
    skill_id: int | None
    skill_name: str | None
    status: str  # verified | partial | provisional | not_verified | no_claim | unmapped
    guidance: str
    cv_warning: str | None
    evidence: list[PrepEvidenceResponse]
    study_links: list[StudyLinkResponse]

    @classmethod
    def from_item(cls, item: Any) -> "InterviewPrepItemResponse":
        # interview_prep_service.PrepItem is a plain dataclass, built field-by-field
        # like GapResponse.from_gap.
        return cls(
            key=item.key,
            requirement_id=item.requirement_id,
            requirement_text=item.text,
            is_required=item.is_required,
            skill_id=item.skill_id,
            skill_name=item.skill_name,
            status=item.status,
            guidance=item.guidance,
            cv_warning=item.cv_warning,
            evidence=[PrepEvidenceResponse(**vars(e)) for e in item.evidence],
            study_links=[StudyLinkResponse(**vars(s)) for s in item.study_links],
        )


class InterviewPrepResponse(BaseModel):
    job_description_id: int
    title: str | None
    company: str | None
    items: list[InterviewPrepItemResponse]


class ExtractorInfo(BaseModel):
    name: Literal["skill_list", "claude", "ollama"]
    paid: bool
    model: str | None = None  # the local Ollama model, when that reader is active


class ExtractionResponse(BaseModel):
    accepted: list[JobRequirementResponse]
    rejected: list[RejectedRequirementResponse]
    # Existing requirements that had no skill and now match one you've saved since.
    linked: list[JobRequirementResponse] = []
    # Set when the AI reader was configured but couldn't be used this time.
    note: str | None = None


class ComparisonResultResponse(BaseModel):
    """Public shape of a ComparisonResult; `evidence_ids` are pulled from the join rows."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_requirement_id: int
    knowledge_status: str
    reasoning: str
    evidence_ids: list[int]
    created_at: datetime

    @model_validator(mode="before")
    @classmethod
    def _evidence_ids_from_links(cls, data: Any) -> Any:
        # Same reason as JobRequirementResponse.skill_name above: `evidence_ids` has no
        # ORM attribute counterpart (ComparisonResult has `.evidence_links`), so this
        # must intercept the raw object before any per-field lookup is attempted.
        if isinstance(data, dict):
            return data
        return {
            "id": data.id,
            "job_requirement_id": data.job_requirement_id,
            "knowledge_status": data.knowledge_status,
            "reasoning": data.reasoning,
            "evidence_ids": [link.evidence_id for link in data.evidence_links],
            "created_at": data.created_at,
        }


class JobGapsResponse(BaseModel):
    """One job's gaps, for the all-jobs call the dashboard makes (one request, not one per job)."""

    job_description_id: int
    gaps: list["GapResponse"]


class GapResponse(BaseModel):
    """A skill the job asks for that you haven't proven yet (interview_prep_service.job_gaps).

    Live since stage 89: the same skills as the match and the prep sheet. `requirement` and
    `result` are there only when it's a saved requirement / was compared (history).
    """

    key: str
    requirement_text: str
    skill_id: int | None
    skill_name: str | None  # None: requirement text that matches no skill
    is_required: bool
    status: str  # current: partial | provisional | not_verified | no_claim | unmapped
    study_links: list[StudyLinkResponse]
    requirement: JobRequirementResponse | None
    result: ComparisonResultResponse | None

    @classmethod
    def from_gap(cls, gap: Any) -> "GapResponse":
        item = gap.item
        return cls(
            key=item.key,
            requirement_text=item.text,
            skill_id=item.skill_id,
            skill_name=item.skill_name,
            is_required=item.is_required,
            status=item.status,
            study_links=[StudyLinkResponse(**vars(s)) for s in item.study_links],
            requirement=JobRequirementResponse.model_validate(gap.requirement) if gap.requirement else None,
            result=ComparisonResultResponse.model_validate(gap.result) if gap.result else None,
        )


class UserSkillCreate(BaseModel):
    skill_id: int


class UserSkillResponse(BaseModel):
    """Public shape of a UserSkill claim; `skill_name`/`evidence_ids` are pulled from relationships."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    skill_id: int
    skill_name: str
    status: str
    notes: str | None
    evidence_ids: list[int]
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def _skill_name_and_evidence_ids_from_relationships(cls, data: Any) -> Any:
        # Same reason as JobRequirementResponse.skill_name and
        # ComparisonResultResponse.evidence_ids: neither `skill_name` (UserSkill has
        # `.skill`, not `.skill_name`) nor `evidence_ids` (UserSkill has
        # `.evidence_links`, not `.evidence_ids`) has an ORM attribute counterpart, so
        # a per-field from_attributes lookup would fail before a field_validator ran.
        if isinstance(data, dict):
            return data
        return {
            "id": data.id,
            "skill_id": data.skill_id,
            "skill_name": data.skill.name,
            "status": data.status,
            "notes": data.notes,
            "evidence_ids": [link.evidence_id for link in data.evidence_links],
            "created_at": data.created_at,
            "updated_at": data.updated_at,
        }


class EvidenceCreate(BaseModel):
    # Validated against the real EvidenceType enum by Pydantic itself: a bad value is a
    # 422 shape error before any route code runs, same idea as StatusUpdate.status below.
    evidence_type: EvidenceType
    title: str = Field(max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    url: str | None = Field(default=None, max_length=2000)
    work_experience_id: int | None = None
    project_id: int | None = None
    education_id: int | None = None

    @model_validator(mode="after")
    def _at_most_one_source(self) -> "EvidenceCreate":
        # A clear 422 up front; the database's ck_evidence_at_most_one_source check
        # constraint is the backstop if some future code path skips this schema.
        sources = [self.work_experience_id, self.project_id, self.education_id]
        if sum(source is not None for source in sources) > 1:
            raise ValueError(
                "Evidence can come from at most one source: a work experience, a project, "
                "or an education record."
            )
        return self


class EvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    evidence_type: str
    title: str
    description: str | None
    url: str | None
    work_experience_id: int | None
    project_id: int | None
    education_id: int | None
    created_at: datetime


class ProjectCreate(BaseModel):
    name: str = Field(max_length=300)
    role: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    url: str | None = Field(default=None, max_length=2000)
    start_date: date | None = None
    end_date: date | None = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: str | None
    description: str | None
    url: str | None
    start_date: date | None
    end_date: date | None
    created_at: datetime


class WorkExperienceCreate(BaseModel):
    company: str = Field(max_length=300)
    role: str = Field(max_length=300)
    start_date: date
    end_date: date | None = None  # None means "current job"
    description: str | None = Field(default=None, max_length=10000)


class WorkExperienceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company: str
    role: str
    start_date: date
    end_date: date | None
    description: str | None
    created_at: datetime


class WorkDraftResponse(BaseModel):
    """A draft read from a CV: copied words only, nothing saved yet."""

    model_config = ConfigDict(from_attributes=True)

    company: str | None
    role: str | None
    start_date: date | None
    end_date: date | None
    dates_text: str | None  # the CV's own wording, e.g. "Jan 2022 - Present"
    description: str | None
    duplicate: bool  # the profile already has this company + role


class EducationDraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    institution: str | None
    degree: str | None
    field_of_study: str | None
    start_date: date | None
    end_date: date | None
    dates_text: str | None
    description: str | None
    duplicate: bool


class ProjectDraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str | None
    url: str | None
    start_date: date | None
    end_date: date | None
    dates_text: str | None
    description: str | None
    duplicate: bool


class ProfileDraftsResponse(BaseModel):
    """What "Fill from my CV" found. The user reviews it; saving uses the normal endpoints."""

    model_config = ConfigDict(from_attributes=True)

    name: str | None  # the person's name from the top of the CV, if found
    characters: int
    sections_found: list[str]
    work_experiences: list[WorkDraftResponse]
    educations: list[EducationDraftResponse]
    projects: list[ProjectDraftResponse]


class EducationCreate(BaseModel):
    institution: str = Field(max_length=300)
    degree: str | None = Field(default=None, max_length=300)
    field_of_study: str | None = Field(default=None, max_length=300)
    start_date: date | None = None
    end_date: date | None = None
    description: str | None = Field(default=None, max_length=10_000)


class EducationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    institution: str
    degree: str | None
    field_of_study: str | None
    start_date: date | None
    end_date: date | None
    description: str | None
    created_at: datetime


# PATCH bodies: every field optional. Routes read model_dump(exclude_unset=True), so a
# field that's left out is "keep as is", while an explicit null is "clear it" (refused
# by the service for required fields).


class EvidenceUpdate(BaseModel):
    evidence_type: EvidenceType | None = None
    title: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    url: str | None = Field(default=None, max_length=2000)
    work_experience_id: int | None = None
    project_id: int | None = None
    education_id: int | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=300)
    role: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    url: str | None = Field(default=None, max_length=2000)
    start_date: date | None = None
    end_date: date | None = None


class WorkExperienceUpdate(BaseModel):
    company: str | None = Field(default=None, max_length=300)
    role: str | None = Field(default=None, max_length=300)
    start_date: date | None = None
    end_date: date | None = None
    description: str | None = Field(default=None, max_length=10000)


class EducationUpdate(BaseModel):
    institution: str | None = Field(default=None, max_length=300)
    degree: str | None = Field(default=None, max_length=300)
    field_of_study: str | None = Field(default=None, max_length=300)
    start_date: date | None = None
    end_date: date | None = None
    description: str | None = Field(default=None, max_length=10000)


class EvidenceLinkCreate(BaseModel):
    evidence_id: int


class StatusUpdate(BaseModel):
    # Validated against the real VerificationStatus enum by Pydantic itself.
    status: VerificationStatus


class CVPresenceUpdate(BaseModel):
    present: bool


class CVAdoptResponse(BaseModel):
    """What "Add all my CV skills" did. Claims are provisional, never verified."""

    model_config = ConfigDict(from_attributes=True)

    added_skills: list[str]
    marked_on_cv: list[str]
    claimed: list[str]
    already_done: list[str]
    name_saved: str | None


class CVReplaceResponse(BaseModel):
    """What "Start fresh with this CV" did: the old person's data removed (counts), the
    new CV's skills added (provisional), and its profile entries as drafts to review."""

    model_config = ConfigDict(from_attributes=True)

    removed: dict[str, int]
    adopted: CVAdoptResponse
    drafts: ProfileDraftsResponse


class MatchItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    skill_id: int | None
    name: str
    is_required: bool


class JobMatchResponse(BaseModel):
    """How well you match a job right now (see match_service)."""

    percent: int
    total: int
    proven: list[MatchItemResponse]
    on_cv: list[MatchItemResponse]
    missing: list[MatchItemResponse]
    has_cv: bool  # False: nothing to compare with yet, so ask for the CV first

    @classmethod
    def from_match(cls, match: Any) -> "JobMatchResponse":
        def items(group: list) -> list[MatchItemResponse]:
            return [MatchItemResponse.model_validate(i) for i in group]

        return cls(
            percent=match.percent,
            total=match.total,
            proven=items(match.proven),
            on_cv=items(match.on_cv),
            missing=items(match.missing),
            has_cv=match.has_cv,
        )


class CVPresenceResponse(BaseModel):
    """Public shape of a CVSkillPresence; `skill_name` is pulled from the relationship."""

    model_config = ConfigDict(from_attributes=True)

    skill_id: int
    skill_name: str
    present: bool
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def _skill_name_from_relationship(cls, data: Any) -> Any:
        # Same reason as UserSkillResponse.skill_name: `skill_name` has no ORM attribute
        # counterpart (CVSkillPresence has `.skill`, not `.skill_name`).
        if isinstance(data, dict):
            return data
        return {
            "skill_id": data.skill_id,
            "skill_name": data.skill.name,
            "present": data.present,
            "updated_at": data.updated_at,
        }


class CVStatusResponse(BaseModel):
    """One cv_service.CombinedSkillStatus, reshaped for the API."""

    skill_id: int
    skill_name: str
    knowledge_status: str | None
    cv_status: str
    recommendation: str | None

    @classmethod
    def from_combined_status(cls, combined: Any) -> "CVStatusResponse":
        # cv_service.CombinedSkillStatus is a plain dataclass, not an ORM model, so this
        # is built field-by-field rather than via from_attributes (same pattern as
        # RejectedRequirementResponse.from_rejection / GapResponse.from_gap).
        return cls(
            skill_id=combined.skill.id,
            skill_name=combined.skill.name,
            knowledge_status=(
                combined.knowledge_status.value if combined.knowledge_status is not None else None
            ),
            cv_status=combined.cv_status.value,
            recommendation=combined.recommendation,
        )


class LearningResourceCreate(BaseModel):
    # Validated against the real LearningMode enum by Pydantic itself (bad value -> 422).
    mode: LearningMode
    title: str = Field(max_length=300)
    url: str = Field(max_length=2_000)


class LearningResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    skill_id: int
    mode: str
    title: str
    url: str
    created_at: datetime


class LearningModeResources(BaseModel):
    """One learning mode for one skill: its derived YouTube search link + saved links."""

    mode: str
    search_query: str
    search_url: str
    resources: list[LearningResourceResponse]


class SkillLearningResourcesResponse(BaseModel):
    skill_id: int
    skill_name: str
    modes: list[LearningModeResources]


class PathLinkResponse(BaseModel):
    label: str
    url: str


class PathStepResponse(BaseModel):
    key: str  # start | finish | prove | verify
    title: str
    detail: str
    state: str  # done | current | todo
    links: list[PathLinkResponse]


class LearningPathResponse(BaseModel):
    skill_id: int
    skill_name: str
    next_step: str | None  # None when every step is done
    steps: list[PathStepResponse]

    @classmethod
    def from_path(cls, path: Any) -> "LearningPathResponse":
        # learning_path_service.LearningPath is a plain dataclass, built field-by-field.
        return cls(
            skill_id=path.skill.id,
            skill_name=path.skill.name,
            next_step=path.next_step,
            steps=[
                PathStepResponse(
                    key=s.key,
                    title=s.title,
                    detail=s.detail,
                    state=s.state,
                    links=[PathLinkResponse(label=l.label, url=l.url) for l in s.links],
                )
                for s in path.steps
            ],
        )


class CVSkillRef(BaseModel):
    skill_id: int
    skill_name: str


class CVFoundSkill(CVSkillRef):
    matched_text: str
    on_cv: bool


class SkillSuggestionResponse(BaseModel):
    """A catalogue skill the text mentions that isn't saved yet. Only a suggestion."""

    name: str
    category: str
    matched_text: str

    @classmethod
    def from_suggestion(cls, suggestion: Any) -> "SkillSuggestionResponse":
        return cls(name=suggestion.name, category=suggestion.category, matched_text=suggestion.matched_text)


class CVScanResponse(BaseModel):
    """A CV scan preview: nothing has been saved yet."""

    characters: int
    found: list[CVFoundSkill]
    on_cv_not_found: list[CVSkillRef]
    suggestions: list[SkillSuggestionResponse]

    @classmethod
    def from_scan(cls, scan: Any) -> "CVScanResponse":
        # cv_import_service.CVScan is a plain dataclass, built field-by-field like
        # GapResponse.from_gap.
        return cls(
            characters=scan.characters,
            found=[
                CVFoundSkill(
                    skill_id=item.skill.id,
                    skill_name=item.skill.name,
                    matched_text=item.matched_text,
                    on_cv=item.on_cv,
                )
                for item in scan.found
            ],
            on_cv_not_found=[
                CVSkillRef(skill_id=skill.id, skill_name=skill.name) for skill in scan.on_cv_not_found
            ],
            suggestions=[SkillSuggestionResponse.from_suggestion(s) for s in scan.suggestions],
        )


class CVPresenceBatch(BaseModel):
    """The user's confirmed choices after reviewing a CV scan."""

    present_skill_ids: list[int] = []
    absent_skill_ids: list[int] = []


class LearningProgressUpdate(BaseModel):
    # "not_started" is accepted here but never stored: it means "no row" (see
    # learning_progress_service). Any other value is a 422 from Pydantic itself.
    status: Literal["not_started", "studying", "finished"]


class LearningProgressResponse(BaseModel):
    """The user's progress on one skill; updated_at is None when not started."""

    skill_id: int
    skill_name: str
    status: str
    updated_at: datetime | None

    @classmethod
    def for_skill(cls, skill: Any, progress: Any | None) -> "LearningProgressResponse":
        # Built field-by-field (like CVStatusResponse.from_combined_status): "not
        # started" has no row, so there may be no ORM object to read from at all.
        return cls(
            skill_id=skill.id,
            skill_name=skill.name,
            status=progress.status.value if progress is not None else "not_started",
            updated_at=progress.updated_at if progress is not None else None,
        )
