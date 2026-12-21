"""Typed projections of the tools allowed over the local, read-only bridge."""

from typing import Annotated, Literal, NotRequired

from pydantic import Field, JsonValue

from .results import BuildInfoResult, Record
from .worktree.results import ListWorktreesResult


class BridgeArguments(Record, total=False):
    repo_path: Annotated[str, Field(description="待查询 worktree 所属仓库的绝对路径。")]


class LocalAnnotations(Record):
    readOnlyHint: Literal[True]
    openWorldHint: Literal[False]
    destructiveHint: NotRequired[Literal[False]]
    idempotentHint: NotRequired[bool]


class LocalTool(Record):
    name: str
    description: str
    inputSchema: dict[str, JsonValue]
    outputSchema: dict[str, JsonValue]
    annotations: LocalAnnotations
    _meta: dict[str, JsonValue]


class BridgeListing(Record):
    ok: Literal[True]
    status: Literal["listed"]
    server_version: str
    tools: list[LocalTool]


class LocalCall(Record):
    resultType: Literal["complete"]
    isError: Literal[False]
    content: Annotated[list[JsonValue], Field(max_length=0)]
    structuredContent: BuildInfoResult | ListWorktreesResult
    _meta: NotRequired[dict[str, JsonValue]]


class BridgeCall(Record):
    server_version: str
    tool_name: str
    result: LocalCall


class BridgeSuccess(BridgeCall):
    ok: Literal[True]
    status: Literal["called"]


class BridgeTargetFailure(BridgeCall):
    ok: Literal[False]
    status: Literal["target_failed"]


FailureStatus = Literal[
    "invalid_request",
    "installation_unavailable",
    "tool_not_available",
    "server_mismatch",
    "incomplete_discovery",
    "tool_error",
    "timeout",
    "stdio_failed",
]


class BridgeFailure(Record):
    ok: Literal[False]
    status: FailureStatus


BridgeResult = BridgeListing | BridgeSuccess | BridgeTargetFailure | BridgeFailure
