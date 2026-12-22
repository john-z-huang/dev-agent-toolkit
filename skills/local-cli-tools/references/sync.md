# 同步基线

<!-- 由 scripts/sync_cli_skill.py 按工具与参数原文生成。 -->

## audit_worktree_base_sync

只读审计准确 worktree 的 HEAD、branch、base commit、merge-base、ahead/behind、dirty、操作中、detached 与锁定状态；适用于开始同步前核对本地快照。base_ref 仅接受本地 refs/heads、refs/remotes 下的准确 ref、未带前缀的本地分支名或完整 commit OID，不接受任意 revision 表达式；不会 fetch。remote 省略/null 时不联网且 publication_status=unknown；指定已配置 remote 名称时仅 live 查询当前分支的同名远端 ref，网络/认证失败为 ok=false、status=unknown，不能推断为 unpublished。ok=true 表示审计成功；status 为 up_to_date（base 已是 head 祖先）、fast_forwardable、diverged、blocked 或 unknown。ahead_by/behind_by 始终按 HEAD 相对 base 统计。只读本地 Git；remote 非空时 live 查询最多等待120秒并在 network_accessed 标明联网，不调用 OpenAI，也不读取宿主会话。示例：{"repo_path":"/workspace/repo-feature","base_ref":"refs/remotes/origin/main","remote":"origin"}。接口边界：本工具不调用 OpenAI、不读取宿主会话。恢复审计另返回 recovery_context（status 为 none/managed_in_progress/unmanaged/needs_review）与 current_state_fingerprint。只有 managed_in_progress 提供可调用恢复工具的 operation_id、kind、current_head_oid 及指纹；none 无操作，unmanaged 未由本服务记录，needs_review 需人工核查。顶层 blocked 可因原生冲突操作存在而成立，与 recovery_context 是否可恢复独立；传恢复工具的是 recovery_context.current_head_oid。指纹为有界内容快照，任何解决、暂存或元数据变化后必须重新审计；记录或复杂状态拒绝不构成删除/采用记录的授权。工作树同步与恢复不限制文件数量。恢复记录最多 256 KiB，单个 Git 原生文件最多 1 MiB，索引最多 16 MiB，单个相关工作文件最多 8 MiB，工作文件合计最多 32 MiB，最多重放 20000 个提交。

- `repo_path`（string，必填）要审计的准确 worktree/Git 仓库绝对根目录，不接受子目录。
- `base_ref`（string，必填）目标基线：本地分支名、refs/heads/<name>、refs/remotes/<remote>/<name> 的准确引用，或完整40/64位 commit OID；不接受任意 revision 表达式。
- `remote`（string / null，可选，默认 `null`）可选、已配置的 remote 名称。省略/null 表示纯本地快照且 publication_status=unknown、不联网；非空时联网查询当前分支的同名远端 ref，URL、未配置名称和查询失败均不视为 unpublished。

## pull_origin_branch_fast_forward

将当前已检出的同名分支通过 `git pull --ff-only origin branch_name` 快进同步；适合明确要求从 origin 更新，不能用于非快进合并或其他分支。要求 repo_path 是绝对根路径、branch_name 有效且等于当前分支，跟踪文件无暂存/未暂存更改；未跟踪文件可保留。ok=true 才表示同步成功；失败不尝试非快进替代。会访问 origin 网络并更新本地分支/文件，需要用户授权与适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话。

- `repo_path`（string，必填）当前待同步 worktree 的绝对仓库根路径。
- `branch_name`（string，必填）必须与当前检出的分支同名；固定从 origin 拉取且只允许快进。

## fetch_upstream_branch

从已配置的 upstream 获取指定 branch_name，更新 remote-tracking 信息；适合随后检查或快进合并前，不会合并、推送或创建 remote。repo_path 为绝对仓库根目录；upstream 必须已存在，branch_name 格式有效。ok=true 表示 fetch 成功。会联网，不改工作区文件但更新本地 Git remote refs；这是本地写入，不属于只读 CLI 覆盖，需对应用户授权和适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话。

