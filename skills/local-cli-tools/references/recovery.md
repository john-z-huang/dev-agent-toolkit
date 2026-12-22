# 恢复操作

<!-- 由 scripts/sync_cli_skill.py 按工具与参数原文生成。 -->

## continue_repository_merge

对本服务启动并记录在当前 worktree gitdir 的简单 merge 执行一次原生 continue。要求由 audit_worktree_base_sync 提供 managed_in_progress recovery_context 和新 fingerprint；调用方先核实当前目录、UUID、HEAD、冲突解决内容。无记录、篡改、跨 worktree、锁、复杂 todo 或旧快照拒绝。continue 要求冲突已解决并暂存；拒绝未合并、未暂存及无关暂存内容。此工具离线；执行本地 Git 写操作，需要用户授权与适用的宿主写入审批；保留正常 hooks，不自动 stage/edit/skip/reset/stash/push，不调用 OpenAI，也不读取宿主会话。成功必须核实分支历史、操作结束及受保护内容并清理记录；needs_review=true 时检查现场，不循环重试。action_started=true 表示 Git 已启动，失败不能假定无副作用；记录清理失败或回读不确定会保留记录。仅受管理简单 merge 或 merge-backend pick-only rebase；exec/edit/reset/merge todo、autostash/updateRefs、混合或无记录操作均拒绝。工作树同步与恢复不限制文件数量。恢复记录最多 256 KiB，单个 Git 原生文件最多 1 MiB，索引最多 16 MiB，单个相关工作文件最多 8 MiB，工作文件合计最多 32 MiB，最多重放 20000 个提交。超限时拒绝操作，忽略与恢复无关的已忽略依赖目录。成功清理当前worktree gitdir记录；失败保留现场，记录和指纹本身不授予写入权限。成功仅 ok=true/completed=true；非零 continue 返回 still_in_progress 与刷新上下文，needs_review=true。合成调用：{"repo_path":"/workspace/topic","operation_id":"11111111-1111-4111-8111-111111111111","expected_current_head_oid":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","expected_state_fingerprint":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}

- `repo_path`（string，必填）必填，当前操作所属 worktree 的绝对仓库根路径；不能传同仓库其他 checkout。
- `operation_id`（string，必填）必填，最新 audit 的 recovery_context.operation_id 标准 UUID；绑定当前 checkout 和具体操作。
- `expected_current_head_oid`（string，必填）必填，最新 audit 的 recovery_context.current_head_oid 完整40/64位 commit OID；操作前重新比较。
- `expected_state_fingerprint`（string，必填）必填，最新 audit.current_state_fingerprint 的64位小写 SHA-256；涵盖记录、原生状态、index、HEAD和相关文件，变化即拒绝。

## continue_repository_rebase

对本服务启动并记录在当前 worktree gitdir 的简单 rebase 执行一次原生 continue。要求由 audit_worktree_base_sync 提供 managed_in_progress recovery_context 和新 fingerprint；调用方先核实当前目录、UUID、HEAD、冲突解决内容。无记录、篡改、跨 worktree、锁、复杂 todo 或旧快照拒绝。continue 要求冲突已解决并暂存；拒绝未合并、未暂存及无关暂存内容。rebase continue 会对记录的 configured remote 做 live 查询，已发布则拒绝；执行本地 Git 写操作，需要用户授权与适用的宿主写入审批；保留正常 hooks，不自动 stage/edit/skip/reset/stash/push，不调用 OpenAI，也不读取宿主会话。成功必须核实分支历史、操作结束及受保护内容并清理记录；needs_review=true 时检查现场，不循环重试。action_started=true 表示 Git 已启动，失败不能假定无副作用；记录清理失败或回读不确定会保留记录。仅受管理简单 merge 或 merge-backend pick-only rebase；exec/edit/reset/merge todo、autostash/updateRefs、混合或无记录操作均拒绝。工作树同步与恢复不限制文件数量。恢复记录最多 256 KiB，单个 Git 原生文件最多 1 MiB，索引最多 16 MiB，单个相关工作文件最多 8 MiB，工作文件合计最多 32 MiB，最多重放 20000 个提交。超限时拒绝操作，忽略与恢复无关的已忽略依赖目录。成功清理当前worktree gitdir记录；失败保留现场，记录和指纹本身不授予写入权限。成功仅 ok=true/completed=true；非零 continue 返回 still_in_progress 与刷新上下文，needs_review=true。记录remote的 live查询最长120秒，配置缺失、查询失败、未知或已发布均拒绝。合成调用：{"repo_path":"/workspace/topic","operation_id":"11111111-1111-4111-8111-111111111111","expected_current_head_oid":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","expected_state_fingerprint":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}

- `repo_path`（string，必填）必填，当前操作所属 worktree 的绝对仓库根路径；不能传同仓库其他 checkout。
- `operation_id`（string，必填）必填，最新 audit 的 recovery_context.operation_id 标准 UUID；绑定当前 checkout 和具体操作。
- `expected_current_head_oid`（string，必填）必填，最新 audit 的 recovery_context.current_head_oid 完整40/64位 commit OID；操作前重新比较。
- `expected_state_fingerprint`（string，必填）必填，最新 audit.current_state_fingerprint 的64位小写 SHA-256；涵盖记录、原生状态、index、HEAD和相关文件，变化即拒绝。

## abort_repository_merge

对本服务启动并记录在当前 worktree gitdir 的简单 merge 执行一次原生 abort。要求由 audit_worktree_base_sync 提供 managed_in_progress recovery_context 和新 fingerprint；调用方先核实当前目录、UUID、HEAD、冲突解决内容。无记录、篡改、跨 worktree、锁、复杂 todo 或旧快照拒绝。abort 丢弃恢复范围内解决工作；必填 strict boolean confirm_discard_resolution_work 必须为 true。此工具离线；执行本地 Git 写操作，需要用户授权与适用的宿主写入审批；保留正常 hooks，不自动 stage/edit/skip/reset/stash/push，不调用 OpenAI，也不读取宿主会话。成功必须核实分支历史、操作结束及受保护内容并清理记录；needs_review=true 时检查现场，不循环重试。action_started=true 表示 Git 已启动，失败不能假定无副作用；记录清理失败或回读不确定会保留记录。仅受管理简单 merge 或 merge-backend pick-only rebase；exec/edit/reset/merge todo、autostash/updateRefs、混合或无记录操作均拒绝。工作树同步与恢复不限制文件数量。恢复记录最多 256 KiB，单个 Git 原生文件最多 1 MiB，索引最多 16 MiB，单个相关工作文件最多 8 MiB，工作文件合计最多 32 MiB，最多重放 20000 个提交。超限时拒绝操作，忽略与恢复无关的已忽略依赖目录。成功清理当前worktree gitdir记录；失败保留现场，记录和指纹本身不授予写入权限。成功仅 ok=true/aborted=true；失败 needs_review 取决于是否已启动Git，不能自动重试。合成调用：{"repo_path":"/workspace/topic","operation_id":"11111111-1111-4111-8111-111111111111","expected_current_head_oid":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","expected_state_fingerprint":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","confirm_discard_resolution_work":true}

- `repo_path`（string，必填）必填，当前操作所属 worktree 的绝对仓库根路径；不能传同仓库其他 checkout。
- `operation_id`（string，必填）必填，最新 audit 的 recovery_context.operation_id 标准 UUID；绑定当前 checkout 和具体操作。
- `expected_current_head_oid`（string，必填）必填，最新 audit 的 recovery_context.current_head_oid 完整40/64位 commit OID；操作前重新比较。
- `expected_state_fingerprint`（string，必填）必填，最新 audit.current_state_fingerprint 的64位小写 SHA-256；涵盖记录、原生状态、index、HEAD和相关文件，变化即拒绝。
- `confirm_discard_resolution_work`（boolean，必填）必填严格布尔值，必须为 true，明确确认丢弃操作范围内的冲突解决工作；false/null/省略/字符串/数字均不允许。

## abort_repository_rebase

对本服务启动并记录在当前 worktree gitdir 的简单 rebase 执行一次原生 abort。要求由 audit_worktree_base_sync 提供 managed_in_progress recovery_context 和新 fingerprint；调用方先核实当前目录、UUID、HEAD、冲突解决内容。无记录、篡改、跨 worktree、锁、复杂 todo 或旧快照拒绝。abort 丢弃恢复范围内解决工作；必填 strict boolean confirm_discard_resolution_work 必须为 true。此工具离线；执行本地 Git 写操作，需要用户授权与适用的宿主写入审批；保留正常 hooks，不自动 stage/edit/skip/reset/stash/push，不调用 OpenAI，也不读取宿主会话。成功必须核实分支历史、操作结束及受保护内容并清理记录；needs_review=true 时检查现场，不循环重试。action_started=true 表示 Git 已启动，失败不能假定无副作用；记录清理失败或回读不确定会保留记录。仅受管理简单 merge 或 merge-backend pick-only rebase；exec/edit/reset/merge todo、autostash/updateRefs、混合或无记录操作均拒绝。工作树同步与恢复不限制文件数量。恢复记录最多 256 KiB，单个 Git 原生文件最多 1 MiB，索引最多 16 MiB，单个相关工作文件最多 8 MiB，工作文件合计最多 32 MiB，最多重放 20000 个提交。超限时拒绝操作，忽略与恢复无关的已忽略依赖目录。成功清理当前worktree gitdir记录；失败保留现场，记录和指纹本身不授予写入权限。成功仅 ok=true/aborted=true；失败 needs_review 取决于是否已启动Git，不能自动重试。合成调用：{"repo_path":"/workspace/topic","operation_id":"11111111-1111-4111-8111-111111111111","expected_current_head_oid":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","expected_state_fingerprint":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","confirm_discard_resolution_work":true}

- `repo_path`（string，必填）必填，当前操作所属 worktree 的绝对仓库根路径；不能传同仓库其他 checkout。
- `operation_id`（string，必填）必填，最新 audit 的 recovery_context.operation_id 标准 UUID；绑定当前 checkout 和具体操作。
- `expected_current_head_oid`（string，必填）必填，最新 audit 的 recovery_context.current_head_oid 完整40/64位 commit OID；操作前重新比较。
- `expected_state_fingerprint`（string，必填）必填，最新 audit.current_state_fingerprint 的64位小写 SHA-256；涵盖记录、原生状态、index、HEAD和相关文件，变化即拒绝。
- `confirm_discard_resolution_work`（boolean，必填）必填严格布尔值，必须为 true，明确确认丢弃操作范围内的冲突解决工作；false/null/省略/字符串/数字均不允许。
