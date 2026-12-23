---
name: code-lint-format
description: 代码静态分析与格式化。检查或配置 Python 的 Ruff、ty，Node.js 项目的 Prettier、ESLint 和 TypeScript 类型检查，或按指定范围格式化代码。
---

# 代码静态分析与格式化

收到格式、lint、类型检查或相关配置任务时，先按[检查与格式化](hooks/lint-format.md)确定操作范围。仅准备解释器或运行程序时无需加载。

- [Python](references/python.md) 适用于 Ruff、ty 和 pyproject.toml。
- [Node.js](references/node.md) 适用于 JavaScript、TypeScript、Prettier 和 ESLint。

混合仓库按受影响的项目分别选择。示例中的 Homebrew Bash 路径仅用于已确认的本机环境，其他环境按实际解释器和项目命令执行。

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
