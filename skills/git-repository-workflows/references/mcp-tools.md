# git-repository-workflows 工具参考

通过本地 MCP Client 调用 `dev-agent-toolkit-tools`，仓库工具传入目标 checkout 的绝对 Git 根路径 `repo_path`。

## 提交草稿

在已核实的仓库根目录暂存改动后，通过本地 MCP Client 生成候选。示例服务 ID 为 `dev-agent-toolkit-tools`。

```bash
/bin/bash -c 'exec mcp-client-cli call dev-agent-toolkit-tools generate_git_commit_message --arg repo_path "$PWD"'
```

1. 核对 `result.structuredContent` 中的 `ok` 和 `adoptable` 均为 `true`。对照实际暂存内容审阅 `message`，保留同次返回的 `staged_paths` 与 `snapshot`。
2. 按[暂存与提交](../hooks/git-commit.md)完成分支、暂存区和最终提交信息检查。获得提交授权后，通过同一服务调用 `commit_repository_changes`，用 `--stdin` 或 `--file` 传递 JSON 对象。传入同一 `repo_path`、审阅后的 `message`，将 `staged_paths` 原样传作 `expected_paths`，将 `snapshot` 原样传作 `expected_snapshot`。
3. 服务会在提交前比对分支、HEAD、暂存路径和暂存指纹。快照变化时重新生成并审阅。提交结果不明时按[恢复 Hook](../hooks/recovery.md)核对。

## 检查与只读审计

| 工具 | 输入 | 用途 |
|---|---|---|
| `check_branch_names` | `branch_names?`, `repo_path?` | 校验一组分支名；不传 `branch_names` 时必须传 `repo_path`，检查当前分支。 |
| `check_commit_message` | `message` | 校验提交标题、中文说明和禁止的署名；纯文本操作。 |
| `check_staged_changes` | `repo_path` | 固定执行暂存区空白检查，不运行测试。 |
| `audit_repository_state` | `repo_path` | 读取 Git 根目录、分支、状态、remote 名称及 GitHub Fork/default branch；不输出 remote URL。 |
| `list_repository_worktrees` | `repo_path` | 读取 worktree 路径、HEAD 和分支。 |
| `audit_worktree_base_sync` | `repo_path`, `base_ref`, `remote?` | 本地快照审计 head/base OID、merge-base、ahead/behind 和阻塞状态；`remote=null` 默认不联网、发布状态 unknown，提供已配置 remote 名称时 live 查询同名需求分支的发布状态，不 fetch。 |
| `capture_untracked_file_manifest` | `repo_path` | 返回未忽略未跟踪普通文件的相对路径、SHA-256 和大小；不复制/保存；拒绝符号链接和特殊文件。 |

## 本地 Git 操作

这些操作均要求 Skill 前置授权。切换、拉取、合并、rebase 和复制会先检查工作区状态或身份；冲突时保留现场并停止。

