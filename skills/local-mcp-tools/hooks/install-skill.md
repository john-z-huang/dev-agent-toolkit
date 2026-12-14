# 安装与更新 dev-agent-toolkit Skill

## 进入条件

需要首次部署或更新可被 Code Agent 加载的 Skill 快照，或排查已安装快照。已安装快照需显式更新。

## 执行条件

用 `--name <name>` 选择 Skill，默认只操作 `local-mcp-tools`，目标为 `~/.agents/skills/<name>`。显式 `--all` 才批量处理，不能与单目录 `--target` 合用。旧版快照先用 `show --target` 核对，迁移前用 `--dry-run` 查看受影响文件和能力拆分。新目录独立安装，保留旧版和用户修改，重新发现并分别核验授权。首次安装要求目录尚不存在。用 `--target` 指定独立的仓库外目录，并在预览、正式操作和回读中沿用同一目标。目标路径不得含 `..` 或符号链接。

从核实的源码根目录选择对应命令。根脚本调用 `scripts/skills.sh`，通过 `uv` 查找本地 Python 3.11 或更新版本，直接读取和校验源码中的 Skill，无须安装 MCP Server。安装、更新和 `--dry-run` 使用同一份源码。预览不会创建目标、锁或文件。

```bash
/bin/bash ./dev-agent-toolkit-helper skills install
/bin/bash ./dev-agent-toolkit-helper skills update
/bin/bash ./dev-agent-toolkit-helper skills show
```

更新只接受本工具管理且完整的快照。检测到用户修改、缺失或额外资源、链接或特殊文件时保留现场。发布使用 macOS/Linux 的原子目录操作。按情况查阅 [安装入口排查](../references/installation.md#源码与脚本排查) 或 [锁竞争与中断恢复](../references/installation.md#安装与更新中断处理)。

## 离开条件

用 `/bin/bash ./dev-agent-toolkit-helper skills show` 带上原选择参数，回读目标、来源版本、已安装版本和状态。同版本内容一致时更新可返回 `unchanged`。按宿主支持的方式重新加载 Skill。需要验收可发现性时核对实际 Skill 入口。

## 重新进入条件

目标目录、快照内容、checkout 或宿主变化时重新核对对应项。
