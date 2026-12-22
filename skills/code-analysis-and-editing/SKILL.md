---
name: code-analysis-and-editing
description: 查找定义和引用，追踪调用与数据流，理解代码、文档与依赖，修改项目文件并验证页面。
---

# 理解、修改和验证项目

- 精确查找、读日志或机械替换可直接处理。跨文件分析先查[代码理解](hooks/code-understanding.md)。
- 编辑前查[项目修改](hooks/project-change.md)。涉及页面运行效果时按[浏览器验证](references/web-browser-validation.md)验收。
- 准备完成 MCP Server 的 Issue 或 PR 时，按[版本规则](hooks/project-change.md#自动更新-mcp-server-版本)自动更新版本，每次交付只处理一次。

## 适用条件

按动作和资源状态组合所有适用 Hook，核对进入、执行、离开与重新进入条件。区分未查、不适用和通过。状态变化后只重查受影响条件。读取指引不授予操作权限。

## 项目 MCP 调用

遵守指定入口。直接调用或传管道数据按 `local-cli-tools` 使用 `dev-toolkits-cli`。通过 MCP 时按 `local-mcp-tools` 使用 `mcp-client-cli`。复用有效描述，未知工具查 `tools/list`，缺参数查 `tools/schema`。相对链接从当前资源解析，去掉锚点，仅访问同一服务本 Skill 清单内的 URI 并核对摘要。

## 宿主审批兼容

- 操作仓库前核实工作树，`repo_path` 用绝对根路径。保护用户改动，不输出或记录凭据，不添加 Agent 署名或生成声明。
- 写入审批以当前宿主的权限和配置为准。确认无独立审批时无需安装或模拟其他宿主的机制。逐项核对授权和校验，已有授权不重复询问。修改不授权提交、推送、合并、删除、重写历史、更改配置或保存会话。
- 只向获准目的地发送必要事实。判断和生成须审核出站内容并复核结果。用途、内容或目的地变化时重审。
- 核对调用和业务结果。仅缺少能力时可在授权内等效补足，保留必要校验和只读边界。条件缺失、拒绝、审核失败或结果不明时暂停相关操作，按[恢复](hooks/recovery.md)核实，不得换工具绕过。报告或交接前查[交付](hooks/completion.md)。
