# 分支与工作树

<!-- 由 scripts/sync_cli_skill.py 按工具与参数原文生成。 -->

## list_repository_worktrees

只读列出 repo_path 仓库的 worktree 路径、HEAD、分支以及 detached/locked 状态，适合创建/删除 worktree 前核对拓扑。repo_path 为绝对仓库根目录。仅在 ok=true 时采用 worktrees 列表；失败看 error。无写入、无网络。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）拥有待列举 worktrees 的 Git 仓库绝对根路径。

## switch_repository_branch

在同一 worktree 切换到已存在的本地 branch_name；用于用户明确要求切换且目标状态已核实的场景，不会自动创建或跟踪 remote 分支。repo_path 为绝对仓库根目录；仅允许当前仓库策略认可的本地名字，且已跟踪暂存/未暂存更改会拒绝（未跟踪文件可以保留）。ok=true 表示切换成功。会改变本地 worktree 检出分支，不联网；需用户明确授权和适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）要切换分支的 worktree 仓库绝对根路径。
- `branch_name`（string，必填）已存在且已核实的本地目标分支名；工具不会自动创建或跟踪远端分支。

## create_repository_branch

在当前 worktree 的现有 HEAD 提交上原子创建本地工作分支并将 HEAD 指向它；适合用户明确要求新建当前点分支且保留当前工作区时。与 switch_repository_branch 不同，本工具不切换到既有分支；与 create_repository_worktree 不同，本工具不创建第二个目录，也不要求选择 base。repo_path 必须是绝对 Git 根目录；branch_name 必须通过项目分支策略和 git check-ref-format，不能为 main/master 或任何已存在/冲突的本地引用。expected_head_oid 省略/null 时由工具捕获当前 HEAD；提供非null值时须为40/64位 hex 且与当前HEAD解析出的commit OID一致，空字符串无效。OID是唯一并发条件：HEAD改指向同OID的另一符号目标仍可通过。要求HEAD是commit、worktree未锁定、index无冲突、无merge/rebase等操作；存在可执行reference-transaction hook或Git环境重定向时在写入前拒绝。Git须支持全局--no-lazy-fetch、update-ref stdin事务及option no-deref/symref-update旧OID条件；不支持时安全失败，不移除保护选项重试。缺失的promisor对象不会隐式取回。允许暂存、未暂存、同文件混合修改和未跟踪文件。成功结果需 `ok=true`、`created=true`，并核对 `start_head_oid`；失败看 `error_code`/`error`。事务失败时 `created=null` 且 `needs_review=true` 表示先核对 refs 再决定重试；事务已成功但回读失败时 `created=true`、`ok=false`，不得盲目重试。只写本地 refs、HEAD及Git可能维护的reflog，不checkout、不改文件/index、不联网、不调用OpenAI。需要用户明确授权和适用的宿主写入审批。最小示例：{"repo_path":"/workspace/repo","branch_name":"feat/synthetic","expected_head_oid":null}。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）目标 Git 仓库或 linked worktree 的绝对根目录；必须精确指向 Git 根，不能传子目录。支持含空格或非 ASCII 字符的路径。
- `branch_name`（string，必填）要创建的本地工作分支名；须通过项目 branch_errors 策略和 git check-ref-format，禁止 main/master、既有分支、符号引用及文件/目录前缀冲突；工具不会选择任意 base。
- `expected_head_oid`（string / null，可选，默认 `null`）可选的 HEAD commit OID；省略或 null 表示由工具捕获调用时HEAD。提供非null值时必须是40/64位十六进制且与当前HEAD OID匹配，空字符串无效。它只约束OID，不约束HEAD符号目标名称；同OID换target可接受。

## create_repository_worktree

从已存在的本地 base_branch 新建本地 branch_name 和 worktree 目录；仅适合用户明确要求使用或创建 worktree 时使用。不会同步 upstream、复制未跟踪文件或开始实现。repo_path 为绝对仓库根目录；target_worktree_path 必须是不存在、位于源仓库目录之外的绝对路径；目标分支须符合项目策略且不存在，不能已被其他 worktree 检出，base_branch 须存在。ok=true 才表示二者创建成功。新增本地分支与目录，需要明确授权和适用的宿主写入审批；不联网。示例：{"repo_path":"/workspace/repo","target_worktree_path":"/workspace/repo-feature","branch_name":"feat/synthetic","base_branch":"main"}。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）源 Git 仓库绝对根路径。
- `target_worktree_path`（string，必填）新 worktree 目标绝对路径；必须不存在且位于源仓库目录之外。
- `branch_name`（string，必填）要新建的本地工作分支名；须符合项目分支规则且当前不存在。
- `base_branch`（string，必填）已存在的本地基分支；不会自动 fetch 或取用 remote ref。

## capture_untracked_file_manifest

为 repo_path 生成未忽略、未跟踪普通文件清单，包含仓库根相对 POSIX path、SHA-256 和字节数；供后续 copy 工具校验使用。不是备份，也不包含 ignored 文件。ok=false 时检查 unsupported_paths；符号链接、特殊文件或无法哈希项不会纳入 entries。只读本地状态与文件内容，无网络/写入。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）读取未忽略未跟踪文件的 Git 仓库绝对根路径。

## copy_untracked_files_to_worktree

按先前 capture_untracked_file_manifest 返回值，将符合 SHA-256/size 的普通未跟踪文件复制到同仓库目标 worktree；用于明确希望把未跟踪输入带入新 worktree 的场景。manifest 每项含仓库相对 POSIX path、64位小写十六进制 sha256、非负字节 size；源文件仍须未跟踪、未忽略且指纹一致。target_worktree_path 须为已存在同仓库 worktree 的绝对路径。目标存在文件、symlink、路径穿越均拒绝，绝不覆盖。仅 ok=true 且 copied 含所有期望路径才完整采用；ok=false 仍可能部分复制，copied仅列已复制项，无自动 rollback。失败先检查 target，再由用户决定是否补做，禁止盲目重跑。会写目标文件但不暂存、不联网；需授权与适用的宿主写入审批。结构示例：{"repo_path":"/workspace/repo","target_worktree_path":"/workspace/repo-feature","manifest":[{"path":"notes/input.md","sha256":"0000000000000000000000000000000000000000000000000000000000000000","size":123}]}；示例摘要和大小仅为占位，实际值必须原样取自 capture_untracked_file_manifest。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）包含 manifest 源文件的 Git 仓库绝对根路径。
- `target_worktree_path`（string，必填）已存在且与源仓库同属一个 Git common-dir 的 worktree 绝对路径。
- `manifest`（array，必填）先前清单中的条目；每项 path 为仓库根相对 POSIX 路径，sha256 为64位小写十六进制，size 为非负字节数。复制前会重新校验源状态与指纹。

## remove_repository_worktree

移除指定的同仓库本地 worktree 目录；仅适用于用户明确要求删除该 worktree 且确认其中无须保留内容。不会删除本地或远端分支，不使用 force。repo_path 是绝对仓库根目录；target_worktree_path 必须是绝对路径且属于同仓库，branch_name 必须匹配目标检出的分支，目标工作区须干净且不能是 repo_path 本身。ok=true 才表示目录移除。删除本地 worktree 目录，需明确用户授权与适用的宿主写入审批；不联网。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）拥有目标 worktree 的源仓库绝对根路径。
- `target_worktree_path`（string，必填）待移除 worktree 的绝对路径；必须是同一 Git common-dir 下、非源仓库本身且干净。
- `branch_name`（string，必填）目标 worktree 当前必须检出的分支名，用于防止删除错目录。
