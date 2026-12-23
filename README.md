# Dev Toolkits

`dev-toolkits` 为 Code Agent 提供 Git、GitHub 和文档起草工具。通过本地 CLI 或 MCP Server 调用时，工具名、参数和业务结果相同。

[安装与配置](INSTALL.md#首次安装) · [按任务选择 Skill](#按任务选择-skill) · [Skill 查阅指南](docs/skills.md)

## 调用工具

内联示例采用本机 Homebrew Bash。其他环境请按实测版本调整路径和语法；已有脚本按其解释器约定运行。

在 Git 仓库根目录选择一种方式查询工作树。以下示例只读取本地仓库，无需配置 OpenAI。

### 纯本地 CLI

用 `list` 查看工具，用 `schema <工具名>` 查参数，再用 `call` 执行。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 把当前仓库的绝对路径作为文本参数传入
dev-toolkits-cli call list_repository_worktrees --arg "repo_path=$PWD"
BASH
```

成功时输出 `ok=true`，`worktrees` 列出工作树。

### MCP 客户端

先[配置 MCP Client CLI 并核实服务](INSTALL.md#配置-mcp-客户端)。用 `tools/list` 查看工具，或用 `tools/schema` 查参数。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 使用已核实的服务端路径，避免同名登记指向其他安装
set -e
server=$(command -v dev-toolkits-mcp-server-cli)
mcp-client-cli call "$server" list_repository_worktrees --arg repo_path "$PWD"
BASH
```

确认客户端返回 `ok=true` 且 `result.isError` 不为 `true`，再查看 `result.structuredContent` 中的 `ok` 和 `worktrees`。工具执行出错时查看 `result.content`。

## 按任务选择 Skill

| 任务 | Skill | 常用操作 |
|---|---|---|
| 直接调用工具 | [local-cli-tools](skills/local-cli-tools/SKILL.md) | [组合 JSON 参数与管道输入](skills/local-cli-tools/hooks/local-cli.md) |
| 管理 MCP 服务 | [local-mcp-tools](skills/local-mcp-tools/SKILL.md) | [核对更新后的服务](skills/local-mcp-tools/hooks/updated-local-mcp.md) |
| 操作 Git 仓库 | [git-repository-workflows](skills/git-repository-workflows/SKILL.md) | [暂存与提交](skills/git-repository-workflows/hooks/git-commit.md)、[同步和恢复工作树](skills/git-repository-workflows/hooks/worktree.md) |
| 管理 GitHub 项目 | [github-issues-and-pull-requests](skills/github-issues-and-pull-requests/SKILL.md) | [创建 Issue、推送与发起 PR](skills/github-issues-and-pull-requests/hooks/github-delivery.md) |
| 阅读或修改代码 | [code-analysis-and-editing](skills/code-analysis-and-editing/SKILL.md) | [追踪调用](skills/code-analysis-and-editing/hooks/code-understanding.md)、[修改并验证](skills/code-analysis-and-editing/hooks/project-change.md) |
| 完成 Issue 或 PR | [project-versioning](skills/project-versioning/SKILL.md) | [按交付更新已有项目版本](skills/project-versioning/hooks/project-version.md)，无版本项目跳过 |
| 代码静态分析与格式化 | [code-lint-format](skills/code-lint-format/SKILL.md) | [检查与写入范围](skills/code-lint-format/hooks/lint-format.md)、[Python](skills/code-lint-format/references/python.md)、[Node.js](skills/code-lint-format/references/node.md) |
| 准备运行环境 | [shell-commands-and-runtimes](skills/shell-commands-and-runtimes/SKILL.md) | [环境检查](skills/shell-commands-and-runtimes/hooks/environment.md)、[恢复](skills/shell-commands-and-runtimes/hooks/recovery.md)、[交付](skills/shell-commands-and-runtimes/hooks/completion.md) |
| 使用 OpenAI 工具 | [api-input-review-and-content-generation](skills/api-input-review-and-content-generation/SKILL.md) | [审核外发内容](skills/api-input-review-and-content-generation/hooks/external-api.md)、[起草文档与检索资料](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md) |
| 整理历史会话 | [session-history](skills/session-history/SKILL.md) | [核对来源与事实](skills/session-history/hooks/session-facts.md) |

## 查阅模板

[Issue 模板](skills/github-issues-and-pull-requests/assets/issue.md)、[PR 模板](skills/github-issues-and-pull-requests/assets/pr.md)、[会话摘要模板](skills/session-history/references/session-facts.md#摘要格式与时间边界)。
