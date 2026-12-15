"""Run in an isolated interpreter with just the protocol package installed."""

from mcp_server_protocol_impl import (
    TextResource,
    ToolSpec,
    create_mcp_server,
    register_tool,
    run_stdio,
)
from pydantic import BaseModel


class Greeting(BaseModel):
    message: str


def greet(name: str) -> Greeting:
    return Greeting(message=f"Hello, {name}")


if __name__ == "__main__":
    server = create_mcp_server("example")
    register_tool(
        server,
        greet,
        ToolSpec(
            description="Greet a visitor",
            parameter_descriptions={"name": "Visitor name"},
        ),
    )
    server.add_resource(TextResource(uri="memory://example/guide", text="Welcome"))
    run_stdio(server)
