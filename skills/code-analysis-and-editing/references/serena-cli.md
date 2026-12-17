# 用 mcp-client-cli 查询 Serena LSP

以下示例在 Dev Agent Toolkit 仓库根目录用 `mcp-client-cli 0.3.3` 和 uv tool 安装的 `serena-agent 2.1.1.dev0+0.1`（tools 接口、`python_ty`）实测。按当前工具说明和 Schema 选用，其他后端见[项目绑定与能力确认](serena.md#项目绑定与能力确认)。

## 建立并复用会话

从已核实、受信任的目标根目录启动。登记的服务可能在启动时自动激活当前目录，写入日志和索引，或执行项目的 `activation_command`。新项目、独立子项目或需改配置时先查[项目配置](serena.md#项目配置)和[子项目根目录](serena.md#monorepo-与独立子模块的-lsp-初始化)。

多阶段任务先看[管理调用链进度](#管理调用链进度)，替换下方示例的所有目标。单点查询省略 `--chain` 和目标参数。在项目根目录依次运行以下命令，每条单独核对。用实际登记 ID 替换 `serena`。已有有效会话时复用。没有 CLI ID 直接打开会话，`session status` 必须带现有 ID。`server info` 仅供独立探测，不保留项目状态。

```bash
/bin/bash -c 'exec mcp-client-cli registry list'
/bin/bash -c 'exec mcp-client-cli session open serena --chain "$@"' _ '生成报表' '下载返回' '无权限时拒绝'
```

把打开结果的 **`result.session_id`** 代入后续每条命令的 `CLI_ID`。各次 Shell 调用可独立运行，无需保留 Shell 变量。同一注册表和服务的 `request`、`call` 都带上 `--session`，漏传时不能假定沿用已激活的项目。用 `request` 查协议方法，用 `call` 执行工具。未知工具查 `tools/list`，已知工具缺参数定义查 `tools/schema`，将示例里的 `find_symbol` 换成目标工具。

```bash
/bin/bash -c 'exec mcp-client-cli call serena initial_instructions --session "$1"' _ 'CLI_ID'
/bin/bash -c 'exec mcp-client-cli request serena tools/schema --session "$1" --json "$2"' _ 'CLI_ID' '{"name":"find_symbol"}'
```

从手册正文（本例在 `result.structuredContent.result`）分别读取两项。

- `<active-project>` 给出绝对路径及语言服务。与目标一致就直接查询。路径不明时按已暴露的 `get_current_config` 和启动绑定核实。项目不符时，确认有权激活且工具可用，再用 `activate_project`，核实返回路径和语言。固定项目无法切换时停止该项目的查询。普通查询无需 onboarding 或写 Memory。
- `<session>` 中的 **Serena ID** 只用于 Schema 要求的 `session` 字段。本机 `activate_project` 的参数对象形如 `{"project":"/绝对/项目根目录","session":"SERENA_ID"}`，调用时仍需 `--session` 指定 CLI ID。下列 LSP 查询都只传 CLI 的 `--session`，不额外加 `session` 或 `repo_path`。

## 管理调用链进度

跨文件、跨阶段或多路径任务在第一条 `session open` 上加 `--chain`，把下例各项换成原题的起点、交接阶段、每个终点、要求的失败分支和对照情形。**每个目标是一个参数**。已有会话在查询前用 `chain add`。单点查询可省略进度管理。进度在本机临时会话内，不写项目文件或 Memory。

1. 核对项目，按 `chain.next` 先查第一项的生产入口。跟踪数据文件时，查处理它的代码。例如追踪图片如何被打包，从构建钩子查选择和复制操作，图片没有语言服务也可继续。用 `find_symbol` 取完整正文。**顶层 `chain.sources` 的数字与 `result.structuredContent.result` 的符号逐一同序**。例如 `[null,4]` 表示文件项没有正文，第二个符号用 4。只用数字对应的正文，不要把零基位置当文件行号。来源号跨查询保留，不是文件行号或待查项号。
2. 一旦正文能回答某项，下一条就执行下方 `chain record`，不要等到全部查完。若只能证明一半，下一步查询缺失的调用或返回。下例中，待查项 1 的调用语句在来源 4，保存语句在来源 5。每个 `来源号=片段` 是独立参数，原样复制目标行的一段连续文本，保留标点和大小写，避开敏感数据。匹配零行或多行时从已返回的同一正文改选唯一片段，无需重读。一个调用跨多行时取包含关键调用的那一行。
3. 读取返回的 `result.goals[].evidence[]`，用其中的路径、符号和一基 `line` 引用。**下一步查 `next` 对应的第一处缺口**。没有来源号时看 `chain.notice` 和[恢复表](#按返回结果恢复)，先纠正查询。已知方法名但类名可能错时，只传方法名。

```bash
/bin/bash -c 'exec mcp-client-cli chain record "$@"' _ 'CLI_ID' '1' '生成器将报表交给存储层' '4=store.save(report)' '5=return path'
/bin/bash -c 'exec mcp-client-cli chain check "$1"' _ 'CLI_ID'
```

`chain check` 返回完整清单。退出码 1 且错误为 `chain_incomplete` 时仍读 `result`。按 `pending` 继续查询，不能把一次查询成功当作任务完成。补项、纠错和受阻时分别选用下列命令，正常流程无需执行。

```bash
/bin/bash -c 'exec mcp-client-cli chain add "$@"' _ 'CLI_ID' '缓存命中如何返回'
/bin/bash -c 'exec mcp-client-cli chain reopen "$@"' _ 'CLI_ID' '2'
/bin/bash -c 'exec mcp-client-cli chain block "$@"' _ 'CLI_ID' '3' '依赖源码缺失，已核实转交，无法核实外部处理'
```

只有确实存在外部障碍才标记受阻。空匹配、猜错类名、测试里未出现调用都应继续查。无待查项后按[离开条件](../hooks/code-understanding.md#离开条件)核对原题和受阻项再关闭。过期会清空进度，及时复用已取得的证据，在新会话登记余项。

## 选择最短查询路径

以下用本仓库的一个测试方法演示。切换项目时替换文件和符号。文件路径相对于**当前激活根目录**，符号层级在文件内用 `/` 分隔。纯字符串用可重复的 `--arg`。含布尔值、整数或数组时用一个 `--json` 传完整参数对象，保留 JSON 类型，不与 `--arg` 混用。

**已知函数或类名，定义文件不确定**时，直接查这个非空名称。不要把调用文件、测试文件或猜测的路径当作定义文件。若当前路径下返回空数组，下一步去掉 `relative_path`，保留确切的符号名，在整个工作区重查。以下命令在本机命中 `SkillDistributionTests/assert_no_agents_links` 并返回结构化正文。

```bash
/bin/bash -c 'exec mcp-client-cli call serena find_symbol --session "$1" --json "$2"' _ 'CLI_ID' '{"name_path_pattern":"assert_no_agents_links","include_body":true}'
```

命中多处时按调用者的导入和实际类型选择。名称过于常见时先限定已知模块目录，或只取候选再选实现。若连方法名也是猜测且未命中，改用下方的关键词定位。已知定义文件则按[带文件行号的查询](#带文件行号的查询)直接限定它。只需签名可用 `include_info:true`，开启 `include_body` 时 `depth` 和 `include_info` 被忽略。

**入口未知先查文件名。** 例如查发布测试，先用下方第一条命令找文件，按模块选候选再查概览。分析构建时可将 `file_mask` 换成 `*build*.py`，按项目语言调整。已知文件名就用完整文件名。

**仅有文本线索时**，第二条命令查一个独特的名称。查询程序实现要限制到代码文件，显式给出 `max_answer_chars`，避免命中文档、归档和大段生成内容。不要把多个关键词用 `|` 拼成全仓正则。路径未知时用 `.`。匹配点号用 `[.]`，左括号用 `[(]`。

```bash
/bin/bash -c 'exec mcp-client-cli call serena find_file --session "$1" --json "$2"' _ 'CLI_ID' '{"relative_path":".","file_mask":"*distribution*.py","skip_ignored_files":true}'
/bin/bash -c 'exec mcp-client-cli call serena search_for_pattern --session "$1" --json "$2"' _ 'CLI_ID' '{"relative_path":".","substring_pattern":"assert_skill_links","restrict_search_to_code_files":true,"max_answer_chars":1500}'
```

若宿主截断输出，即使工具返回 `complete`，下一步也要按已有候选查符号或缩小文件范围。上例定位到测试文件，用 `find_symbol` 分别取 `SkillDistributionTests/check_single_install` 和 `SkillDistributionTests/assert_skill_links`。假设来源号为 1、2，下面的命令会同时定位调用和断言。实测调用行的搜索标记是 215，证据行是 216，引用后者。

```bash
/bin/bash -c 'exec mcp-client-cli chain record "$@"' _ 'CLI_ID' '1' '单项安装检查调用链接断言，核实目标已交付' '1=self.assert_skill_links(target, shipped)' '2=self.assertIn(relative, shipped'
```

**已有候选文件**时，知道非空符号名就直接查实现。缺名称才查具体源码文件的概览。传目录会报参数错误。若入口文件如 `__main__.py` 的概览为空，用 `search_for_pattern` 限定该文件查导入或调用，转到被导入的源码文件查符号。不要把入口没有定义误判为整个项目没有 LSP。Python 用 `depth:1` 可列出类的方法。

```bash
/bin/bash -c 'exec mcp-client-cli call serena get_symbols_overview --session "$1" --json "$2"' _ 'CLI_ID' '{"relative_path":"skills/tests/test_skill_distribution.py","depth":1}'
```

**拿到名称立即查正文。** 例如上述概览给出类 `SkillDistributionTests` 和方法 `assert_skill_links`，下一步按[带文件行号的查询](#带文件行号的查询)传入二者组成的名称。目录清单、搜索和概览只用于定位。即使搜索返回很长的正文，也不能直接引用 `> 数字:`。

**从定义查引用**时，取上一步命中的 `relative_path` 和 `name_path` 原值，包含重载下标。这里传定义文件。查实现时按 `find_implementations` 的 Schema 传同一组定位信息。

```bash
/bin/bash -c 'exec mcp-client-cli call serena find_referencing_symbols --session "$1" --arg relative_path "$2" --arg name_path "$3"' _ 'CLI_ID' 'skills/tests/test_skill_distribution.py' 'SkillDistributionTests/assert_skill_links'
```

**从使用处查声明**时传使用文件和仅含一个捕获组的 `regex`，只捕获标识符。用调用上下文或 `containing_symbol_name_path` 消歧。上一步查到 `check_single_install` 内有 `self.assert_skill_links(...)`，下例应返回原方法定义。

```bash
/bin/bash -c 'exec mcp-client-cli call serena find_declaration --session "$1" --json "$2"' _ 'CLI_ID' '{"relative_path":"skills/tests/test_skill_distribution.py","regex":"self\\.(assert_skill_links)\\(","containing_symbol_name_path":"SkillDistributionTests/check_single_install"}'
```

**参数失败时留在当前会话。** `invalid_json` 先修正本地输入，纯字符串改用上面的 `--arg`。查工具定义要用 `request serena tools/schema`，误用 `call serena tools/schema` 会报 `tool_not_found`。不要为一个已知工具反复拉取整个清单。确认文件和非空符号名后继续查实现。

## 带文件行号的查询

用下列命令替换 CLI ID、相对路径和符号，布尔值用 JSON 的 `true`。

```bash
/bin/bash -c 'exec mcp-client-cli call serena find_symbol --session "$1" --json "$2"' _ 'CLI_ID' '{"relative_path":"skills/tests/test_skill_distribution.py","name_path_pattern":"SkillDistributionTests/assert_skill_links","include_body":true}'
```

检查 `result.structuredContent.status` 为 `complete` 且 `result.structuredContent.result` 非空。从每个符号的 `body` 和 `body_location` 核实语句位置。多阶段任务用[进度命令](#管理调用链进度)登记语句，直接用返回的 `line`。单点查询在内存中用 `body_location.start_line + 正文零基下标 + 1`，空行、注释和装饰器都计数。若有零基 `end_line`，它应等于起始行加正文行数减一。位置矛盾时不猜行号，不为编号再次读取文件。

## 沿调用链推进

以“导出的报表如何下载”为例。先查实际生成函数和调用者，确认保存位置。再查下载入口如何找到同一份产物，追到读取及返回。测试里复制了一份报表，只能说明测试怎样准备数据。

- **动态调用。** 看见 `handler = registry[key]`，继续找 `handler(...)` 和返回值的用途。若它传给另一函数，跟进接收者。静态引用为空时改用注册键、文件名或输出字段定位。
- **空匹配后换线索。** 若 `ReportController/download` 未命中，概览也只见列目录的方法，继续查下载路径。把搜索目录换回 `.`，按请求名、路由键或接口方法名找到其他模块、基类或框架适配层，再查目标实现。相邻方法不能替代目标实现。
- **框架接管。** 核实委托、传入数据和返回处理。区分项目已证实的行为与外部实现。任务要求继续追踪时，在权限范围内查依赖实现或已有端到端测试。不要执行未授权的构建或写入。

在原会话中逐条补查。若说明里出现“应该由框架处理”“尚未确认”或“由主代理补充”，先检查该处还能查哪个调用点，再决定是否结束。

## 按返回结果恢复

先看退出状态、外层 `ok` 和 `result.isError`。失败时保留 `error.code`，检查 `result.content` 中的具体错误和启动时的 stderr。成功时按输出 Schema 读取 `result.structuredContent`，或检查工具实际返回的 `content`。本例符号工具的 `content: []` 很正常，数据在 `result.structuredContent.result`，还要检查同级 `status`。

| 观察到的结果 | 下一步 |
| --- | --- |
| 启动时报 `connection_lost` | 查 stderr 中最先出现的具体原因。实测 Serena 无法创建日志目录也会报此错。按宿主审批处理权限，不改登记或绕过限制。 |
| 已开会话中断或 `session_unavailable` | 核对注册表、服务和 CLI ID，查 `session status`。正常关闭后也可能返回此错。确认原会话失效后重新打开，重读 `initial_instructions`，更新两个 ID，复核项目并重做受影响的只读查询。 |
| `tool_error`、`Field required` 或类型错误 | 读错误详情，对照当前 `inputSchema.required`、`properties` 和参数类型。在有效会话内改正再查。 |
| `FileNotFoundError` | 核对激活根、相对路径和文件归属。示例少写 `skills/` 会失败，补齐后同一会话即可查询。 |
| `complete` 但数组或对象为空 | 只表示本次未命中。路径不确定时省略路径重查已知名称。定义文件已确认时用概览核对拼写和层级。实测 `SkillDistributionTests.assert_skill_links` 改用斜杠后命中。空引用还要核对索引及跨模块覆盖。 |
| `shortened`、`too_long` 或超过 `max_matches` | 分别可能得到部分候选、`null` 或带候选的工具错误。缩小路径、精确到成员、减少深度或去掉正文。若误设了过小的 `max_answer_chars`，移除该限制。`max_matches: 1` 检查唯一性，不保证返回第一条。 |
| `Cannot extract symbols` 或语言服务未就绪 | 对照活动语言和文件类型，选同一语言的已知文件验证。初始化进行中待就绪再查。实测仅启用 `python_ty` 时 Markdown 失败，Python 仍可查。按[降级条件](serena.md#不可用时的降级)仅处理受影响的范围。 |

会话状态不明时查第一行。**关闭前按[代码理解的离开条件](../hooks/code-understanding.md#离开条件)逐项查漏。** 单次 `complete` 不代表调用链已查完。补齐缺失环节或明确阻塞后，用第二行关闭自己打开的会话，核实关闭结果。若操作结果为 `outcome_unknown`，先回读实际状态再决定是否重试。

```bash
/bin/bash -c 'exec mcp-client-cli session status "$1"' _ 'CLI_ID'
/bin/bash -c 'exec mcp-client-cli session close "$1"' _ 'CLI_ID'
```
