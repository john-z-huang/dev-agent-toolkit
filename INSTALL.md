# 安装与构建 Dev Agent Toolkit

## 首次安装

需要 Git 和 `uv`。发行包要求 Python 3.11 或更新版本，构建和安装由 uv 选择受管 Python。Code Agent 通过 MCP Client CLI 调用已安装的本地 STDIO 服务。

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

4. 安装 [MCP Client CLI](#独立-mcp-client)，将已安装的 `dev-agent-toolkit-tools` 登记到客户端注册表。用 `uv tool dir --bin` 核对实际可执行文件路径，在客户端中登记为 `dev-agent-toolkit-tools`，或复用已有服务 ID。配置示例见 [登记下游服务](https://github.com/john-z-huang/mcp-client-cli#注册-server)。

5. 通过客户端调用只读工具，核对实际处理请求的服务版本。已有注册项使用其实际服务 ID。

   ```bash
   /bin/bash -c 'exec dev_agent_toolkit_mcp_client_cli registry list'
   /bin/bash -c 'exec dev_agent_toolkit_mcp_client_cli call dev-agent-toolkit-tools get_mcp_server_build_info'
   ```

   使用 OpenAI 工具时，启动 CLI 的进程须提供非空的 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL`。详见 [客户端环境传递与排查](skills/dev-agent-toolkit/references/openai-workflow-tools.md#本地-mcp-client-环境传递与排查)。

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
