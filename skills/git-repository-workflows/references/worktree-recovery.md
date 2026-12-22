# 恢复受管理的合并或变基

## 审计现场

1. 只接管本服务在当前工作树发起并记录的简单操作。手工操作、记录缺失或损坏、与原生状态不符时停止，不重建记录或改写 Git 元数据。
2. 用操作固定的 base OID 和 `remote=null` 调用 `audit_worktree_base_sync`。顶层 `blocked` 禁止新同步。只有 `recovery_context.status=managed_in_progress` 且指纹非空才可恢复。变基中 HEAD 可暂时分离。
3. 核对类型、原分支与起点、HEAD、冲突路径和阻塞项。每次写入传同次审计的操作 ID、当前 HEAD 和指纹。解决冲突、暂存、外部修改或再冲突后都须重审。

## 继续或中止

- **继续**须明确授权。只做获准的机械修正，业务取舍和丢弃提交另行确认。审阅并精确暂存，保留钩子，暂存被拒即停。重审后调用一次 `continue_repository_merge` 或 `continue_repository_rebase`，变基须联机确认未发布。新冲突不自动循环或跳过。
- **中止**须明确获准丢弃本次已暂存和未暂存的解决内容。确认能保护无关修改、未跟踪和忽略文件后才用 `abort_repository_merge` 或 `abort_repository_rebase`。

## 回读结果

核对原生状态、索引、工作目录和恢复记录。继续后验证分支、新 HEAD 及基线祖先关系并重跑检查。中止后核对原分支、起点和保留项。记录可能早于原生操作写入。起止或清理结果不明时按[失败恢复](../hooks/recovery.md)报告，不自行删除记录、重试、reset、skip 或 quit。
