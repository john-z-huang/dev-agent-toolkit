# GitHub 操作

## 多账号核验

1. 按用户指定的 URL 或仓库全名核实 `HOST/OWNER/REPO`。涉及本地仓库时核对根目录和 remote，Fork 分别核实源与目标。
2. 宿主连接器或独立凭据的 MCP 以对应连接身份为准。先核对账号与目标，只读查询用成功回执验证读取权限。写入前另核实所有者或目标仓库的 `viewerPermission` 等权限依据。公开可读不能证明可写。本机切换不改变其他连接。
3. 仅直接使用 gh 或依赖 gh 的工具先运行 `gh auth status --active`，核实环境凭据、实际账号及目标仓库权限。当前账号不适用时，用 `gh auth status --hostname HOST --no-refresh` 查候选。获准后用 `gh auth switch --hostname HOST --user LOGIN` 切换，再查活动账号和权限。
4. 身份无法确认时暂停。区分网络、认证、权限与工具缺失。只有已核实所有候选均无权限时才按权限不足请用户介入。禁止索取或输出令牌。

使用已授权的工具或 Connector，禁止浏览器和浏览器自动化。补查时显式指定仓库。REST 显式 GET，GraphQL 仅用已核实的 query。保护规则、首次配置 upstream 或账号修复等能力缺口按[补充规则](../SKILL.md#项目-mcp-调用)处理。修改另核授权并回读，查询失败不能视为没有规则。

## 提交证据

- 纯需求或缺陷无提交时不索要补丁。交付已有改动时，核实 base、head 和比较基点，逐笔覆盖全部待交付补丁，包括已推送但未进入 base 的提交。结合最终净差异排除已回退或被修正的行为。
- 中文短稿可给 `generate_skill_content` 传 `kind`、`facts` 和 `changes`，后者含绝对根路径 `repo_path` 和完整 `base`、`head` OID。先确认摘录外发权限。手工取证时可分批，每笔保留 SHA、路径和必要摘要，遗漏写入 `missing_facts`。末次提交、工作区差异或短号摘要不能代替完整审阅。

## 正文草稿

需要连续补证或反馈时按[多轮修订](draft-sessions.md)保留会话。已用 `save` 导出标题和正文时跳过创建、导入，直接按下方步骤 3 至 5 审阅和校验，显式指定 `--title-file`。

1. 选[Issue 模板](../assets/issue.md)或[PR 模板](../assets/pr.md)，优先遵守用户格式。默认中文，明确要求其他语言时使用对应模板。自定义结构传 `output_format`，创建与检查沿用同一 `--template` 和 `--title-file`。
2. 核实[草稿脚本](../scripts/github_draft.py)和 Python 3。使用指定目录或独立临时目录，父目录须存在。用 `create` 创建正文和同目录的 `.title.txt`，不覆盖文件。已有 MCP 候选时跳过创建，把核实后的 MCP Client 成功 JSON 原样传给 `from-mcp` 的标准输入，其余参数同 `create`。
3. 核对 `quality_status`、`adoptable`、事实、章节和缺口。未导入的候选分别写入 `candidate.title` 和 `candidate.content` 对应的两个文件。默认 PR 的“关联 Issue”节单独写一行 `Closes #123`，也可用列表项。
4. 用 `check` 校验单行非空标题、二级章节顺序、空章节及残留提示。退出 0 后回读两个 UTF-8 定稿，核对验证现状和目标 Issue。修订后重新检查。
5. 报告两条绝对路径，分别传给 `title_file` 和 `body_file`。若按授权用 gh 补足，`--title` 取同一标题文件的单行文本，`--body-file` 传正文路径。

示例使用已核实的默认脚本路径和解释器。创建后先填写两个文件，再单独执行检查。PR 把两处 `issue` 和文件名改为 `pr` 和 `pr.md`。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 在任务目录独占创建标题和正文模板
python3 "$HOME/.agents/skills/dev-agent-toolkit/github-issues-and-pull-requests/scripts/github_draft.py" create issue ./issue.md
BASH
```

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 填写两个文件后校验定稿
python3 "$HOME/.agents/skills/dev-agent-toolkit/github-issues-and-pull-requests/scripts/github_draft.py" check issue ./issue.md
BASH
```

## Issue

1. 用 `audit_repository_state` 确认目标和身份，`list_github_issue_labels` 查已有标签。至少选择一个与主要目的相符的工作类型标签，辅助标签不能替代。
2. 说明问题或目标、影响、范围、验收，按需补充复现、限制和依赖。用 `create_github_issue` 发布定稿，回读开放状态、标签和本人指派。

## 推送与 PR

1. 核对授权、测试、干净工作区、当前需求分支、origin 和提交范围。关联 Issue 必须开放、有工作类型标签、已指派本人。用 `push_issue_branch_to_origin` 推送同名分支，禁止强推。
2. 核实已推送 head 和实际 base。正文写明变化、验收及关闭引用（`Closes`、`Fixes` 或 `Resolves` 加 Issue 编号）。用 `create_github_pull_request` 传两份定稿及明确的分支和 Issue。回读开放状态、本人指派和分支。
3. 未知编号先按授权查询。创建后和请求审核前用 `audit_issue_pr_policy` 核实开放状态、关联与实际 base/head。另查内容及 CI。任一步失败暂停交付。[合并与清理](merge-cleanup.md)另行核验。
