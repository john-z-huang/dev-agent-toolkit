# Shell 环境与脚本

适用于 Shell 脚本的生成、执行和兼容性验证，也包含通过 Bash 在终端执行 JavaScript 和 Python 的写法。先确认脚本实际运行环境。Python 环境选择见 [`python-environment.md`](python-environment.md)。

## 本机 macOS 环境事实

本机交互 Shell 默认为 Zsh 5.9，系统自带的 `/bin/bash` 和 `/bin/sh` 版本为 `3.2.57(1)-release`。在其他 macOS、容器或远端环境中，按实际可用的 Shell 和版本判断。

## 本地新生成脚本

- 默认生成 Bash 脚本，不生成 Zsh 脚本；不要因为当前终端默认为 Zsh 就改变脚本选择。
- Bash 脚本文件第一行必须使用 `#!/bin/bash` 或 `#!/usr/bin/env bash` 声明运行环境，避免被默认 Zsh 按不兼容语法执行。
- 为本机生成的 Bash 脚本必须兼容 Bash `3.2.57(1)-release`，不使用超过该版本的特性。例如不要使用关联数组、`mapfile` 或 `readarray`。
- 按 shebang 执行可执行脚本，或显式使用适用的 Bash；不要用 `zsh script.sh` 或 `sh script.sh` 验证 Bash 脚本的运行行为。

### 直接在终端运行

本机终端工具提供 `shell` 参数时，每次显式设为 `/bin/bash`。传给工具的命令和交给用户粘贴的内联命令使用同一写法。把下面从 `/bin/bash` 到结束标记的文本直接作为命令，保留真实换行。即使外层工具使用其他解释器，也由系统 Bash 读取正文。

```bash
/bin/bash -s -- 'AGENTS.md' <<'BASH'
# 用一个正则匹配一级或二级标题，竖线只属于模式
grep -nE '^(# |## )' "$1"
BASH
```

- 外层只负责启动 Bash 和传参。`<<'BASH'` 让正文原样交给 Bash。结束标记 `BASH` 顶格独占一行，前后不留空白。Bash 和内嵌代码分别写中文注释。
- 在正文里直接引用 `grep`、`sed`、`jq` 的固定表达式。单引号内再写单引号会结束外层字符串，令正则中的 `|` 变成管道。不要再套 `bash -c`、`eval` 或多层反斜杠。
- `-s --` 后直接传带引号的参数，从 `"$1"` 起读取。只有已有 `bash -c` 的命令字符串后才需要为 `$0` 留位，例如 `_`。脚本文件和 `-s` 均不加这个占位符。将任意原文放在文件或数据流中，不把它插入命令字符串。
- Bash 已从标准输入读取脚本。业务命令需要输入时，在正文内用管道、文件重定向或另一个有独立分隔符的 here-document。要让外部管道直接供给整个脚本时，使用脚本文件。

### 管道状态

只读管道用 `pipefail` 使任一环节失败都能反映在整体状态中。要同时报告各段状态，紧接管道用一次赋值保存 `$?` 和 `PIPESTATUS`。分开赋值、提前打印或先执行其他命令都会覆盖状态。下例需要在失败后取状态，未启用 `set -e`。对写入或联网，先在独立步骤确认上游完整成功，不能靠事后检查阻止已启动的下游。

```bash
/bin/bash -s -- 'a b' 'c|d' <<'BASH'
# 按参数逐行输出并计数，不将数据拼成代码
set -o pipefail
printf '%s\n' "$@" | wc -l
# 在任何其他命令前将整体和两段状态一次性保存
rc=("$?" "${PIPESTATUS[@]}")
printf '整体=%s 输出=%s 计数=%s\n' "${rc[0]}" "${rc[1]}" "${rc[2]}" >&2
exit "${rc[0]}"
BASH
```

### 在终端运行 JavaScript 和 Python

本机 macOS 的 JavaScript 和 Python 命令也通过选定的 Bash 绝对路径启动。先核对项目根目录、运行时版本和依赖环境。JavaScript 示例使用 Node.js，项目指定运行时、版本或模块类型时沿用项目配置。Python 项目使用已确认的项目解释器或项目约定的 `uv run -- python`，独立任务无其他环境要求且兼容 Python 3.14 时可使用 uv 托管环境。

