# 七个独立 Skill 的迁移与查阅成本

## 从单一入口迁移

原来的 `skill://dev-agent-toolkit/SKILL.md` 拆分为[七个按任务选择的入口](../README.md#按任务选择-skill)。服务注册名仍是 `dev-agent-toolkit-tools`。升级后用新连接重新发现，核对来源、URI 和 SHA-256。旧 URI 不提供别名，旧授权不会自动转移。原来的 `hooks/index.md` 所承担的全局导航由名称和描述取代，本地工具索引仅供本领域参考。

下表中的文件保留相对路径，将旧地址 `skill://dev-agent-toolkit/<path>` 改为 `skill://<name>/<path>`。例如旧 `hooks/git-commit.md` 迁至 `skill://git-repository-workflows/hooks/git-commit.md`。共享的 `hooks/recovery.md`、`hooks/completion.md` 和入口通用条件从[统一来源](../skills/_shared)生成，每个目录都有一份。

| 目标入口 | 沿用的旧相对路径 |
|---|---|
| [`local-mcp-tools`](../skills/local-mcp-tools/SKILL.md) | `hooks/index.md`、`hooks/install-skill.md`、`hooks/install-tooling.md`、`hooks/updated-local-mcp.md`、`references/automation-index.md`、`references/cli-fallback.md`、`references/read-only-queries.md`、`references/installation.md` |
| [`git-repository-workflows`](../skills/git-repository-workflows/SKILL.md) | `hooks/git-commit.md`、`hooks/worktree.md`、`references/git-hooks.md`、`references/rewrite-weather-commit-subjects.md`、`references/worktree-base-sync.md`、`references/worktree-recovery.md`、`references/worktree.md` |
| [`github-issues-and-pull-requests`](../skills/github-issues-and-pull-requests/SKILL.md) | `assets/issue.md`、`assets/pr.md`、`hooks/github-delivery.md`、`references/fork-maintenance.md`、`references/github.md`、`references/merge-cleanup.md`、`references/stacked-pr.md`、`scripts/github_draft.py`、`scripts/validate_github_draft.py` |
| [`code-analysis-and-editing`](../skills/code-analysis-and-editing/SKILL.md) | `hooks/code-understanding.md`、`hooks/project-change.md`、`references/code-understanding.md`、`references/serena-mcp-tool-upgrade.md`、`references/serena.md`、`references/web-browser-validation.md` |
| [`shell-commands-and-runtimes`](../skills/shell-commands-and-runtimes/SKILL.md) | `hooks/environment.md`、`references/environment.md`、`references/node-environment.md`、`references/python-environment.md`、`references/shell-environment.md` |
| [`api-input-review-and-content-generation`](../skills/api-input-review-and-content-generation/SKILL.md) | `hooks/external-api.md`、`references/openai-workflow-tools.md` |
| [`session-history-and-memory`](../skills/session-history-and-memory/SKILL.md) | `hooks/session-facts.md`、`references/session-facts.md` |

## 已合并的参考资料

各领域的 `references/mcp-tools.md` 已移除。工具名已知时复用当前服务返回的描述和参数定义，缺少详情时查 `tools/schema`。查调用方法直接读[本地工具入口](../skills/local-mcp-tools/SKILL.md)，核对运行版本见[更新验证](../skills/local-mcp-tools/hooks/updated-local-mcp.md)。

下列旧文件位于 `references/` 下。已缓存旧 URI 的客户端应重新发现并核对清单。

| 旧文件 | 操作条件或流程 |
|---|---|
| `check-branch-name.md`、`check-staged-changes.md`、`check-commit-message.md` | [分支与工作树](../skills/git-repository-workflows/references/worktree.md)、[暂存与提交](../skills/git-repository-workflows/hooks/git-commit.md) |
| `check-pr-policy.md` | [推送与 PR](../skills/github-issues-and-pull-requests/references/github.md#推送与-pr) |
| `squash-merge.md`、`pr-merge-cleanup.md` | [合并与本地清理](../skills/github-issues-and-pull-requests/references/merge-cleanup.md) |
| `api-input-review.md`、`web-search.md` | [外发审核](../skills/api-input-review-and-content-generation/hooks/external-api.md)、[生成和公开搜索](../skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#选择工具与证据) |

会话来源核对、排序与 Memory 读写顺序见[会话事实与摘要](../skills/session-history-and-memory/references/session-facts.md)。

## 已安装旧版时

服务端升级不改本地 Skill。先核对旧目录和所需能力，预览新文件。旧版若使用了自定义路径，请在第一步传入实际目录。

```bash
/bin/bash -c 'exec /bin/bash ./dev-agent-toolkit-helper skills show --target "$HOME/.agents/skills/dev-agent-toolkit"'
/bin/bash ./dev-agent-toolkit-helper skills install --all --dry-run
```

`show` 校验受管标记及文件摘要，完整旧目录返回 `legacy`、原清单和新的七个名称。发现修改时保留现场，先核实自定义内容。原目录不会被自动覆盖或移除。按[独立安装步骤](../INSTALL.md#独立安装-skill)选择所需名称。如七个默认目录都不存在且确需全部迁移，可使用下列命令。

```bash
/bin/bash ./dev-agent-toolkit-helper skills install --all
/bin/bash ./dev-agent-toolkit-helper skills show --all
```

逐项回读后，在宿主中改用新入口并停用旧入口，避免重复加载。遇到中断时先核对已发布目录和保留的暂存副本，按名称补齐，详见[恢复方法](../skills/local-mcp-tools/references/installation.md#安装与更新中断处理)。

## 测量方法

在项目根目录运行下列命令。需要已准备好的 uv 工作区和已安装的 `mcp-client-cli`。默认通过 STDIO 连接工作区内的 `packages/.venv/bin/dev-agent-toolkit-tools`，也可用 `--server` 指定已更新的注册服务 ID。脚本只发现和读取资源，不激活 Skill 或调用业务工具。

```bash
/bin/bash -c 'uv run --project packages --offline --locked -- python scripts/measure_skills.py --timings'
```

以 `mcp-client-cli 0.3.1` 实测，协商协议为 `2026-07-28`。下表按各场景独立统计，脚本在同一连接中复用相同请求的结果。业务请求不计初始化和会话管理。清单为 `skills/list` 或 `skills/get` 的完整结果。正文取 `contents[].text`，全部结果为各 `result` 的紧凑 JSON 之和，保留 Unicode 和元数据，不含 CLI 外壳。字节数均按 UTF-8 计算。重复量只计算第二份及以后的入口公共规则，不含生成标记和未读取的恢复、交付文件。

| 查阅范围 | 请求数 | 正文 B | 清单 B | 全部结果 B | 公共规则重复 B |
|---|---:|---:|---:|---:|---:|
| 仅发现 | 1 | 0 | 11,716 | 11,716 | 0 |
| 首次查本地 MCP 调用方法 | 2 | 3,114 | 11,716 | 15,327 | 0 |
| 已知本地 MCP 入口，无有效条目 | 2 | 3,114 | 2,254 | 5,865 | 0 |
| Git 入口与提交 Hook | 3 | 3,816 | 11,716 | 16,512 | 0 |
| 上一行加 GitHub 入口与交付 Hook | 5 | 8,250 | 11,716 | 21,954 | 1,551 |
| 上一行再加代码入口、理解与修改 Hook | 8 | 12,607 | 11,716 | 27,792 | 3,102 |

[单入口基线](https://github.com/john-z-huang/dev-agent-toolkit/issues/197)的清单为 8,762 B，首次查本地调用方法需要 4 次请求、33,883 B 正文和 44,364 B 全部结果。当前清单比单入口增加 2,954 B，首次查阅的全部结果减少 65.5%。初始化 `instructions` 单独从 8,664 B 减至 7,475 B。

与首次拆分的七入口版本（`de5896d`）相比，合并重复工具说明后，资源从 73 个减至 60 个。清单缩小 16.0%，首次查本地调用方法的全部结果从 17,746 B 降至 15,327 B。将清单内所有资源的 `size` 相加，静态内容从 258,553 B 减至 183,435 B。这个总量包含草稿脚本，客户端发现时不会下载所有正文。表中只统计 Skill 查阅，不含另外查询工具说明或实际调用的成本。

同一台机器上，首次查本地 MCP 调用方法的两次请求独立执行、一次 `batch`、预热 `session` 的三轮中位数分别为 2.715 s、1.378 s、0.241 s。计时包含 CLI 启动，排除会话开启、预热与关闭。批处理预先给定目标 URI，仅用于比较连接开销。以上耗时不作为持续集成阈值。
