"""Reusable MCP server interfaces, independent of any application catalog."""

from mcp.server import MCPServer
from mcp.server.extension import Extension
from mcp.server.mcpserver.resources import TextResource
from mcp.types import CallToolResult, InputRequiredResult, Tool, ToolAnnotations

from .registration import ToolHandler, ToolSpec, register_tool
from .results import serialize_call_result, serialize_tool
from .server import ServerPolicy, create_mcp_server, run_stdio

__all__ = [
    "CallToolResult",
    "Extension",
    "InputRequiredResult",
    "MCPServer",
    "ServerPolicy",
    "TextResource",
    "Tool",
    "ToolAnnotations",
    "ToolHandler",
    "ToolSpec",
    "create_mcp_server",
    "register_tool",
    "run_stdio",
    "serialize_call_result",
    "serialize_tool",
]
