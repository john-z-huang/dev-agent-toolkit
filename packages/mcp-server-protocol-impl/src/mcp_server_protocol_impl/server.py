"""Construct MCP servers with application-supplied discovery and call policies."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from mcp.server import MCPServer
from mcp.server.extension import Extension
from mcp.server.lowlevel.helper_types import ReadResourceContents
from mcp.server.mcpserver.exceptions import (
    ResourceNotFoundError,
    ToolError,
    UnexpectedToolError,
)
from mcp.server.mcpserver.server import Context
from mcp.shared.exceptions import MCPError
from mcp.types import (
    INVALID_PARAMS,
    CallToolResult,
    GetPromptResult,
    InputRequiredResult,
    Resource,
    Tool,
)
from pydantic import AnyUrl, JsonValue, ValidationError

from .results import normalize_result

_INVALID_ARGUMENTS = "Invalid tool arguments; review the published input schema."


@dataclass(frozen=True, kw_only=True)
class ServerPolicy:
    """Resource listing filters do not restrict reads of registered URIs."""

    listed_resource_uris: frozenset[str] | None = None
    exact_arguments: Mapping[str, frozenset[str]] = field(default_factory=dict)
    closed_arguments: frozenset[str] = frozenset()
    compact_schemas: frozenset[str] = frozenset()


def _compact_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Drop redundant SDK labels, never a business property named 'title'."""
    result = schema.copy()
    for group in ("properties", "$defs"):
        if group not in schema:
            continue
        fields = {}
        for key, value in schema[group].items():
            child = _compact_schema(value)
            if child.get("title") in (key, key.replace("_", " ").title()):
                child.pop("title")
            fields[key] = child
        result[group] = fields
    return result


class _ProtocolServer(MCPServer):
    def __init__(self, *, policy: ServerPolicy, **settings: Any):
        self._policy = policy
        super().__init__(**settings)

    async def list_resources(self) -> list[Resource]:
        resources = await super().list_resources()
        visible = self._policy.listed_resource_uris
        if visible is None:
            return resources
        return [item for item in resources if item.uri in visible]

    async def list_tools(self) -> list[Tool]:
        tools = await super().list_tools()
        for tool in tools:
            if tool.name in self._policy.compact_schemas:
                tool.input_schema = _compact_schema(tool.input_schema)
                if tool.output_schema is not None:
                    tool.output_schema = _compact_schema(tool.output_schema)
            if (
                tool.name in self._policy.exact_arguments
                or tool.name in self._policy.closed_arguments
            ):
                tool.input_schema = tool.input_schema.copy()
                tool.input_schema["additionalProperties"] = False
        return tools

    async def get_prompt(
        self,
        name: str,
        arguments: dict[str, JsonValue] | None = None,
        context: Context | None = None,
    ) -> GetPromptResult | InputRequiredResult:
        if self._prompt_manager.get_prompt(name) is None:
            raise MCPError(INVALID_PARAMS, "Unknown prompt")
        return await super().get_prompt(name, arguments, context)

    async def read_resource(
        self, uri: AnyUrl | str, context: Context | None = None
    ) -> Iterable[ReadResourceContents] | InputRequiredResult:
        try:
            return await super().read_resource(uri, context)
        except ResourceNotFoundError:
            if context is not None and context.protocol_version == "2025-11-25":
                raise MCPError(-32002, "Resource not found") from None
            raise

    async def call_tool(
        self, name: str, arguments: dict[str, JsonValue], context: Context | None = None
    ) -> CallToolResult | InputRequiredResult:
        if context is not None and self._tool_manager.get_tool(name) is None:
            raise MCPError(INVALID_PARAMS, "Unknown tool")
        required = self._policy.exact_arguments.get(name)
        if required is not None and arguments.keys() != required:
            raise ToolError(_INVALID_ARGUMENTS)
        if name in self._policy.closed_arguments:
            tool = self._tool_manager.get_tool(name)
            if (
                tool is not None
                and arguments.keys() - tool.parameters["properties"].keys()
            ):
                raise ToolError(_INVALID_ARGUMENTS)
        try:
            result = await super().call_tool(name, arguments, context)
        except ToolError as error:
            if isinstance(error.__cause__, ValidationError):
                if isinstance(error, UnexpectedToolError):
                    raise ToolError("Tool returned an invalid result.") from None
                raise ToolError(_INVALID_ARGUMENTS) from None
            raise
        if isinstance(result, CallToolResult):
            return normalize_result(result)
        return result


def create_mcp_server(
    name: str,
    *,
    description: str | None = None,
    instructions: str | None = None,
    version: str = "",
    extensions: Sequence[Extension] = (),
    policy: ServerPolicy | None = None,
) -> MCPServer:
    """Create a server without loading project files or registering any tools."""
    return _ProtocolServer(
        name=name,
        description=description,
        instructions=instructions,
        version=version,
        extensions=extensions,
        policy=policy or ServerPolicy(),
    )


def run_stdio(server: MCPServer) -> None:
    server.run(transport="stdio")
