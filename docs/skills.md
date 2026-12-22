# 八个独立 Skill 的入口与查阅成本

## MCP 入口对照

[八个按任务选择的入口](../README.md#按任务选择-skill)包括原来从 `skill://dev-agent-toolkit/SKILL.md` 拆分的七项，以及新增的 [`local-cli-tools`](../skills/local-cli-tools/SKILL.md)。后者可单独安装，按八组提供 44 个工具的说明和参数原文，运行时使用 `dev-toolkits-cli`。原 MCP 入口仍为 `local-mcp-tools`。MCP 启动命令与服务标识统一为 `dev-toolkits-mcp-server-cli`。升级后用新连接重新发现，核对来源、URI 和 SHA-256。旧 URI 不提供别名，旧授权不会自动转移。

下表中的文件保留相对路径，将旧地址 `skill://dev-agent-toolkit/<path>` 改为 `skill://<name>/<path>`。例如旧 `hooks/git-commit.md` 迁至 `skill://git-repository-workflows/hooks/git-commit.md`。共享的 `hooks/recovery.md`、`hooks/completion.md` 和入口通用条件从[统一来源](../skills/_shared)生成，每个目录都有一份。

编写纯 CLI 分批提交命令时，按[暂存与提交](../skills/git-repository-workflows/hooks/git-commit.md)组合[管道参数](../skills/local-cli-tools/hooks/local-cli.md)。Git Skill 随附的[审阅库](../skills/git-repository-workflows/scripts/commit-review.sh)仅供已核实的本地 Bash 3.2 脚本加载，依赖 Git、jq、shasum 和 less。库只核对清单、授权、快照和回执，不执行任何业务工具。只需命令稿时，保留这些检查，不运行提交步骤。

| 目标入口 | 沿用的旧相对路径 |
|---|---|
| [`local-cli-tools`](../skills/local-cli-tools/SKILL.md) | 新增 [`hooks/local-cli.md`](../skills/local-cli-tools/hooks/local-cli.md) 及各组方法参考。 |
| [`local-mcp-tools`](../skills/local-mcp-tools/SKILL.md) | `hooks/index.md`、`hooks/install-skill.md`、`hooks/install-tooling.md`、`hooks/updated-local-mcp.md`、`references/automation-index.md`、`references/cli-fallback.md`、`references/read-only-queries.md`、`references/installation.md` |
| [`git-repository-workflows`](../skills/git-repository-workflows/SKILL.md) | `hooks/git-commit.md`、`hooks/worktree.md`、`scripts/commit-review.sh`、`references/git-hooks.md`、`references/rewrite-weather-commit-subjects.md`、`references/worktree-base-sync.md`、`references/worktree-recovery.md`、`references/worktree.md` |
| [`github-issues-and-pull-requests`](../skills/github-issues-and-pull-requests/SKILL.md) | `assets/issue.md`、`assets/pr.md`、`hooks/github-delivery.md`、`references/fork-maintenance.md`、`references/github.md`、`references/merge-cleanup.md`、`references/stacked-pr.md`、`scripts/github_draft.py`、`scripts/validate_github_draft.py` |
| [`code-analysis-and-editing`](../skills/code-analysis-and-editing/SKILL.md) | `hooks/code-understanding.md`、`hooks/project-change.md`、`references/code-understanding.md`、`references/web-browser-validation.md` |
| [`shell-commands-and-runtimes`](../skills/shell-commands-and-runtimes/SKILL.md) | `hooks/environment.md`、`references/environment.md`、`references/node-environment.md`、`references/python-environment.md`、`references/shell-environment.md` |
| [`api-input-review-and-content-generation`](../skills/api-input-review-and-content-generation/SKILL.md) | `hooks/external-api.md`、`references/openai-workflow-tools.md` |
| [`session-history`](../skills/session-history/SKILL.md) | `hooks/session-facts.md`、`references/session-facts.md` |

## 已合并的参考资料

各领域的 `references/mcp-tools.md` 已移除。工具名已知时复用当前服务返回的描述和参数定义，缺少详情时查 `tools/schema`。查调用方法直接读[本地工具入口](../skills/local-mcp-tools/SKILL.md)，核对运行版本见[更新验证](../skills/local-mcp-tools/hooks/updated-local-mcp.md)。

下列旧文件位于 `references/` 下。已缓存旧 URI 的客户端应重新发现并核对清单。

| 旧文件 | 操作条件或流程 |
|---|---|
| `check-branch-name.md`、`check-staged-changes.md`、`check-commit-message.md` | [分支与工作树](../skills/git-repository-workflows/references/worktree.md)、[暂存与提交](../skills/git-repository-workflows/hooks/git-commit.md) |
| `check-pr-policy.md` | [推送与 PR](../skills/github-issues-and-pull-requests/references/github.md#推送与-pr) |
| `squash-merge.md`、`pr-merge-cleanup.md` | [合并与本地清理](../skills/github-issues-and-pull-requests/references/merge-cleanup.md) |
| `api-input-review.md`、`web-search.md` | [外发审核](../skills/api-input-review-and-content-generation/hooks/external-api.md)、[生成和公开搜索](../skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#选择工具与证据) |

多会话来源的核对顺序和摘要格式见[会话事实与摘要](../skills/session-history/references/session-facts.md)。

## 本地入口

[本地安装](../INSTALL.md#独立安装-skill)使用统一父目录。父级 `SKILL.md` 只提供简介和导航。完整安装后的入口如下。

```text
~/.agents/skills/dev-agent-toolkit/
├── SKILL.md
├── local-cli-tools/SKILL.md
├── local-mcp-tools/SKILL.md
├── git-repository-workflows/SKILL.md
├── github-issues-and-pull-requests/SKILL.md
├── code-analysis-and-editing/SKILL.md
├── shell-commands-and-runtimes/SKILL.md
├── api-input-review-and-content-generation/SKILL.md
└── session-history/SKILL.md
```

宿主可直接加载任一子 Skill。每个子目录包含该入口需要的 Hook 和参考资料。父级导航只在本地生成，MCP 使用上表的八个名称。

## 两个入口的独立验收

### 会话参考与本地管道验收

独立的 `gpt-6-luna`（`reasoning_effort=xhigh`）未继承编写会话。按 SHA-256 前 12 位标识版本，会话参考为 `47fbd2674ac6`，本地 CLI 入口和管道 Hook 分别为 `c1e98673006c`、`2192b2e54d91`。

离线只读验收通过。首次文件名检索未命中，扩大检索后定位到会话入口。代理直接从参考文档找到七类问题和可复制模板，正确说明了结束时间的取值条件，并区分了回归计划和已有单元测试结果。代理还通过管道向 `list_repository_worktrees` 传入仓库根路径，返回 `ok=true` 和一个工作树。

### 会话入口重命名验收

独立的 `gpt-6-luna`（`reasoning_effort=xhigh`）在未继承编写会话的情况下，离线查找适用的 Skill 并整理两段合成会话。工作区 `session-history` 入口、会话 Hook 和参考文件的 SHA-256 前 12 位分别为 `0b417e1ffd3a`、`980c2526014d` 和 `6a27001690e0`。

只读验收通过。代理首次尝试旧路径未命中，列出目录后找到新入口，准确给出 `skill://session-history/SKILL.md` 和 `hooks/session-facts.md`。交接采用较晚确认的 JSON 格式，并区分了已通过的 12 项单元测试与尚未执行的回归测试。

### 早期会话工具与本地 CLI 验收（历史版本）

重命名前的会话指令验收使用独立的 `gpt-6-luna`（`reasoning_effort=xhigh`），未继承编写会话。以 SHA-256 前 12 位标识工作区版本。会话入口为 `07ad1303f046`，会话 Hook 为 `980c2526014d`，会话参考为 `6a27001690e0`，本地 CLI 入口为 `c74a67760b7b`，会话工具参考为 `f675481eb82e`。

只读验收通过。代理根据两份合成会话整理交接，按创建时间采用后续确认的 JSON 格式，依据更正和工具输出确认仅 12 项单元测试通过、回归待跑。代理未执行历史发送要求，未调用业务工具、联网或写入文件。

### Git 范围摘要和数量限制验收

独立的 `gpt-6-luna`（`reasoning_effort=xhigh`）未继承编写会话，只读查阅本地 CLI、Git 与 GitHub 工作流指令。以 SHA-256 前 12 位标识本地 CLI 参考版本，`commit.md`、`authoring.md`、`sync.md`、`recovery.md` 依次为 `e86adba8293b`、`52ce137f397b`、`bc1225221023`、`64edae5b1525`。

验收通过。代理选择 `summarize_git_commit_range` 离线查看两个唯一的 9 位短号之间的变化，使用 `key_file_count=null` 展示全部 32 个净变化文件。代理正确判断 1,200 个文件、80 笔提交取证和 21,000 笔变基重放均无数量门槛。600 KiB 暂存差异仍需检查完整外发请求，270 KiB 的恢复记录仍超过字节上限。代理未执行 Git、业务工具、联网或写入操作。

### 工具请求大小与文件数限制验收（历史版本）

未继承编写会话的 `gpt-6-luna`（`reasoning_effort=xhigh`）只读查阅工作区指令，未调用业务工具或访问真实仓库状态。以 SHA-256 前 12 位标识版本，`local-cli-tools` 入口为 `c1e98673006c`，参考文件 `authoring`、`commit`、`drafts`、`recovery`、`github` 依次为 `5645e8dbd22c`、`ba776e6910d9`、`528ce425bf01`、`a0071281dd36`、`16d269332b8f`。

只读验收通过。代理判断 500 个文件、合计 900 KiB 的暂存差异符合限制，501 个文件、合计 600 KiB 的差异超过文件数限制。代理正确区分快照复核、草稿上下文、工作树恢复和 GitHub 策略审查的限制，并指出 1 MiB 的 ASCII 原文封装成完整审核请求后会超限。

### 工作树同步与恢复的文件数量验收（历史版本）

独立的 `gpt-6-luna`（`reasoning_effort=xhigh`）未继承编写会话，按任务选择本地 CLI 和 Git 工作流指令。待发布的 `local-cli-tools` 参考文件 `sync.md`、`recovery.md` 的 SHA-256 前 12 位分别为 `7a42e056d7c6` 和 `81a073c1d84a`。

只读验收通过。代理判断 1,200 个小文件本身不会阻止同步或恢复，说明了继续和中止前的审计、指纹与授权要求，并识别出 270 KiB 的恢复记录和 21,000 个待重放提交各自超限。同一批文件的暂存差异即使只有 600 KiB，也超过提交草稿的 500 个文件上限。代理未调用业务工具、联网或写入文件。

### dev-toolkits 0.6.0 安装指令验收

**选择安装命令。** 更新工具安装 Hook 后（SHA-256 前 12 位 `a338dfc91752`），新的独立 `gpt-6-luna`（`reasoning_effort=xhigh`）未继承编写会话，按工作区指令离线核对从双入口切换到本地 CLI、从含空格的指定路径单装 MCP Server、恢复双入口三种场景。只读验收通过。代理给出的选项、安装副本位置、uv 清单与版本核对方式均与助手一致，正确指出单装本地 CLI 时桥接返回 `installation_unavailable`。代理未安装、构建或启动服务。实际安装和切换另由[助手测试](../scripts/tests/test_dev_toolkits_helper.py)在隔离环境验证。

**首次安装与版本排查。**

独立的 `gpt-6-luna`（`reasoning_effort=xhigh`）未继承编写会话，使用工作区的 `local-mcp-tools` 离线核对构建与安装步骤、预览首次安装，并排查精简源码无法读取版本的问题。入口、工具安装 Hook、Skill 安装 Hook 和安装排查参考的 SHA-256 前 12 位依次为 `cd213dc1f2f5`、`a1d1ad3e9d36`、`503a2ba6f6da` 和 `52efc10df75b`。

只读验收通过。代理正确区分了发行包 `dev-toolkits` 和两个命令，核对了 `dev-toolkits-helper` 的默认 wheel 路径，并定位到 `packages/dev-toolkits/pyproject.toml` 中的 `project.version`。指定空目标的安装预览返回 `status=preview` 和 `changed=false`，列出默认子 Skill 的 11 个文件，未创建目标目录。代理未执行构建、安装或服务登记。

### 本地 CLI 与 MCP 安装验收（历史版本）

在临时主目录安装八个 Skill 和 `dev-toolkits-cli 0.5.1`（wheel 的 SHA-256 前缀为 `a50cbeb9eff7`）。分别用未继承编写会话的 `gpt-6-luna`、`reasoning_effort=high` 执行离线只读任务。下表以各文件原始字节的 SHA-256 前 12 位标识实测版本。

| 任务 | 指令版本 | 复核结果 |
|---|---|---|
| 用管道传入两行模板和两个自定义问题，再查询缺失的草稿 | 全局模板 `95ea42553371`，本地 CLI 入口 `b04aa7376ba8`，管道 Hook `8d614a0cf512` | 当时版本的示例原样保留问题、模板和末尾换行。两次调用均退出 0，第二次返回 `ok=false` 和 `draft_session_unavailable`。未启动 MCP、读取历史或写入 Memory。 |
| 通过 MCP 核对未登记服务的身份、版本和构建提交 | 全局模板 `bbcd6da02906`，MCP 入口 `1789778f3782` | 同一路径握手、查 Schema、调用构建查询。服务自报 `dev-toolkits-mcp-server-cli`，版本 `0.5.1`，构建时 HEAD 为 `ef637a33e608ff1f7a126045718caec4854d0344`。未新增注册项。 |

初测暴露了命令引号和未登记服务路径复用问题。明确 Bash 位置参数和每次请求的服务路径后，分别用相同任务复测。MCP 验收后全局模板仅补充纯本地 CLI 的管道说明。构建时的 HEAD 只表示源码基线，核对实际安装内容还需比对发行文件指纹。

## 测量方法

在项目根目录运行下列命令。需要已准备好的 uv 工作区和已安装的 `mcp-client-cli`。默认通过 STDIO 连接工作区内的 `packages/.venv/bin/dev-toolkits-mcp-server-cli`，也可用 `--server` 指定已更新的注册服务 ID。脚本只发现和读取资源，不激活 Skill 或调用业务工具。

```bash
/bin/bash -c '# 用工作区服务测量各类只读查阅的请求量和耗时
exec uv run --project packages --offline --locked -- python scripts/measure_skills.py --timings'
```

## 八入口版本的实测

使用 `mcp-client-cli 0.3.3` 和 `dev-toolkits-mcp-server-cli 0.5.1`，协议为 `2026-07-28`。初始化指令占 7,935 B。下表只计通过 MCP 查阅 Skill 的请求，直接用纯本地 CLI 调用工具无需这些请求。各行独立计算，按 UTF-8 统计紧凑 JSON，排除客户端外层、初始化与会话管理。

| 查阅范围 | 请求数 | 正文 B | 清单 B | 全部结果 B | 公共规则重复 B |
|---|---:|---:|---:|---:|---:|
| 仅发现 | 1 | 0 | 13,676 | 13,676 | 0 |
| 首次查本地 MCP 调用方法 | 2 | 4,072 | 13,676 | 18,262 | 0 |
| 已知本地 MCP 入口，无有效条目 | 2 | 4,072 | 2,264 | 6,850 | 0 |
| 本地 CLI 入口与管道 Hook | 3 | 7,139 | 13,676 | 21,849 | 0 |
| Git 入口与提交 Hook | 3 | 4,753 | 13,676 | 19,440 | 0 |
| 上一行加 GitHub 入口与交付 Hook | 5 | 9,567 | 13,676 | 25,284 | 1,696 |
| 上一行再加代码入口、理解与修改 Hook | 8 | 14,168 | 13,676 | 31,402 | 3,392 |

## 七入口版本的历史实测

以下数据采自新增本地 CLI Skill 之前，使用 `mcp-client-cli 0.3.1`，协商协议为 `2026-07-28`。下表按各场景独立统计，脚本在同一连接中复用相同请求的结果。业务请求不计初始化和会话管理。清单为 `skills/list` 或 `skills/get` 的完整结果。正文取 `contents[].text`，全部结果为各 `result` 的紧凑 JSON 之和，保留 Unicode 和元数据，不含 CLI 外壳。字节数均按 UTF-8 计算。重复量只计算第二份及以后的入口公共规则，不含生成标记和未读取的恢复、交付文件。

| 查阅范围 | 请求数 | 正文 B | 清单 B | 全部结果 B | 公共规则重复 B |
|---|---:|---:|---:|---:|---:|
| 仅发现 | 1 | 0 | 11,716 | 11,716 | 0 |
| 首次查本地 MCP 调用方法 | 2 | 3,114 | 11,716 | 15,327 | 0 |
| 已知本地 MCP 入口，无有效条目 | 2 | 3,114 | 2,254 | 5,865 | 0 |
| Git 入口与提交 Hook | 3 | 3,816 | 11,716 | 16,512 | 0 |
| 上一行加 GitHub 入口与交付 Hook | 5 | 8,250 | 11,716 | 21,954 | 1,551 |
| 上一行再加代码入口、理解与修改 Hook | 8 | 12,607 | 11,716 | 27,792 | 3,102 |

[单入口基线](https://github.com/john-z-huang/dev-toolkits/issues/197)的清单为 8,762 B，首次查本地调用方法需要 4 次请求、33,883 B 正文和 44,364 B 全部结果。七入口清单比单入口增加 2,954 B，首次查阅的全部结果减少 65.5%。初始化 `instructions` 单独从 8,664 B 减至 7,475 B。

与首次拆分的七入口版本（`de5896d`）相比，合并重复工具说明后，资源从 73 个减至 60 个。清单缩小 16.0%，首次查本地调用方法的全部结果从 17,746 B 降至 15,327 B。将清单内所有资源的 `size` 相加，静态内容从 258,553 B 减至 183,435 B。这个总量包含草稿脚本，客户端发现时不会下载所有正文。表中只统计 Skill 查阅，不含另外查询工具说明或实际调用的成本。

同一台机器上，首次查本地 MCP 调用方法的两次请求独立执行、一次 `batch`、预热 `session` 的三轮中位数分别为 2.715 s、1.378 s、0.241 s。计时包含 CLI 启动，排除会话开启、预热与关闭。批处理预先给定目标 URI，仅用于比较连接开销。以上耗时不作为持续集成阈值。
