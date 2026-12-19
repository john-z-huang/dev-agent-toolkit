# 仓库结构与开发流程

本文件说明本仓库的目录、uv 工作区和若干历史实现决定。用户安装与使用说明见 [安装与构建指南](../INSTALL.md)。

## 目录结构

- [八个独立入口](../README.md#按任务选择-skill)位于 `skills/<name>/SKILL.md`。按需选择同目录的 `hooks/` 和 `references/`。
- 公共条件、恢复和交付只编辑 `skills/_shared/`。改动后从仓库根运行 `/bin/bash -c 'uv run --project packages --offline --locked -- python scripts/sync_skill_contracts.py'`，将生成的入口尾部及两个 Hook 与源文件一起交付。
- [`packages/`](../packages/pyproject.toml) 是 uv 工作区，包含 CLI、服务注册、工具实现和 MCP 协议实现四个成员。
- `archive/mcp-server-ts/`：已归档且不再支持的历史 TypeScript MCP 实现；其历史说明见该目录的 [`README.md`](../archive/mcp-server-ts/README.md)。
- `scripts/`：构建、Skill 管理脚本和供标准 Git Hook 集成使用的可移植校验资产；`.githooks/`：Hook 入口。
- `.agents/`：本目录，仅用于开发和维护本仓库，不随发行包交付。

## MCP 工作区

在仓库根目录运行 `/bin/bash -c 'cd packages && uv sync --locked'`。工作区根负责成员声明、开发依赖、Ruff 和 ty 配置。所有成员共用 `packages/uv.lock` 和 `packages/.venv`。

| 成员 | Python 包 | 职责 |
|---|---|---|
| [dev-toolkits-cli](../packages/dev-toolkits-cli/pyproject.toml) | `dev_toolkits_cli`、`dev_toolkits_mcp_server_cli` | 本地直接调用、MCP stdio 启动、共用发行包 |
| [mcp-server-register](../packages/mcp-server-register/pyproject.toml) | `mcp_server_register` | 创建服务、集中注册工具、维护服务指令、工具说明与参数 Schema |
| [mcp-server-tools](../packages/mcp-server-tools/pyproject.toml) | `mcp_server_tools` | 业务函数、请求模型、本地校验和本地 MCP 客户端桥接 |
| [mcp-server-protocol-impl](../packages/mcp-server-protocol-impl/pyproject.toml) | `mcp_server_protocol_impl` | 服务构造、工具注册、结果处理、stdio 和可选 Skills 扩展 |

成员目录与发行包同名，Python 导入名使用下划线。本地命令为 `dev-toolkits-cli`，MCP 的启动命令、默认注册 ID 与握手标识均为 `dev-toolkits-mcp-server-cli`。

调用方向为 `dev-toolkits-cli → mcp-server-register → mcp-server-tools`。注册模块和工具模块都直接依赖 `mcp-server-protocol-impl`。两个入口共享 `tool_catalog()`。本地 CLI 按函数签名和类型创建参数与结果模型，直接调用函数。仅桥接工具自身需要加载 MCP 客户端。MCP 入口解析完参数后调用 `run_server()`。注册模块用 `create_server()` 组装工具、说明和 Skill 快照，再交给 `run_stdio()` 启动。

[协议模块](../packages/mcp-server-protocol-impl/src/mcp_server_protocol_impl/) 不得导入其他工作区成员。它通过 `create_mcp_server()`、`ToolSpec` 和 `register_tool()` 适配 MCP SDK。项目传入 `ServerPolicy` 和工具元数据，选择可列出的资源及有严格参数要求的工具。`SkillsExtension` 接收内存快照，发布文件由 [`skill_files.py`](../packages/mcp-server-register/src/mcp_server_register/skill_files.py) 选择。工具模块使用共享的协议类型和序列化接口，自行管理桥接进程及白名单。独立使用方式见[最小服务](../packages/mcp-server-protocol-impl/tests/sample_server.py)。

测试与被测模块放在一起，目录统一命名为 `tests/`。跨层用例按调用入口归属，通用注册、结果和扩展行为在协议模块验证，完整项目的 stdio 用例放在 CLI，调用组装后的进程内 MCP 的用例放在服务注册模块，直接调用工具的用例放在工具模块。同一成员的测试使用相对导入，跨成员共享的夹具放在 [packages/tests/](../packages/tests/)。仓库脚本和 Skill 分别使用 `scripts/tests/` 和 `skills/tests/`。运行方式见[离线测试](verification.md#离线测试)。

### 新增或修改工具

1. 在 [工具包](../packages/mcp-server-tools/src/mcp_server_tools/) 中实现工具。按职责选择 `repository`、`worktree`、`memory`、`openai` 或 `authoring` 子包。服务构建信息、环境发现和本地 MCP 调用也在工具包中。
2. 在 [registration.py](../packages/mcp-server-register/src/mcp_server_register/registration.py) 中注册方法及副作用注解。在 [descriptions.py](../packages/mcp-server-register/src/mcp_server_register/descriptions.py) 中维护工具和参数说明。服务级规则写入 [instructions.py](../packages/mcp-server-register/src/mcp_server_register/instructions.py)。
3. 在 [本地 CLI 参考生成脚本](../scripts/sync_cli_skill.py) 中核对方法分组，使用工作区 Python 运行该脚本，从真实工具描述同步本地 Skill 的方法与参数说明。
4. 同步[工具目录](../INSTALL.md#按任务查找用法)，通过[离线测试](verification.md#离线测试)核对 stdio 初始化、工具发现和调用。修改依赖时，在工作区根运行 `uv lock` 并核对[交付边界](distribution.md)。

## 仓库脚本

仓库根目录的 [`dev-agent-toolkit-helper`](../dev-agent-toolkit-helper) 调用 `scripts/build.sh` 同时构建本地 CLI 和服务端，通过 `uv tool` 安装构建产物，并调用 `scripts/skills.sh` 管理 Skill。用 `/bin/bash ./dev-agent-toolkit-helper --help` 查看选项。具体用法见[安装与构建指南](../INSTALL.md)。

[MCP Client CLI](https://github.com/john-z-huang/mcp-client-cli) 在独立仓库构建和安装。通过客户端注册表调用本地服务。

## 异步与指令迁移（#95 / #96）

以下内容记录当时的实现决定，保留作为历史背景。

OpenAI 工具通过 `AsyncOpenAI` 和 `httpx2.AsyncClient` 原生异步等待；MCP 名称、参数 Schema、注解和返回结构保持兼容，仍一次调用完成后返回。同步本地工具继续由 MCP 工作线程执行；异步服务中的阻塞 Git/gh 查询仅局部交给线程。审核、生成及质量审查保持数据依赖，不自动并行；取消停止后续阶段与重试，通过有界屏蔽清理释放客户端。

请求数据与 JSON Schema 在首次等待前固定，同一请求超时重试复用已审核内容；每次实际请求和重试仍重新读取当前两项环境配置。每次尝试独立创建/关闭客户端，不共享全局连接池；配置轮换后，任务内日志仍脱敏进行中请求的旧配置。审核自身只豁免递归语义审核，不豁免本地检测。

本次移除公开 `decide_skill_workflow` 及固定路由输入/返回字段；调用方直接按当前动作条件选择工具，没有替代路由 API。Python 直接调用联网服务的方法现在需要 `await`，独立脚本可在顶层使用 `asyncio.run`，不能在 MCP 请求内嵌套事件循环。已检查本仓库及可访问的 token-io-decoupling 源码，未发现该外部项目的直接调用；这不证明其他用户没有集成。发布/更新前，下游应迁移同步 Python 调用和已移除的路由接口，旧工作流路径需更新为 Hook 路径。

源码改动不自动安装发布包、更新已安装 Skill 或重新加载 MCP；这些是独立动作。现有 `.githooks` 继续承担本地提交校验，与指令 Hooks 分开。
