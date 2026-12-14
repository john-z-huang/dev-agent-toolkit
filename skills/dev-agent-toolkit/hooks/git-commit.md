# 暂存与提交

## 进入条件

准备修改 Git index 或创建 commit 时适用；仅编辑文件或分析不触发。

## 执行条件

暂存范围须在授权内且变更归属明确。通过 [本地 MCP Client](../references/mcp-tools.md#通过本地-mcp-client-调用) 调用本流程的 MCP 工具。整文件用 `stage_repository_paths`，混合修改按 [命令行补充](../references/cli-fallback.md) 选择准确 hunk。核对实际 staged diff。

用户提供完整提交信息时保留原文。需要起草时，先暂存本次改动，再按[提交草稿](../references/mcp-tools.md#提交草稿)调用 `generate_git_commit_message`。确认 `adoptable=true` 后对照暂存内容审阅候选。生成失败按[恢复](recovery.md)处理。

提交需获得对应授权并通过项目检查。分别完成[分支](../references/check-branch-name.md)、[暂存区](../references/check-staged-changes.md)和[提交信息](../references/check-commit-message.md)检查。调用 `commit_repository_changes` 时传入已核对的路径和最终消息，采用生成的草稿时还须传入原始快照。保留正常 [Git Hook](../references/git-hooks.md)。

## 离开条件

成功：暂存内容精确符合范围；提交还须实际成功并核对 OID、消息、内容与后续状态。暂停：检查失败或范围不一致。`committed=true` 且 `ok=false` 表示已提交而回读不全，适用 [恢复](recovery.md)，不直接重试。

## 重新进入条件

暂存内容、目标分支、HEAD、提交信息或相关验证依据变化。
