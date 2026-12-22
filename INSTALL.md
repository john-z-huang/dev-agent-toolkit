# Dev Toolkits 安装、构建与使用指南

## 首次安装

需要 Git 和 `uv`。发行包 `dev-toolkits` 要求 Python 3.11 或更新版本，构建和安装由 uv 选择受管 Python。已有旧版仓库时，请先阅读[更名说明](docs/project-rename.md)。

1. 获取源码。首次克隆后进入 `dev-toolkits/` 目录。已有本地副本时，直接在原仓库根目录执行后续命令。

   ```bash
   /bin/bash -s <<'BASH'
   # 将源码克隆到当前目录下的 dev-toolkits 文件夹
   git clone https://github.com/john-z-huang/dev-toolkits.git
   BASH
   ```

2. 需要本地指令文件时，从源码[独立安装 Skill](#独立安装-skill)。使用本地 CLI 选 `--name local-cli-tools`，使用 MCP 选 `--name local-mcp-tools`（默认）。安装前用 `--dry-run` 核实目标。**安装会直接覆盖默认位置的旧版单体 Skill，不留备份。** 通过 MCP 读内置快照时可跳过本步。

3. 构建并安装。以下示例默认同时安装两个命令。若只需要其中一个，请在构建后按[选择安装的命令](#选择安装的命令)操作，只验证所选入口。本地 CLI 用法见[组合参数与管道](#纯本地-cli)。

   ```bash
   /bin/bash -s -- <<'BASH'
   # 在 dist 下生成 dev-toolkits 的源码包和 wheel
   /bin/bash ./dev-toolkits-helper mcp build
   BASH
   /bin/bash -s -- <<'BASH'
   # 确认构建成功后，将当前版本的 wheel 安装到 uv 工具环境
   /bin/bash ./dev-toolkits-helper mcp install
   BASH
   /bin/bash -s -- <<'BASH'
   # 核对 dev-toolkits 下的两个命令及其版本，任一检查失败即停止
   set -e
   uv tool list --show-paths
   dev-toolkits-cli --version
   dev-toolkits-mcp-server-cli --version
   BASH
   ```

4. 仅使用 MCP 时才需要配置客户端。安装 [MCP Client CLI](#独立-mcp-client)，核实服务端绝对路径后[登记服务](https://github.com/john-z-huang/mcp-client-cli#注册-server)。默认 ID 为 `dev-toolkits-mcp-server-cli`，无启动参数。使用自定义注册 ID 时替换示例中的 ID，握手的 `serverInfo.name` 固定为 `dev-toolkits-mcp-server-cli`。

   ```bash
   /bin/bash -c '# 查询已有注册项，避免重复登记
   exec mcp-client-cli registry list'
   /bin/bash -c '# 通过实际连接读取版本和构建提交
   exec mcp-client-cli call dev-toolkits-mcp-server-cli get_mcp_server_build_info'
   ```

每次外发的完整 JSON 按 UTF-8 计量，最多 1 MiB（1,048,576 字节）。自动审核请求也受此限制，指令、元数据与转义会占用额度。使用 OpenAI 工具时，调用进程须提供非空的 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL`。工具参数不能覆盖环境配置。详见[配置与请求边界](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#配置与请求边界)。

## 纯本地 CLI

`dev-toolkits-cli` 从同一目录选择 45 个工具中的一个，直接调用 Python 实现。无需 MCP 握手、服务注册或 `mcp-client-cli`。各方法原有的联网、授权、写入和审核要求仍然适用。桥接方法 `call_updated_local_mcp` 本身仍按原约定访问新 MCP 进程。详见[按任务分组的工具与参数原文](skills/local-cli-tools/SKILL.md)。

```bash
/bin/bash -s -- <<'BASH'
# 列出当前版本提供的方法
dev-toolkits-cli list
BASH

/bin/bash -s -- <<'BASH'
# 核对只读工作树查询的参数与返回结构
dev-toolkits-cli schema list_repository_worktrees
BASH

/bin/bash -s -- <<'BASH'
# 查询本地安装包的版本与构建提交
dev-toolkits-cli call get_mcp_server_build_info
BASH
```

调用格式为 `call 工具名` 加以下选项。文本按 UTF-8 读取。未给的参数沿用方法默认值。布尔值、整数、数组、对象和显式 `null` 使用 JSON。

| 选项 | 作用 |
|---|---|
| `--arg KEY=TEXT` | 可多次传文本字段，按第一个等号拆分。点号进入对象字段。 |
| `--json OBJECT` | 给出一个顶层参数对象，可与其他不同字段组合。 |
| `--json -` | 将标准输入解析成完整参数对象。 |
| `--stdin KEY` | 将标准输入原文填入字段，保留空格和末尾换行。 |
| `--stdin-json KEY` | 将标准输入解析为单个 JSON 值并填入字段。 |

以下两次调用均离线执行。第一条从仓库根目录传入路径原文，核对 `ok=true` 和 `worktrees`。第二条传入 JSON 字符串，演示新进程中查询不存在的草稿。预期退出码为 0，业务结果为 `ok=false`、`error_code=draft_session_unavailable`。

```bash
/bin/bash -s -- "$PWD" <<'BASH'
# 在仓库根目录执行，原样传入绝对路径，不追加换行
set -o pipefail
printf '%s' "$1" | dev-toolkits-cli call list_repository_worktrees --stdin repo_path
BASH

/bin/bash -s -- '"missing-draft"' <<'BASH'
# 将带引号的 JSON 字符串解析为当前进程中不存在的合成草稿 ID
set -o pipefail
printf '%s' "$1" | dev-toolkits-cli call get_issue_pr_draft --stdin-json draft_session_id
BASH
```

嵌套字段可组合使用 `--arg request.purpose=用途` 和 `--stdin request.content`。标准输入只能使用一次，重复或冲突字段会在执行前报错。

标准输出为 JSON。退出码 0 表示正常返回，直接核对业务对象的 `ok`、`passed`、`status`、`adoptable` 等字段。参数错误退出 2，执行或输出错误退出 1，标准错误含 JSON 错误码。发生部分成功或结果未知时先回查现场。

**多轮草稿**使用 `session`。保持同一个进程的标准输入输出打开，每行传 `{"tool":"工具名","arguments":{}}`，读取一行结果再决定下一步。先用 `start_issue_pr_draft`，保留 ID 和最新版本，再在同一进程修订、查询或关闭。关闭输入结束会话，进程内草稿随之失效。业务失败也会返回一行结果，参数或执行错误会结束会话。

## 按任务查找用法

从[八个入口](README.md#按任务选择-skill)选择本次动作涉及的 Skill，按需读对应的 Hook 和参考。优先复用有效描述。缺少参数详情时，本地用 `schema`，MCP 用 `tools/schema`。

| 任务 | 参考文档 |
|---|---|
| 选择工具和查询参数 | [纯本地调用](skills/local-cli-tools/SKILL.md)、[本地 MCP 调用](skills/local-mcp-tools/SKILL.md) |
| 查看或复制模板 | [直接打开模板文件](README.md#查阅模板)、[通过 MCP 读取模板](#通过-mcp-读取模板) |
| 管理分支和 worktree | [原地创建工作分支](skills/git-repository-workflows/references/worktree.md#已有-checkout-原地建分支)、[基线同步](skills/git-repository-workflows/references/worktree-base-sync.md)、[冲突恢复](skills/git-repository-workflows/references/worktree-recovery.md) |
| 起草提交信息并提交 | [生成、审阅与应用提交草稿](skills/git-repository-workflows/hooks/git-commit.md) |
| 起草、修订和发布 Issue 或 PR | [多轮修订草稿](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#issuepr-多轮修订草稿)、[GitHub 操作](skills/github-issues-and-pull-requests/references/github.md) |
| 用命令行补充查询 | [CLI 适用条件](skills/local-mcp-tools/references/cli-fallback.md)、[Git 和 gh 只读查询](skills/local-mcp-tools/references/read-only-queries.md) |
| 整理历史会话并准备摘要 | [会话来源与事实核对](skills/session-history/references/session-facts.md)、[摘要准备](skills/session-history/references/session-facts.md#摘要准备) |
| 使用 OpenAI 工具 | [API 输入审核](skills/api-input-review-and-content-generation/hooks/external-api.md)、[判断、生成和公开搜索](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#选择工具与证据) |
| 开发和验证 Dev Toolkits 本身 | [仓库开发入口](AGENTS.md) |

### 通过 MCP 读取模板

模板随 Skill 资源发布。按[通过 MCP 读取 Skill](#通过-mcp-读取-skill)核对所属 Skill 的清单，再用 `resources/read` 读取对应 URI。`tools/list` 中没有单独的模板查询工具。

| 所需内容 | 资源 URI |
|---|---|
| Issue 正文 | `skill://github-issues-and-pull-requests/assets/issue.md` |
| PR 正文 | `skill://github-issues-and-pull-requests/assets/pr.md` |
| 会话阅读问题与摘要模板 | `skill://session-history/references/session-facts.md` |

会话参考中的「默认阅读问题」列出核对提纲，「摘要格式与时间边界」提供可复制的 Markdown 模板。

## 构建与升级

[仓库助手](dev-toolkits-helper)沿用 `mcp build` 和 `mcp install`。构建脚本读取 [dev-toolkits 的项目配置](packages/dev-toolkits/pyproject.toml)，在 `dist/` 生成 `dev_toolkits-<版本>.tar.gz` 和 `dev_toolkits-<版本>-py3-none-any.whl`。默认安装当前版本的 wheel，其中包括两个程序、共享模块和八个 Skill 的只读快照。指定其他 wheel 时把路径放在安装选项之后。重装同版本先核对命令归属，再使用 `mcp install --force`。

### 选择安装的命令

在仓库根目录用 `/bin/bash ./dev-toolkits-helper` 执行下表中的一个动作。三种模式共用一个 `dev-toolkits` 工具环境。**切换模式会替换该包原先安装的命令集合。** 要从单个命令扩展到两个，选择 `--both`。

| 动作 | 安装的命令 |
|---|---|
| `mcp install --cli-only` | `dev-toolkits-cli` |
| `mcp install --mcp-only` | `dev-toolkits-mcp-server-cli` |
| `mcp install` 或 `mcp install --both` | 两个命令 |

例如，指定已构建的 wheel，只安装本地 CLI。将参数替换为实际路径。

```bash
/bin/bash -s -- 'dist/dev_toolkits-0.6.0-py3-none-any.whl' <<'BASH'
# 从指定的双入口 wheel 仅安装本地命令，保留路径中的空格
/bin/bash ./dev-toolkits-helper mcp install --cli-only "$1"
BASH
```

用 `uv tool list --show-paths` 核对 `dev-toolkits` 下的命令，再对所选命令运行 `--version`。单选保留共享模块和依赖，只改变可执行入口。仅安装本地 CLI 时，依赖本环境内 MCP 服务端的 `call_updated_local_mcp` 会返回 `installation_unavailable`。

单选时，助手用本机 Python 3.11 或更新版本在 `dist/.install/<命令名>/` 生成安装副本，原始 wheel 不变。uv 会记录副本路径，请保留该副本以便后续重装。直接用 uv 安装原始 wheel 仍会安装两个命令。

### 从旧版迁移

从旧版升级前，用 `uv tool list --show-paths` 核对命令归属。若旧发行包 `dev-toolkits-cli` 或 `mcp-server-cli` 仍占用入口，确认可以移除后再卸载对应旧包，安装 `dev-toolkits`。新包仍提供 `dev-toolkits-cli` 和 `dev-toolkits-mcp-server-cli`，只需安装一次。

若客户端仍指向早期命令 `dev-agent-toolkit-tools` 或旧工具环境的绝对路径，将启动路径更新为新安装的 `dev-toolkits-mcp-server-cli`，同步检查脚本、权限规则和服务名校验。可保留自定义注册 ID。用新连接核对握手标识和构建信息，旧连接不会自动切换。

独立安装的 Skill 与 wheel 分别更新。详见[项目工具合同](skills/local-mcp-tools/hooks/install-tooling.md)。

## 通过 MCP 读取 Skill

使用支持 [SEP-2640](https://modelcontextprotocol.io/extensions/skills/overview) 的客户端，确认 `server info` 显示协议版本 `2026-07-28`、`resources` 和 `extensions["io.modelcontextprotocol/skills"].directoryRead: true`。首次使用时只列举一次。根据名称和描述选择入口，清单中已有有效条目时直接读正文。例如，以下两次请求即可查到本地工具用法。

```bash
/bin/bash -c '# 读取服务发布的 Skill 清单
exec mcp-client-cli request dev-toolkits-mcp-server-cli skills/list'
/bin/bash -c '# 按 URI 获取独立入口
exec mcp-client-cli request dev-toolkits-mcp-server-cli resources/read --json "$1"' _ '{"uri":"skill://local-mcp-tools/SKILL.md"}'
```

已知入口但没有有效条目时用 `skills/get` 代替全量列举。需要浏览时才读目录，目录 URI 末尾不加斜杠。工具名已知时可直接用 `tools/schema`。

```bash
/bin/bash -c '# 查询指定入口的清单
exec mcp-client-cli request dev-toolkits-mcp-server-cli skills/get --json "$1"' _ '{"uri":"skill://git-repository-workflows/SKILL.md"}'
/bin/bash -c '# 列举指定目录内的参考资料
exec mcp-client-cli request dev-toolkits-mcp-server-cli resources/directory/read --json "$1"' _ '{"uri":"skill://git-repository-workflows/hooks"}'
/bin/bash -c '# 按方法名查询参数
exec mcp-client-cli request dev-toolkits-mcp-server-cli tools/schema --json "$1"' _ '{"name":"check_staged_changes"}'
```

服务端一页返回八个条目，每项含完整 YAML 元数据、按 URI 排序的清单、原始字节数和 SHA-256。`resources/list` 仅列出入口。每个 Skill 自带适用条件和资料。依照返回的 TTL 和缓存范围，按来源与 URI 去重，向同一服务请求并核对摘要。相对链接从当前资源所在目录解析，再选择清单中的 URI。正文均为文本，含 GitHub 草稿脚本。阅读不等于启用、安装、授权或执行。

已选定多个入口，且请求彼此独立时可用 `batch` 共用连接。以下示例只取 Git 与 GitHub 的入口。

```bash
/bin/bash -c '# 批量读取 Git 与 GitHub 两个入口
exec mcp-client-cli batch dev-toolkits-mcp-server-cli --json "$1"' _ '[{"method":"resources/read","params":{"uri":"skill://git-repository-workflows/SKILL.md"}},{"method":"resources/read","params":{"uri":"skill://github-issues-and-pull-requests/SKILL.md"}}]'
```

分页或多轮操作用同一会话。将示例中的 `SESSION_ID` 换成打开时返回的 ID。在返回 `nextCursor` 时，将其原样放入下一次请求的 `cursor`，空字符串也要传递。结束或出错时关闭会话。

```bash
/bin/bash -c '# 打开新服务会话，保留实际会话标识
exec mcp-client-cli session open dev-toolkits-mcp-server-cli'
/bin/bash -c '# 读取服务发布的 Skill 清单
exec mcp-client-cli request dev-toolkits-mcp-server-cli skills/list --session "$1"' _ 'SESSION_ID'
/bin/bash -c '# 用打开时返回的标识关闭本次会话
exec mcp-client-cli session close "$1"' _ 'SESSION_ID'
```

## 独立 MCP Client

[MCP Client CLI](https://github.com/john-z-huang/mcp-client-cli) 已迁至独立仓库。已有安装可用 `mcp-client-cli registry list` 核对注册表。首次安装时运行以下命令。

```bash
/bin/bash -c 'exec uv tool install --managed-python git+https://github.com/john-z-huang/mcp-client-cli.git'
/bin/bash -c 'exec mcp-client-cli --help'
```

直接使用 `mcp-client-cli` 调用已登记的服务。源码安装、wheel 构建和 Python API 见 [客户端文档](https://github.com/john-z-huang/mcp-client-cli#安装)。

### 减少起草时的重复输入

- 离线查看提交范围用 `summarize_git_commit_range`。传入绝对仓库根路径 `repo_path` 以及 `base`、`head` 的完整提交号或至少 7 位的唯一短号。`commits` 只列出短号和主题，`net` 从唯一合并基点统计到 `head`，不包含未提交内容。`key_files` 按增删行总数排序，默认显示前 10 项。`key_file_count` 传 `null` 显示全部，展示数量不影响总数。重命名只列一次，二进制文件的行数为 `null`。每次 Git 输出上限为 1 MiB。摘要不替代提交前的完整差异审阅或写操作要求的完整提交号。
- Git 工具不按文件数量拒绝请求。工作树同步和恢复也不限制变基重放笔数。恢复记录和 Git 原生控制文件仍有独立的字节上限。
- 提交信息用 `generate_git_commit_message`，默认只传仓库根路径 `repo_path`。在仓库根目录使用[单参数调用示例](skills/git-repository-workflows/hooks/git-commit.md)，复用已登记的环境配置。服务读取暂存差异，返回消息、路径列表和快照。已核对路径且需要精简返回时可加 `compact: true`，用文件数替代路径列表，标题和正文的生成规则不变。审阅后提交时传原始快照作为 `expected_snapshot` 并提供完整消息，仍需授权和检查。
- Issue 或 PR 用 `generate_skill_content`，例如 `{"request":{"kind":"issue","facts":"空报表导出失败，预期返回空列表。"}}`。已有提交时再加 `request.changes`，含 `repo_path` 和完整提交 ID `base`、`head`。仅在允许发送相关摘录时使用。服务只读取本地提交，不读取未提交内容；历史不完整、范围为空或超限时不调用模型。不限制提交笔数或文件数量。每份 Git 差异和合并后的摘录各限 1 MiB（1,048,576 字节）。完整证据请求仍可用。
- 预计需要补证时直接用同一 CLI 会话的 `start_issue_pr_draft` 和 `revise_issue_pr_draft`。首轮 `draft` 可用短格式，补证只需会话和版本标识、新请求 ID 与增量 `facts`。短稿生成已报告缺口时跳过质量审查，不返回可采用稿。若补入新事实后仍缺证据，使用响应中的最新 `revision` 继续，只追加新事实。默认每轮至多一次生成和一次独立审查。仅显式设置 `repair_once: true` 时，首轮无事实缺口且质量审查未通过可再改写和审查一次。每个阶段仍独立进行出站审核，以上次数不含审核和底层传输重试。
- 采用前核对 `adoptable` 和依据。可用 [草稿脚本](skills/github-issues-and-pull-requests/references/github.md#正文草稿) 的 `from-mcp` 从标准输入导入 CLI 结果，无需 Agent 重写标题和正文。文件须回读，发布仍需另行授权。

调用工具后先检查 CLI 的 `ok` 和 `result.isError`。若 `result.isError` 为 `true`，从 `result.content` 读取错误说明。本服务的工具正常返回时，业务结果统一放在 `result.structuredContent` 中，`result.content` 为空数组。业务失败也按此格式返回，请核对结果中的 `ok`、`status` 等字段。原先从 `content[0].text` 解析 JSON 的客户端（包括调用 `generate_skill_content` 的客户端）需改为直接读取 `structuredContent`。

## 独立安装 Skill

本地文件与服务端内置快照分别更新。默认目录为 `~/.agents/skills/dev-agent-toolkit/<name>/`。父级 `SKILL.md` 只介绍项目并链接已安装的子 Skill。宿主可直接加载每个子目录的 `SKILL.md`，从该目录读取 Hook、参考文档和其他资源。MCP 发布八个独立入口。

本地 CLI 指令可用 `--name local-cli-tools` 单独安装。无选择参数时仅管理 `local-mcp-tools`。用 `--name` 选择一项，其他子目录保持原样。显式指定 `--target` 时，传入仓库外单个 Skill 的完整目标目录，脚本不会追加目录名或写入父级导航。预览、安装、查看和更新时使用同一名称和路径。

```bash
/bin/bash -s -- <<'BASH'
# 预览所选 Skill的目标和覆盖范围
/bin/bash ./dev-toolkits-helper skills install --name git-repository-workflows --dry-run
BASH
/bin/bash -s -- <<'BASH'
# 确认预览范围后安装所选 Skill
/bin/bash ./dev-toolkits-helper skills install --name git-repository-workflows
BASH
/bin/bash -s -- <<'BASH'
# 核对所选 Skill的安装状态和版本
/bin/bash ./dev-toolkits-helper skills show --name git-repository-workflows
BASH
/bin/bash -s -- <<'BASH'
# 已有安装先预览所选 Skill的更新
/bin/bash ./dev-toolkits-helper skills update --name git-repository-workflows --dry-run
BASH
/bin/bash -s -- <<'BASH'
# 确认预览范围后更新所选 Skill
/bin/bash ./dev-toolkits-helper skills update --name git-repository-workflows
BASH
```

要一次安装全部八个子 Skill，在首次安装时使用 `--all`，不能与 `--name` 或 `--target` 合用。

```bash
/bin/bash -s -- <<'BASH'
# 预览全部八个 Skill的目标和覆盖范围
/bin/bash ./dev-toolkits-helper skills install --all --dry-run
BASH
/bin/bash -s -- <<'BASH'
# 确认预览范围后安装全部八个 Skill
/bin/bash ./dev-toolkits-helper skills install --all
BASH
/bin/bash -s -- <<'BASH'
# 核对全部八个 Skill的安装状态和版本
/bin/bash ./dev-toolkits-helper skills show --all
BASH
```

如果 `~/.agents/skills/dev-agent-toolkit/` 中已有旧版单体 Skill，预览会用 `replace_directory` 标出该目录。**安装直接替换整个旧目录，包括旧版指令、资源及本地改动，不留备份。** 已安装的独立子 Skill 使用 `update` 更新。更新要求所选子目录为完整且未修改的受管安装。

批量写入先预检所有目标，再逐项原子发布。若只装了部分子项，先用 `show --all` 确认状态，再用 `install --name` 补齐。详见 [Skill 合同](skills/local-mcp-tools/hooks/install-skill.md)。

## 迁移全局 AGENTS.md 管理

全局指令模板和命令已迁至 [Global Instructions Manager](https://github.com/john-z-huang/global-instructions-manager)。请按独立项目的说明安装工具，先用 `global-instructions-manager show` 核对状态，再用 `global-instructions-manager update --dry-run` 预览。已受管的文件、指纹记录和备份可继续使用。更新 Dev Toolkits 或 Skill 不会改写这些文件。

## 安装排查

### Skill 安装或更新失败

核对本地 Python 版本、源码是否完整以及目标快照状态。见 [Skill 安装排查](skills/local-mcp-tools/references/installation.md)。

### CLI 缺少 OpenAI 环境变量

检查启动 CLI 的进程是否持有非空变量，以及实际服务声明的变量名。环境变更后使用新会话。见 [客户端环境传递与排查](skills/api-input-review-and-content-generation/references/openai-workflow-tools.md#本地-mcp-client-环境传递与排查)。
