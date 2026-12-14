# session-history-and-memory 工具参考

通过本地 MCP Client 调用 `dev-agent-toolkit-tools`，仓库工具传入目标 checkout 的绝对 Git 根路径 `repo_path`。

## 会话事实辅助工具

以下三项助手均为离线只读，只处理调用方提供的数据。默认问题与模板随 Python 包发布。读取原文所需的权限和能力见[宿主适用范围](session-facts.md#宿主适用范围)。

用 [本地 MCP 调用](../SKILL.md#项目-mcp-调用) 的 `tools/list` 按用途和输入字段查找会话工具的实际名称，再用 `tools/schema` 核对参数。

| 工具 | 输入 | 用途 |
|---|---|---|
| 获取摘要指引 | `custom_questions?`, `custom_template?` | 返回默认阅读清单和 Markdown 模板；自定义问题或模板替换对应默认内容，不强加默认章节。 |
| 整理会话来源 | `sources` | 对来源去重并按创建时间倒序分组；缺时间、时间相等或同一会话元数据冲突时标明歧义，不推断优先级。 |
| 准备摘要写入参数 | `repo_path`, `source`, `summary`, `evidence_refs`, `topic?`, `persistence_allowed?`, `existing_memory_name?` | 校验项目、来源和安全名称，生成 Serena `write_memory` 的参数。用户禁止保存时跳过，不生成写入载荷。已有记录可保留原名。 |

`source`/`sources` 的必填字段为 `source_link`，可选字段为 `thread_id`、`created_at`、`ended_at`、`title`。这些数据由调用者从宿主会话读取结果提取。仅接受 `source_link` 字段说明中规定的 URI 格式，链接中的会话 ID 必须为小写标准 UUID。时间使用带时区、包含秒且小数最多六位的 ISO 8601，缺少结束元数据时不推算结束时间。工具只检查调用者提供的数据，不证明这些元数据来自宿主，也不证明事实或证据引用真实。时间排序只用于已读取来源的事实优先级，不能据此宣布原会话没有相关事实或允许跳过原文查询。

排序工具返回 `priority_groups`、`missing_created_at`、`ambiguities` 和 `ready`；`ready=false` 表示需要澄清，不能把组内列表顺序当作优先级。同一会话的冲突元数据会报错。准备工具在允许保存时另要求非空 `title`、明确的 `created_at`、非空 `summary` 和 `evidence_refs`；成功返回 `status=prepared` 及 `payload={memory_name, content}`，禁止保存时返回 `status=skipped`、`payload=null`，项目路径校验失败时返回 `ok=false`、`error`、`payload=null`。

`summary` 是 Code Agent 按默认模板或用户指定结构撰写的完整 Markdown 文档。准备工具令 `payload.content` 与其精确一致，来源元数据单独放在响应的 `metadata`；其中 `memory_project_root` 只表示当前 Serena 的目标项目，不能当作原会话的 `project_scope`。Code Agent 必须逐项核对 `evidence_refs` 与原会话，确保未混入当前会话的新事实。`topic` 的默认值见工具 Schema。禁止绝对路径、路径穿越和 `global` 跨项目主题；主题每段最多 100 个 UTF-8 字节，已有条目的名称须为同主题下以相同 thread ID 结尾的安全名称，并计入 Serena 自动添加的 `.md` 长度。`persistence_allowed` 只是调用参数，不能替代用户指令或实际权限。

摘要的原文核对、去重、保存与回读见 [Serena Memory 位置与创建](session-facts.md#serena-memory-位置与创建)。

## 项目 Memory 只读工具

两个工具从 MCP 进程启动目录下的 `.serena/memories/` 读取本地 UTF-8 文件。先核实实际启动目录是目标项目根。名称支持子目录、可选 `mem:` 前缀和可选 `.md` 后缀。绝对路径、全局 Memory、越界路径及符号链接均会被拒绝。

| 工具 | 输入 | 用途 |
|---|---|---|
| `serena_memory_tail_read` | `memory_path`, `tail_lines` | 返回总行数、所读行号范围和尾部文本，保留 LF、CRLF 和 CR 行尾。 |
| `serena_memory_write_check` | `memory_path`, `changed_content`, `tail_lines` | 在相同范围内做区分大小写的字面匹配，返回 `success` 和匹配偏移。匹配只能证明该范围包含预期文本。 |

`tail_lines` 为 0–10000 的整数，0 返回空文本和总行数。所读尾部与 `changed_content` 各限 64000 字符。目录或文件缺失、不可读或超限时返回 `status=unavailable` 和 `reason_code`。两项均离线只读。保存到 Serena 时，通过 Client CLI 调用已授权的 Serena Memory 工具。
