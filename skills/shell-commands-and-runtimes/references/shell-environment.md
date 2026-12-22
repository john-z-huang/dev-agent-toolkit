# Shell 环境与脚本

## 选择解释器

- 本机 macOS 新脚本默认 Bash，首行用 `#!/bin/bash` 或 `#!/usr/bin/env bash`。兼容 Bash 3.2，避免关联数组、`mapfile` 和 `readarray`。用系统 `/bin/bash` 实测参数和输出，`-n` 只检查语法。
- 已有脚本遵守 shebang 和项目约定。Zsh 核实本机 5.9 兼容性，不擅自升级或改写。
- 容器和远端优先 `sh`，确认目标解释器和版本后才用专属特性。

## 直接在终端运行

1. 本机终端每次将 `shell` 设为 `/bin/bash`，直接传完整命令。使用带引号的 here-document，保留真实换行，结束标记顶格独占一行。Bash 与内嵌代码逐层写中文注释。
2. `-s --` 后从 `"$1"` 读取参数，不加 `_`。原文走位置参数、文件或数据流。不要再套 `bash -c`、`eval` 或多层转义。
3. 外层标准输入已用于脚本。业务输入另用管道、文件重定向或独立分隔符。需要接收外部管道的脚本写成文件。

```bash
/bin/bash -s -- 'AGENTS.md' <<'BASH'
# 用一个正则匹配一级或二级标题，竖线只属于模式
grep -nE '^(# |## )' "$1"
BASH
```

## 管道状态

只读管道启用 `pipefail`。紧接管道用一次赋值同时保存整体和各段状态。下例需要在失败后取值，不启用自动失败退出。下游写入或联网前，必须先独立核实上游完整成功。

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

## 在终端运行 JavaScript 和 Python

先核实项目根、运行时、模块类型和依赖。用 `"$@"` 转发参数。下例假定已核实 `node` 和 `python3`，实际按项目选择[Python 环境](python-environment.md)。

| 执行方式 | 首个业务参数 |
|---|---|
| `node -e`，代码后加 `--` | `process.argv[1]` |
| `node -`，参数紧跟 `-` | `process.argv[2]` |
| `python -c` 或 `python -` | `sys.argv[1]`，uv 的 `--` 放在解释器前 |

```bash
/bin/bash -s -- 'docs/my file.txt' <<'BASH'
# 将路径作为单个参数传给 Node.js，保留空格
node - "$@" <<'JS'
// 跳过解释器和标准输入标记，只提取文件名
console.log(require("node:path").basename(process.argv[2]));
JS
BASH
```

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

程序还要读标准输入时用内联代码或脚本文件。保存、分发或重复运行时按项目约定交付文件，并用目标解释器验证。
