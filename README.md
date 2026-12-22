# Dev Toolkits

## 项目目标

[Dev Toolkits](https://github.com/john-z-huang/dev-toolkits) 是面向 Code Agent 的通用开发工具包。团队可以沿用现有工作流程，在不同项目中复用开发指南和工具。

发行包 `dev-toolkits` 提供两个命令，共享 45 个工具的方法、参数和业务结果。[首次安装](INSTALL.md#首次安装)默认同时安装两个命令，也可[只安装本地 CLI 或 MCP Server](INSTALL.md#选择安装的命令)。

| 命令 | 用途 |
|---|---|
| [`dev-toolkits-cli`](INSTALL.md#纯本地-cli) | 直接按方法名调用，组合文本和 JSON 参数，接收 Shell 管道输入。无需 MCP 客户端或服务注册。 |
| [`dev-toolkits-mcp-server-cli`](INSTALL.md#通过-mcp-读取-skill) | 无参数启动 MCP stdio 服务，握手标识与命令同名，供 MCP 客户端发现、调用工具和读取 Skill。 |

MCP Server 发布八个可单独查阅或安装的 Skill。支持 [SEP-2640](https://modelcontextprotocol.io/extensions/skills/overview) 的客户端可从 `skills/list` 按名称和描述选择。CLI 和 MCP 的使用说明分别见 `skill://local-cli-tools/SKILL.md` 和 `skill://local-mcp-tools/SKILL.md`。详见[Skill 查阅指南](docs/skills.md)。

[本地安装](INSTALL.md#独立安装-skill)将所选 Skill 放在 `~/.agents/skills/dev-agent-toolkit/` 下。父级 `SKILL.md` 仅提供简介和导航，每个子目录都有完整的操作指令和配套资源，可直接加载。

## 按任务选择 Skill

| 独立 Skill | 何时选择 | 直接查阅 |
|---|---|---|
| [`local-cli-tools`](skills/local-cli-tools/SKILL.md) | 本地直接调用工具、向字段传递管道数据，按任务查阅 45 个方法的原文与参数。 | [命令与管道](skills/local-cli-tools/hooks/local-cli.md) |
| [`local-mcp-tools`](skills/local-mcp-tools/SKILL.md) | 发现和调用本地 MCP 工具，管理 Dev Toolkits、Skill 和 MCP 的安装与更新。 | [install-skill](skills/local-mcp-tools/hooks/install-skill.md)、[install-tooling](skills/local-mcp-tools/hooks/install-tooling.md)、[updated-local-mcp](skills/local-mcp-tools/hooks/updated-local-mcp.md) |
| [`git-repository-workflows`](skills/git-repository-workflows/SKILL.md) | 编写或审计提交命令，检查分支和暂存改动，分批提交，管理工作树并处理同步与冲突。 | [git-commit](skills/git-repository-workflows/hooks/git-commit.md)、[worktree](skills/git-repository-workflows/hooks/worktree.md) |
| [`github-issues-and-pull-requests`](skills/github-issues-and-pull-requests/SKILL.md) | 核实 GitHub 账号和仓库，管理 Issue、推送、PR、合并及清理。 | [github-delivery](skills/github-issues-and-pull-requests/hooks/github-delivery.md) |
| [`code-analysis-and-editing`](skills/code-analysis-and-editing/SKILL.md) | 追踪调用与数据流，理解代码、文档与依赖，修改项目文件并验证页面。 | [code-understanding](skills/code-analysis-and-editing/hooks/code-understanding.md)、[project-change](skills/code-analysis-and-editing/hooks/project-change.md) |
| [`shell-commands-and-runtimes`](skills/shell-commands-and-runtimes/SKILL.md) | 准备 Shell、Python、Node.js 和 Modal 环境，执行命令、格式化和静态检查。 | [environment](skills/shell-commands-and-runtimes/hooks/environment.md) |
| [`api-input-review-and-content-generation`](skills/api-input-review-and-content-generation/SKILL.md) | 在外发前审核输入，使用 OpenAI 判断和生成工具，并处理重试或拒绝。 | [external-api](skills/api-input-review-and-content-generation/hooks/external-api.md) |
| [`session-history`](skills/session-history/SKILL.md) | 核实历史会话来源，提取事实并按需生成交接摘要。 | [session-facts](skills/session-history/hooks/session-facts.md) |

声明式 Hooks 保留进入、执行、离开和重新进入条件。提交并创建 PR 时同时满足 Git 和 GitHub 条件。用外部 API 起草时再核对外发审核。Agent 按动作选择，状态变化只复核受影响条件。读取、审批和授权彼此独立。

## 主要功能

| 功能 | 支持的操作 |
|---|---|
| Git 与 worktree | 创建分支、同步 worktree 基线、恢复中断的操作，在提交前检查暂存内容和提交信息。 |
| GitHub 协作 | 创建 Issue 和 PR、推送分支、核对关联和合并条件，按授权合并 PR。 |
| 历史会话与摘要 | 按[默认阅读问题](skills/session-history/references/session-facts.md#默认阅读问题)核对来源，使用[摘要模板](skills/session-history/references/session-facts.md#摘要格式与时间边界)整理交接。 |
| OpenAI 辅助判断 | 审核准备发送给 API 的内容，辅助检查分支名、提交信息和 Issue 与 PR 的关联。 |
| 文档起草与审查 | 根据项目事实起草提交信息、计划、交接文档和会话摘要，支持多轮修订和审查 Issue 与 PR 草稿。 |
| 公开资料检索 | 为缺少联网搜索能力的 Agent 检索公开资料，返回附有来源的摘要。 |

## 查阅模板

只需填写格式时，直接打开 [Issue 模板](skills/github-issues-and-pull-requests/assets/issue.md)、[PR 模板](skills/github-issues-and-pull-requests/assets/pr.md)或[会话摘要模板](skills/session-history/references/session-facts.md#摘要格式与时间边界)。也可以[通过 MCP 读取模板](INSTALL.md#通过-mcp-读取模板)。查阅模板无需调用生成工具或配置 OpenAI API。

需要根据事实起草正文时，使用 `generate_skill_content`。已有 Issue 或 PR 草稿时，使用 `get_issue_pr_draft` 在同一进程内回读。