| 工具 | 输入 | 固定动作与边界 |
|---|---|---|
| `stage_repository_paths` | `repo_path`, `paths` | 按显式相对文件路径暂存；拒绝绝对路径、路径穿越、目录、符号链接、重复项和已有暂存内容；只允许经过 index 核验的已跟踪删除；暂存后复核路径集合完全一致。整文件操作，不支持 hunk。 |
| `commit_repository_changes` | `repo_path`, `message`, `expected_paths`, `expected_snapshot?` | 采用生成的草稿时传入原始快照。要求暂存路径与预期集合精确一致，提交信息符合固定格式且 `git diff --cached --check` 通过；调用固定 `git commit -m`，不跳过 hooks，并回读提交 SHA、message、文件和状态。 |
| `switch_repository_branch` | `repo_path`, `branch_name` | 切换到已存在的本地分支；tracked dirt 时拒绝。 |
| `create_repository_branch` | `repo_path`, `branch_name`, `expected_head_oid?` | 从当前 HEAD 原地创建并切换新分支，支持 detached/普通分支及已有修改；以旧 OID 条件的 Git 引用事务保护，不创建其他 checkout。详细约束见下节。 |
| `pull_origin_branch_fast_forward` | `repo_path`, `branch_name` | 当前同名分支执行 `origin` 快进拉取；tracked changes 时拒绝。 |
| `fetch_upstream_branch` | `repo_path`, `branch_name` | 获取 `upstream` 的指定分支；要求 remote 已存在，不合并/推送。 |
| `fetch_repository_branch` | `repo_path`, `remote`, `branch_name` | 获取已配置 remote 的指定分支对象与 FETCH_HEAD，校验不回退后按旧 OID 条件更新明确的 remote-tracking ref；不切换 checkout、不修改本地 base 分支、不合并/推送。采用成功回读的 `fetch_ref`、`fetched_oid` 和 `fetched_at`；失败也可能已获取对象/写入 FETCH_HEAD。 |
| `merge_upstream_branch_fast_forward` | `repo_path`, `branch_name` | 将已获取的 `upstream` 同名分支快进合入当前同名分支；要求工作区干净。 |
| `rebase_repository_branch` | `repo_path`, `branch_name`, `base_branch`, `expected_head_oid?`, `expected_base_oid?`, `old_base_oid?`, `remote?` | 当前干净需求分支 rebase 到核验的本地 base 引用或完整提交 OID；live 核验 remote 上同名分支未发布，已发布或未知时拒绝。可指定旧边界仅重放后续提交；冲突保留现场，不自动恢复。 |
| `merge_repository_branch` | `repo_path`, `branch_name`, `base_ref`, `expected_head_oid`, `expected_base_oid`, `remote?` | 在准确需求 checkout 快进或普通 merge，保留已发布提交；要求显式预期 head/base OID，核对发布状态与远端 tip。冲突保留现场，不自动 rebase 或推送。 |
| `continue_repository_merge` | `repo_path`, `operation_id`, `expected_current_head_oid`, `expected_state_fingerprint` | 核对本服务管理的merge记录及最新快照，要求已解决并正确暂存，再执行一次原生continue；不自动暂存或解决冲突。 |
| `continue_repository_rebase` | 同上 | 核对受管理的简单rebase及最新快照，重新live核实记录中的remote同名分支未发布，再执行一次continue；可能停在下一冲突，不自动循环或skip。 |
| `abort_repository_merge` | 上述四项及必填 `confirm_discard_resolution_work` | 明确授权撤销并确认丢弃本次解决内容后，离线执行一次原生merge abort；核对恢复原分支/head，不清理无关文件。 |
| `abort_repository_rebase` | 同上 | 同样核对受管理rebase及丢弃范围，离线执行原生rebase abort；不以reset、stash或手工元数据改写作为后备。 |
| `create_repository_worktree` | `repo_path`, `target_worktree_path`, `branch_name`, `base_branch` | 在不存在的绝对目标路径创建新分支/worktree；要求起点存在、分支合规且未被检出。 |
| `remove_repository_worktree` | `repo_path`, `target_worktree_path`, `branch_name` | 按精确路径和分支身份移除干净 worktree；不删除本地分支或远端分支，不强制清理。 |
| `copy_untracked_files_to_worktree` | `repo_path`, `target_worktree_path`, `manifest` | 从清单按相对路径复制到同仓库 worktree；复制前复核大小、指纹和未跟踪状态，拒绝覆盖/路径穿越/symlink。失败时可能已有部分文件复制，按返回清单检查。 |
| `configure_project_hooks_path` | `repo_path` | 要求 `.githooks/pre-commit` 和 `commit-msg` 已存在，且配置未指向其他路径；设置仓库本地 `core.hooksPath`。不复制 Hook 资产。 |

### 已有 worktree 的基线同步工具

按 [基线同步策略](worktree-base-sync.md) 选择动作、核对发布状态和验证范围。同步工具不调用 OpenAI、不读会话、不写 Memory。推送及 PR base 更新是独立动作。

