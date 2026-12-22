# 检查与提交

<!-- 由 scripts/sync_cli_skill.py 按工具与参数原文生成。 -->

## check_branch_names

检查显式分支名，或在未给 branch_names 时读取 repo_path 当前分支；适合准备创建、重命名分支或提交时验证命名规则。不能据此推断分支已存在、已推送或适合合并。repo_path 必须为目标仓库绝对根目录；同时提供 branch_names 与 repo_path 时只检查所列名字。逐项看 checks[].passed/errors；本地结果字段 local_passed=true 才表示本地硬规则通过。通过后还会联网调用 Decisions，结果可能有 decision/ai_status/error_code，顶层 passed 是本地与 AI 合并结果。只读 Git；本地失败会跳过 API，不改分支。最小示例：{"branch_names":["feat/synthetic"]}。Decisions 固定使用 gpt-6-luna，不传推理强度。每次外发的完整 JSON（含自动审核请求）按 UTF-8 最多 1048576 字节。每次请求读取非空 OPENAI_API_KEY 和 OPENAI_BASE_URL，缺失即停止。工具参数不可覆盖配置；用 Client CLI 的 server info 查看初始化指令中的 OpenAI 请求配置。api_timeout 表示内部重试耗尽，禁止自动重试整工具。不读取宿主会话。

- `branch_names`（array / null，可选，默认 `null`）可选的分支名列表；每项按项目硬规则独立检查。null/省略时改为读取 repo_path 当前分支；空列表无效。
- `repo_path`（string / null，可选，默认 `null`）目标仓库绝对根路径。仅 branch_names 为 null 时必须提供；提供名称列表时不会从该仓库读取分支。

## check_commit_message

检查完整提交信息的主题格式、中文说明和禁止署名；适合提交前验证，不用于解释 Git 状态。message 是完整 message，可含正文；空行及左侧去空格后以 # 开头的注释行会在本地检查时忽略。先看 local_passed/errors；只有 local_passed=true 才表示本地硬检查通过，之后才联网请求 Decisions，且模型仍可返回 requires_fix/insufficient_evidence。顶层 passed 是本地与 AI 合并结果，只有 passed=true 可采用为检查通过。不读写仓库；本地失败不联网。示例：{"message":"docs: 更新合成说明"}。Decisions 固定使用 gpt-6-luna，不传推理强度。每次外发的完整 JSON（含自动审核请求）按 UTF-8 最多 1048576 字节。每次请求读取非空 OPENAI_API_KEY 和 OPENAI_BASE_URL，缺失即停止。工具参数不可覆盖配置；用 Client CLI 的 server info 查看初始化指令中的 OpenAI 请求配置。api_timeout 表示内部重试耗尽，禁止自动重试整工具。不调用 Git/GitHub，不读取宿主会话。

- `message`（string，必填）完整提交标题与可选正文；本地检查会跳过空行和左trim后以 # 开头的注释行。

## check_staged_changes

对 repo_path 的暂存区运行固定 `git diff --cached --check`，检查空白错误；适用于 stage 后、commit 前。只读暂存内容，不运行测试或用户命令。repo_path 必须是绝对仓库根目录。passed=true 表示该 Git 检查成功；否则检查 diagnostics/error/exit_code，再修复并重跑。无网络、无写入。额外查询按共享规则执行；工具未暴露时可按相同空白检查条件用 CLI 补足，但本工具实际失败不能改走 CLI 绕过。接口边界：本工具不调用 OpenAI、不读取宿主会话。

- `repo_path`（string，必填）目标 Git 仓库的绝对根路径。

## summarize_git_commit_range

离线概览本地 Git 提交范围。commits 按拓扑从旧到新列出 base..head 的短提交号和主题，不返回正文或补丁。net 统计唯一合并基点到 head 的净改动，key_files 按增删行之和降序、同分按路径排序。重命名保留 previous_path，二进制文件行数为 null。不按文件数或提交数拒绝输入，每次 Git 输出最多 1048576 字节。只读，不联网、不调用模型、不读取未提交内容。仅 ok=true 时采用。空范围、浅仓库、歧义、超限或不可用时返回 error_code。短号仅供展示，不代替写操作要求的完整 OID。示例：{"repo_path":"/workspace/project","base":"1a2b3c4","head":"9d8e7f6"}。接口边界：本工具不调用 OpenAI、不读取宿主会话。

