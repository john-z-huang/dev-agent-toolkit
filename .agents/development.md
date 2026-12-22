# 开发流程

## 准备工作区

同步 [uv 工作区](../packages/pyproject.toml)。所有成员共用 `packages/uv.lock` 和 `packages/.venv`。

```bash
/bin/bash -s -- <<'BASH'
# 按锁文件安装所有工作区成员及开发依赖
uv sync --project packages --all-packages --locked
BASH
```

| 修改目标 | 从这里开始 |
|---|---|
| 本地 CLI、MCP stdio 启动 | [dev-toolkits](../packages/dev-toolkits/src/) 下的 `dev_toolkits_cli` 和 `dev_toolkits_mcp_server_cli` |
| 服务组装、工具注册与说明 | [mcp-server-register](../packages/mcp-server-register/src/mcp_server_register/) |
| 业务逻辑、请求模型、校验和本地桥接 | [mcp-server-tools](../packages/mcp-server-tools/src/mcp_server_tools/) |
| 协议适配、结果序列化、Skills 扩展 | [mcp-server-protocol-impl](../packages/mcp-server-protocol-impl/src/mcp_server_protocol_impl/)，参见[最小服务](../packages/mcp-server-protocol-impl/tests/sample_server.py) |

依赖方向为 `dev-toolkits → mcp-server-register → mcp-server-tools`。注册和工具模块都可依赖协议模块，协议模块禁止导入其他工作区成员。

## 新增或修改工具

1. 按 [MCP 开发规范](mcp-server-guidelines.md)定义类型，在工具模块的对应子包实现方法。两个入口共用 `tool_catalog()`。本地 CLI 直接调用函数，只有桥接方法需要启动 MCP 客户端。
2. 在 [registration.py](../packages/mcp-server-register/src/mcp_server_register/registration.py) 注册方法和副作用注解。工具及参数说明写入 [descriptions.py](../packages/mcp-server-register/src/mcp_server_register/descriptions.py)，服务级指令写入 [instructions.py](../packages/mcp-server-register/src/mcp_server_register/instructions.py)。
3. 核对 [GROUPS](../scripts/sync_cli_skill.py) 中每个公开方法恰好出现一次，重新生成 CLI 参考。用法变化时更新[用户指南](../INSTALL.md#按任务查找用法)。

```bash
/bin/bash -s -- <<'BASH'
# 从工具目录重新生成本地 CLI 的分组参考
uv run --project packages --offline --locked -- python scripts/sync_cli_skill.py
BASH
```

按[测试范围](verification.md#离线测试)补齐用例，核对生成差异并运行检查。涉及依赖或发布文件时另查[打包步骤](distribution.md)。

## 修改 Skill

- 单项指令写在 `skills/<名称>/SKILL.md` 的 `## 适用条件` 标题之前，配套内容放在同目录的 `hooks/` 或 `references/`。
- 公共条件、恢复和交付规则只改 [skills/_shared/](../skills/_shared/)。运行下列命令，将源文件、生成的入口尾部和两个公共 Hook 一起提交。

```bash
/bin/bash -s -- <<'BASH'
# 同步各个 Skill 的公共条件及恢复、交付指引
uv run --project packages --offline --locked -- python scripts/sync_skill_contracts.py
BASH
```

修改 Git 提交钩子时，检查 [.githooks/](../.githooks/) 和 [scripts/](../scripts/) 中对应的校验脚本。
