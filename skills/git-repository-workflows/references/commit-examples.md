# 暂存区预检与提交示例

按[暂存与提交](../hooks/git-commit.md)核实批次及授权。以下按入口选用，不要依次执行三个示例。示例中的 Homebrew Bash 路径仅用于已核实的本机环境。

- `stage_repository_paths` 只暂存指定路径。`check_staged_changes` 接收仓库绝对根路径 `repo_path`，只检查暂存空白问题，项目测试另跑。
- 已有完整消息时跳过起草。否则让 `generate_git_commit_message` 自读暂存差异，默认只传 `repo_path`。核实路径后可加布尔值 `compact=true`，仅将回执中的路径清单换成数量，不缩减模型输入。不重建差异、模板、路径列表、正文或指纹。
- 文件中的提交消息通过内容审核并核实联网授权后，用 `dev-toolkits-cli call check_commit_message --stdin message < "$file"` 原样送检，核对 `passed`。
- 候选和 `review_notes` 只展示一次。保留 JSON 编码，检查回执只给结论。`commit_repository_changes` 须另核提交授权，使用同一份已审消息及原始快照。

## 离线只读预检

按分支定位唯一工作树并检查暂存区，只返回结论，不复制路径，不替代批次审阅。下例在仓库根目录执行。

```bash
/opt/homebrew/bin/bash -s -- 'main' <<'BASH'
# 取工作树清单，任一段失败都不采信结果
set -o pipefail
dev-toolkits-cli call list_repository_worktrees --arg "repo_path=$PWD" |
  jq -ec --arg branch "$1" '
    # 只传唯一匹配的绝对路径
    if .ok != true then error(.error // "工作树查询失败") else .worktrees end |
    map(select(.branch == $branch)) |
    if length == 1 then {repo_path:.[0].path} else error("未唯一匹配分支") end
  ' |
  dev-toolkits-cli call check_staged_changes --json - |
  jq -ec '
    # 此工具的业务结论为 passed
    if .passed == true then {passed} else error(.error // .diagnostics[0] // "暂存检查失败") end'
BASH
```

## 纯 CLI 复用审阅结果

整文件分批脚本的主体片段，不能单独执行。在可信本地脚本启用 `set -euo pipefail`，加载 `git-repository-workflows/scripts/commit-review.sh`（Bash 3.2 可直接加载同目录的 `commit-review_compatible.sh`）并通过 `review_start`。各 `review_*` 须在当前 Shell 顶层独立执行，不放入管道、条件或子 Shell。审阅库从终端读取授权，复用其 Git 和 jq 校验。

```bash
# 本批仓库参数只定义一次，路径数组直接取自已审阅清单
repo_arg=(--arg "repo_path=$CR_REPO")
staged=$(printf '%s\n' "$CR_PATHS" | dev-toolkits-cli call stage_repository_paths "${repo_arg[@]}" --stdin-json paths)
review_staged "$staged"

# 核实暂存内容和外发授权，再检查分支
diff_check=$(dev-toolkits-cli call check_staged_changes "${repo_arg[@]}")
review_diff "$diff_check"
branch_check=$(dev-toolkits-cli call check_branch_names "${repo_arg[@]}")
review_branch "$branch_check"

# 审阅库检查草稿和快照，生成 CR_MESSAGE 和 CR_PAYLOAD
draft=$(dev-toolkits-cli call generate_git_commit_message "${repo_arg[@]}" --json '{"compact":true}')
review_draft "$draft"

# 仅传 JSON 字符串，不传仓库路径，也不重新拼接标题和正文
checked=$(printf '%s\n' "$CR_MESSAGE" | dev-toolkits-cli call check_commit_message --stdin-json message)
review_message "$checked"

# 确认通过且获准提交后，复用原消息和原快照
result=$(printf '%s\n' "$CR_PAYLOAD" | dev-toolkits-cli call commit_repository_changes "${repo_arg[@]}" --json -)
review_result "$result"
```

## MCP 从同一次起草回执提取检查与提交参数

启用 `set -euo pipefail`，分步审阅。外层 `ok=true` 只表示 MCP 调用成功，空暂存区仍报 `no_staged_changes`。同一 Bash 进程复用已核实的服务 `server`、仓库绝对路径 `repo`。跨终端从私有文件重定向读取，不复制到对话。

```bash
# 路径、差异、分支检查和外发授权已通过，仅请求精简回执
client=(mcp-client-cli call "$server")
input=$(jq -nec --arg repo "$repo" '
  # compact 是布尔值
  {repo_path:$repo, compact:true}
')
draft=$(printf '%s\n' "$input" | "${client[@]}" generate_git_commit_message --stdin | jq -ec '
  # 保留整份业务草稿用于审阅，拒绝不可采用的结果
  if .ok == true and .result.isError != true then .result.structuredContent
  else error(.error.code // "起草调用失败") end |
  if .ok == true and .adoptable == true then .
  else error(.error_code // "草稿不可采用，核实缺失事实") end')
```

核对 `staged_path_count`、消息、审阅提示及 `snapshot` 中的 `branch`、`head_oid`、`staged_sha256` 与审阅状态一致。确认可外发再检查消息。

```bash
# 只发送原消息，不重写正文，不把整个草稿交给检查工具
input=$(jq -ec '
  # 保留 JSON 编码和末尾换行
  {message}
' <<< "$draft")
printf '%s\n' "$input" | "${client[@]}" check_commit_message --stdin | jq -e '
  # 同时检查客户端、工具和最终业务结论
  .ok == true and .result.isError != true and .result.structuredContent.passed == true'
```

检查通过、提交另获授权且消息和快照未变才执行下段。

```bash
# 从原草稿取值，检查工具的回执不能替代快照
input=$(jq -ec --arg repo "$repo" '
  # 仅改字段名，保留完整快照
  {repo_path:$repo, message, expected_snapshot:.snapshot}
' <<< "$draft")
result=$(printf '%s\n' "$input" | "${client[@]}" commit_repository_changes --stdin)
```

输入准备失败即停。消息变化重检，快照变化重审并重新起草。提交后核对业务层 `committed`、`ok` 及仓库状态。`committed=true` 且 `ok=false` 表示已提交但回读不全。
