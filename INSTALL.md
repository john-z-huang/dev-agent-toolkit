# 安装与配置 Dev Toolkits

## 首次安装

内联示例采用本机 Homebrew Bash。其他环境请按实测版本调整路径和语法；已有脚本按其解释器约定运行。

先用 `bash --version` 核实版本。下例在 Bash 中用 `"$BASH"` 复用当前解释器，从其他 Shell 调用时换成已核实的 Bash 绝对路径。助手、构建和 Skill 安装脚本的原名入口在 Bash 4.4 及以上运行现代版，3.2 至 4.3 在执行业务前转到同目录的兼容版。助手沿用当前解释器调用对应子脚本。业务失败不会换版重试。

仅有 Bash 3.2 时也可直接执行 `"$BASH" ./dev-toolkits-helper_compatible --help`。独立部署兼容助手时保留 `scripts/build_compatible.sh`、`scripts/skills_compatible.sh` 及原有业务依赖。Git 审阅库使用当前 Shell 的 `source`，其现代版最低为 Bash 4.0。

准备 Git、Bash 和 [uv](https://docs.astral.sh/uv/)。项目要求 Python 3.11 或更新版本。构建和安装工具时由 uv 管理 Python。只安装一个命令或管理本地 Skill 时，uv 还需能在本机找到符合要求的 Python。

已有源码时跳过克隆。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 将项目克隆到当前目录下的 dev-toolkits 文件夹
git clone https://github.com/john-z-huang/dev-toolkits.git
BASH
```

进入仓库根目录 `dev-toolkits/`，再运行下文的助手命令。只需本地指令文件时，直接[安装 Skill](#独立安装-skill)。

## 构建与升级

升级或切换模式前，先按第 3 步查看已安装的命令。若旧发行包 `dev-toolkits-cli` 或 `mcp-server-cli` 仍占用命令，确认可移除后再卸载对应旧包。参见[更名说明](docs/project-rename.md)。

1. 首次安装或更新源码后构建发行包。已有所需的原始 wheel 时跳到第 2 步。

   ```bash
   /opt/homebrew/bin/bash -s -- <<'BASH'
   # 在 dist/ 下生成源码包和包含两个命令的 wheel
   "$BASH" ./dev-toolkits-helper mcp build
   BASH
   ```

2. 选择安装模式。**切换模式会替换同一 uv 工具环境中的命令集合。**

   | 模式 | 安装的命令 |
   |---|---|
   | `--cli-only` | `dev-toolkits-cli` |
   | `--mcp-only` | `dev-toolkits-mcp-server-cli` |
   | `--both`（默认） | 同时安装两个命令 |

   将示例中的 `--both` 换成所选模式。默认使用 `dist/` 中当前项目版本的 wheel，指定其他 wheel 时将路径放在所有选项之后。重装同版本时保留所选模式并加 `--force`。

   ```bash
   /opt/homebrew/bin/bash -s -- <<'BASH'
   # 把所选命令安装到 uv 的 dev-toolkits 工具环境
   "$BASH" ./dev-toolkits-helper mcp install --both
   BASH
   ```

3. 核对 `dev-toolkits` 下的版本和命令路径，再用所选命令的 `--version` 验证安装。

   ```bash
   /opt/homebrew/bin/bash -s -- <<'BASH'
   # 检查实际安装的命令及其归属
   uv tool list --show-paths
   BASH
   ```

单独安装一个命令时，保留 `dist/.install/<命令名>/` 下的安装副本，供 uv 重装。仅安装本地 CLI 时，`call_updated_local_mcp` 会返回 `installation_unavailable`。

只用本地 CLI 可直接[运行示例](README.md#纯本地-cli)。

## 配置 MCP 客户端

在支持 stdio 的客户端中，将启动程序设为 `dev-toolkits-mcp-server-cli` 的绝对路径，启动参数留空。升级后重新连接。

以下示例使用 [MCP Client CLI](https://github.com/john-z-huang/mcp-client-cli)。已安装该客户端时跳过第一步。

1. 安装客户端。

   ```bash
   /opt/homebrew/bin/bash -s -- <<'BASH'
   # 在独立的 uv 工具环境中安装客户端
   uv tool install --managed-python git+https://github.com/john-z-huang/mcp-client-cli.git
   BASH
   ```

2. 用服务端路径连接，无需登记。确认 `result.serverInfo.name` 为 `dev-toolkits-mcp-server-cli`，再[调用工具](README.md#mcp-客户端)。

   ```bash
   /opt/homebrew/bin/bash -s -- <<'BASH'
   # 找不到服务端时停止，避免连接到其他程序
   set -e
   server=$(command -v dev-toolkits-mcp-server-cli)
   mcp-client-cli server info "$server"
   BASH
   ```

如需[登记服务](https://github.com/john-z-huang/mcp-client-cli#注册-server)，先用 `registry list` 和 `registry get` 核对已有配置。确认启动路径一致后，可将示例中的 `"$server"` 换成服务 ID。

### 通过 MCP 读取 Skill

以本地 CLI 指引为例，先查询资源清单。

```bash
/opt/homebrew/bin/bash -s -- '{"uri":"skill://local-cli-tools/SKILL.md"}' <<'BASH'
# 先查询指定 Skill 的清单
set -e
server=$(command -v dev-toolkits-mcp-server-cli)
mcp-client-cli request "$server" skills/get --json "$1"
BASH
```

确认入口 URI 在清单中，再读取正文并按[查阅指南](docs/skills.md#通过-mcp-读取)核对字节数和摘要。

```bash
/opt/homebrew/bin/bash -s -- '{"uri":"skill://local-cli-tools/SKILL.md"}' <<'BASH'
# 只读取清单中已确认的入口
set -e
server=$(command -v dev-toolkits-mcp-server-cli)
mcp-client-cli request "$server" resources/read --json "$1"
BASH
```

## 独立安装 Skill

本地 Skill 与服务端内置快照分别更新。未传选择参数时，`install`、`update`、`show` 默认选择全部 Skill（等效 `--all`），结果位于 `skills` 数组。旧调用方如需维持单项范围及单对象回执，每一步加 `--name local-mcp-tools`。仅获准操作单项时必须明确指定名称。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 只预览安装范围，不写入目标目录
"$BASH" ./dev-toolkits-helper skills install --dry-run
BASH
```

核对目标。若预览显示 `replace_directory`，安装将直接替换整个旧目录且不留备份，先保存需要保留的改动。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 安装预览中选定的 Skill，成功后检查版本和路径
set -e
"$BASH" ./dev-toolkits-helper skills install
"$BASH" ./dev-toolkits-helper skills show
BASH
```

- 部分安装升级时先用 `skills show --all` 核对。已安装的受管项逐项用 `skills update --name <名称>`，缺失项获准后用 `skills install --name <名称>`，均先加 `--dry-run`。全量写入先预检所有目标，逐目录发布，中断后核实已写入项。
- 单传 `--target` 仍只操作 `local-mcp-tools`。自定义路径时，每一步都用 `--target` 指定仓库外单个 Skill 的完整目录，不能与 `--all` 合用。
- 已安装的 Skill 按[本地查阅指南](docs/skills.md#从本地文件读取)更新。遇到错误时，按[安装排查](skills/local-mcp-tools/references/installation.md)检查目标状态。

## 配置 OpenAI 工具

1. 在启动 CLI 或服务端的环境中设置非空的 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL`。不要把密钥写入工具参数或服务登记。
2. 用 MCP Client CLI 启动未登记的服务时，按需加上 `--pass-env OPENAI_API_KEY --pass-env OPENAI_BASE_URL`。更改环境后新建会话。
3. 发送前核对授权和大小。含指令、元数据与转义的完整 JSON 请求按 UTF-8 计量，每次最多 1 MiB，自动审核请求也受此限制。参见[配置与排查](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#配置与请求边界)。

## 按任务查找用法

- [查看工具调用示例](README.md#调用工具)或[按任务选择 Skill](README.md#按任务选择-skill)。
- 离线查看提交范围用 [`summarize_git_commit_range`](skills/local-cli-tools/references/commit.md#summarize_git_commit_range)，传入仓库绝对路径 `repo_path`，以及 `base` 和 `head` 的完整提交号或至少 7 位的唯一短号。需要全部净变化文件时将 `key_file_count` 设为 `null`。
- [起草提交信息](skills/git-repository-workflows/hooks/git-commit.md)用 `generate_git_commit_message`。
- [起草 Issue 或 PR](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#issuepr-多轮修订草稿)用 `generate_skill_content`。如需多轮修订，在同一会话中使用 `start_issue_pr_draft` 和 `revise_issue_pr_draft`。
