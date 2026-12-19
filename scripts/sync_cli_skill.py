"""Generate the local CLI Skill references from the live, public tool catalog."""

import json
from collections.abc import Iterator
from pathlib import Path

from dev_toolkits_cli.dispatch import LocalTool
from mcp_server_register.registration import Tool, tool_catalog

ROOT = Path(__file__).resolve().parents[1] / "skills/local-cli-tools/references"

# 分组只决定查阅位置。工具、说明和参数均来自运行时目录。
GROUPS = {
    "commit": (
        "检查与提交",
        (
            "check_branch_names",
            "check_commit_message",
            "check_staged_changes",
            "stage_repository_paths",
            "commit_repository_changes",
            "configure_project_hooks_path",
        ),
    ),
    "worktrees": (
        "分支与工作树",
        (
            "list_repository_worktrees",
            "switch_repository_branch",
            "create_repository_branch",
            "create_repository_worktree",
            "capture_untracked_file_manifest",
            "copy_untracked_files_to_worktree",
            "remove_repository_worktree",
        ),
    ),
    "sync": (
        "同步基线",
        (
            "audit_worktree_base_sync",
            "pull_origin_branch_fast_forward",
            "fetch_upstream_branch",
            "fetch_repository_branch",
            "merge_upstream_branch_fast_forward",
            "merge_repository_branch",
            "rebase_repository_branch",
        ),
    ),
    "recovery": (
        "恢复操作",
        (
            "continue_repository_merge",
            "continue_repository_rebase",
            "abort_repository_merge",
            "abort_repository_rebase",
        ),
    ),
    "github": (
        "GitHub",
        (
            "audit_repository_state",
            "audit_issue_pr_policy",
            "list_github_issue_labels",
            "create_github_issue",
            "push_issue_branch_to_origin",
            "create_github_pull_request",
            "merge_github_pull_request",
            "cleanup_merged_pr_local_branch",
            "push_fork_main_fast_forward",
        ),
    ),
    "sessions": (
        "会话与摘要",
        (
            "get_codex_session_summary_guidance",
            "order_codex_session_sources",
            "prepare_codex_session_memory",
            "decide_codex_session_action",
        ),
    ),
    "authoring": (
        "审核、生成与搜索",
        (
            "check_api_input",
            "generate_skill_content",
            "generate_git_commit_message",
            "web_search",
        ),
    ),
    "drafts": (
        "进程内草稿",
        (
            "start_issue_pr_draft",
            "revise_issue_pr_draft",
            "get_issue_pr_draft",
            "close_issue_pr_draft",
        ),
    ),
    "environment": (
        "运行环境和桥接",
        (
            "get_mcp_server_build_info",
            "get_mcp_environment",
            "call_updated_local_mcp",
        ),
    ),
}


def method_section(name: str, tool: Tool) -> str:
    schema = LocalTool.bind(tool).inputs.model_json_schema()
    lines = [f"## {name}", "", tool.description, ""]
    if not tool.parameter_descriptions:
        lines.append("无需传参。")
    for key, text in tool.parameter_descriptions.items():
        field = schema["properties"][key]
        variants = field.get("anyOf", [field])
        types = list(dict.fromkeys(item.get("type", "object") for item in variants))
        required = "必填" if key in schema.get("required", []) else "可选"
        if "default" in field:
            required += (
                "，默认 `" + json.dumps(field["default"], ensure_ascii=False) + "`"
            )
        lines.append(f"- `{key}`（{' / '.join(types)}，{required}）{text}")
    return "\n".join(lines)


def generated_files() -> Iterator[tuple[Path, bytes]]:
    tools = tool_catalog()
    names = [name for _, group in GROUPS.values() for name in group]
    if len(names) != len(set(names)) or set(names) != tools.keys():
        raise ValueError("Every public tool must be documented exactly once")
    for slug, (title, group) in GROUPS.items():
        sections = [
            f"# {title}",
            "<!-- 由 scripts/sync_cli_skill.py 按工具与参数原文生成。 -->",
        ]
        sections.extend(method_section(name, tools[name]) for name in group)
        yield ROOT / f"{slug}.md", ("\n\n".join(sections) + "\n").encode("utf-8")


if __name__ == "__main__":
    for path, data in generated_files():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
