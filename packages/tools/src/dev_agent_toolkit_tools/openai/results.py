"""Public review information. Never expose request content or provider exceptions."""

from typing import Literal, NotRequired

from ..results import Record


class Finding(Record):
    field: str
    start: int | None
    end: int | None
    rule_id: str
    category: str
    recommendation: str


class ReviewDetails(Record):
    status: Literal[
        "passed",
        "blocked_local",
        "needs_revision",
        "insufficient_evidence",
        "unavailable",
    ]
    stage: Literal["local", "semantic", "complete"]
    findings: list[Finding]
    input_hash: str | None
    policy_version: str
    external_review_performed: bool


class InputReview(ReviewDetails):
    passed: bool
    error_code: NotRequired[str]
    api_status_code: NotRequired[int]


class ApiError(Record):
    error_code: str
    api_input_review: NotRequired[ReviewDetails]
    status_code: NotRequired[int]


class ApiFailure(ApiError):
    ok: Literal[False]
