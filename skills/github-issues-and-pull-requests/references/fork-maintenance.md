# 维护个人 Fork

仅在 `audit_repository_state` 返回非空 GitHub `parent` 时适用。核实工作区、默认分支和远端。`upstream` 是只读上游，`origin` 是个人 Fork。

## 同步上游

1. 确认 `upstream` 指向真实 parent 后用 `fetch_upstream_branch` 获取基线。首次配置须有准确 URL 和配置授权，按[补充规则](../SKILL.md#项目-mcp-调用)执行并回读。
2. `main` 只作上游镜像。核实切换安全且当前为本地 `main` 后用 `merge_upstream_branch_fast_forward` 快进合入已获取的引用。
3. 确认 `main` 与 `upstream/main` 的快进关系及推送授权，用 `push_fork_main_fast_forward` 更新远端镜像。
4. 发现个人提交混入镜像、分叉、认证或快进失败时保留现场，核实差异和归属。禁止用旧引用、任意 SHA、重置或强推绕过。

## 交付个人需求

- 按项目约定核实 `personal-<project>` 或 `personal/<project>`。首次创建、同步和设置跟踪分别核实授权，基线不明时停止。
- 从最新维护分支建需求分支，只在需求分支提交和推送。[发起 PR](github.md#推送与-pr)时明确以维护分支为 base。若混入未合并需求，核实分支关系，不改写公开历史。
- 镜像和维护分支应禁删、禁强推，维护分支应要求 PR。更改默认分支、规则集或保护需明确授权和审批，完成后回读。
