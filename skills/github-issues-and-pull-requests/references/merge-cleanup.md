# 合并与清理

## 合并前后

先用 `audit_issue_pr_policy` 确认实际 base、head 和关联 Issue。Fork 需求 PR 应以个人维护分支为目标。核对审核决定、可合并状态和必需检查。没有上报检查时，须从目标分支保护和生效规则证实没有必需检查，查询失败或结果不明就暂停。

只在明确授权后用 `merge_github_pull_request`。目标为 `main` 时只允许 squash，仓库不允许时停止。保留返回的 `pre_merge_head_oid` 并回读远端合并结果和实际 base。命令执行后回读失败时先核实远端，禁止重复合并。

## 本地清理

合并不授权同步或删除。另获授权后，确认 PR 已合并、工作区干净且分支未被占用，再用 `cleanup_merged_pr_local_branch`。先切换并快进同步实际 base，再尝试普通删除本地 head。保留远端分支和工作树。

Squash 后普通删除可能因祖先关系失败。只将合并前保存的 `pre_merge_head_oid` 作为 `merged_head_oid`，须与本地分支当前 SHA 完全一致才允许强制删除。不得用合并后的 SHA 替代，缺失或不匹配时保留分支。

部分成功时按 `actions` 回读当前分支、同步和删除状态。保留已完成的步骤，按[恢复条件](../hooks/recovery.md)处理失败。只有能力未覆盖时才按[补充规则](../SKILL.md#项目-mcp-调用)执行同等核验。