- `repo_path`（string，必填）已配置 upstream remote 的仓库绝对根路径。
- `branch_name`（string，必填）要从 upstream 获取的远端分支名；只更新 remote-tracking 信息，不合并。

## fetch_repository_branch

从已配置 remote 获取单个准确分支到 refs/remotes/<remote>/<branch>；用于基线核验前刷新远端分支。只接收 remote 名称和合法 branch_name，不接受 URL、任意 refspec 或 Git 参数。工具先将精确分支 fetch 到 FETCH_HEAD/对象库，再拒绝 remote-tracking ref 回退，只在目标不存在或新 tip 为旧 tip 后代时用 OID compare-and-swap 更新该单个 ref。使用空 refmap、关闭 tags/prune/prune-tags/子模块/自动维护，不 checkout、merge、push 或更新其他分支。失败可能已写 FETCH_HEAD 或对象；查看 fetch_head_written、tracking_ref_updated、needs_review 和 error_code 后先只读核验。remote fetch 最多等待120秒，并使用 common-dir 协作锁（不阻止其他 Git、编辑器或文件修改）；会联网并写本地 Git FETCH_HEAD/对象库及成功时单一 remote-tracking ref。工具不调用 OpenAI，也不读取宿主会话。需对应用户授权与适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话。

- `repo_path`（string，必填）目标 Git worktree 的绝对仓库根目录。
- `remote`（string，必填）已配置 remote 的名称，不接受 remote URL；缺失或未配置会拒绝。
- `branch_name`（string，必填）要从 remote 的 refs/heads 获取的合法分支名；工具只请求该分支并将成功 tip 更新至 refs/remotes/<remote>/<branch>。

## merge_upstream_branch_fast_forward

把已 fetch 的 `upstream/branch_name` 快进合入当前同名本地分支；只有明确授权同步且确认基点适合时使用。不会自行 fetch 或创建 merge commit。要求 branch_name 与当前分支一致、工作区完全干净、upstream 已配置且对应 remote ref 已存在；先单独调用 fetch_upstream_branch。ok=true 才表示本地快进完成。会改变本地分支和工作区；使用本地已取回 ref，不额外联网；需授权和适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话。

- `repo_path`（string，必填）待快进同步的本地 worktree 绝对仓库根路径。
- `branch_name`（string，必填）必须与当前检出分支同名，且 upstream/<branch_name> 已由单独 fetch 获取。

## merge_repository_branch

将准确的当前需求分支与已核验 base 合并；用于已发布需求分支需要包含更新后的 base 时保留公开历史。不同于 merge_upstream_branch_fast_forward，本工具支持普通非快进 merge commit；不自动 fetch、push 或回退到 rebase。branch_name 必须等于当前分支；base_ref 仅为准确本地 branch/remote-tracking ref 或完整 commit OID；expected_head_oid 与 expected_base_oid 必须提供准确 40/64 位 OID。remote 默认为 origin，必须是 configured remote；live 同名远端需求 ref 若存在，其 commit 必须本地可读且为当前 head 祖先，否则拒绝。调用前仍需核实已知 PR、协作者及下游消费者。拒绝非空 branch.<current>.mergeOptions 配置，避免它改变合并策略；显式关闭 autostash/squash 并显式提交，使用 `git merge --ff --no-edit --no-overwrite-ignore`，能快进时快进，分叉时创建普通 merge commit。只拒绝与目标变更路径重叠的 ignored 未跟踪文件，正常 hooks 仍运行。ok=true/merged=true 才表示操作与 HEAD、父提交、干净状态回读全部通过；冲突保留现场、不自动 abort/reset/回滚。remote 检查最多等待120秒；写操作持有 common-dir 协作锁，但不能阻止其他 Git、编辑器或文件修改。会联网核验 remote 并修改当前 worktree/ref，可能写 merge commit；不调用 OpenAI，也不读取宿主会话。需要用户授权和适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话。工作树同步与恢复不限制文件数量。恢复记录最多 256 KiB，单个 Git 原生文件最多 1 MiB，索引最多 16 MiB，单个相关工作文件最多 8 MiB，工作文件合计最多 32 MiB，最多重放 20000 个提交。

