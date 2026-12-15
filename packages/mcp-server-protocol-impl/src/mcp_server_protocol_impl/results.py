"""MCP result normalization and wire-format serialization."""

import json
from typing import Any

from mcp.types import CallToolResult, TextContent, Tool
from pydantic import JsonValue


def serialize_tool(tool: Tool) -> dict[str, JsonValue]:
    return tool.model_dump(mode="json", by_alias=True, exclude_none=True)


def serialize_call_result(result: CallToolResult) -> dict[str, JsonValue]:
    return result.model_dump(mode="json", by_alias=True, exclude_none=True)


def _same_json(left: Any, right: Any) -> bool:
    """Compare JSON values without treating true as 1 or false as 0."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            _same_json(value, right[key]) for key, value in left.items()
        )
    if isinstance(left, list):
        return len(left) == len(right) and all(
            _same_json(a, b) for a, b in zip(left, right)
        )
    return left == right


def _has_duplicate_text(result: CallToolResult) -> bool:
    """Only discard the SDK's plain JSON copy of a structured result."""
    if result.is_error or result.structured_content is None or len(result.content) != 1:
        return False
    block = result.content[0]
    if (
        not isinstance(block, TextContent)
        or block.annotations is not None
        or block.meta is not None
    ):
        return False
    try:
        return _same_json(json.loads(block.text), result.structured_content)
    except (ValueError, RecursionError):
        return False


def normalize_result(result: CallToolResult) -> CallToolResult:
    if _has_duplicate_text(result):
        result = result.model_copy()
        result.content = []
    return result
