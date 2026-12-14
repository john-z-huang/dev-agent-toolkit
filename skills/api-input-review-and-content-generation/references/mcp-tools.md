# api-input-review-and-content-generation 工具参考

通过本地 MCP Client 调用 `dev-agent-toolkit-tools`，仓库工具传入目标 checkout 的绝对 Git 根路径 `repo_path`。

## OpenAI 判断与生成

联网 API 工具使用 `open_world_hint=true` 和 `idempotent_hint=false`。固定模型、环境配置、代理、重试及宿主时限见 [OpenAI 工具协议](openai-workflow-tools.md#配置与请求边界)。

| 工具 | 输入 | 返回 |
|---|---|---|
| `web_search` | `request` 含必填的公开 `query`、可选的域名白名单和回答语言 | 联网返回摘要、行内引用和来源，详见 [公开网络搜索](web-search.md)。 |
| `check_api_input` | `request` 只含必填的 `purpose` 和拟发送的完整 `content` | 先本地检查，再按默认许可联网审核。查看 `passed`、状态和安全修订提示。许可范围及实际出站复检见 [API 输入审核](api-input-review.md)。 |
| [会话动作判断](openai-workflow-tools.md#会话事实输入) | `request` 包含历史读取状态、事实覆盖、保存限制和新增事实来源 | 通过 `lookup_action` 和 `persistence_action` 建议查询与保存方式。当前新事实不能写入历史摘要。 |
| `start_issue_pr_draft` / `revise_issue_pr_draft` | 首轮完整draft；修订携带会话ID、版本、唯一请求ID、反馈及显式证据变更 | 进程内有界修订，生成与独立审查；反馈不等于证据，重启失效。详见[多轮协议](openai-workflow-tools.md#issuepr-多轮修订草稿)。 |
| `get_issue_pr_draft` / `close_issue_pr_draft` | 草稿会话ID | 离线回读/释放进程状态，不发布或写Memory；运行中close拒绝。 |
| `generate_git_commit_message` | 先暂存本次改动，只传 `repo_path` | 读取暂存差异并返回候选、`adoptable`、路径和指纹。须审阅并调用 `check_commit_message`。详见提交前的本地消息检查（标题、中文说明与禁止署名）。 |
| `generate_skill_content` | 强类型 `request`，包含内容种类、用户目标/受众、分类型项目事实与来源，以及可选查询重点、格式和会话来源。Issue/PR/提交信息内置默认布局，自定义结构通过 `output_format` 提供。Issue/PR 其他语言须 `language_override` 引用用户原文。 | Responses 结构化候选；Issue/PR 生成后另做一次有界语义审查，须检查 `quality_status`/`adoptable` 与缺失项，`ok=true` 不等于可发布。不会自行读取仓库。 |

`check_branch_names`、`check_commit_message`、`audit_issue_pr_policy` 先做本地硬校验，通过后调用 Decisions。采纳条件见 [判断工具与硬校验](openai-workflow-tools.md#判断工具与硬校验)。
