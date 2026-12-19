"""The complete public tool catalog, in discovery order."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, NotRequired, TypedDict

from mcp_server_tools.authoring import (
    ai_workflow,
    draft_sessions,
    generate_skill_content,
)
from mcp_server_tools.authoring.commit_content import generate_git_commit_message
from mcp_server_tools.authoring.web_search import web_search
from mcp_server_tools.build_info import get_mcp_server_build_info
from mcp_server_tools.environment import get_mcp_environment
from mcp_server_tools.local_mcp import (
    BRIDGE_METADATA_KEY,
    call_updated_local_mcp,
)
from mcp_server_tools.memory import codex_session_facts as sessions
from mcp_server_tools.openai.api_input_review import check_api_input
from mcp_server_tools.repository import validation, workflows
from mcp_server_tools.worktree import worktree_sync as sync
from mcp_server_tools.worktree import worktrees
from mcp_server_tools.worktree.create_branch import create_repository_branch

from .descriptions import PARAMETER_DESCRIPTIONS, TOOL_DESCRIPTIONS

if TYPE_CHECKING:
    from mcp_server_protocol_impl import MCPServer, ToolHandler


class Hints(TypedDict):
    read_only_hint: bool
    open_world_hint: bool
    destructive_hint: NotRequired[bool]
    idempotent_hint: NotRequired[bool]


@dataclass(frozen=True)
class Tool:
    service: "ToolHandler"
    description: str
    parameter_descriptions: Mapping[str, str]
    hints: Hints
    local_stdio: bool


def tool_catalog() -> dict[str, Tool]:
    """Both entry points dispatch only to these public functions."""
    tools: dict[str, Tool] = {}

    def add(
        service: "ToolHandler",
        hints: Hints,
        *,
        local_stdio: bool = False,
    ) -> None:
        key = service.__name__
        if key in tools:
            raise ValueError(f"Duplicate tool: {key}")
        tools[key] = Tool(
            service,
            TOOL_DESCRIPTIONS[key],
            PARAMETER_DESCRIPTIONS[key],
            hints,
            local_stdio,
        )

    local_read = Hints(read_only_hint=True, open_world_hint=False)
    remote_read = Hints(read_only_hint=True, open_world_hint=True)
    api_read = Hints(
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=False,
        open_world_hint=True,
    )
    local_write = Hints(
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=False,
        open_world_hint=False,
    )
    remote_write = Hints(
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=False,
        open_world_hint=True,
    )
    local_destructive = Hints(
        read_only_hint=False,
        destructive_hint=True,
        idempotent_hint=False,
        open_world_hint=False,
    )
    remote_destructive = Hints(
        read_only_hint=False,
        destructive_hint=True,
        idempotent_hint=False,
        open_world_hint=True,
    )
    local_query = Hints(
        read_only_hint=True, destructive_hint=False, open_world_hint=False
    )
    repeatable_read: Hints = {**local_query, "idempotent_hint": True}

    # Git and worktrees
    add(ai_workflow.check_branch_names, api_read)
    add(ai_workflow.check_commit_message, api_read)
    add(validation.check_staged_changes, local_read)
    add(workflows.stage_repository_paths, local_write)
    add(workflows.commit_repository_changes, local_destructive)
    add(worktrees.list_repository_worktrees, local_read, local_stdio=True)
    add(
        sync.audit_worktree_base_sync,
        {**remote_read, "idempotent_hint": True},
    )
    add(workflows.switch_repository_branch, local_write)
    add(create_repository_branch, local_write)
    add(workflows.pull_origin_branch_fast_forward, remote_write)
    add(workflows.fetch_upstream_branch, remote_write)
    add(sync.fetch_repository_branch, remote_write)
    add(workflows.merge_upstream_branch_fast_forward, local_write)
    add(sync.merge_repository_branch, remote_write)
    add(sync.rebase_repository_branch, remote_destructive)
    add(sync.continue_repository_merge, local_destructive)
    add(sync.continue_repository_rebase, remote_destructive)
    add(sync.abort_repository_merge, local_destructive)
    add(sync.abort_repository_rebase, local_destructive)
    add(worktrees.remove_repository_worktree, local_destructive)
    add(worktrees.create_repository_worktree, local_write)
    add(worktrees.capture_untracked_file_manifest, local_read)
    add(worktrees.copy_untracked_files_to_worktree, local_write)
    add(
        workflows.configure_project_hooks_path,
        {**local_write, "idempotent_hint": True},
    )

    # GitHub
    add(ai_workflow.audit_issue_pr_policy, api_read)
    add(validation.cleanup_merged_pr_local_branch, remote_destructive)
    add(workflows.audit_repository_state, remote_read)
    add(workflows.list_github_issue_labels, remote_read)
    add(workflows.create_github_issue, remote_write)
    add(workflows.push_issue_branch_to_origin, remote_write)
    add(workflows.create_github_pull_request, remote_write)
    add(workflows.merge_github_pull_request, remote_destructive)
    add(
        workflows.push_fork_main_fast_forward,
        {**remote_destructive, "idempotent_hint": True},
    )

    # Sessions and authoring
    add(sessions.get_codex_session_summary_guidance, repeatable_read, local_stdio=True)
    add(sessions.order_codex_session_sources, repeatable_read)
    add(sessions.prepare_codex_session_memory, repeatable_read)
    add(ai_workflow.decide_codex_session_action, api_read)
    add(generate_skill_content, api_read)
    add(generate_git_commit_message, api_read)
    add(check_api_input, api_read)
    add(draft_sessions.start_issue_pr_draft, remote_write)
    add(draft_sessions.revise_issue_pr_draft, remote_write)
    add(
        draft_sessions.get_issue_pr_draft,
        {**local_query, "idempotent_hint": False},
    )
    add(draft_sessions.close_issue_pr_draft, local_destructive)
    add(web_search, api_read)

    add(get_mcp_environment, local_query)
    add(get_mcp_server_build_info, local_query, local_stdio=True)
    add(call_updated_local_mcp, local_query)
    return tools


def register_tools(server: "MCPServer") -> None:
    from mcp_server_protocol_impl import ToolAnnotations, ToolSpec, register_tool

    for name, tool in tool_catalog().items():
        register_tool(
            server,
            tool.service,
            ToolSpec(
                name=name,
                description=tool.description,
                parameter_descriptions=tool.parameter_descriptions,
                annotations=ToolAnnotations(**tool.hints),
                meta={BRIDGE_METADATA_KEY: True} if tool.local_stdio else None,
            ),
        )
