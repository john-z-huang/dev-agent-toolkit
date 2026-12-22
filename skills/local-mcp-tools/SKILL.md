---
name: local-mcp-tools
description: 发现和调用本地 MCP 工具，管理 Dev Toolkits、Skill 和 MCP 的安装与更新。
---

# 连接与调用本地 MCP

1. 用 `registry list` 选服务 ID。首次使用或配置变化时用 `registry get` 核对 `result.config.command`，不显示敏感参数。自定义注册表的 `--registry` 放在子命令前。
2. 没有匹配项时可用可信 stdio 程序的绝对路径。仅未登记的程序可用 `--server-args` 传 JSON 字符串数组。安装、登记和更新须另获授权。
3. 用 `server info` 核实身份。Dev Toolkits 的程序和 `result.serverInfo.name` 都须为 `dev-toolkits-mcp-server-cli`。不符即停。后续请求沿用同一 ID 或路径。
4. 用 `request` 查询方法和资源，核对注解与权限后用 `call` 调工具。字符串用 `--arg NAME VALUE`，其他类型用 `--json`、`--stdin` 或 `--file`。GitHub 操作需已授权的 `gh`。
5. 核对客户端 `ok`。`result.isError=true` 时读 `content`，Dev Toolkits 正常返回时检查 `result.structuredContent` 中的业务结果。其他服务按其 Schema 核对结构化或文本结果。

## 会话与资源

- 独立只读请求可用 `batch`。多轮或分页用 `session open`，同一注册表和服务下传 `--session <result.session_id>`。`--pass-env` 只传变量名，不能与 `--session` 并用。
- 原样传递 `nextCursor` 到下一页的 `cursor`，包括空字符串，字段缺失时停止。用已有 ID 查 `session status`。有效会话中可修正单次参数错误。结束时 `session close`，环境或服务更新后新建连接。
- 查 Skill 时核对协议 `2026-07-28`、`resources` 和 `io.modelcontextprotocol/skills` 扩展。按 `ttlMs` 和 `cacheScope` 复用有效清单。缺清单且已知入口时用 `skills/get`，未知时用 `skills/list`，再按 URI 用 `resources/read` 读取并核对字节数、SHA-256 和 YAML。仅在 `directoryRead=true` 时浏览目录，目录 URI 末尾不加斜杠。

按需查[安装 Skill](hooks/install-skill.md)、[构建和登记工具](hooks/install-tooling.md)、[核对更新](hooks/updated-local-mcp.md)或[补充查询](hooks/index.md)。

## 适用条件

按动作和资源状态组合所有适用 Hook，核对进入、执行、离开与重新进入条件。区分未查、不适用和通过。状态变化后只重查受影响条件。读取指引不授予操作权限。

## 项目 MCP 调用

遵守指定入口。直接调用或传管道数据按 `local-cli-tools` 使用 `dev-toolkits-cli`。通过 MCP 时按 `local-mcp-tools` 使用 `mcp-client-cli`。复用有效描述，未知工具查 `tools/list`，缺参数查 `tools/schema`。相对链接从当前资源解析，去掉锚点，仅访问同一服务本 Skill 清单内的 URI 并核对摘要。

## 宿主审批兼容

- 操作仓库前核实工作树，`repo_path` 用绝对根路径。保护用户改动，不输出或记录凭据，不添加 Agent 署名或生成声明。
- 写入审批以当前宿主的权限和配置为准。确认无独立审批时无需安装或模拟其他宿主的机制。逐项核对授权和校验，已有授权不重复询问。修改不授权提交、推送、合并、删除、重写历史、更改配置或保存会话。
- 只向获准目的地发送必要事实。判断和生成须审核出站内容并复核结果。用途、内容或目的地变化时重审。
- 核对调用和业务结果。仅缺少能力时可在授权内等效补足，保留必要校验和只读边界。条件缺失、拒绝、审核失败或结果不明时暂停相关操作，按[恢复](hooks/recovery.md)核实，不得换工具绕过。报告或交接前查[交付](hooks/completion.md)。
