# GitHub

<!-- 由 scripts/sync_cli_skill.py 按工具与参数原文生成。 -->

## audit_repository_state

审计指定仓库的本地根路径、当前分支、status 行和 remote 名称，并尝试读取 GitHub 仓库身份/Fork/default branch；适合需要确认当前动作目标时使用。repo_path 必须是绝对仓库根目录。ok=true 只表示本地 `git status` 与 `git remote` 成功；GitHub 数据单独看 github/github_error，可能出现 ok=true 且 github=null、github_error 非空，不能据此声称 GitHub 已核验。remote URL 不返回。只读；会尝试联网 `gh repo view`，无写入。若其他只读查询未被 MCP/已授权 Connector 覆盖，可在当前仓库范围执行受限只读 CLI；先核实范围并遵循共享只读边界。此工具失败、认证/网络问题或状态异常不构成绕过门禁的理由。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）目标 Git/GitHub 仓库绝对根路径；GitHub 查询基于该目录的 gh 上下文。

## audit_issue_pr_policy

联网只读检查用户指定的 GitHub Issue/PR 状态及可选 PR base/head、Issue 关闭引用；适合创建 PR 前按请求范围核验。至少给 issue_number 或 pr_number；expected_base/head 仅可与 pr_number 一起使用。Issue-only 与 PR-only 均有效。只读审计本身会联网查询 GitHub；local_passed=true 表示审计符合本地策略并允许继续调用 OpenAI Decisions，local_passed=false 只阻止 OpenAI 请求，不表示此前没有查询 GitHub。顶层 passed 表示本地审计与 AI 决策均通过；同时检查 decision/ai_status/error_code。只查开放状态、显式期望的 base/head，并仅在同时给 issue_number 与 pr_number 时查 Closes/Fixes/Resolves 引用；不查 CI、labels、mergeability。只读，不修改 GitHub。若需额外只读查询且本工具未覆盖，可按共享规则使用受限 gh CLI；REST `gh api` 须显式 `--method GET`，在已知 endpoint 路径中指明 owner/repo（不是 `--repo` 选项）；GraphQL 限已审阅 query。参数、副作用不明或写入操作不适用。Decisions 固定使用 gpt-6-luna，不传推理强度。每次请求读取非空 OPENAI_API_KEY 和 OPENAI_BASE_URL，缺失即停止。工具参数不可覆盖配置；用 Client CLI 的 server info 查看初始化指令中的 OpenAI 请求配置。api_timeout 表示内部重试耗尽，禁止自动重试整工具。不读取宿主会话或读写 Memory。

- `repo_path`（string，必填）用于解析仓库和 GitHub CLI 上下文的绝对仓库根路径。
- `repo`（string / null，可选，默认 `null`）可选 owner/repo；省略时从 repo_path 仓库解析。
- `issue_number`（integer / null，可选，默认 `null`）可选正数 Issue 编号；提供时只检查该 Issue 的开放状态。Issue-only 请求有效。
- `pr_number`（integer / null，可选，默认 `null`）可选正数 PR 编号；提供时检查开放状态及可选 base/head。与 issue_number 同时提供时还检查 PR 正文关闭引用。
- `expected_base`（string / null，可选，默认 `null`）可选期望 base 名；仅与 pr_number 一起使用并进行精确比较。
- `expected_head`（string / null，可选，默认 `null`）可选期望 head 名；仅与 pr_number 一起使用并进行精确比较。

## list_github_issue_labels

联网只读列出指定 GitHub 仓库最多 100 个 Issue label，适合创建 Issue 前核对可用 label。repo_path 是用于认证/上下文的绝对仓库根目录；repo 可显式指定 owner/repo，否则按本地仓库解析。仅当 ok=true 且 labels 内容已核对时采用；结果最多100项，不代表其余标签不存在。不会创建或修改 labels/GitHub 资源。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）目标仓库绝对根路径，用于校验仓库并提供 gh 上下文。
- `repo`（string / null，可选，默认 `null`）可选 owner/repo；省略时从 repo_path 推断目标 GitHub 仓库。

## create_github_issue

