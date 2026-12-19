# 暂存与提交

## 进入条件

编写、审计或执行暂存、起草、提交命令时适用。只要命令稿时保留所有运行时检查，不执行脚本或调用业务工具。仅编辑文件不触发提交。脚本与逐批启动命令分开交付，按用户最后确认的分组写中文说明。

工具参数 `repo_path` 用已核实的仓库绝对根路径。纯 CLI 配合 `local-cli-tools/hooks/local-cli.md`。MCP 复用已核实的登记和配置，按需补充缺少的环境变量名。

## 执行条件

### 判断改动边界

每个仓库单独核实根目录、分支、完整 HEAD、改动归属和项目检查。已有暂存时停止，不清空现场。整文件按实际依赖分批。混合修改按[补充规则](../SKILL.md#项目-mcp-调用)精确选择 hunk。

| 同一仓库的顺序 | 暂存前工作树 | 仅暂存本批 | 提交后工作树 |
|---|---|---|---|
| 先提交 A | A 和 B | A | B |
| 再提交 B | B | B | 空 |
| 独立仓库单批 C | C | C | 空 |

不同批次路径不得重叠。展开所有未跟踪文件，禁用重命名折叠，按 NUL 解析状态和路径。核对路径、内容和已跟踪删除。前笔身份由提交号、唯一父提交、路径集和内容确认，不从标题推断。按实际清单计数。

### 纯 CLI 整文件分批命令稿

有已审计的批次清单且需起草消息时，复用本 Skill 的[只读审阅库](../scripts/commit-review.sh)。它封装上表、受控终端授权、暂存指纹、回执和 Git 回读，**不会调用任何业务方法**。由命令稿明确编排六次 CLI 调用。不要再手写一套 Git、摘要、授权或 jq 检查。无本地可信副本时说明缺口，不执行远端文本。

- 使用 Bash 3.2、Git、jq、shasum 和 less。脚本开头启用 `set -euo pipefail`，直接 source 已核实的 `"$HOME/.agents/skills/dev-agent-toolkit/git-repository-workflows/scripts/commit-review.sh"`。核实 CLI 可执行。包括命令替换和启动用法在内，每步分行并写中文注释，不用 `&&`、`||` 或分号串接步骤。
- 每次只允许一个批次参数。先检查参数个数，再校验批次名。分支只选择同仓库的批次顺序。清单路径和摘要各定义一次，各分支共用一次 `review_start`。先将 `dirname` 的结果独立赋给变量，再拼接文件名。不要把命令替换嵌进函数实参，否则取路径失败可能被函数的退出码掩盖。
- 清单只接受简单相对文件名（ASCII 字母、数字、点、下划线、斜线和连字符）。批次对象含 `repo`、`base`、`files`，后者将路径映射到 SHA-256，已跟踪删除用 `-`。
- `review_start` 依次接收清单路径、审阅方独立提供的 SHA-256、预期分支、当前批次、**同一仓库全部批次名的有序位置参数**（包含当前批次，单批也须再传一次）。它检查配置、基线和全部待处理文件，从终端确认项目检查与暂存授权，再复查现场，设置 `CR_REPO` 和 JSON 数组 `CR_PATHS`。
- 每次工具调用单独赋值，下一行将原始 JSON 作为唯一的带引号参数直接传给对应函数。函数必须在当前 Shell 顶层单独调用，禁止放进管道、命令替换、条件、逻辑链或子 Shell。函数依赖自动失败退出，且会设置后续步骤使用的变量。

| 依次调用的方法 | 回执接收函数 | 审阅效果 |
|---|---|---|
| `stage_repository_paths` | `review_staged` | 匹配暂存路径，固定审阅前的分支、HEAD 和暂存指纹 |
| `check_staged_changes` | `review_diff` | 要求通过，在本地完整分页，核实端点和纯 CLI 外发授权后复查快照 |
| `check_branch_names` | `review_branch` | 要求通过并复查快照 |
| `generate_git_commit_message` | `review_draft` | 必须用布尔 `compact=true`。核对候选、数量和快照，展示并审阅一次，设置 `CR_MESSAGE` 和 `CR_PAYLOAD` |
| `check_commit_message` | `review_message` | 检查通过后，独立确认提交授权并复查快照 |
| `commit_repository_changes` | `review_result` | 识别部分成功，核对回执和 Git 现场，输出精简摘要 |

### 所有入口的规则

1. 明确获准后只暂存本批。要求 `ok=true` 且 `staged_paths` 与请求集合相等。保留[原生 Git Hooks](../references/git-hooks.md)。空白检查不能代替项目测试。
2. 在显示差异前固定审阅快照。首次可能联网的分支检查前就要核实入口、端点和外发授权。纯 CLI 不继承 MCP 授权。联网方法要求 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL`，不得输出凭据。工具自动审核出站内容，失败不得切换入口或自动重试。每次外发或提交前核对审阅快照未变。
3. 用户已提供完整消息时保留原文并跳过起草。其他场景默认只向起草工具传 `repo_path`。不要手工复制差异。已核实路径时可用 `compact=true` 缩短回执，超限按依赖重分批。只接受 `ok=true` 且 `adoptable=true` 的草稿。核对数量或路径，以及 `snapshot` 的 `branch`、`head_oid`、`staged_sha256`。审阅事实、范围、格式和 `review_notes`，证据不足先补证。
4. 分支、暂存和完整消息检查分别要求顶层 `passed=true`。标题为 `<type>: 中文说明`，类型限 feat、fix、docs、refactor、test、chore、perf、build 或 ci，禁止署名和生成声明。确认提交授权后原样传入同次草稿的 `snapshot` 作为 `expected_snapshot`。无草稿时传已审阅的精确 `expected_paths`。

## 离开条件

先单独处理 `committed=true` 且 `ok=false`，明确提示提交已发生、回读不全，停止并[核实现场](recovery.md)。成功要求两者均为真。核对实际提交号、消息、路径和状态，从 Git 回读 HEAD、唯一父提交、分支、空暂存区和剩余工作树。只输出提交号和必要计数。

## 重新进入条件

暂存内容、目标分支、HEAD、提交信息或相关验证依据变化时重查。草稿快照改变时重新起草和审阅。
