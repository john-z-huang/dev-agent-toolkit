# Dev Agent Toolkit

## 项目目标

Dev Agent Toolkit 是面向 Code Agent 的通用开发工具包。团队可以沿用现有工作流程，在不同项目中复用开发指南和工具。

[Skill](skills/dev-agent-toolkit/SKILL.md) 通过声明式 Hooks 说明每项操作的适用条件和检查要求。Agent 根据任务决定执行顺序，按需调用[本地 Python MCP 工具](INSTALL.md)。

MCP Server 随包提供同版本的只读 Skill。支持 [Skills 扩展（SEP-2640）](https://modelcontextprotocol.io/extensions/skills/overview) 的客户端可以[通过 MCP 查询并按需读取](INSTALL.md#通过-mcp-读取-skill)，无需预先安装本地 Skill。

## 主要功能

| 功能 | 支持的操作 |
|---|---|
| Git 与 worktree | 创建分支、同步 worktree 基线、恢复中断的操作，在提交前检查暂存内容和提交信息。 |
| GitHub 协作 | 创建 Issue 和 PR、推送分支、核对关联和合并条件，按授权合并 PR。 |
| 会话与项目记忆 | 整理历史会话来源，按创建时间排序，准备摘要写入参数。以只读方式核对 Serena 项目记忆末尾的内容。 |
| OpenAI 辅助判断 | 审核准备发送给 API 的内容，判断是否需要查询历史会话或更新摘要。 |
| 文档起草与审查 | 根据项目事实起草提交信息、计划、交接文档和会话摘要，支持多轮修订和审查 Issue 与 PR 草稿。 |
| 公开资料检索 | 为缺少联网搜索能力的 Agent 检索公开资料，返回附有来源的摘要。 |
