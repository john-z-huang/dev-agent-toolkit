# 构建与安装工具

## 进入条件

用户要求构建、安装、重装或登记服务。先核对项目、版本、uv 工具目录、写入范围和联网授权。[本地 Skill](install-skill.md)独立管理。

## 执行条件

### 本地 CLI 与 MCP Server

1. 在 [Dev Toolkits](https://github.com/john-z-huang/dev-toolkits) 根目录核对 `packages/dev-toolkits/pyproject.toml`。需要新包时构建，检查 `dist/dev_toolkits-<版本>.tar.gz` 和 `dist/dev_toolkits-<版本>-py3-none-any.whl`。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 构建同时包含两个命令的源码包和 wheel
/bin/bash ./dev-toolkits-helper mcp build
BASH
```

2. 用 `uv tool list --show-paths` 和 `uv tool dir --bin` 核对原命令归属。切换模式会替换同一 `dev-toolkits` 环境的命令集合。

| 模式 | 安装范围 |
|---|---|
| `--cli-only` | 仅 `dev-toolkits-cli`。桥接 `call_updated_local_mcp` 缺服务端，返回 `installation_unavailable`。 |
| `--mcp-only` | 仅 `dev-toolkits-mcp-server-cli` |
| `--both` 或省略 | 两个命令 |

3. 替换下例的模式。默认用当前版本 wheel，指定文件时依次传模式、uv 选项和加引号的原始 wheel 路径。确认归属后重装同版本可加 `--force`。单选需本机 Python 3.11 以上，保留 `dist/.install/<命令名>/` 副本供 uv 使用，原始 wheel 不变。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 以双入口为例，确认所选范围后才执行安装
/bin/bash ./dev-toolkits-helper mcp install --both
BASH
```

### MCP Client

已有客户端先检查注册表。获准首次安装时运行下例，用 `--help` 验证。源码构建见[独立客户端说明](https://github.com/john-z-huang/mcp-client-cli#安装)。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 从独立仓库安装 MCP 客户端到 uv 工具环境
uv tool install --managed-python git+https://github.com/john-z-huang/mcp-client-cli.git
BASH
```

### 登记本地服务

先核对 ID 和可执行文件的绝对路径。只登记 `dev-toolkits-mcp-server-cli`，启动参数留空。匹配则复用，否则按授权用 `registry add` 或 `registry update` 提交启动配置。按需指定工作目录，环境变量只传名称，禁止登记凭据。用 `registry get` 回读。

## 离开条件

回读 uv 清单，只对所选命令用 `--version`。本地 CLI 用 `list` 或 `schema` 验证，MCP 用新连接[核对构建与发现](updated-local-mcp.md)。部分成功先回读产物和安装状态。

## 重新进入条件

源码、版本、wheel、安装环境或范围变化。