在明确用户授权后，从起草阶段已校验并回读的 title_file 和 body_file 创建 GitHub Issue，默认指派当前 gh 用户。两个路径必须是服务进程可读的 UTF-8 普通文件绝对路径，可位于仓库外。标题文件只含一行非空标题，正文文件须是非空的 .md 或 .markdown。工具只读定稿，通过 gh --title 和 --body-file 提交，不生成或改写文案；文件无效时在联网前返回 ok=false、created=false 和 error。repo_path 为绝对仓库根目录，repo 为 owner/repo；labels 至少一项且须存在于最多读取的前100个 label 中。ok=true 表示创建后回读开放状态、labels、当前用户 assignee 均通过。created=true 且 ok=false 表示已创建但回读未确认，先回读，不可盲目重试。会联网创建 Issue，需明确用户授权和适用的宿主写入审批。示例：{"repo_path":"/workspace/repo","repo":"owner/repo","title_file":"/tmp/github-draft/issue.title.txt","body_file":"/tmp/github-draft/issue.md","labels":["<先从 list_github_issue_labels 核对的精确名称>"]}。文件路径和标签均须换成已核实的实际值。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）作为 gh 上下文的目标仓库绝对根路径。
- `repo`（string，必填）Issue 目标仓库，精确 owner/repo。
- `title_file`（string，必填）必填，已校验并回读的 Issue 标题文件绝对路径。服务须能读取只含一行非空标题的 UTF-8 普通文件。
- `body_file`（string，必填）必填，已校验并回读的 Issue 正文文件绝对路径。服务须能读取非空 UTF-8 .md 或 .markdown 普通文件，可位于仓库外。
- `labels`（array，必填）至少一个精确存在的 label 名称；会从仓库前100项中核对。

## push_issue_branch_to_origin

验证指定 Issue 开放、有 label 且指派给当前 gh 用户后，将当前本地非主分支推到 origin；仅适用于用户明确授权推送并确认关联 Issue。不会 force push。repo_path 绝对仓库根目录；repo 为 owner/repo，issue_number 为正整数，branch_name 必须是当前检出的非 main/master 分支；工作区须完全干净。ok=true 表示 push 命令成功，不代表 PR 已创建。会联网读取 GitHub Issue 并推送远端分支，需明确授权与适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）当前分支所在的本地仓库绝对根路径。
- `repo`（string，必填）Issue 所在 GitHub 仓库，精确 owner/repo。
- `branch_name`（string，必填）要推送的分支；必须是当前检出的非 main/master 分支且工作区干净。
- `issue_number`（integer，必填）须为正数且对应开放、有 label、指派给当前 gh 用户的 Issue。

## create_github_pull_request

为显式 head/base 从起草阶段已校验并回读的 title_file 和 body_file 创建开放 PR，适用于本地验证完成且分支已推送之后。两个路径必须是服务进程可读的 UTF-8 普通文件绝对路径，可位于仓库外。标题文件只含一行非空标题，正文文件须是非空的 .md 或 .markdown 且含指定 Issue 的 Closes/Fixes/Resolves #N 关联。工具只读定稿，通过 gh --title 和 --body-file 提交，不生成或改写文案；文件或关闭关联无效时在联网前返回 ok=false、created=false 和 error。repo_path 为绝对仓库根目录，repo 为 owner/repo；base/head 不同且有效，Issue 必须开放，本地 head 分支须存在。默认指派当前 gh 用户。ok=true 表示回读的 OPEN/base/head/Issue 关联/本人指派均核验成功。created=true 且 ok=false 表示已创建但回读未确认，先回读，不得盲重试。会联网创建 PR，需明确用户授权与适用的宿主写入审批。示例：{"repo_path":"/workspace/repo","repo":"owner/repo","base_branch":"main","head_branch":"feat/synthetic","issue_number":12,"title_file":"/tmp/github-draft/pr.title.txt","body_file":"/tmp/github-draft/pr.md"}。示例正文应含 Closes #12。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）包含本地 head branch 的仓库绝对根路径。
- `repo`（string，必填）PR 目标 GitHub 仓库，精确 owner/repo。
- `title_file`（string，必填）必填，已校验并回读的 PR 标题文件绝对路径。服务须能读取只含一行非空标题的 UTF-8 普通文件。
- `body_file`（string，必填）必填，已校验并回读的 PR 正文文件绝对路径。服务须能读取非空 UTF-8 .md 或 .markdown 普通文件，可位于仓库外。内容须包含 Closes/Fixes/Resolves #<issue_number>。
- `base_branch`（string，必填）PR 目标分支。
- `head_branch`（string，必填）PR 来源分支；本地必须存在且与 base 不同，通常需已推送。
- `issue_number`（integer，必填）关联的正数且开放的 GitHub Issue 编号。

