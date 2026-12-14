# Dev Agent Toolkit 安装、构建与使用指南

## 首次安装

需要 Git 和 `uv`。发行包要求 Python 3.11 或更新版本，构建和安装由 uv 选择受管 Python。从 `dev-workflow-standards` 迁移时，请先阅读[更名说明](docs/project-rename.md)。

1. 获取源码。已有本地 checkout 时，可以跳过克隆。从本地源码仓库的根目录执行后续命令。

   ```bash
   /bin/bash -c 'git clone https://github.com/john-z-huang/dev-agent-toolkit.git'
   ```

2. 安装 Skill 并检查状态。默认安装到 `~/.agents/skills/dev-agent-toolkit`。启动器用现有 Python 直接读取 checkout。

   ```bash
   /bin/bash ./dev-agent-toolkit --skills-install
   /bin/bash ./dev-agent-toolkit --skills-show
   ```

3. 需要使用项目 MCP 工具时，从源码仓库根目录构建并安装 MCP Server。构建产物放在 `dist/`，安装时选用与 Server 当前版本匹配的 wheel。

   ```bash
   /bin/bash ./dev-agent-toolkit --help
   /bin/bash ./dev-agent-toolkit --mcp-server-build
   /bin/bash ./dev-agent-toolkit --mcp-server-install
   /bin/bash -c 'uv tool list --show-paths && tool_bin=$(uv tool dir --bin) && "$tool_bin/dev-agent-toolkit" --help'
   ```

4. 安装 [MCP Client CLI](#独立-mcp-client)，用 `uv tool dir --bin` 核对 `dev-agent-toolkit-tools` 的可执行文件路径。在客户端注册表中用同名 ID [登记服务](https://github.com/john-z-huang/mcp-client-cli#注册-server)，或复用已有服务 ID。

5. 通过客户端调用只读工具，核对实际处理请求的服务版本。将示例中的服务 ID 换成注册表中的实际值。

   ```bash
   /bin/bash -c 'exec dev_agent_toolkit_mcp_client_cli registry list'
   /bin/bash -c 'exec dev_agent_toolkit_mcp_client_cli call dev-agent-toolkit-tools get_mcp_server_build_info'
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

`/bin/bash ./dev-agent-toolkit --mcp-server-build` 在仓库的 `dist/` 生成 Server 的 sdist 和 wheel。`/bin/bash ./dev-agent-toolkit --mcp-server-install` 默认安装与 Server 当前版本匹配的 wheel。重装时可加 `--force`，也可显式传入 wheel 路径和 `uv tool install` 选项。旧命令 `--uv-build` 和 `--uv-tool-install` 分别是这两个 Server 命令的别名。详细步骤见 [项目工具合同](skills/dev-agent-toolkit/hooks/install-tooling.md)。

## 独立 MCP Client

[MCP Client CLI](https://github.com/john-z-huang/mcp-client-cli) 已迁至独立仓库。已有安装可以继续使用，命令名、Python 导入路径和注册表位置保持不变。首次安装时运行以下命令。

```bash
/bin/bash -c 'exec uv tool install --managed-python git+https://github.com/john-z-huang/mcp-client-cli.git'
/bin/bash -c 'exec dev_agent_toolkit_mcp_client_cli --help'
```

原启动器的客户端构建、安装和转发选项已移除。直接使用 `dev_agent_toolkit_mcp_client_cli` 调用已登记的服务。源码安装、wheel 构建和 Python API 见 [客户端文档](https://github.com/john-z-huang/mcp-client-cli#安装)。

## 独立安装 Skill

选择 `/bin/bash ./dev-agent-toolkit --skills-install` 或 `/bin/bash ./dev-agent-toolkit --skills-update`。启动器通过 `uv` 查找现有 Python 3.11 或更新版本，从源码管理文档。用 `--skills-show` 回读状态。默认目标为 `~/.agents/skills/dev-agent-toolkit`，也可通过 `--target` 选择独立的仓库外目录。见 [Skill 合同](skills/dev-agent-toolkit/hooks/install-skill.md)。

## 迁移全局 AGENTS.md 管理

全局指令模板和命令已迁至 [Global Instructions Manager](https://github.com/john-z-huang/global-instructions-manager)。原先使用 `--agents-*` 或 `dev-agent-toolkit agents` 的用户，请按独立项目的说明安装工具，先用 `global-instructions-manager show` 核对状态，再用 `global-instructions-manager update --dry-run` 预览。已受管的文件、指纹记录和备份可继续使用。更新 Toolkit 或 Skill 不会改写这些文件。

## 安装排查

### 发布包缺少 Skill 资源

先核对是否使用了完整 wheel 安装的管理 CLI。见 [Skill 命令入口排查](skills/dev-agent-toolkit/references/installation.md#包资源缺失与命令入口排查)。

### CLI 缺少 OpenAI 环境变量

检查启动 CLI 的进程是否持有非空变量，以及实际服务声明的变量名。环境变更后使用新会话。见 [客户端环境传递与排查](skills/dev-agent-toolkit/references/openai-workflow-tools.md#本地-mcp-client-环境传递与排查)。