- `repo_path`（string，必填）本地 Git 仓库或工作树的绝对根路径。
- `base`（string，必填）比较起点的完整提交号或可唯一识别的十六进制前缀，至少 7 位。
- `head`（string，必填）范围末端的完整提交号或可唯一识别的十六进制前缀，至少 7 位。
- `key_file_count`（integer / null，可选，默认 `10`）只影响关键文件展示数量，正整数，默认 10，传 null 显示全部净变更文件。

## stage_repository_paths

仅将 paths 明列的普通仓库相对文件路径加入 Git index，适用于确认最终 diff 后的精确暂存。先检查 repo_path 与 paths，并确认用户授权；不会自动加入其他文件。paths 必须非空、唯一、无绝对路径或穿越路径；允许精确 tracked deletion。已有暂存内容会拒绝。仅当 ok=true 且 staged_paths 与请求完全一致时继续提交。会修改本地 index，需要明确用户授权和适用的宿主写入审批；不联网。示例：{"repo_path":"/workspace/repo","paths":["src/example.py"]}。接口边界：本工具不调用 OpenAI、不读取宿主会话。

- `repo_path`（string，必填）目标 Git 仓库的绝对根路径。
- `paths`（array，必填）需要精确暂存的仓库根相对 POSIX 文件路径列表；不得为空、重复、绝对路径、目录或含路径穿越。tracked deletion 可列入。

## commit_repository_changes

仅在用户授权 commit、已审阅暂存差异并通过检查后提交。传完整 message 和已审阅的 expected_snapshot 或 expected_paths。两者都传时均须匹配。提供 expected_snapshot 时，提交前重新比对草稿的分支、HEAD OID 和暂存指纹。快照变化时返回 commit_snapshot_changed。快照复核不限制文件数量，暂存差异最多 1048576 字节，超限返回 commit_snapshot_unavailable。成功需看 ok=true、committed=true 及回读的 commit_oid/message/paths/status。若 committed=true 但 ok=false，提交已发生而后续回读不全，先查仓库，不要重试。会运行 `git commit` 和正常 hooks（hooks 可能执行项目检查或其他副作用），可能创建提交；不绕过 hooks。固定 Git 操作本身不主动访问网络；仓库配置的 hooks 可能有额外效果。需用户授权与适用的宿主写入审批。示例：{"repo_path":"/workspace/repo","message":"docs: 更新合成说明","expected_paths":["README.md"]}。接口边界：本工具不调用 OpenAI、不读取宿主会话。

- `repo_path`（string，必填）目标 Git 仓库的绝对根路径。
- `message`（string，必填）完整提交信息，主题须通过既有本地规则；commit 会正常触发仓库 hooks。
- `expected_paths`（array / null，可选，默认 `null`）已审阅的仓库相对路径集，须与暂存完全相等。仅传入 expected_snapshot 时可省略或为 null。
- `expected_snapshot`（object / null，可选，默认 `null`）可选。原样传入生成工具返回的 snapshot，提交前校验分支、HEAD OID 和暂存指纹。

## configure_project_hooks_path

将目标仓库本地 `core.hooksPath` 固定设为 `.githooks`；仅当本仓库 `.githooks/pre-commit` 和 `commit-msg` wrappers 已存在且用户明确要求启用时使用。不会复制、安装或联网获取 hook。repo_path 为绝对仓库根目录；若当前配置指向其他位置会拒绝覆盖。ok=true 表示仓库本地配置已设定。修改 `.git/config`，需明确授权与适用的宿主写入审批。接口边界：本工具不调用 OpenAI、不读取宿主会话。

- `repo_path`（string，必填）要修改其本地 core.hooksPath 配置的仓库绝对根路径。
