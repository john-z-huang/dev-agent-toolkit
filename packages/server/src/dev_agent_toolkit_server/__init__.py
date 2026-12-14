"""Create a stdio-ready MCP server with the complete tool catalog."""

from typing import Any

from dev_agent_toolkit_tools import SERVER_NAME
from dev_agent_toolkit_tools.build_info import SERVER_VERSION
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.server import Context
from mcp.types import Resource, Tool
from pydantic import ValidationError

from .instructions import SERVER_DESCRIPTION, SERVER_INSTRUCTIONS
from .registration import register_tools
from .skills import ENTRY_URIS, SkillsExtension

_COMMIT_MESSAGE_TOOL = "generate_git_commit_message"
_INVALID_ARGUMENTS = "Invalid tool arguments; review the published input schema."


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
    ) -> Any:
        if name == _COMMIT_MESSAGE_TOOL and arguments.keys() != {"repo_path"}:
            raise ToolError(_INVALID_ARGUMENTS)
        try:
            return await super().call_tool(name, arguments, context)
        except ToolError as error:
            if isinstance(error.__cause__, ValidationError):
                raise ToolError(_INVALID_ARGUMENTS) from None
            raise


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
