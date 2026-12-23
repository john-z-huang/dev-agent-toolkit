# Skill 查阅指南

内联示例采用本机 Homebrew Bash。其他环境请按实测版本调整路径和语法；已有脚本按其解释器约定运行。

先[按任务选择 Skill](../README.md#按任务选择-skill)，再从本地文件或 MCP 服务读取。

## 从本地文件读取

已安装且无需更新时，直接跳到第 4 步。

1. 参照[安装命令](../INSTALL.md#独立安装-skill)，首次安装用 `install`，更新用 `update`。默认选择全部（等效 `--all`）。仅操作一项用 `--name <名称>`。单独传 `--target` 沿用旧版单项行为。
2. 加上 `--dry-run` 预览。若出现 `replace_directory`，先备份要保留的本地改动，安装会覆盖整个旧目录。
3. 确认目标后去掉 `--dry-run` 执行，再用 `show` 核对所选 Skill 的路径和版本。
4. 打开 `~/.agents/skills/dev-agent-toolkit/<名称>/SKILL.md`，按任务查阅其中链接的 Hook 和参考文档。

## 通过 MCP 读取

1. 按[连接与读取步骤](../INSTALL.md#通过-mcp-读取-skill)，用 `server info` 确认服务名为 `dev-toolkits-mcp-server-cli`、协议版本为 `2026-07-28`，并支持 `resources` 和 `io.modelcontextprotocol/skills`。
2. 已有有效清单时直接复用。否则，已知入口 URI 时用 `skills/get`，未知时用 `skills/list` 按名称查找。
3. 用 `resources/read` 读取 `skill://<名称>/SKILL.md`，例如 `skill://local-cli-tools/SKILL.md`。对照清单核对字节数和 SHA-256。
4. 从当前文件所在目录解析相对链接，只读取同一服务、同一 Skill 清单中的资源。

## 测量查阅开销（可选）

准备好 uv 工作区和 `mcp-client-cli` 后，在仓库根目录运行以下命令，查看请求数、响应字节数和耗时。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 使用工作区服务测量 Skill 查阅开销
uv run --project packages --offline --locked -- python scripts/measure_skills.py --timings
BASH
```

测量已登记的服务时，在命令末尾加上 `--server <服务 ID>`。