将业务参数逐项加引号传给 Bash，再用 `"$@"` 原样传给语言解释器。以下示例分别用带引号的 `BASH` 与 `JS` 或 `PY` 分隔正文和源码。每个结束标记各占一行。示例假定已核实 `node` 和 `python3`，实际任务按项目要求选择解释器。

#### JavaScript

短代码用 `node -e`，在业务参数前加 `--`，从 `process.argv[1]` 起读取。多行代码用 `node -` 读取带引号的 here-document，此时 `process.argv[1]` 是 `-`，业务参数从 `process.argv[2]` 开始，直接放在 `-` 后。

```bash
/bin/bash -s -- 'docs/my file.txt' <<'BASH'
# 将路径作为单个参数传给 Node.js，保留空格
node - "$@" <<'JS'
// 跳过解释器和标准输入标记，只提取文件名
console.log(require("node:path").basename(process.argv[2]));
JS
BASH
```

#### Python

短代码用 `python -c`，多行代码用 `python -` 读取带引号的 here-document。两种写法都从 `sys.argv[1]` 起读取业务参数。示例中的 `--` 用于结束 `uv run` 的选项，业务参数直接放在 Python 代码字符串或 `-` 后。

```bash
/bin/bash -s -- 'docs/my file.txt' <<'BASH'
# 将路径作为单个参数传给 Python，保留空格
python3 - "$@" <<'PY'
# 只提取文件名，不访问文件系统
import sys
from pathlib import PurePath
print(PurePath(sys.argv[1]).name)
PY
BASH
```

here-document 通过标准输入提供源码。脚本还需要从标准输入读取数据时，用内联代码或脚本文件执行。需要保存、分发或重复运行时，优先交付 `.js`、`.mjs`、`.cjs` 或 `.py` 文件，按目标项目的模块及环境约定选择。用实际目标解释器运行示例，验证参数和输出。

## 已有脚本

运行已有 Zsh 脚本时，确认所用特性不超出本机 Zsh 5.9。超过该版本时，按当前任务的修改范围处理兼容性，不擅自升级 Shell 或重写脚本。

默认生成规则不要求把已有的 `sh`、Bash 或 Zsh 脚本统一改写。先尊重已有 shebang、项目要求和目标环境；需要修复兼容性时，只修改任务涉及的部分。

## Docker 与远端云环境

在 Docker 容器或远端云环境中，默认优先选择 `sh` 作为预期运行脚本的 Shell。确认目标环境中存在 Bash 或 Zsh 等其他 Shell 后，再按任务需要选择。不要将本机的 Shell 路径或版本当作远端可用性的证据。

## 选择与验证案例

| 场景 | 处理 |
|---|---|
| 在本机 Zsh 终端直接运行 Bash 命令 | 用[带引号的 here-document](#直接在终端运行)启动系统 Bash，按 Bash 3.2 验证参数和输出。 |
| 新建本地 Bash 脚本文件 | 生成带 Bash shebang 的 Bash 3.2 兼容脚本。 |
| 本地已有 Zsh 脚本 | 检查 Zsh 5.9 兼容性，按已有 shebang 或显式 Zsh 执行。 |
| 容器或远端尚未确认 Bash/Zsh 可用 | 优先编写可由 `sh` 执行的脚本，不使用 Bash 专属语法。 |
| 已确认目标环境存在 Bash，任务需要其特性 | 可以选择 Bash，并按目标实际版本检查兼容性。 |

语法检查使用目标 Shell 的 `-n`；它只能证明语法可解析，不能单独证明特性兼容或运行行为正确。验证本机 Bash 时核对执行的解释器确为兼容基线，不能仅凭较新 Bash 的语法检查宣称通过 Bash 3.2 验收。

## 依据

本规则迁自本机全局 `AGENTS.md` 的 Shell 章节，迁移范围与验收要求见 [Issue #64](https://github.com/john-z-huang/dev-workflow-standards/issues/64)。