## merge_github_pull_request

在明确授权后合并 GitHub PR；仅用于已审查且允许合并的目标，不会使用 admin/auto 或删远端分支。先联网核验 PR OPEN/MERGEABLE、reviewDecision、required checks。base 为 main 时只允许 squash。当 gh 提示当前 PR 分支没有上报检查或没有上报必需检查时，工具会查询目标分支的保护配置和生效规则。仅在确认未要求检查时继续，查询失败或结果不明时停止。repo_path 为绝对仓库根目录，repo 为 owner/repo，pr_number 正数；merge_method 只能 squash/merge/rebase。ok=true 且 merged=true 表示命令后回读 MERGED 和 base 成功；失败检查 error/checks。成功响应提供合并前 pre_merge_head_oid，供本地清理时精确比对。会联网并改变远端 GitHub 状态、关闭 PR；需明确用户授权和适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）用于 gh 调用的仓库绝对根路径。
- `repo`（string，必填）PR 所属 GitHub 仓库，精确 owner/repo。
- `pr_number`（integer，必填）待合并正数 PR 编号。PR 必须 OPEN、MERGEABLE，且必需检查全部通过或已确认没有必需检查。
- `merge_method`（string，必填）合并方式：squash、merge 或 rebase；base 为 main 时只能 squash。

## cleanup_merged_pr_local_branch

PR 已合并后，将本地仓库切到 PR base、快进同步 origin/base，再删除本地 PR head；只用于用户明确授权的合并后清理，不会合并 PR 或删除远端分支。联网读取 PR 并要求 MERGED、工作区干净；repo_path 为绝对仓库根路径。branch_name 可省略（使用 PR head），若给出必须匹配；merged_head_oid 应为合并前记录的 OID。先尝试安全 `-d`；仅普通删除失败且所给 OID 与当前本地分支 OID 完全相同才用 `-D`。completed=true 表示清理完成；失败时查看 actions，因为可能已切换/拉取 base。操作会联网 pull 并改变本地分支/删除本地分支，需明确授权和适用的宿主写入审批。示例：{"repo_path":"/workspace/repo","pr_number":12,"repo":"owner/repo","branch_name":"feat/synthetic","merged_head_oid":"0000000000000000000000000000000000000000"}；SHA 仅为格式示例，实际值可取自已授权 merge 工具返回的 pre_merge_head_oid。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）需要做合并后本地清理的仓库绝对根路径；工作区必须干净。
- `pr_number`（integer，必填）已合并的正数 PR 编号；工具会联网回读 MERGED 状态与实际 base/head。
- `repo`（string / null，可选，默认 `null`）可选 owner/repo，省略时按 repo_path 解析。
- `branch_name`（string / null，可选，默认 `null`）可选本地 head 分支名；如提供必须与 PR head 一致。
- `merged_head_oid`（string / null，可选，默认 `null`）可选合并前记录的40/64位 hex head OID；仅当 -d 失败且本地OID精确匹配时允许 -D。

## push_fork_main_fast_forward

把已确认 GitHub Fork 的本地 main 快进推送到 origin/main；仅用于用户明确要求同步 Fork 镜像，不用于普通功能分支发布。repo_path 为绝对仓库根目录，repo 为 owner/repo；必须是 Fork、GitHub 默认分支为 main、当前检出 main、工作区完全干净，upstream/main 已是本地 main 祖先，且 origin/upstream remotes 预先存在。ok=true 表示 push 成功，不 force。会联网读取 Fork 信息并更新远端 main，风险高，需明确授权与适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话或 Memory，也不写入 Memory。

- `repo_path`（string，必填）已确认 Fork 的本地仓库绝对根路径；必须检出干净 main。
- `repo`（string，必填）目标 GitHub Fork，精确 owner/repo；其 parent/default branch 会联网核验。
