---
name: shell-commands-and-runtimes
description: 准备 Shell、Python、Node.js 和 Modal 环境，执行命令、格式化和静态检查。
---

# 命令与运行环境

从首次查询开始，生成、展示或执行命令前核对[执行环境](hooks/environment.md)。本机终端工具支持 `shell` 时每次指定 `/bin/bash`，按[终端写法](references/shell-environment.md#直接在终端运行)传入带引号的 here-document。

只查当前任务涉及的[权限与路径](references/environment.md)、[Python 与 Modal](references/python-environment.md)或[Node.js](references/node-environment.md)。

## 适用条件

按动作和资源状态组合所有适用 Hook，核对进入、执行、离开与重新进入条件。区分未查、不适用和通过。状态变化后只重查受影响条件。读取指引不授予操作权限。

## 项目 MCP 调用

遵守指定入口。直接调用或传管道数据按 `local-cli-tools` 使用 `dev-toolkits-cli`。通过 MCP 时按 `local-mcp-tools` 使用 `mcp-client-cli`。复用有效描述，未知工具查 `tools/list`，缺参数查 `tools/schema`。相对链接从当前资源解析，去掉锚点，仅访问同一服务本 Skill 清单内的 URI 并核对摘要。

## 宿主审批兼容

- 操作仓库前核实工作树，`repo_path` 用绝对根路径。保护用户改动，不输出或记录凭据，不添加 Agent 署名或生成声明。
- 写入审批以当前宿主的权限和配置为准。确认无独立审批时无需安装或模拟其他宿主的机制。逐项核对授权和校验，已有授权不重复询问。修改不授权提交、推送、合并、删除、重写历史、更改配置或保存会话。
- 只向获准目的地发送必要事实。判断和生成须审核出站内容并复核结果。用途、内容或目的地变化时重审。
- 核对调用和业务结果。仅缺少能力时可在授权内等效补足，保留必要校验和只读边界。条件缺失、拒绝、审核失败或结果不明时暂停相关操作，按[恢复](hooks/recovery.md)核实，不得换工具绕过。报告或交接前查[交付](hooks/completion.md)。
