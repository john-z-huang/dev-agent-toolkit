# 安装与更新 Skill

## 进入条件

从 Dev Toolkits 源码安装或更新本地指令。无需安装 MCP Server，服务端快照另行更新。

## 执行条件

1. 核对仓库根目录和可由 uv 找到的本地 Python 3.11 以上版本。无选择参数默认全部（等效 `--all`），全量回执读 `skills` 数组。只获准管理一项时用 `--name <名称>`。`--all` 不与 `--name` 或 `--target` 合用。
2. 默认目标为 `~/.agents/skills/dev-agent-toolkit/<名称>/`，父级 `SKILL.md` 只作导航。`--target` 指向仓库外单个 Skill 的完整目录，不生成父级导航，未指定名称时仍选 `local-mcp-tools`。路径不能含 `..` 或符号链接。
3. 在仓库根目录使用 `dev-toolkits-helper` 的 `skills install`，更新时换成 `skills update`。在同一源码和目标上先加 `--dry-run` 预览，不创建目标、文件或锁。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 预览全部入口，单项操作须加 --name 和目标名称
/bin/bash ./dev-toolkits-helper skills install --dry-run
BASH
```

**出现 `replace_directory` 会直接替换默认父目录下的旧版单体安装，删除其中本地改动且不留备份。** 核实覆盖范围和授权后，去掉 `--dry-run` 执行。更新只接受完整的受管副本。部分安装先用 `skills show --all` 核对，按名称分别预览并更新已有项、安装获准的缺项。修改、缺失、额外文件、链接或特殊文件导致拒绝时保留现场，按[安装排查](../references/installation.md)处理。

## 离开条件

执行同一助手的 `skills show`，沿用原选择参数核对目标、来源版本、已安装版本和状态。同版本同内容可返回 `unchanged`。按宿主方式重新加载，核对实际入口。

## 重新进入条件

源码、目标、快照或宿主变更。
