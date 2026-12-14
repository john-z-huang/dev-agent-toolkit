# 已有 worktree 的基线同步

适用：需求 worktree 已存在，而其实际目标 base 已合入其他 PR；或用户要求检查、更新该需求分支。只检查已有 checkout 不要求重新创建 worktree，也不授权同步其他 checkout。创建新的 worktree 仍遵循 [`worktree.md`](worktree.md) 的创建前同步门禁。

多个 worktree 共享大部分分支引用，各自的 HEAD、index 和工作目录独立。获取远端引用或更新本地默认分支不会自动让需求分支包含新提交。同步的验收条件是需求分支包含本次核验的目标 base，且自身需求提交得到保留；不是让所有 worktree 的 HEAD 相同。

## 确认目标与授权

- 用 `audit_repository_state` 核对准确的需求 checkout 根路径、仓库身份、默认分支和 Fork parent；用 `list_repository_worktrees` 确认分支所在路径。所有 repo-bound 工具明确传入该目标的绝对 `repo_path`。
- 已有 PR 使用核验过的实际 base；尚无 PR 时，使用用户批准的依赖分支或仓库约定。Fork 核实上游后使用只允许快进的个人维护基线；不得机械地选择 `main`。堆叠 PR 另查实际父分支与旧分叉点，核实 squash 后的提交范围。
- 区分只读审计、fetch 的本地引用写入、merge/rebase 的工作区及历史写入、推送与 PR 更新。只读结果、工具可用或同步成功都不授予后续写入权限；沿用已有明确授权，不扩大到其他分支、checkout 或外部动作。

## 获取基线与审计快照

在需求工作树用 `fetch_repository_branch` 获取实际 base，无须切换其他 checkout。只采用成功回读的引用及 OID。获取失败或结果不明时核对现场，不能用旧缓存替代。

将返回的 `fetch_ref` 交给 `audit_worktree_base_sync` 审计。核对分支、干净状态、提交关系和远端发布证据。仅查本地或联机核验失败时，发布状态仍未知。将此次 head/base OID 传入对应写工具复核，引用移动后重新审计。

## 策略选择

| 已核验状态 | 动作 |
|---|---|
| 需求 head 已包含目标 base | 无需同步；继续检查验证证据是否适用。 |
| head 可快进到 base | 在对应授权内快进；仍使用有前置校验与回读的同步工具。 |
| 未发布需求分支与 base 分叉 | 使用 `rebase_repository_branch`；先核实发布状态，重放自己的需求提交。 |
| 已发布需求分支与 base 分叉 | 使用 `merge_repository_branch`，保留已有公开提交；后续仍使用普通非强制 push。 |
| 发布状态或提交边界不明 | 停止依赖这些事实的修改，补齐证据。 |
| dirty、detached、锁定、未完成操作或冲突 | 保留现场，按 [`恢复条件`](../hooks/recovery.md) 处理。 |

已发布包括已有远端需求分支；已知有 PR、协作者或下游分支消费者时，不能仅凭某个远端同名引用不存在就当作可改写的私有分支。工具的发布状态核验只证明其明确查询的范围，不取代这些已知事实。没有远端配置也不证明历史上从未发布。

当前策略不支持改写已发布分支后的强推；不要为绕过拒绝而删除远端分支、另换推送入口或使用裸 `--force`。merge 失败也不自动切换为 rebase。

## 堆叠分支与 squash

父 PR squash 合入目标分支后，原父提交通常不成为 squash 提交的祖先；不能只凭祖先检查就断言内容尚未集成。先核验父 PR 的合并结果、旧父分支边界及子需求自己的提交范围。

未发布子分支需要迁移时，可使用增强 rebase 的旧边界参数，在新 base 上仅重放属于子需求的提交。边界必须是核验过的具体提交，并满足工具的祖先校验；工具不证明这些提交的业务归属。缺少旧边界或无法排除其他需求时停止，不猜测 merge-base、不重复带入父需求。

已发布子分支继续采用 merge。若这不能得到可独立审查的 PR 差异，报告需要调整的拓扑和差异，等待该调整的明确决定，不悄悄改写公开历史。PR base 更新是独立动作，当前同步工具不执行它。

## 并发、冲突与重新验证

- 同一目标依次集成，只操作下一个待交付的 checkout。协作锁不能阻止外部修改。保留原生 Hooks，不自动 stash、清理、重置或连带改写其他分支。
- 冲突或回读不确定时先核对实际状态，仅在用户明确选择后按[受限恢复](worktree-recovery.md)继续或撤销。
- 在新 head 上验证已包含核实过的 base、需求提交保留，并重跑适用检查。推送或合并前再核对 PR base、head 和远端变化，状态改变后重新评估验证证据。

Git 行为依据：[worktree 引用共享](https://git-scm.com/docs/git-worktree#_refs)、[rebase --onto](https://git-scm.com/docs/git-rebase#_transplanting_a_topic_branch_with_onto)。
