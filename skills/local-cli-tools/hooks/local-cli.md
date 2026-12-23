# 调用本地工具

## 进入条件

用 `dev-toolkits-cli` 直接调用时，先核实目标、权限和副作用。未知工具用 `list`，缺参数定义用 `schema <工具名>`，无需登记服务或 MCP 握手。两个入口共用方法、参数、校验和业务结果，进程状态不共享。不得为复用数据切换入口。

## 执行条件

### 组合参数

在 `call <工具名>` 后传方法本身的参数，区分大小写。省略字段沿用默认值，显式空值用 JSON 的 `null`。

| 选项 | 输入方式 |
|---|---|
| `--arg 字段=文本` | 可重复。只按第一个等号拆分。用点分隔对象字段，如 `request.purpose`。 |
| `--json '对象'` | 顶层参数对象，可含布尔值、整数、数组和嵌套对象。 |
| `--json -` | 从标准输入读整个 JSON 参数对象。 |
| `--stdin 字段` | 将标准输入的 UTF-8 原文作为一个字符串，保留空格、引号和全部换行。 |
| `--stdin-json 字段` | 将标准输入解析成一个 JSON 值，可直接填入对象或数组参数。 |

标准输入只用一次，授权输入与业务数据分开。单文件用 `< "$file"`，命令输出优先用管道。固定参数可用 `--arg` 或 `--json` 补充。可给同一对象传不同字段，禁止重复赋值或把标量当对象。不要传凭据或把输出拼成 Shell 代码。

### 为后续工具传值

按下游 Schema 就地复用正文、差异、路径、快照和标识符，只写增量和转换逻辑。多来源用 jq 一次组装，文本用 `--rawfile`、短串用 `--arg`、JSON 文件用 `--slurpfile`（返回数组）。同一进程复用已验证的 JSON 变量，跨进程用任务私有文件。

1. 仅离线只读且无需中间判断时直接串接工具。写入或联网前，单独完成上游计算，核对退出码、业务状态和完整性。`pipefail` 无法阻止下游提前执行。不要用进程替换隐藏失败。
2. 用 `jq -ec` 提取 JSON 字符串、数组或对象。只投影已核实的必要字段，用 `printf` 送入 `--stdin-json`，完整参数对象用 `--json -`。避免在命令替换中用 `jq -r` 解码正文，以免丢失末尾换行。将原文写入文件时用 `jq -j` 避免追加换行。
3. 完整差异留在本地，候选和审阅提示只展示一次。成功回报必要标识和计数，失败保留原因和实际副作用。

### 生成 Git 提交命令

编写、审计或执行时先读 `git-repository-workflows` 的 `hooks/git-commit.md`。采用审阅库时，仓库参数为 `--arg "repo_path=$CR_REPO"`。用 `printf '%s\n'` 传已校验的 JSON，不重新解码或拼装。每次调用单独赋值，随后在当前 Shell 顶层调用对应的回执函数。交互授权从 `/dev/tty` 单独读取，无法交互时停止。

| 工具 | 命令行参数 | 已通过上游校验的管道输入 |
|---|---|---|
| `stage_repository_paths` | 仓库参数和 `--stdin-json paths` | `"$CR_PATHS"`，本批 JSON 路径数组 |
| `check_staged_changes`、`check_branch_names` | 仅仓库参数 | 无 |
| `generate_git_commit_message` | 仓库参数，采用审阅库时加 `--json '{"compact":true}'` | 无 |
| `check_commit_message` | **只有** `--stdin-json message`，不传仓库参数 | `"$CR_MESSAGE"`，JSON 字符串 |
| `commit_repository_changes` | 仓库参数和 `--json -` | `"$CR_PAYLOAD"`，含 `message`、`expected_snapshot` 的 JSON 对象 |

### 管道示例

遵守目标环境的解释器约定。下例使用已核实的本机 Homebrew Bash 5.x。用引号保护 here-document，首个参数为 `"$1"`。Bash 和内嵌代码分别写中文注释，业务数据另走管道或文件。

```bash
/opt/homebrew/bin/bash -s -- "$PWD" <<'BASH'
# 在仓库根目录执行，原样传入绝对路径，不追加换行
set -o pipefail
printf '%s' "$1" | dev-toolkits-cli call list_repository_worktrees --stdin repo_path
BASH
```

核对 `ok=true`、`repo_path` 和 `worktrees`。审核嵌套输入可组合 `--arg request.purpose=用途` 和 `--stdin request.content`。

### 多轮草稿

只启动一次 `session`。每行发送一个 JSON 对象，如 `{"tool":"get_mcp_server_build_info","arguments":{}}`，逐行读取上一轮结果。修订用返回的草稿 ID、最新版本和新请求 ID。先释放草稿再关闭输入。单次 `call` 退出后草稿失效。

使用 here-document 启动时先用文件描述符 3 保留宿主输入，再交还给会话。标准错误与 JSON 分开。

```bash
/opt/homebrew/bin/bash -s -- 3<&0 <<'BASH'
# 保留同一个 CLI 进程，后续每轮从宿主接收一行 JSON
exec dev-toolkits-cli session <&3 3<&-
BASH
```

## 离开条件

退出 0 时读标准输出的 JSON 业务对象，按方法定义核对 `ok`、`passed`、`status` 或 `adoptable` 等适用字段。上例构建信息只返回 `server_version` 和 `git_commit`，不要求 `ok`。参数、输入或方法名错误退出 2，执行或输出错误退出 1。查标准错误中的 JSON 错误码。会话遇到这些错误会结束，已完成操作仍有效。

## 重新进入条件

参数错误核对当前 Schema。输入或用途变化重查授权和审核。中断、部分成功或结果不明先回读现场。
