# Dev Agent Toolkit 安装、构建与使用指南

## 首次安装

需要 Git 和 `uv`。发行包要求 Python 3.11 或更新版本，构建和安装由 uv 选择受管 Python。从 `dev-workflow-standards` 迁移时，请先阅读[更名说明](docs/project-rename.md)。

1. 获取源码。已有本地 checkout 时，可以跳过克隆。从本地源码仓库的根目录执行后续命令。

   ```bash
   /bin/bash -c 'git clone https://github.com/john-z-huang/dev-agent-toolkit.git'
   ```

2. 仅在宿主需要本地文件时，从源码安装 Skill 并检查状态。准备[通过 MCP 读取 Skill](#通过-mcp-读取-skill) 时可跳过本步。脚本使用已安装的 Python 3.11 或更新版本，默认安装 `~/.agents/skills/dev-agent-toolkit/local-mcp-tools/`。**安装会直接覆盖默认位置的旧版单体 Skill，不留备份。** 其他任务按[名称选择](README.md#按任务选择-skill)，或按[独立安装说明](#独立安装-skill)用 `--all` 一次安装全部七项。

   ```bash
   /bin/bash ./dev-agent-toolkit-helper skills install
   /bin/bash ./dev-agent-toolkit-helper skills show
   ```

3. 需要使用 MCP 工具时，构建并安装服务端。安装后仅提供 `dev-agent-toolkit-tools`，由客户端无参数启动并通过标准输入输出通信。

   ```bash
   /bin/bash ./dev-agent-toolkit-helper mcp build
   /bin/bash ./dev-agent-toolkit-helper mcp install
   /bin/bash -c 'uv tool list --show-paths'
   /bin/bash -c 'exec dev-agent-toolkit-tools --version'
   ```

4. 安装 [MCP Client CLI](#独立-mcp-client)，用 `uv tool dir --bin` 核对 `dev-agent-toolkit-tools` 的可执行文件路径。在客户端注册表中用同名 ID [登记服务](https://github.com/john-z-huang/mcp-client-cli#注册-server)，或复用已有服务 ID。

5. 通过客户端调用只读工具，核对实际处理请求的服务版本。将示例中的服务 ID 换成注册表中的实际值。

   ```bash
   /bin/bash -c 'exec mcp-client-cli registry list'
   /bin/bash -c 'exec mcp-client-cli call dev-agent-toolkit-tools get_mcp_server_build_info'
   ```

   使用 OpenAI 工具时，启动 CLI 的进程须提供非空的 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL`。运行时配置见 `server info`，排查步骤见[配置与请求边界](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#配置与请求边界)。

## 按任务查找用法

从[七个入口](README.md#按任务选择-skill)选择本次动作涉及的 Skill，按需读对应的 Hook 和参考。没有固定的核心入口。项目 MCP 服务 ID 仍为 `dev-agent-toolkit-tools`。工具参数、示例和返回字段以当前服务说明为准。优先复用已发现的描述，缺少详情时按工具名查询 `tools/schema`。

| 任务 | 参考文档 |
|---|---|
| 选择工具和查询参数 | [本地 MCP 调用](skills/local-mcp-tools/SKILL.md) |
| 管理分支和 worktree | [原地创建工作分支](skills/git-repository-workflows/references/worktree.md#已有-checkout-原地建分支)、[基线同步](skills/git-repository-workflows/references/worktree-base-sync.md)、[冲突恢复](skills/git-repository-workflows/references/worktree-recovery.md) |
| 起草提交信息并提交 | [生成、审阅与应用提交草稿](skills/git-repository-workflows/hooks/git-commit.md) |
| 起草、修订和发布 Issue 或 PR | [多轮修订草稿](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#issuepr-多轮修订草稿)、[GitHub 操作](skills/github-issues-and-pull-requests/references/github.md) |
| 用命令行补充查询 | [CLI 适用条件](skills/local-mcp-tools/references/cli-fallback.md)、[Git 和 gh 只读查询](skills/local-mcp-tools/references/read-only-queries.md) |
| 整理历史会话并核对项目记忆 | [会话来源与摘要保存](skills/session-history-and-memory/references/session-facts.md)、[核对与写入 Memory](skills/session-history-and-memory/references/session-facts.md#serena-memory-位置与创建) |
| 使用 OpenAI 工具 | [API 输入审核](skills/api-input-review-and-content-generation/hooks/external-api.md)、[判断、生成和公开搜索](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#选择工具与证据) |
| 开发和验证 Toolkit 本身 | [仓库开发入口](AGENTS.md) |

## 构建与安装 MCP Server

仓库根目录的 [`dev-agent-toolkit-helper`](dev-agent-toolkit-helper) 是随源码提供的 Bash 脚本。先选命令组 `mcp` 或 `skills`，再写动作和选项。在命令组或动作后加 `--help` 可查看对应帮助。从其他目录运行时，使用脚本的绝对路径。

按[首次安装](#首次安装)第 3 步构建和安装。`mcp build` 调用 `scripts/build.sh` 构建 [uv 工作区](packages/pyproject.toml)中的 [mcp-server-cli](packages/mcp-server-cli/pyproject.toml)，将 sdist 和 wheel 写入 `dist/`。`mcp install` 默认选取当前版本的 `mcp_server_cli-<版本>-py3-none-any.whl`。重装同版本用 `mcp install --force`，指定其他 wheel 时把文件路径放在安装选项之后。

uv 工具清单中的发行包名是 `mcp-server-cli`。从旧版升级时，若原来的 `dev-agent-toolkit-tools` 已占用同名命令，确认该命令属于本项目后再用 `mcp install --force` 更新。客户端仍使用原来的命令路径和服务 ID。

升级后，`uv tool list --show-paths` 可能同时列出新旧两个发行包，并显示同一个命令路径。核对该路径最终指向 `mcp-server-cli` 环境，再通过客户端新连接调用 `get_mcp_server_build_info` 确认实际运行的构建。新旧发行包的版本号可能相同。

wheel 包含全部内部模块和构建时的 Skill 快照。安装时由 uv 解析第三方依赖，仅安装 `dev-agent-toolkit-tools` 一个命令。用 `--help` 查看启动选项，`--version` 查看安装版本。注册 MCP 服务时将参数列表留空。升级服务端会更新内置快照，保留已独立安装的 Skill。详见[项目工具合同](skills/local-mcp-tools/hooks/install-tooling.md)。

## 通过 MCP 读取 Skill

使用支持 [SEP-2640](https://modelcontextprotocol.io/extensions/skills/overview) 的客户端，确认 `server info` 显示协议版本 `2026-07-28`、`resources` 和 `extensions["io.modelcontextprotocol/skills"].directoryRead: true`。首次使用时只列举一次。根据名称和描述选择入口，清单中已有有效条目时直接读正文。例如，以下两次请求即可查到本地工具用法。

```bash
/bin/bash -c 'exec mcp-client-cli request dev-agent-toolkit-tools skills/list'
/bin/bash -c 'exec mcp-client-cli request dev-agent-toolkit-tools resources/read --json "$1"' _ '{"uri":"skill://local-mcp-tools/SKILL.md"}'
```

已知入口但没有有效条目时用 `skills/get` 代替全量列举。需要浏览时才读目录，目录 URI 末尾不加斜杠。工具名已知时可直接用 `tools/schema`。

```bash
/bin/bash -c 'exec mcp-client-cli request dev-agent-toolkit-tools skills/get --json "$1"' _ '{"uri":"skill://git-repository-workflows/SKILL.md"}'
/bin/bash -c 'exec mcp-client-cli request dev-agent-toolkit-tools resources/directory/read --json "$1"' _ '{"uri":"skill://git-repository-workflows/hooks"}'
/bin/bash -c 'exec mcp-client-cli request dev-agent-toolkit-tools tools/schema --json "$1"' _ '{"name":"check_staged_changes"}'
```

服务端一页返回七个条目，每项含完整 YAML 元数据、按 URI 排序的清单、原始字节数和 SHA-256。`resources/list` 仅列出入口。每个 Skill 自带适用条件和资料。依照返回的 TTL 和缓存范围，按来源与 URI 去重，向同一服务请求并核对摘要。相对链接从当前资源所在目录解析，再选择清单中的 URI。正文均为文本，含 GitHub 草稿脚本。阅读不等于启用、安装、授权或执行。

已选定多个入口，且请求彼此独立时可用 `batch` 共用连接。以下示例只取 Git 与 GitHub 的入口。

```bash
/bin/bash -c 'exec mcp-client-cli batch dev-agent-toolkit-tools --json "$1"' _ '[{"method":"resources/read","params":{"uri":"skill://git-repository-workflows/SKILL.md"}},{"method":"resources/read","params":{"uri":"skill://github-issues-and-pull-requests/SKILL.md"}}]'
```

分页或多轮操作用同一会话。将示例中的 `SESSION_ID` 换成打开时返回的 ID。在返回 `nextCursor` 时，将其原样放入下一次请求的 `cursor`，空字符串也要传递。结束或出错时关闭会话。

```bash
/bin/bash -c 'exec mcp-client-cli session open dev-agent-toolkit-tools'
/bin/bash -c 'exec mcp-client-cli request dev-agent-toolkit-tools skills/list --session "$1"' _ 'SESSION_ID'
/bin/bash -c 'exec mcp-client-cli session close "$1"' _ 'SESSION_ID'
```

## 独立 MCP Client

[MCP Client CLI](https://github.com/john-z-huang/mcp-client-cli) 已迁至独立仓库。已有安装可用 `mcp-client-cli registry list` 核对注册表。首次安装时运行以下命令。

```bash
/bin/bash -c 'exec uv tool install --managed-python git+https://github.com/john-z-huang/mcp-client-cli.git'
/bin/bash -c 'exec mcp-client-cli --help'
```

直接使用 `mcp-client-cli` 调用已登记的服务。源码安装、wheel 构建和 Python API 见 [客户端文档](https://github.com/john-z-huang/mcp-client-cli#安装)。

### 减少起草时的重复输入

- 提交信息用 `generate_git_commit_message`，默认只传仓库根路径 `repo_path`。在仓库根目录使用[单参数调用示例](skills/git-repository-workflows/hooks/git-commit.md)，复用已登记的环境配置。服务读取暂存差异，返回消息、路径列表和快照。已核对路径且需要精简返回时可加 `compact: true`，用文件数替代路径列表，标题和正文的生成规则不变。审阅后提交时传原始快照作为 `expected_snapshot` 并提供完整消息，仍需授权和检查。
- Issue 或 PR 用 `generate_skill_content`，例如 `{"request":{"kind":"issue","facts":"空报表导出失败，预期返回空列表。"}}`。已有提交时再加 `request.changes`，含 `repo_path` 和完整提交 ID `base`、`head`。仅在允许发送相关摘录时使用。服务只读取本地提交，不读取未提交内容；历史不完整、范围为空或超限时不调用模型。最多 20 个提交，每份差异最多 256 KiB、99 个路径，Git 摘录总计最多 12000 字节。完整证据请求仍可用。
- 预计需要补证时直接用同一 CLI 会话的 `start_issue_pr_draft` 和 `revise_issue_pr_draft`。首轮 `draft` 可用短格式，补证只需会话和版本标识、新请求 ID 与增量 `facts`。短稿生成已报告缺口时跳过质量审查，不返回可采用稿。若补入新事实后仍缺证据，使用响应中的最新 `revision` 继续，只追加新事实。默认每轮至多一次生成和一次独立审查。仅显式设置 `repair_once: true` 时，首轮无事实缺口且质量审查未通过可再改写和审查一次。每个阶段仍独立进行出站审核，以上次数不含审核和底层传输重试。
- 采用前核对 `adoptable` 和依据。可用 [草稿脚本](skills/github-issues-and-pull-requests/references/github.md#正文草稿) 的 `from-mcp` 从标准输入导入 CLI 结果，无需 Agent 重写标题和正文。文件须回读，发布仍需另行授权。

调用工具后先检查 CLI 的 `ok` 和 `result.isError`。若 `result.isError` 为 `true`，从 `result.content` 读取错误说明。本服务的工具正常返回时，业务结果统一放在 `result.structuredContent` 中，`result.content` 为空数组。业务失败也按此格式返回，请核对结果中的 `ok`、`status` 等字段。原先从 `content[0].text` 解析 JSON 的客户端（包括调用 `generate_skill_content` 的客户端）需改为直接读取 `structuredContent`。

## 独立安装 Skill

本地文件与服务端内置快照分别更新。默认目录为 `~/.agents/skills/dev-agent-toolkit/<name>/`。父级 `SKILL.md` 只介绍项目并链接已安装的子 Skill。宿主可直接加载每个子目录的 `SKILL.md`，从该目录读取 Hook、参考文档和其他资源。MCP 仍只发布七个独立入口。

无选择参数时仅管理 `local-mcp-tools`。用 `--name` 选择一项，其他子目录保持原样。显式指定 `--target` 时，传入仓库外单个 Skill 的完整目标目录，脚本不会追加目录名或写入父级导航。预览、安装、查看和更新时使用同一名称和路径。

```bash
/bin/bash ./dev-agent-toolkit-helper skills install --name git-repository-workflows --dry-run
/bin/bash ./dev-agent-toolkit-helper skills install --name git-repository-workflows
/bin/bash ./dev-agent-toolkit-helper skills show --name git-repository-workflows
/bin/bash ./dev-agent-toolkit-helper skills update --name git-repository-workflows --dry-run
/bin/bash ./dev-agent-toolkit-helper skills update --name git-repository-workflows
```

要一次安装全部七个子 Skill，在首次安装时使用 `--all`，不能与 `--name` 或 `--target` 合用。

```bash
/bin/bash ./dev-agent-toolkit-helper skills install --all --dry-run
/bin/bash ./dev-agent-toolkit-helper skills install --all
/bin/bash ./dev-agent-toolkit-helper skills show --all
```

如果 `~/.agents/skills/dev-agent-toolkit/` 中已有旧版单体 Skill，预览会用 `replace_directory` 标出该目录。**安装直接替换整个旧目录，包括旧版指令、资源及本地改动，不留备份。** 已安装的独立子 Skill 使用 `update` 更新。更新要求所选子目录为完整且未修改的受管安装。

批量写入先预检所有目标，再逐项原子发布。若只装了部分子项，先用 `show --all` 确认状态，再用 `install --name` 补齐。详见 [Skill 合同](skills/local-mcp-tools/hooks/install-skill.md)。

## 迁移全局 AGENTS.md 管理

全局指令模板和命令已迁至 [Global Instructions Manager](https://github.com/john-z-huang/global-instructions-manager)。请按独立项目的说明安装工具，先用 `global-instructions-manager show` 核对状态，再用 `global-instructions-manager update --dry-run` 预览。已受管的文件、指纹记录和备份可继续使用。更新 Toolkit 或 Skill 不会改写这些文件。

## 安装排查

### Skill 安装或更新失败

核对本地 Python 版本、源码是否完整以及目标快照状态。见 [Skill 安装排查](skills/local-mcp-tools/references/installation.md)。

### CLI 缺少 OpenAI 环境变量

检查启动 CLI 的进程是否持有非空变量，以及实际服务声明的变量名。环境变更后使用新会话。见 [客户端环境传递与排查](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#本地-mcp-client-环境传递与排查)。