- `base_ref` / rebase 的 `base_branch`：明确的本地分支、完整 `refs/heads/...`、`refs/remotes/...` 或完整提交 OID；不接受任意 revision 表达式或命令。使用刚获取的 `fetch_ref` 时同时传 `fetched_oid` 作为预期 base OID。直接使用 OID固定提交时，另行核对其来源引用是否已变化。
- `remote`：已有配置的 remote 名称，不是 URL；审计默认 `null`，表示不联网而非“未发布”。rebase 的默认值为 `origin`；缺少配置、网络失败或结果未知时停止，不提供本地模式豁免。实际 live 查询仅核验该 remote 的同名分支；其他已知 PR、协作者和下游依赖仍由调用方核对。不要将 `null`、空字符串与省略混用。
- `expected_head_oid` / `expected_base_oid`：完整 40/64 位十六进制提交 OID，merge 必填；rebase 可省略或 `null` 以兼容旧调用，但依赖先前审计的同步动作必须提供刚核验的值。可选参数省略时使用调用时捕获的状态，不能据此声称比较过先前审计。写入前状态改变须重新审计。
- `old_base_oid`：rebase 可省略或 `null`；提供时为已核验的旧父分支边界完整 OID，要求属于当前 head 的祖先，用于 `--onto`。工具校验祖先关系，不判断提交的业务归属或证明父 PR 已 squash 集成。
- 审计关系状态为 `up_to_date`（head 包含 base）、`fast_forwardable`（head 落后且可快进）、`diverged`（双方各有独有提交）；`blocked` 表示状态不允许同步，`unknown` 表示所需事实无法确认。`ahead_by` / `behind_by` 相对于所给 base，不能当作相对于远端需求分支的计数。发布状态与提交图关系分别核对。
- `ok=true` 仅表示对应工具的观测或动作及回读满足条件。snapshot/fetch 时间和 OID 不是远端永不变化的保证。失败先检查 `error_code`、冲突路径和 `needs_review`；已执行但回读失败不能当作未发生写入，不盲目重试。成功也不代表项目测试通过。
- fetch 不依赖“没有 `+` 就不会回退”的假设：下载和最终 remote-tracking 引用更新分别核验。旧目标为符号引用、回退/分叉或条件更新时 OID 已改变均停止；下载阶段的对象和 FETCH_HEAD 副作用不自动回滚，也不代表最终目标引用已成功更新。
- 写工具使用共同 Git 目录下的协作锁并在动作前复核状态；这不锁定所有外部 Git 进程或普通文件编辑。默认不更新其他分支，不隐式 stash；正常 hooks 继续执行。受限continue/abort需按下节单独决定和调用，不自动恢复，不封装自动冲突解决或强推。
- 新同步工具的远端 Git 子进程禁止终端凭据提示，超时为 120 秒；超时返回安全错误而非原始远端异常。fetch 超时也可能留下下载对象或 FETCH_HEAD 变化，先回读，不自动重试整个工具。

参数与数据依赖示例（合成数据；按实际所需动作选用，不是固定队列）：

```json
{"repo_path":"/workspace/topic","remote":"origin","branch_name":"main"}
```

以上传给 `fetch_repository_branch`。采用返回的 `fetch_ref` 后审计：

```json
{"repo_path":"/workspace/topic","base_ref":"refs/remotes/origin/main","remote":"origin"}
```

已发布分支将审计得到的完整 `head_oid`、`base_oid` 分别传入 `merge_repository_branch` 的两个必填预期 OID；未发布分支将同样值传入 rebase，且将 `base_ref` 放入兼容参数 `base_branch`。不要复制示例路径或编造 OID。

### 受管理操作的 continue/abort

按 [受限恢复](worktree-recovery.md) 核对可恢复状态、最新审计快照和用户对继续或撤销的独立授权。审计返回的操作 ID 是规范 UUID，head OID 是完整的 40/64 位十六进制值，状态指纹是 64 位小写十六进制 SHA-256，覆盖恢复记录、Git 原生状态、index 和相关工作目录内容。三项都须使用同一次最新审计的原值。

恢复动作写当前 checkout、index 和引用，继续操作可能创建提交，撤销可能丢弃已暂存及未暂存的解决内容。rebase continue 仅联网查询记录中的 remote，其余恢复入口离线。恢复记录由本地代码管理，四个工具均不调用 OpenAI、不读会话、不写 Memory。

