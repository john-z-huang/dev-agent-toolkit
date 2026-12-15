"""Create a stdio-ready MCP server with the complete tool catalog."""

import json
from typing import Any

from dev_agent_toolkit_tools import SERVER_NAME
from dev_agent_toolkit_tools.build_info import SERVER_VERSION
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.server import Context
from mcp.types import CallToolResult, InputRequiredResult, Resource, TextContent, Tool
from pydantic import ValidationError

from .instructions import SERVER_DESCRIPTION, SERVER_INSTRUCTIONS
from .registration import register_tools
from .skills import ENTRY_URIS, SkillsExtension

_COMMIT_MESSAGE_TOOL = "generate_git_commit_message"
_INVALID_ARGUMENTS = "Invalid tool arguments; review the published input schema."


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


class _SafeMCPServer(MCPServer):
    """Hide rejected argument values from tool errors and server logs."""

    async def list_resources(self) -> list[Resource]:
        # Supporting files remain readable by URI without flooding discovery.
        return [
            item for item in await super().list_resources() if item.uri in ENTRY_URIS
        ]

    async def list_tools(self) -> list[Tool]:
        tools = await super().list_tools()
        for tool in tools:
            if tool.name == _COMMIT_MESSAGE_TOOL:
                tool.input_schema = {**tool.input_schema, "additionalProperties": False}
        return tools

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Context | None = None
    ) -> CallToolResult | InputRequiredResult:
        if name == _COMMIT_MESSAGE_TOOL and arguments.keys() != {"repo_path"}:
            raise ToolError(_INVALID_ARGUMENTS)
        try:
            result = await super().call_tool(name, arguments, context)
        except ToolError as error:
            if isinstance(error.__cause__, ValidationError):
                raise ToolError(_INVALID_ARGUMENTS) from None
            raise
        if isinstance(result, CallToolResult) and _has_duplicate_text(result):
            return result.model_copy(update={"content": []})
        return result


def create_server() -> MCPServer:
    """Bind project-local tools to the startup directory of this server."""
    server = _SafeMCPServer(
        SERVER_NAME,
        description=SERVER_DESCRIPTION,
        instructions=SERVER_INSTRUCTIONS,
        version=SERVER_VERSION or "",
        extensions=[SkillsExtension()],
    )
    register_tools(server)
    return server
