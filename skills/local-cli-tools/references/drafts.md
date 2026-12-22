# 进程内草稿

<!-- 由 scripts/sync_cli_skill.py 按工具与参数原文生成。 -->

## start_issue_pr_draft

创建 Issue/PR 草稿，只有 changes 读取本地 Git 范围。保留 draft_session_id 和 revision，复用同一连接。示例：{"request":{"request_id":"synthetic-start-0001","draft":{"kind":"issue","facts":"导出空报表报错。"}}}。仅可信单用户 stdio 进程内存（process_memory），闲置1800秒或重启失效。不写文件或发布内容，遵守当前用户授权和适用的宿主写入审批。一次性用 generate_skill_content。默认中文 Markdown，无需传通用模板。短稿缺事实时用 facts 补证，勿重发。前稿和反馈不是证据。最多16会话、每会话16次尝试，缓存512KiB、上下文 1048576 字节、结果64KiB。成功或短稿保存增量补证时推进 revision；同 request_id 同内容重放原版，冲突拒绝。仅 adoptable 时审阅 candidate，发布另需授权。经统一客户端联网调用 OpenAI Responses.parse 生成和审查，两阶段均使用 medium 并审核完整出站快照；store=False，truncation=disabled。Responses 固定使用 gpt-6.2-sol。每次外发的完整 JSON（含自动审核请求）按 UTF-8 最多 1048576 字节。每次请求读取非空 OPENAI_API_KEY 和 OPENAI_BASE_URL，缺失即停止。工具参数不可覆盖配置；用 Client CLI 的 server info 查看初始化指令中的 OpenAI 请求配置。api_timeout 表示内部重试耗尽，禁止自动重试整工具。

- `request`（object，必填）严格结构化草稿操作，字段语义/默认/限制见嵌套Schema与工具说明；反馈不是事实，引用必须可追溯。

## revise_issue_pr_draft

修订已有草稿。request含draft_session_id、expected_revision、唯一request_id 和 feedback（短稿补证可只传 facts）；版本不符返回 draft_revision_conflict，先用 get_issue_pr_draft 回读。evidence_changes 默认不变，add ID 必须为新，replace/remove 必须已存在且三组不重叠；output_format 省略/null 保留，字符串替换。撤回引用导致语言覆盖无效时本地拒绝。仅可信单用户 stdio 进程内存（process_memory），闲置1800秒或重启失效。不写文件或发布内容，遵守当前用户授权和适用的宿主写入审批。一次性用 generate_skill_content。默认中文 Markdown，无需传通用模板。短稿缺事实时用 facts 补证，勿重发。前稿和反馈不是证据。最多16会话、每会话16次尝试，缓存512KiB、上下文 1048576 字节、结果64KiB。成功或短稿保存增量补证时推进 revision；同 request_id 同内容重放原版，冲突拒绝。仅 adoptable 时审阅 candidate，发布另需授权。经统一客户端联网调用 OpenAI Responses.parse 生成和审查，两阶段均使用 medium 并审核完整出站快照；store=False，truncation=disabled。Responses 固定使用 gpt-6.2-sol。每次外发的完整 JSON（含自动审核请求）按 UTF-8 最多 1048576 字节。每次请求读取非空 OPENAI_API_KEY 和 OPENAI_BASE_URL，缺失即停止。工具参数不可覆盖配置；用 Client CLI 的 server info 查看初始化指令中的 OpenAI 请求配置。api_timeout 表示内部重试耗尽，禁止自动重试整工具。

- `request`（object，必填）严格结构化草稿操作，字段语义/默认/限制见嵌套Schema与工具说明；反馈不是事实，引用必须可追溯。

## get_issue_pr_draft

离线回读草稿，不调用 OpenAI。ok=true 时 短稿待补证看 missing_facts，否则 result 是最后完成的候选，status 为 idle/in_progress，另返回 revision/evidence_revision 与 expires_in_seconds；用于查看结果或处理中断。仅可信单用户 stdio 进程内存（process_memory），闲置1800秒或重启失效。不写文件或发布内容，遵守当前用户授权和适用的宿主写入审批。

- `draft_session_id`（string，必填）start返回的当前进程草稿ID；非空且最多120字符，未知或过期失败；不是用户身份。

## close_issue_pr_draft

离线释放指定草稿及缓存，不调用 OpenAI。ok=true/status=closed 表示已释放且无法恢复；正在运行时返回 draft_in_progress，不取消请求。仅可信单用户 stdio 进程内存（process_memory），闲置1800秒或重启失效。不写文件或发布内容，遵守当前用户授权和适用的宿主写入审批。

- `draft_session_id`（string，必填）start返回的当前进程草稿ID；非空且最多120字符，未知或过期失败；不是用户身份。
