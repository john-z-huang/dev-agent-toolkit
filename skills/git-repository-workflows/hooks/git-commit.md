# 暂存与提交

## 进入条件

编写、审计或执行暂存、起草和提交命令。仅编辑文件不触发提交。只要命令稿时保留运行时检查，不执行脚本或业务工具。按用户最后确认的分组写中文说明，脚本和逐批启动命令分开交付。

## 执行条件

### 核对批次

1. 分仓库核实绝对根路径、分支、完整 HEAD、改动归属和项目测试。已有暂存时停止，不清空。保留[原生 Git 钩子](../references/git-hooks.md)。
2. 按 NUL 解析状态和路径，展开全部未跟踪文件，关闭重命名折叠。核对路径、内容、已跟踪删除和实际数量。整文件按依赖分批，路径互斥。混合修改按[补充规则](../SKILL.md#项目-mcp-调用)精确选择差异块。
3. 每批分别核对同仓库剩余改动、本批暂存范围、提交后保留项。例如先交 A 再交 B，首次工作树含 A 和 B，只暂存 A，提交后保留 B。前笔以提交号、唯一父提交、路径集和内容确认。
4. 仅当本批用于完成 Issue 或 PR 时，按 `project-versioning` 复核已有项目版本。单次提交不触发递增。

### 检查与提交顺序

按需查[离线预检、CLI 与 MCP 提交示例](../references/commit-examples.md)。首次可能联网的操作（含分支检查、起草和消息检查）前核实入口及外发授权。

所有入口按下表检查。纯 CLI 使用审阅库时按中列接收回执。分支、暂存和完整消息检查均要求顶层 `passed=true`。每次外发和提交前复核同一分支、HEAD 和暂存指纹。

| 方法 | 审阅函数 | 必须核对 |
|---|---|---|
| `stage_repository_paths` | `review_staged` | 获准后只暂存本批。`ok=true` 且 `staged_paths` 与请求集合相同。显示差异前固定快照。 |
| `check_staged_changes` | `review_diff` | 完整差异留在本地分页审阅。空白检查不替代测试。 |
| `check_branch_names` | `review_branch` | 此步可能联网，事先核对指定入口、端点和外发授权。 |
| `generate_git_commit_message` | `review_draft` | 默认只传 `repo_path`，不抄写差异。已核对路径可精简回执，审阅库要求布尔 `compact=true`。 |
| `check_commit_message` | `review_message` | 检查完整消息。标题为 `<type>: 中文说明`，类型限 feat、fix、docs、refactor、test、chore、perf、build、ci。 |
| `commit_repository_changes` | `review_result` | 核实提交授权仍有效。同次草稿的原始 `snapshot` 作为 `expected_snapshot`，无草稿传已审阅的精确 `expected_paths`。 |

- 首次可能联网前确认 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL` 非空。CLI 不继承 MCP 授权。出站审核拒绝时按下节修订并重新送审，禁止换入口或原样重发被拒输入。
- 用户提供完整消息时保留原文并跳过起草。否则要求 `ok=true`、`adoptable=true`，核对路径或数量及 `snapshot.branch`、`head_oid`、`staged_sha256`。审阅事实、范围、格式和 `review_notes`，缺证先补，超限按依赖重分批。

### 重新起草

先按[失败与恢复](recovery.md)核实被拒的步骤和对象。确认尚未提交且仍允许起草和检查后，在已有授权内自动处理，无需请用户重新授权。结合 `error_code` 和可用的 `api_input_review.status`、`findings` 判断。即使状态为 `unavailable`，明确的 `model_refusal` 也按对应步骤重新起草或修订输入，新版本仍须通过审核。

- **文案被拒**时，弃用旧稿和检查结果，直接进入下列流程。适用于宿主否决候选、`check_commit_message` 的出站审核拒绝文案或消息检查返回 `decision=requires_fix`。
- **起草输入被拒**时，先在授权内修正 `generate_git_commit_message` 从暂存区读取的输入，再自动进入下列流程。切换 `compact` 只改变回执。不得为通过审核擅改暂存范围或把被拒内容送往其他工具。

1. 复核分支、HEAD 和暂存指纹。快照变化时先重新审阅范围。沿原入口重新调用 `generate_git_commit_message`，不重复暂存或重跑整批。
2. 按上表审阅新稿及快照。要求修订（`needs_revision`）时按反馈修正文案，缺证（`insufficient_evidence`）时从差异补证或删去无依据的说法。消息检查会送审标题和本地检查结果，标题被拒时只改正文无效。
3. 重新调用 `check_commit_message` 校验完整新消息，由工具重新审核实际出站内容。仅在 `passed=true` 且通过适用的宿主审核后，用新草稿的原始 `snapshot` 继续提交。再次被拒时按新反馈修订，禁止循环重放相同输入。

用户拒绝、宿主禁止操作、审核服务不可用、`api_timeout` 或授权内无法消除阻塞时，暂停受影响的调用并说明原因。写入结果不明时先核实现场，禁止直接重试提交。

### 纯 CLI 整文件分批命令稿

使用已审计清单并需起草时，按 `local-cli-tools/hooks/local-cli.md` 传参。复用[只读审阅库](../scripts/commit-review.sh)，不重写其 Git、摘要、授权或 jq 检查。库不调用工具，命令稿须明确编排上表六次调用。

1. 核实所选 Bash（4.0 及以上用现代库，3.2 至 3.x 用[独立兼容库](../scripts/commit-review_compatible.sh)）、Git、jq、shasum、less 和 CLI。开头启用 `set -euo pipefail`，直接 source 经核实的 `"$HOME/.agents/skills/dev-agent-toolkit/git-repository-workflows/scripts/commit-review.sh"`。原名入口在旧版 Bash 中就地加载同目录兼容库，也可直接 source 已核实的兼容库。禁止启动子进程代替 source。缺可信副本时停止，不执行远端文本。逐步分行加中文注释，禁止逻辑链和分号串接。
2. 只接受一个批次参数，先查个数再查名称。清单和摘要各定义一次。批次对象含 `repo`、`base`、`files`。路径只含 ASCII 字母、数字、点、下划线、斜线和连字符，映射到 SHA-256，已跟踪删除用 `-`。
3. 分支只选同仓库批次顺序。`dirname` 结果单独赋值后再拼文件名，禁止命令替换嵌入函数实参。共用一次 `review_start`，依次传清单路径、独立审阅的 SHA-256、预期分支、当前批次、**同仓库全部有序批次名**（含当前，单批也重复传）。确认检查和暂存授权后使用 `CR_REPO` 和 `CR_PATHS`。
4. 每次调用单独赋值，下一行用唯一的带引号原始 JSON 参数调用对应审阅函数。函数必须在当前 Shell 顶层独立运行，禁止放进管道、命令替换、条件或子 Shell。`review_draft` 只展示一次候选，设置 `CR_MESSAGE` 和 `CR_PAYLOAD`。

## 离开条件

`committed=true` 且 `ok=false` 时明确报告提交已发生、回读不全，停止并[核实现场](recovery.md)。两者均为真后回读提交号、唯一父提交、消息、路径、分支、HEAD、空暂存区和剩余改动。仅回报提交号和必要计数。

## 重新进入条件

分支、HEAD、暂存内容、消息或验证依据变化时复查。快照变化须重新起草和审阅。
