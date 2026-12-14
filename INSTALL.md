# Dev Agent Toolkit 安装、构建与使用指南

## 首次安装

需要 Git 和 `uv`。发行包要求 Python 3.11 或更新版本，构建和安装由 uv 选择受管 Python。从 `dev-workflow-standards` 迁移时，请先阅读[更名说明](docs/project-rename.md)。

1. 获取源码。已有本地 checkout 时，可以跳过克隆。从本地源码仓库的根目录执行后续命令。

   ```bash
   /bin/bash -c 'git clone https://github.com/john-z-huang/dev-agent-toolkit.git'
   ```

2. 仅在宿主需要本地文件时，从源码安装 Skill 并检查状态。准备[通过 MCP 读取 Skill](#通过-mcp-读取-skill) 时可跳过本步。脚本使用已安装的 Python 3.11 或更新版本，默认目标为 `~/.agents/skills/dev-agent-toolkit`。已有受管安装请按[更新说明](#独立安装-skill)操作。

   ```bash
   /bin/bash ./dev-agent-toolkit-helper skills install
   /bin/bash ./dev-agent-toolkit-helper skills show
   ```

3. 需要使用 MCP 工具时，构建并安装服务端。安装后仅提供 `dev-agent-toolkit-tools`，由客户端无参数启动并通过标准输入输出通信。

   ```bash
   /bin/bash ./dev-agent-toolkit-helper mcp build
   /bin/bash ./dev-agent-toolkit-helper mcp install
   /bin/bash -c 'uv tool list --show-paths'
   /bin/bash -c 'exec dev-agent-toolkit-tools --version'
   ```

4. 安装 [MCP Client CLI](#独立-mcp-client)，用 `uv tool dir --bin` 核对 `dev-agent-toolkit-tools` 的可执行文件路径。在客户端注册表中用同名 ID [登记服务](https://github.com/john-z-huang/mcp-client-cli#注册-server)，或复用已有服务 ID。

5. 通过客户端调用只读工具，核对实际处理请求的服务版本。将示例中的服务 ID 换成注册表中的实际值。

   ```bash
   /bin/bash -c 'exec mcp-client-cli registry list'
   /bin/bash -c 'exec mcp-client-cli call dev-agent-toolkit-tools get_mcp_server_build_info'
   ```

   使用 OpenAI 工具时，启动 CLI 的进程须提供非空的 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL`。模型、代理与超时设置见[配置与请求边界](skills/dev-agent-toolkit/references/openai-workflow-tools.md#配置与请求边界)。

## 按任务查找用法

从 [Skill 入口](skills/dev-agent-toolkit/SKILL.md) 和 [Hook 索引](skills/dev-agent-toolkit/hooks/index.md) 查找操作条件。通过 [MCP Client CLI](skills/dev-agent-toolkit/references/mcp-tools.md#通过本地-mcp-client-调用) 调用本地 STDIO 服务前，先核对服务初始化指令、工具描述和参数 Schema。

| 任务 | 参考文档 |
|---|---|
| 选择工具和查询参数 | [MCP 工具目录](skills/dev-agent-toolkit/references/mcp-tools.md) |
| 管理分支和 worktree | [原地创建工作分支](skills/dev-agent-toolkit/references/mcp-tools.md#原地创建工作分支)、[基线同步](skills/dev-agent-toolkit/references/worktree-base-sync.md)、[冲突恢复](skills/dev-agent-toolkit/references/worktree-recovery.md) |
| 起草提交信息并提交 | [生成、审阅与应用提交草稿](skills/dev-agent-toolkit/references/mcp-tools.md#提交草稿) |
| 起草、修订和发布 Issue 或 PR | [多轮修订草稿](skills/dev-agent-toolkit/references/openai-workflow-tools.md#issuepr-多轮修订草稿)、[GitHub 操作](skills/dev-agent-toolkit/references/github.md) |
| 用命令行补充查询 | [CLI 适用条件](skills/dev-agent-toolkit/references/cli-fallback.md)、[Git 和 gh 只读查询](skills/dev-agent-toolkit/references/read-only-queries.md) |
| 整理历史会话并核对项目记忆 | [会话来源与摘要保存](skills/dev-agent-toolkit/references/session-facts.md)、[会话辅助工具](skills/dev-agent-toolkit/references/mcp-tools.md#会话事实辅助工具)、[Memory 只读工具](skills/dev-agent-toolkit/references/mcp-tools.md#项目-memory-只读工具) |
| 使用 OpenAI 工具 | [API 输入审核](skills/dev-agent-toolkit/references/api-input-review.md)、[判断与内容生成](skills/dev-agent-toolkit/references/openai-workflow-tools.md)、[公开网络搜索](skills/dev-agent-toolkit/references/web-search.md) |
| 开发和验证 Toolkit 本身 | [仓库开发入口](AGENTS.md) |

## 构建与安装 MCP Server

仓库根目录的 [`dev-agent-toolkit-helper`](dev-agent-toolkit-helper) 是随源码提供的 Bash 脚本。先选命令组 `mcp` 或 `skills`，再写动作和选项。在命令组或动作后加 `--help` 可查看对应帮助。从其他目录运行时，使用脚本的绝对路径。

按[首次安装](#首次安装)第 3 步构建和安装。`mcp build` 调用 `scripts/build.sh` 构建 [uv 工作区](packages/pyproject.toml)中的 [CLI 项目](packages/cli/pyproject.toml)，将 sdist 和 wheel 写入 `dist/`。`mcp install` 默认选取当前版本的 wheel。重装同版本用 `mcp install --force`，指定其他 wheel 时把文件路径放在安装选项之后。

wheel 包含全部内部模块和构建时的 Skill 快照。安装时由 uv 解析第三方依赖，仅安装 `dev-agent-toolkit-tools` 一个命令。用 `--help` 查看启动选项，`--version` 查看安装版本。注册 MCP 服务时将参数列表留空。升级服务端会更新内置快照，保留已独立安装的 Skill。详见[项目工具合同](skills/dev-agent-toolkit/hooks/install-tooling.md)。

## 通过 MCP 读取 Skill

使用支持 [SEP-2640](https://modelcontextprotocol.io/extensions/skills/overview) 的客户端，确认 `server info` 显示协议版本 `2026-07-28`、`resources` 和 `extensions["io.modelcontextprotocol/skills"].directoryRead: true`。以下示例依次查询已知入口、浏览根目录和读取一个 Hook。

```bash
/bin/bash -c 'exec mcp-client-cli server info dev-agent-toolkit-tools'
/bin/bash -c 'exec mcp-client-cli request dev-agent-toolkit-tools skills/get --json "$1"' _ '{"uri":"skill://dev-agent-toolkit/SKILL.md"}'
/bin/bash -c 'exec mcp-client-cli request dev-agent-toolkit-tools resources/directory/read --json "$1"' _ '{"uri":"skill://dev-agent-toolkit"}'
/bin/bash -c 'exec mcp-client-cli request dev-agent-toolkit-tools resources/read --json "$1"' _ '{"uri":"skill://dev-agent-toolkit/hooks/index.md"}'
```

`skills/list` 返回同一条目，包括完整 YAML 前置元数据和按 URI 排序的文件清单。每个文件都标有原始字节数和 SHA-256 摘要。`resources/list` 只展示入口。目录 URI 末尾不加斜杠，逐层读取 `inode/directory` 子项即可浏览辅助文件。服务端只提供文本，包括两份 Python 脚本。内容核验、授权、安装、激活和执行由宿主负责。

## 独立 MCP Client

[MCP Client CLI](https://github.com/john-z-huang/mcp-client-cli) 已迁至独立仓库。已有安装可用 `mcp-client-cli registry list` 核对注册表。首次安装时运行以下命令。

```bash
/bin/bash -c 'exec uv tool install --managed-python git+https://github.com/john-z-huang/mcp-client-cli.git'
/bin/bash -c 'exec mcp-client-cli --help'
```

直接使用 `mcp-client-cli` 调用已登记的服务。源码安装、wheel 构建和 Python API 见 [客户端文档](https://github.com/john-z-huang/mcp-client-cli#安装)。

## 独立安装 Skill

本地 Skill 和服务端内置快照分别更新。首次安装见[首次安装](#首次安装)第 2 步。更新时在源码仓库根目录预览、执行并核对状态。

```bash
/bin/bash ./dev-agent-toolkit-helper skills update --dry-run
/bin/bash ./dev-agent-toolkit-helper skills update
/bin/bash ./dev-agent-toolkit-helper skills show
```

通过 `--target` 选择其他仓库外目录时，每次使用同一目标。脚本会保留本地修改并拒绝覆盖。详见 [Skill 合同](skills/dev-agent-toolkit/hooks/install-skill.md)。

## 迁移全局 AGENTS.md 管理

全局指令模板和命令已迁至 [Global Instructions Manager](https://github.com/john-z-huang/global-instructions-manager)。请按独立项目的说明安装工具，先用 `global-instructions-manager show` 核对状态，再用 `global-instructions-manager update --dry-run` 预览。已受管的文件、指纹记录和备份可继续使用。更新 Toolkit 或 Skill 不会改写这些文件。

## 安装排查

### Skill 安装或更新失败

核对本地 Python 版本、源码是否完整以及目标快照状态。见 [Skill 安装排查](skills/dev-agent-toolkit/references/installation.md)。

### CLI 缺少 OpenAI 环境变量

检查启动 CLI 的进程是否持有非空变量，以及实际服务声明的变量名。环境变更后使用新会话。见 [客户端环境传递与排查](skills/dev-agent-toolkit/references/openai-workflow-tools.md#本地-mcp-client-环境传递与排查)。
