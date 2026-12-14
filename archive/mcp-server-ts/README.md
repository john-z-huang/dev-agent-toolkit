# 已归档的 TypeScript MCP 实现

此目录包含历史 TypeScript MCP v2 stdio 实现，已停止维护。当前的[安装流程](../../INSTALL.md)仅安装和注册 [Python MCP 服务](../../mcp-server)。工具输入、副作用和授权边界见 [MCP 工具目录](../../skills/dev-agent-toolkit/references/mcp-tools.md)。

历史 TypeScript 服务需要 Node.js 20 或更高版本。下文仅供查阅旧配置和工具映射。

## 历史构建和注册说明

旧流程从仓库根目录安装锁定的依赖并构建服务。

```bash
/bin/bash -c 'exec npm --prefix ./archive/mcp-server-ts ci'
/bin/bash -c 'exec npm --prefix ./archive/mcp-server-ts run build'
```

旧服务在宿主的 MCP 配置中登记为 `dev-workflow-standards-ts`。注册项使用 Node 可执行文件和构建入口 `dist/server.js` 的绝对路径，直接启动服务，避免 npm 的启动提示干扰 stdio 通信。

旧开发说明还提到，可编辑安装的 Python uv tool 指向活动检出目录，而此 TypeScript MCP 注册项指向单独的 worktree。因此，旧说明建议在移动检出目录前重新安装可编辑工具，并在集成完成前保留 worktree，因为已注册的服务和活动 Skill 文档当时尚未切换。这些是特定检出目录的历史说明，不代表当前注册了 TypeScript 服务。

## 历史工具名映射

旧 TypeScript 服务在对应的 Python 工具名后追加 `_ts`。

| Python 工具 | 历史 TypeScript 工具 |
|---|---|
| `check_branch_names` | `check_branch_names_ts` |
| `check_commit_message` | `check_commit_message_ts` |
| `check_staged_changes` | `check_staged_changes_ts` |
| `stage_repository_paths` | `stage_repository_paths_ts` |
| `commit_repository_changes` | `commit_repository_changes_ts` |
| `audit_issue_pr_policy` | `audit_issue_pr_policy_ts` |
| `cleanup_merged_pr_local_branch` | `cleanup_merged_pr_local_branch_ts` |
| `audit_repository_state` | `audit_repository_state_ts` |
| `list_github_issue_labels` | `list_github_issue_labels_ts` |
| `create_github_issue` | `create_github_issue_ts` |
| `push_issue_branch_to_origin` | `push_issue_branch_to_origin_ts` |
| `create_github_pull_request` | `create_github_pull_request_ts` |
| `merge_github_pull_request` | `merge_github_pull_request_ts` |
| `push_fork_main_fast_forward` | `push_fork_main_fast_forward_ts` |
| `list_repository_worktrees` | `list_repository_worktrees_ts` |
| `switch_repository_branch` | `switch_repository_branch_ts` |
| `pull_origin_branch_fast_forward` | `pull_origin_branch_fast_forward_ts` |
| `fetch_upstream_branch` | `fetch_upstream_branch_ts` |
| `merge_upstream_branch_fast_forward` | `merge_upstream_branch_fast_forward_ts` |
| `rebase_repository_branch` | `rebase_repository_branch_ts` |
| `remove_repository_worktree` | `remove_repository_worktree_ts` |
| `create_repository_worktree` | `create_repository_worktree_ts` |
| `capture_untracked_file_manifest` | `capture_untracked_file_manifest_ts` |
| `copy_untracked_files_to_worktree` | `copy_untracked_files_to_worktree_ts` |
| `configure_project_hooks_path` | `configure_project_hooks_path_ts` |

旧版只读工具带有 `read_only_hint`，其他工具带有写入或破坏性操作注解。工具注解和宿主审批均不能替代用户授权。绑定仓库的工具要求目标仓库的绝对 `repo_path`，操作范围限于该 Git 根目录或 worktree。GitHub CLI 集成使用本机 `gh` 授权，不接收或返回令牌。归档实现与当前 Python 服务的兼容性未经验证。
