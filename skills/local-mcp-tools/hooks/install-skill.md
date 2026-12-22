# 安装与更新 Dev Toolkits 的 Skill

## 进入条件

需要首次部署或更新可被 Code Agent 加载的 Skill 快照，或排查已安装快照。已安装快照需显式更新。

## 执行条件

用 `--name <name>` 选择子 Skill，默认只操作 `local-mcp-tools`。目标为 `~/.agents/skills/dev-agent-toolkit/<name>/`，父级 `SKILL.md` 只提供简介和已安装入口的导航。每个子 Skill 的指令和资源均在自己的目录内。显式 `--all` 才批量处理，不能与 `--name` 或 `--target` 合用。

安装前用 `--dry-run` 核对影响范围。预览中的 `replace_directory` 表示安装会直接覆盖默认父目录中的旧版单体 Skill，清除旧文件和本地改动，不留备份。已安装的子 Skill 用 `update` 更新。用 `--target` 指定单个 Skill 在仓库外的完整目录时，脚本不写父级导航。预览、正式操作和回读沿用同一目标，路径不得含 `..` 或符号链接。

从核实的源码根目录选择对应命令。根脚本调用 `scripts/skills.sh`，通过 `uv` 查找本地 Python 3.11 或更新版本，直接读取和校验源码中的 Skill，无须安装 MCP Server。安装、更新和 `--dry-run` 使用同一份源码。预览不会创建目标、锁或文件。

```bash
/bin/bash -s -- <<'BASH'
# 预览默认子 Skill的目标和覆盖范围
/bin/bash ./dev-toolkits-helper skills install --dry-run
BASH
/bin/bash -s -- <<'BASH'
# 确认预览范围后安装默认子 Skill
/bin/bash ./dev-toolkits-helper skills install
BASH
/bin/bash -s -- <<'BASH'
# 核对默认子 Skill的安装状态和版本
/bin/bash ./dev-toolkits-helper skills show
BASH
/bin/bash -s -- <<'BASH'
# 已有安装先预览默认子 Skill的更新
/bin/bash ./dev-toolkits-helper skills update --dry-run
BASH
/bin/bash -s -- <<'BASH'
# 确认预览范围后更新默认子 Skill
/bin/bash ./dev-toolkits-helper skills update
BASH
```

更新只接受本工具管理且完整的快照。检测到用户修改、缺失或额外资源、链接或特殊文件时保留现场。发布使用 macOS/Linux 的原子目录操作。按情况查阅 [安装入口排查](../references/installation.md#源码与脚本排查) 或 [锁竞争与中断恢复](../references/installation.md#安装与更新中断处理)。

## 离开条件

用 `/bin/bash ./dev-toolkits-helper skills show` 带上原选择参数，回读目标、来源版本、已安装版本和状态。同版本内容一致时更新可返回 `unchanged`。按宿主支持的方式重新加载 Skill。需要验收可发现性时核对实际 Skill 入口。

## 重新进入条件

目标目录、快照内容、checkout 或宿主变化时重新核对对应项。
