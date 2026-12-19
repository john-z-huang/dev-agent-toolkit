# 会话与摘要

<!-- 由 scripts/sync_cli_skill.py 按工具与参数原文生成。 -->

## get_codex_session_summary_guidance

返回包内会话摘要默认问题/模板，或校验并返回用户自定义问题/模板；可在读取原会话前用于准备阅读清单或摘要结构。它不读会话、验证来源内容或写 Memory。custom_questions 若提供须至少含一个非空问题（无数量上限）；custom_template 若提供须非空。ok=true 时采用 questions/template 与 constraints；next_steps 是调用方流程提示，不代表工具已执行。无网络及副作用。接口边界：不调用 OpenAI、不读取宿主会话或 Memory；只返回包内指导资源和调用方问题/模板，不写入 Memory。

- `custom_questions`（array / null，可选，默认 `null`）可选摘要问题列表；提供时至少含一个非空字符串，无数量上限，替换包内默认问题。
- `custom_template`（string / null，可选，默认 `null`）可选非空摘要模板；提供时替换包内默认模板。

## order_codex_session_sources

对会话来源去重，按调用方提供的 created_at 分组并从新到旧排序；适合存在多个候选历史会话时确定优先阅读组。不会读取或核验真实会话。sources 是调用方从多个可读原会话收集的元数据列表，使用 source_link/thread_id/title/created_at/ended_at；同一 thread 元数据冲突会报错。ready=true 表示无时间歧义；priority_groups 是按 created_at 降序排列的来源组，missing_created_at 列出缺时间的来源；相同 created_at 或缺 created_at 会在 ambiguities 中明确保留，不用 UUID、updatedAt 或入参顺序猜先后。metadata_verified 始终 false。纯本地，无网络/写入。示例仅使用合成 UUID：{"sources":[{"source_link":"codex://threads/00000000-0000-4000-8000-000000000011","created_at":"2026-01-01T00:00:00Z","title":"合成会话"}]}。接口边界：不调用 OpenAI、不读取宿主会话或 Memory；只处理调用方给出的多个来源元数据，不写入 Memory。需要会话来源时，只接受真实的 codex://threads/<小写标准UUID> 链接。不接受本地路径或单独的会话 ID，不得伪造链接。本服务不读取宿主历史。读取受限时报告缺口，仅暂停依赖该历史的工作；独立任务可继续。

- `sources`（array，必填）调用方从同一可读会话来源收集的元数据列表；时间相同/缺失会标注歧义，不以其他字段猜排序。

## prepare_codex_session_memory

依据已核对的原会话摘要和引用，生成供调用方审阅的摘要候选。保存前须核对用户许可及原会话来源。repo_path 为目标项目绝对根目录，单独返回并写入 metadata.memory_project_root；source 需含 thread 来源及 created_at/title（source_link 足以推导 thread_id；ended_at 未知时省略/null）；summary 非空，evidence_refs 至少一个原消息/轮次引用。persistence_allowed=false 时返回 status=skipped 且 payload=null；true 时 ok=true/status=prepared 也不代表授权或来源已核验。payload 仅含 memory_name 和 content。先读回既有同 thread Memory，绝不自动写入。无网络、不写文件或 Memory。示例：{"repo_path":"/workspace/project","source":{"source_link":"codex://threads/00000000-0000-4000-8000-000000000011","created_at":"2026-01-01T00:00:00Z","title":"合成会话"},"summary":"经原会话核对的合成摘要","evidence_refs":["turn:2"]}；UUID、时间、标题和引用均为合成值，实际调用须使用已核验来源。接口边界：不调用 OpenAI、不读取宿主会话或 Memory；只校验调用方来源和目标 repo_path、准备待审 payload，不写文件或 Memory。需要会话来源时，只接受真实的 codex://threads/<小写标准UUID> 链接。不接受本地路径或单独的会话 ID，不得伪造链接。本服务不读取宿主历史。读取受限时报告缺口，仅暂停依赖该历史的工作；独立任务可继续。

- `repo_path`（string，必填）目标项目的绝对仓库根路径；先本地校验，单独返回，并写入 metadata.memory_project_root，不属于 payload。
- `source`（object，必填）调用方提供的原会话元数据；source_link须用 codex://threads/<小写标准UUID>，时间须带时区；本模型验证格式，不核验宿主真相。
- `summary`（string，必填）待审的完整摘要文本；工具在允许准备时原样放入 payload.content。
- `evidence_refs`（array，必填）至少一个能回查原会话消息/轮次的引用；仅记录供调用方核对，不验证引用内容。
- `topic`（string，可选，默认 `"codex-sessions"`）Memory相对主题路径；允许多段字母/数字/下划线/连字符并用 / 分隔，各段至多100 UTF-8字节；禁止首段global、空段、.、..、反斜杠、冒号及其他字符。默认 codex-sessions。
- `persistence_allowed`（boolean，可选，默认 `true`）调用方传入的当前用户持久化许可；false 时 payload=null 并返回 skipped。工具不自行核实授权。
- `existing_memory_name`（string / null，可选，默认 `null`）可选既有 Memory 名称；必须位于 topic/ 下、为单个安全条目、逻辑条目不超过252 UTF-8字节，且以该 source.thread_id 结尾（不带.md）；同会话更新时使用，调用方须先读回核对。

## decide_codex_session_action

依据调用方已知的来源可用性/读取程度/相关性和持久化许可，分别建议 lookup_action 与 persistence_action；适合宿主决定先读历史、查项目、澄清、阻塞或等待证据。它不读取 history，也不写 Memory。request 的 relevant_facts_found=null 表示未知，false 表示已核实无相关事实；new_fact_origin 区分原会话、当前会话、无来源。lookup_action 枚举为 read_history/query_project/clarify/blocked：来源无关或已读且无事实时 query_project；来源不可读时 blocked；未读完或已找到相关事实时 read_history（可依据已读证据继续，无需重复读取）；已读但相关性未知时 clarify。persistence_action 为 create_summary/update_summary/skip_persistence/await_source_evidence：原会话证据完整且相关、允许持久化时按既有摘要选择创建或更新；当前会话/无来源、未许可或无相关事实时跳过；许可下来源不可读/未读完/相关性未知时等待证据。ok=true 且两项动作符合 facts 才可作为建议，仍需 Agent 审查。通过 Decisions 联网；无会话/Git/Memory副作用。示例：{"request":{"user_request":"查背景","has_relevant_sources":false,"history_accessible":false,"history_fully_read":false,"relevant_facts_found":null,"persistence_allowed":false,"existing_summary":false,"new_fact_origin":"none"}}。Decisions 固定使用 gpt-6-luna，不传推理强度。每次请求读取非空 OPENAI_API_KEY 和 OPENAI_BASE_URL，缺失即停止。工具参数不可覆盖配置；用 Client CLI 的 server info 查看初始化指令中的 OpenAI 请求配置。api_timeout 表示内部重试耗尽，禁止自动重试整工具。不读写文件或仓库，不调用 Git/GitHub。需要会话来源时，只接受真实的 codex://threads/<小写标准UUID> 链接。不接受本地路径或单独的会话 ID，不得伪造链接。本服务不读取宿主历史。读取受限时报告缺口，仅暂停依赖该历史的工作；独立任务可继续。

- `request`（object，必填）严格结构化历史查找/持久化状态。必填 flags 为布尔值；relevant_facts_found 的 null 表示未知，false 表示已知未发现；origin 区分 original_session/current_session/none。
