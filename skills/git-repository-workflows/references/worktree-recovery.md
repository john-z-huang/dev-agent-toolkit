# 受限的 merge/rebase 恢复

[基线同步](worktree-base-sync.md)中断后，先保留现场。继续与撤销分别需要明确授权。恢复记录用于核对操作身份，不授予写入或丢弃权限。

## 先确认能否接管

1. 只处理本服务在当前 worktree 发起并记录的简单 merge 或 rebase。手工操作、其他工作树、记录缺失或损坏、与原生 Git 状态不符时停止。不得重建记录或改写 Git 元数据来通过检查。
2. 用操作固定的 base OID 在准确 checkout 调用 `audit_worktree_base_sync`，恢复审计用 `remote=null`。rebase 期间 HEAD 可能暂时分离，按受管记录核实原分支。顶层 `blocked` 阻止新同步。只有 `recovery_context.status=managed_in_progress` 且状态指纹非空，才可准备恢复。
3. 核对操作类型、原分支与起点、当前 HEAD、冲突路径和阻塞项。将同一次审计的操作 ID、当前 HEAD 和状态指纹交给所选工具。解决冲突、暂存、外部修改或再次冲突后必须重新审计。

## 继续或撤销

- 继续前审阅冲突解决内容并精确暂存。仅在已授权的机械修正范围内处理，涉及业务取舍或丢弃提交时先取得决定。暂存被拒时停止，保留正常 Git Hooks。
- 用 `continue_repository_merge` 或 `continue_repository_rebase` 继续一次。后者须联机确认未发布。若遇到下一处冲突，重新判断，不自动循环或跳过提交。
- 只有明确授权丢弃本次已暂存和未暂存的解决内容时，才用 `abort_repository_merge` 或 `abort_repository_rebase`。若不能保留无关修改、未跟踪或忽略文件，停止并报告。

## 核验结果

继续后核实需求分支、目标基线祖先关系和新 HEAD，重新验证。撤销后核对原分支、起点及保留内容。两者都要回读原生操作状态、index、工作目录和恢复记录。

记录可能早于原生操作写入。若动作是否开始、结束或记录清理结果不明，报告已有效果和证据缺口，按[恢复 Hook](../hooks/recovery.md)处理。不要自行删除记录、重试、reset、skip 或 quit。

参见 [Git rebase](https://git-scm.com/docs/git-rebase#_mode_options) 和 [Git merge](https://git-scm.com/docs/git-merge#_options)。
