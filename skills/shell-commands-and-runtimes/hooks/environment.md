# Python、Node.js 与 Shell 环境

## 进入条件

选择 Python 环境、调整依赖、运行 Python 或进行 Python 项目的格式化与静态检查时查阅 Python 条件。为 Node.js 项目配置、运行或验证 JavaScript、TypeScript 的格式化与静态检查时查阅 Node.js 条件。编写、执行或验证 Shell 脚本及终端命令块时查阅 Shell 条件。

## 执行条件

本机内联命令按[直接在终端运行](../references/shell-environment.md#直接在终端运行)传入。工具的 `shell` 设为 `/bin/bash`，正文用 `/bin/bash -s --` 和带引号的 here-document。参数从 `"$1"` 起，不加 `_`。执行前检查外层没有再包 `-c`，结束标记独占一行，标准输入的用途没有冲突。

按 [Python 环境参考](../references/python-environment.md) 核对项目根及解释器。项目或用户指定的环境优先。

配置或运行 Python 格式化和静态检查时，遵循 [Ruff 与 ty 的命令和配置](../references/python-environment.md#代码格式化与静态检查)。Code Agent 只通过格式化命令修正代码格式，禁止用 Edit、补丁或其他编辑工具手工调整格式。

安装、添加、升级或修复 Modal 依赖，且本地环境需通过网络代理访问 Modal 平台时，同时遵循 [Modal 代理依赖规则](../references/python-environment.md#modal-代理依赖)。不将此规则套用于无关 Python 包或仅远端运行的环境。

按 [Node.js 环境参考](../references/node-environment.md) 核对项目根、Node.js 版本和包管理器，配置或运行 Prettier 与 ESLint。Code Agent 只通过项目的格式化命令修正代码格式，禁止用 Edit、补丁或其他编辑工具手工调整格式。

按 [Shell 参考](../references/shell-environment.md) 选择目标环境、解释器及传参方式。本机 macOS 命令显式使用 Bash 绝对路径。容器和远端以实际 Shell 能力为准，交付脚本时核对 shebang。终端运行 JavaScript 或 Python 时还须核对项目运行时，并遵循 [内联和多行脚本规则](../references/shell-environment.md#在终端运行-javascript-和-python)。

## 离开条件

成功：环境满足声明约束，执行/验证结果来自实际目标环境。暂停：根目录、版本、依赖归属或目标 Shell 无法确认；不自行改约束或以其他环境结果冒充。

## 重新进入条件

解释器、依赖、项目根、目标平台或运行命令的环境要求变化。

出现引号未闭合或正则片段被当成命令时，检查外层 Shell 和正文边界。先核实已执行的步骤与副作用，再按上面的格式修正。不要逐层增加转义或重放结果不明的写入。