`abort_repository_merge` 的参数形状（全部为合成数据，不可代替实际审计值或用户丢弃授权）：

```json
{"repo_path":"/workspace/topic","operation_id":"00000000-0000-4000-8000-000000000072","expected_current_head_oid":"0123456789012345678901234567890123456789","expected_state_fingerprint":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","confirm_discard_resolution_work":true}
```

两个 abort 工具的参数相同；两个 continue 工具省略丢弃确认参数。

### 原地创建工作分支

先调用 `audit_repository_state` 核对准确 checkout、HEAD 状态和仓库范围；在用户已授权原地创建工作分支且适用的宿主写入审批放行后调用 `create_repository_branch`。与切换已有分支、新建 worktree 分开选择，不把此工具当作同步默认分支或 Fork 初始化工具。

- `repo_path`：当前 checkout 的绝对 Git 根路径，必填；不接受子目录或相邻 worktree 代替目标。
- `branch_name`：必填的新本地工作分支名，须符合项目规则及 Git 引用语法，不得已存在，不新建 `main`/`master`。没有强制覆盖、任意 base 或其他 checkout 路径参数。
- `expected_head_oid`：可省略或传 `null`，表示使用本次调用捕获的当前 HEAD；提供时须是完整的 40/64 位十六进制 OID，并与当前 HEAD 一致。空字符串不是 `null`。无论是否提供，写入事务都会校验捕获的旧 OID；HEAD 改指向同 OID 的另一分支不属于 OID 冲突。该条件不保证 HEAD 符号目标身份、ABA 检测或阻止外部进程编辑普通文件。

工具保留 tracked、untracked 和 index 内容，仅通过引用事务创建新分支、更新 HEAD 与正常 reflog；原有分支保持原来的直接引用，不改为跟随新分支的符号引用。事务在更新 HEAD 前明确使用 `option no-deref`，不能仅凭原分支解析出的 OID 相同就判断原引用未变。工具不执行 checkout、stage、commit、push、同步、stash、自动提权或自动回滚。它离线执行本地校验，不调用 OpenAI、GitHub 或 Memory，并显式禁止 lazy fetch；partial clone 缺少必要对象时失败，不隐式从远端补齐。Git 必须支持全局 `--no-lazy-fetch` 选项，以及所需的 `update-ref --stdin` 事务、`option no-deref` 和 `symref-update ... oid` 语法；不支持时停止，不移除保护选项或降级到分步修改。存在有效的 `reference-transaction` Hook 时保守拒绝，以免执行任意额外副作用；不关闭或绕过 Hook。

拒绝锁定 worktree、未完成 merge/rebase 等 Git 操作、冲突 index、引用锁或权限失败等不安全状态。会将 Git 重定向到其他仓库、index、对象目录或 namespace 的环境覆盖也会拒绝。只有 `ok=true` 才可采纳为成功；`created` 的含义如下：

| `ok` / `created` | 含义与下一步 |
|---|---|
| `true` / `true` | 事务成功，且回读确认 HEAD 指向新分支、两者 OID 等于 `start_head_oid`。 |
| `false` / `false` | 在写入前拒绝；查看 `error_code` 和安全错误说明 `error`，处理前置问题。 |
| `false` / `true` | 事务成功，但后续回读未能确认最终状态；不是成功结果，不要再次创建。 |
| `false` / `null` | 写入阶段失败且无法确定最终副作用；先只读核对现场，不得断言分支没有创建。 |

`needs_review=true` 表示需要核对现场，`repo_path`、`branch_name` 和 `start_head_oid` 提供目标与基点信息。失败后保留现场，不因创建状态不明而盲目重试，也不删除分支补偿。引用事务的语法与锁语义依据 [Git update-ref 官方文档](https://git-scm.com/docs/git-update-ref)；不将引用事务描述为普通文件编辑的全局锁。

最小调用示例（合成路径）：

```json
{"repo_path":"/workspace/repo","branch_name":"agent/retain-local-work","expected_head_oid":null}
```
