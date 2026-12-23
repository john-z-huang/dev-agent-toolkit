---
name: local-mcp-tools
description: 发现和调用本地 MCP 工具，管理 Dev Toolkits、Skill 和 MCP 的安装与更新。
---

# 连接与调用本地 MCP

1. 首次连接或配置变化时按[核验服务](references/client.md#核验服务)确认登记项、实际程序和服务身份。安装、登记和更新须另获授权。
2. 按[传参与回执](references/client.md#传参与回执)核对注解、授权、输入与业务结果。GitHub 操作须已授权的 `gh`。
3. 发现或读取 Skill 时按[Skill 资源](references/client.md#skill-资源)核实协议、来源、缓存和摘要。

## 会话与分页

- 独立只读请求可用 `batch`。多轮或分页用 `session open`，同一注册表和服务下传 `--session <result.session_id>`。`--pass-env` 只传变量名，不能与 `--session` 并用。
- 原样传递 `nextCursor` 到下一页的 `cursor`，包括空字符串，字段缺失时停止。用已有 ID 查 `session status`。有效会话中可修正单次参数错误。结束时 `session close`，环境或服务更新后新建连接。

按需查[安装 Skill](hooks/install-skill.md)、[构建和登记工具](hooks/install-tooling.md)、[核对更新](hooks/updated-local-mcp.md)或[补充查询](hooks/index.md)。

## 适用条件

按动作和资源状态组合所有适用 Hook，核对进入、执行、离开与重新进入条件。区分未查、不适用和通过。状态变化后只重查受影响条件。读取指引不授予操作权限。

同一可信来源、相同适用范围的共享 Hook 按入口声明去重。标识相同只读首个命中项下的一份，分别核验各项结果。不要为去重逐份读文件或重算摘要。标识缺失、不同或有本地改动迹象时分别核实，保留必要的来源校验。共享标识为 `completion.md=021f29d788a98970`、`recovery.md=b936a4840f6df603`。

## 项目 MCP 调用

内联示例按目标环境选 Bash，本机优先可用的 Homebrew Bash，缺少时调整路径和语法。遵守指定入口。直接调用按 `local-cli-tools` 使用 `dev-toolkits-cli`，通过本地 MCP 按 `local-mcp-tools` 使用 `mcp-client-cli`。两者均可用管道，传参方式不决定入口。相对链接从当前资源解析，去掉锚点，仅访问同一服务本 Skill 清单内的 URI 并核对摘要。

## 宿主审批兼容

- 操作仓库前核实工作树，`repo_path` 用绝对根路径。保护用户改动，不输出或记录凭据，不添加 Agent 署名或生成声明。
- 写入审批以当前宿主的权限和配置为准。确认无独立审批时无需安装或模拟其他宿主的机制。逐项核对授权和校验，已有授权不重复询问。修改不授权提交、推送、合并、删除、重写历史、更改配置或保存会话。
- 只向获准目的地发送必要事实。判断和生成须审核出站内容并复核结果。用途、内容或目的地变化时重审。
- 核对调用和业务结果。仅缺少能力时可在授权内等效补足，保留必要校验和只读边界。条件缺失、拒绝、审核失败或结果不明时暂停相关操作，按[恢复](hooks/recovery.md)核实，不得换工具绕过。报告或交接前查[交付](hooks/completion.md)。
