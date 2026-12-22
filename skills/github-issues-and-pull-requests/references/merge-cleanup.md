# 合并与本地清理

## 合并

1. 用 `audit_issue_pr_policy` 核对 Issue、base 和 head。Fork 需求以个人维护分支为目标。确认可合并、审核通过且必需检查满足。无检查上报时按分支保护和生效规则证明没有必需检查，无法确认则暂停。
2. 明确获准后用 `merge_github_pull_request`。目标 `main` 只允许 squash，不支持时停止。保存 `pre_merge_head_oid` 并回读远端结果和实际 base。回读失败先查现场，禁止重复合并。

## 本地清理

1. 单独确认同步和删除授权。核实 PR 已合并、工作区干净、分支未占用后用 `cleanup_merged_pr_local_branch` 切换并快进实际 base，再尝试普通删除本地 head。保留远端分支和工作树。
2. squash 后因祖先关系删除失败时，只能将保存的 `pre_merge_head_oid` 传作 `merged_head_oid`。与当前本地分支提交完全一致才允许强删。缺失或不符则保留，禁止用合并后的提交号替代。
3. 按 `actions` 回读分支、同步和删除状态。部分成功保留已完成项，按[恢复条件](../hooks/recovery.md)处理。