- `repo_path`（string，必填）目标 Git worktree 的绝对仓库根目录。
- `branch_name`（string，必填）必须与当前检出的本地分支完全相同。
- `base_ref`（string，必填）待合并目标：本地分支名、refs/heads/<name>、refs/remotes/<remote>/<name> 的准确引用，或完整 commit OID；不接受任意 revision 表达式。
- `expected_head_oid`（string，必填）必填的当前 HEAD commit OID；必须是40/64位十六进制，工具会在写入前重新比较。
- `expected_base_oid`（string，必填）必填的 base commit OID；必须是40/64位十六进制，工具会重新解析 base_ref 并比较。
- `remote`（string，可选，默认 `"origin"`）已配置 remote 名称，默认 origin；工具会联网核对当前需求分支同名远端 ref，不能传 URL。

## rebase_repository_branch

将当前 branch_name rebase 到固定 base_branch；仅在指定 configured remote 的 live 查询确认该分支未发布、且用户明确授权改写私有历史时使用。已发布需求分支禁止 rebase；若远端分支存在、网络/认证结果未知或 remote 未配置则拒绝；不能把缺少 remote-tracking ref 当成未发布。保留前三个参数兼容旧调用；expected_head_oid/expected_base_oid 非空时与当前 OID 精确比较；旧 base_branch 仅接受本地分支名、refs/heads、refs/remotes 准确 ref 或完整 commit OID。old_base_oid 可选，必须是当前 head 的祖先 commit；仅当已核实堆叠分支旧边界时才使用，工具不猜边界。运行时禁用 autostash/updateRefs，不绕过正常 hooks；仅拒绝与基线或待重放提交路径重叠的 ignored 未跟踪文件。ok=true/rebased=true 才表示目标祖先、当前分支与干净工作区回读成功；冲突留在现场，返回冲突路径与 needs_review，不自动 continue/abort/reset/回滚。remote 检查最多等待120秒；写操作持有 common-dir 协作锁，但不能阻止其他 Git、编辑器或文件修改。会联网做发布检查并改写当前本地分支历史；不推送、不调用 OpenAI，也不读取宿主会话。需要明确授权及适用的宿主写入审批。示例：{"repo_path":"/workspace/repo","branch_name":"feat/synthetic","base_branch":"refs/remotes/origin/main","expected_head_oid":"0123456789012345678901234567890123456789","expected_base_oid":"abcdefabcdefabcdefabcdefabcdefabcdefabcd","old_base_oid":null,"remote":"origin"}。示例 OID 为合成格式值。接口边界：本工具不调用 OpenAI、不读取宿主会话。工作树同步与恢复不限制文件数量。恢复记录最多 256 KiB，单个 Git 原生文件最多 1 MiB，索引最多 16 MiB，单个相关工作文件最多 8 MiB，工作文件合计最多 32 MiB，最多重放 20000 个提交。

- `repo_path`（string，必填）待 rebase 的 worktree 仓库绝对根路径。
- `branch_name`（string，必填）必须是当前检出的本地需求分支；工具会对 configured remote 做 live 查询并拒绝已发布的同名分支。
- `base_branch`（string，必填）目标基线：本地分支名、refs/heads/<name>、refs/remotes/<remote>/<name> 的准确引用，或完整 commit OID；不接受任意 revision 表达式。
- `expected_head_oid`（string / null，可选，默认 `null`）可选的预期 HEAD OID；null/省略时由工具捕获当前值，非空时必须是40/64位十六进制且与当前 HEAD 精确匹配。
- `expected_base_oid`（string / null，可选，默认 `null`）可选的预期 base OID；null/省略时由工具捕获当前值，非空时必须是40/64位十六进制且与解析出的 base 精确匹配。
- `old_base_oid`（string / null，可选，默认 `null`）可选的已核验旧边界 commit OID，须为当前 head 祖先；仅用于堆叠分支迁移，提供后只重放该边界之后的提交。null/省略不推测旧边界。
- `remote`（string，可选，默认 `"origin"`）已配置 remote 名称，默认 origin；缺失、未配置、网络或认证结果未知时均拒绝 rebase。
