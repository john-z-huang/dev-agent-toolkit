# Dev Agent Toolkit 仓库开发入口

本文件是仓库内开发的唯一入口：先按任务查表，只读需要的文档。`.agents/` 仅用于开发和维护本仓库，不随 wheel/sdist 交付；面向使用者的安装与使用说明见 [`README.md`](README.md) 和 [`INSTALL.md`](INSTALL.md)。

Python 代码必须用 `ruff format` 处理格式，禁止通过 Edit、补丁或其他编辑工具手工修正。

## MCP 协议结构与工具返回类型

所有新增和修改的 MCP 方法都必须遵守所支持版本的协议，覆盖核心方法、扩展、工具发现与调用、错误和本地桥接。

- **先定义类型。** 优先复用对应版本的 MCP SDK 类型。协议扩展和工具业务数据使用明确的 Pydantic 模型或可校验的 TypedDict，覆盖请求参数、结果、嵌套对象、清单项和各状态分支。禁止用裸 dict、dict[str, Any]、Any 或无字段约束的对象拼接输入输出结构。协议允许的动态键值使用有明确值类型的映射。SDK 要求的开放元数据和 JSON Schema 仅在对应边界处理，序列化字典不能替代模型。
- **只保留有用途的字段。** 核对协议版本、线上字段名、必填性、可空性和枚举值。业务字段须对应调用者需要的事实、操作结果、失败原因或后续判断依据。禁止为凑齐统一外观添加占位、重复或无依据的字段。保持缺省字段和显式 null 的区别。
- **验证协议边界。** 从类型生成并校验 Schema，通过 MCP Client 验证实际请求和响应。覆盖适用的协议版本、无效参数和未知对象，区分 JSON-RPC 错误、工具执行错误和已建模的业务结果。

所有工具还须满足以下约定。即使协议允许纯文本结果，本仓库也要求客户端能直接读取并校验业务数据。

- **声明输出结构。** 使用明确的 Python 返回类型，通过统一注册入口启用结构化输出。在 `tools/list` 中发布对象类型的 `outputSchema`，声明关键字段、类型、必填项及各状态的约束。禁止仅声明任意对象而不描述业务字段。
- **统一返回格式。** 工具正常完成时（含可预期的业务失败），`result.structuredContent` 必须是符合 `outputSchema` 的标准 JSON 对象，`result.content` 必须为 `[]`。禁止仅返回文本、将业务对象编码为 JSON 字符串或在 `content` 中重复业务数据。工具执行错误按协议设置 `isError: true` 并在 `content` 中保留脱敏错误说明。协议级错误按 JSON-RPC 错误格式返回。
- **提供可用的业务信息。** 查询返回有明确含义的字段，操作返回受影响的对象及实际结果。存在多种业务状态时，用 `ok`、`status` 等字段区分，失败时提供稳定的错误码或原因码，部分成功时说明已完成和未完成的部分。禁止只返回空对象、成功标志或笼统消息，也不得要求客户端解析自然语言才能判断结果。
- **验证客户端实际收到的结果。** 新增工具须补充 MCP 发现和调用测试，核对发布的 `outputSchema`，覆盖成功及适用的业务失败、部分成功和工具执行错误。对正常返回断言 `structuredContent` 符合 Schema、关键业务值正确且 `content == []`。仅测试 Python 函数返回值或检查字段存在不足以通过验收。

## 任务导航

| 任务 | 阅读 |
|---|---|
| 了解 uv 工作区、仓库脚本与构建流程 | [`.agents/development.md`](.agents/development.md) |
| 修改 MCP 服务、输入协议、模型指令、Schema 或测试 | [`.agents/mcp-server-guidelines.md`](.agents/mcp-server-guidelines.md) |
| 运行格式化、静态检查、离线与冒烟测试 | [`.agents/verification.md`](.agents/verification.md) |
| 构建/发布并核对交付内容与 `.agents/` 边界 | [`.agents/distribution.md`](.agents/distribution.md) |
| 安装、使用与面向用户的说明 | [`README.md`](README.md)、[`INSTALL.md`](INSTALL.md) |
| 交付 Skill 的入口与 Hooks 合同 | [八个独立入口及适用条件](README.md#按任务选择-skill) |
