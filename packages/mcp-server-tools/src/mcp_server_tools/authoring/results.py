"""Decisions, generated candidates, draft session state and cited search results."""

from typing import Annotated, Literal, NotRequired

from pydantic import Field
from typing_extensions import TypeIs

from ..openai.results import ApiFailure, ReviewDetails
from ..results import Record


class ValidationDecision(Record):
    passed: bool
    local_passed: bool
    decision: Literal["compliant", "requires_fix", "insufficient_evidence"] | None
    ai_status: Literal[
        "skipped_local_failure", "completed", "blocked_by_api_input_policy", "failed"
    ]
    requires_agent_review: bool
    error_code: NotRequired[str]
    api_status_code: NotRequired[int]
    api_input_review: NotRequired[ReviewDetails]


class BranchCheck(Record):
    branch_name: str
    passed: bool
    errors: list[str]


class BranchValidation(ValidationDecision):
    checked_branch_count: int
    checks: NotRequired[list[BranchCheck]]
    error: NotRequired[str]


class CommitValidation(ValidationDecision):
    subject: NotRequired[str]
    errors: NotRequired[list[str]]


class PolicyValidation(ValidationDecision):
    repo: NotRequired[str]
    errors: NotRequired[list[str]]


LookupAction = Literal["read_history", "query_project", "clarify", "blocked"]
PersistenceAction = Literal[
    "create_summary", "update_summary", "skip_persistence", "await_source_evidence"
]
Effort = Literal["low", "medium", "high"]


class SessionAdvice(Record):
    ok: Literal[True]
    lookup_action: LookupAction
    persistence_action: PersistenceAction
    model: str
    input_hash: str
    rules_hash: str
    requires_agent_review: Literal[True]
    side_effects: Literal[False]
    metadata_verified: Literal[False]
    review_note: str


class DecisionFailure(Record):
    ok: Literal[False]
    error_code: str
    requires_agent_review: Literal[True]
    api_input_review: NotRequired[ReviewDetails]
    api_status_code: NotRequired[int]


SessionDecision = SessionAdvice | DecisionFailure


class Usage(Record, total=False):
    input_tokens: int
    output_tokens: int
    total_tokens: int


class Candidate(Record):
    title: Annotated[str, Field(min_length=1, max_length=1000)]
    content: Annotated[str, Field(max_length=30000)]
    used_evidence_refs: list[str]
    missing_facts: list[str]
    review_notes: list[str]


class QualityReview(Record):
    language_compliant: bool
    evidence_supported: bool
    coverage_sufficient: bool
    missing_facts: list[str]
    review_notes: list[str]
    assessment_source: Literal["model_advice"]


class PriorUsage(Record):
    generation: Usage
    review: Usage


class Generated(Record):
    ok: Literal[True]
    candidate: Candidate
    model: str
    api: Literal["Responses.parse"]
    reasoning_effort: Literal["low", "medium", "high"]
    reasoning_effort_source: Literal["fixed_by_content_kind"]
    usage: Usage
    prior_usage: NotRequired[PriorUsage]
    requires_agent_review: Literal[True]
    executed_external_actions: Literal[False]


class GeneratedCandidate(Generated):
    stored: Literal[False]


class QualityFields(Record):
    adoptable: bool
    quality_status: Literal["ready_for_agent_review", "needs_revision"]
    quality_review: QualityReview
    quality_review_usage: Usage


class QualityApproved(QualityFields):
    ok: Literal[True]


class ReviewedCandidate(GeneratedCandidate, QualityFields):
    pass


class GenerationFailure(ApiFailure):
    requires_agent_review: NotRequired[Literal[True]]
    adoptable: NotRequired[Literal[False]]
    missing_facts: NotRequired[list[str]]
    prior_usage: NotRequired[PriorUsage]


GenerationResult = GeneratedCandidate | ReviewedCandidate | GenerationFailure


def reviewed(result: GenerationResult) -> TypeIs[ReviewedCandidate]:
    return result["ok"] and "quality_review" in result


class DraftRevision(Record):
    draft_session_id: str
    revision: int
    evidence_revision: int


class DraftStorage(DraftRevision):
    executed_external_actions: Literal[False]
    stored: Literal[True]
    storage: Literal["process_memory"]
    changes_summary: str


class SavedDraft(Generated, QualityFields, DraftRevision):
    stored: Literal[True]
    storage: Literal["process_memory"]
    changes_summary: str


class DraftError(Record):
    ok: Literal[False]
    adoptable: Literal[False]
    error_code: str


class DraftFailure(GenerationFailure):
    draft_session_id: str
    revision: int
    evidence_revision: NotRequired[int]
    changes_summary: NotRequired[str]
    stored: NotRequired[Literal[True]]
    storage: NotRequired[Literal["process_memory"]]
    executed_external_actions: NotRequired[Literal[False]]


DraftResult = SavedDraft | DraftFailure | DraftError


class NoCandidate(Record):
    """No revision has completed yet."""


class DraftState(DraftRevision):
    ok: Literal[True]
    status: Literal["idle", "in_progress"]
    result: ReviewedCandidate | NoCandidate
    missing_facts: NotRequired[list[str]]
    expires_in_seconds: int


class DraftClosed(Record):
    ok: Literal[True]
    draft_session_id: str
    status: Literal["closed"]


DraftLookup = DraftState | DraftError
DraftClose = DraftClosed | DraftError


class Snapshot(Record):
    branch: str
    head_oid: Annotated[str, Field(pattern=r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")] | None
    staged_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class CommitDraft(Record):
    ok: Literal[True]
    adoptable: bool
    message: str
    snapshot: Snapshot
    missing_facts: list[str]
    review_notes: list[str]
    requires_agent_review: Literal[True]


class CommitMessage(CommitDraft):
    staged_paths: list[str]
    staged_sha256: str


class CompactCommitMessage(CommitDraft):
    staged_path_count: int


CommitMessageResult = CommitMessage | CompactCommitMessage | GenerationFailure


class Citation(Record):
    block_index: int
    start_index: int
    end_index: int
    url: str
    title: str


class SearchEvidence(Record):
    ok: Literal[True]
    answer: str
    text_blocks: list[str]
    citations: list[Citation]
    sources: list[str]
    search_call_count: int


class SearchSuccess(SearchEvidence):
    stage: Literal["search"]
    model: str
    reasoning_effort: Effort


class SearchSelectionFailure(ApiFailure):
    stage: Literal["effort_selection"]


class SearchFailure(ApiFailure):
    stage: Literal["search"]
    reasoning_effort: Literal["low", "medium", "high"]
    model: NotRequired[str]


SearchResult = SearchSuccess | SearchSelectionFailure | SearchFailure
