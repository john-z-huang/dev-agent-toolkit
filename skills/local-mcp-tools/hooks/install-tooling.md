# 构建与安装项目工具

## 进入条件

用户要求构建本地 CLI、MCP Server 或 MCP Client 发行包、授权刷新对应的 uv tool，或要求登记已安装的本地服务时使用。日常项目 MCP 调用按[本地 MCP 调用](../SKILL.md#项目-mcp-调用)复用注册项。更新已安装 Skill 时按 [安装与更新索引](index.md#安装与更新) 执行。

## 执行条件

先确认目标项目。本地 CLI 和服务端使用 [dev-toolkits](https://github.com/john-z-huang/dev-toolkits) 仓库，客户端使用 [mcp-client-cli](https://github.com/john-z-huang/mcp-client-cli) 仓库。核对源码 checkout、目标项目的 `pyproject.toml` 版本及 `uv tool dir --bin` 对应的安装环境。构建写入仓库的 `dist/`，安装写入 uv tool 环境。构建或解析依赖可能联网。在源码根目录按目标项目选择命令。

### 本地 CLI 与 MCP Server

按用户要求选择安装范围。只安装 `dev-toolkits-cli` 用 `mcp install --cli-only`，只安装 `dev-toolkits-mcp-server-cli` 用 `mcp install --mcp-only`。默认的 `mcp install` 和显式 `mcp install --both` 都安装两个命令。切换模式会替换同一 uv 工具环境中的命令集合，先核对原有命令归属和允许的变更范围。仅安装本地 CLI 时，本环境没有可供 `call_updated_local_mcp` 启动的服务端。

以下示例同时安装两个命令。单选时使用对应选项，安装后只检查所选命令的版本。

```bash
/bin/bash -s -- <<'BASH'
# 在仓库的 dist 目录构建 dev-toolkits 发行包
/bin/bash ./dev-toolkits-helper mcp build
BASH
/bin/bash -s -- <<'BASH'
# 构建成功并获准安装后，将当前版本的 wheel 安装到 uv 工具环境
/bin/bash ./dev-toolkits-helper mcp install
BASH
/bin/bash -s -- <<'BASH'
# 核对发行包归属及两个命令的版本，不启动服务
set -e
uv tool list --show-paths
dev-toolkits-cli --version
dev-toolkits-mcp-server-cli --version
BASH
```

仓库根目录的 `dev-toolkits-helper` 调用 `scripts/build.sh` 构建 `packages/dev-toolkits`，在 `dist/` 生成 `dev_toolkits-<版本>.tar.gz` 和 `dev_toolkits-<版本>-py3-none-any.whl`。uv 工具清单中的发行包名为 `dev-toolkits`。`mcp install` 默认选取当前版本的 wheel。单选在 `dist/.install/<命令名>/` 保留供 uv 使用的副本，原始 wheel 不变。需要指定 wheel 时，在 `mcp install` 后依次传入所选模式、uv 安装选项和原始 wheel 路径。重装同版本且确认命令归属后可加 `--force`，保留所选模式。

本地 `dev-toolkits-cli` 直接执行工具，无需登记。MCP 只登记 `dev-toolkits-mcp-server-cli`，启动参数留空。迁移时确认启动路径和握手标识，旧连接不会自动切换。`--version` 只核对命令版本。需要安装或更新 Skill 时见 [Skill 安装与更新](install-skill.md)。

### MCP Client

首次安装客户端时，可直接从独立仓库安装并检查 CLI。

```bash
/bin/bash -c 'exec uv tool install --managed-python git+https://github.com/john-z-huang/mcp-client-cli.git'
/bin/bash -c 'exec mcp-client-cli --help'
```

已有安装可用 `mcp-client-cli registry list` 核对注册表。需要从源码刷新工具或构建 wheel 时，按[客户端安装与构建说明](https://github.com/john-z-huang/mcp-client-cli#安装)在客户端仓库执行。

### 登记本地服务

先核对客户端中的服务 ID 和已安装可执行文件的绝对路径。将启动路径、参数及所需工作目录作为配置对象传给 `registry add <服务 ID>`。已有匹配注册项时直接复用，获准修改时用 `registry update <服务 ID>`。启动配置只包含运行服务所需的参数和路径，凭据由服务启动时继承的环境提供。仅传变量名，禁止注册凭据。用 `registry get` 回读，再通过客户端确认工具可发现。

## 离开条件

构建后核对 wheel 和 sdist 路径及版本。安装后用 `uv tool list --show-paths` 确认实际版本和入口，按目标验证入口。安装完成只证明 uv tool 环境已更新。发生部分成功时按 [恢复](recovery.md) 核对已生成产物及已安装版本。

本地调用按需用 `list` 和 `schema` 核对方法。使用 MCP 时按[调用已更新的本地 MCP](updated-local-mcp.md)通过客户端注册项验证新版入口和工具 Schema。

## 重新进入条件

源码 checkout、版本、wheel、uv tool 环境或安装范围变化时，复核受影响部分。
