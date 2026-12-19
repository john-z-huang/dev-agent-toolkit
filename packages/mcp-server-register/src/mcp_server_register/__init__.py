"""Assemble the Toolkit server with the project catalog and bundled Skills."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mcp_server_protocol_impl import MCPServer


def create_server() -> "MCPServer":
    """Create the server with its tools and bundled skills."""
    from mcp_server_tools import SERVER_NAME
    from mcp_server_tools.build_info import SERVER_VERSION
    from mcp_server_protocol_impl import ServerPolicy, create_mcp_server
    from .instructions import SERVER_DESCRIPTION, SERVER_INSTRUCTIONS
    from .registration import register_tools
    from .skills import load_skills

    skills = load_skills()
    server = create_mcp_server(
        SERVER_NAME,
        description=SERVER_DESCRIPTION,
        instructions=SERVER_INSTRUCTIONS,
        version=SERVER_VERSION or "",
        extensions=[skills],
        policy=ServerPolicy(
            listed_resource_uris=skills.entry_uris,
            compact_schemas=frozenset(
                {
                    "generate_git_commit_message",
                    "commit_repository_changes",
                    "generate_skill_content",
                    "start_issue_pr_draft",
                    "revise_issue_pr_draft",
                    "get_issue_pr_draft",
                }
            ),
            closed_arguments=frozenset(
                {
                    "generate_git_commit_message",
                    "generate_skill_content",
                    "commit_repository_changes",
                }
            ),
        ),
    )
    register_tools(server)
    return server


def run_server() -> None:
    from mcp_server_protocol_impl import run_stdio

    run_stdio(create_server())
