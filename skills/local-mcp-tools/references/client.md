# 本地 MCP 客户端

## 核验服务

1. 用 `mcp-client-cli registry list` 查 ID。自定义注册表的 `--registry` 放在子命令前。首次或配置变化时用 `registry get <ID>` 核对 `result.config.command`，不回显环境变量或敏感参数。
2. Dev Toolkits 用 `dev-toolkits-mcp-server-cli` 无参数启动 stdio，默认 ID 同名，自定义 ID 也须指向它。可用 `command -v dev-toolkits-mcp-server-cli` 定位。不要登记纯本地 CLI。
3. 只复用匹配项，否则直接用可信程序绝对路径，无需改登记。仅未登记的程序可用 `--server-args` 传 JSON 字符串数组。
4. 用 `server info <服务>` 确认身份。Dev Toolkits 的 `result.serverInfo.name` 必须为 `dev-toolkits-mcp-server-cli`，即使版本和工具名相同，身份不符也停止。后续 `request <服务> <方法>` 和 `call <服务> <工具名>` 沿用同一 ID 或路径。

## 传参与回执

用 `request` 发现方法和资源。复用有效描述，未知工具查 `tools/list`，缺参数定义查 `tools/schema`。核对注解、实际参数和授权后用 `call`。Dev Toolkits 两个入口共用工具名、参数、校验和业务结果，进程状态互不共享。

- 用 `mcp-client-cli call <服务> <工具名> --stdin` 读取完整参数对象。不要直接向 stdio 服务写业务文本。不给 `--stdin` 加字段名，不包 `arguments` 或 JSON-RPC 外层。
- `--stdin` 与 `--json`、`--file`、`--arg` 互斥。已有对象文件用 `--file 路径`，内联对象用 `--json`，少量固定字符串可单用 `--arg 名称 值`。
- 按下游 Schema 就地复用正文、差异、路径、快照和标识符。标准输入只读一次。用 jq 一次组装，文本文件用 `--rawfile`，管道原文用 `-Rs`，短串用 `--arg`，JSON 文件用 `--slurpfile`（返回数组）。保留字段的 JSON 类型。导出正文用 `jq -j`，不用会删除尾随换行的 `$(...)` 搬运原文。
- 仅离线只读且无需中途判断时直接串接工具。下游联网或写入前先独立核实上游成功、输入完整且授权有效。同进程可复用已核实的 JSON 变量，跨进程用任务私有文件。
- 核对客户端 `ok` 和 `result.isError`。工具报错读 `result.content`，保留错误码、原因与副作用。Dev Toolkits 正常响应查 `result.structuredContent` 的业务结果，其他服务按 Schema 读取结构化或文本结果。客户端的 `ok` 不代表业务成功，业务对象也不一定有 `ok`。例如 `get_mcp_server_build_info` 核对 `server_version` 和 `git_commit`。成功后只提取必要字段，不转发响应外层。`outcome_unknown` 先回读现场，不换入口重试。

## Skill 资源

本地安装和服务端快照分别更新。本地缺失且允许 MCP 时，Dev Toolkits 入口为 `skill://<skill-name>/SKILL.md`，不含父目录名。确认服务信息支持 SEP-2640 所需的 `2026-07-28`、`resources` 和 `extensions["io.modelcontextprotocol/skills"]`。通过 `request <服务> <方法>` 调用：

1. 按服务和入口 URI 在 `ttlMs`、`cacheScope` 内复用清单。缺少有效条目时，已知入口用 `skills/get --json '{"uri":"skill://local-mcp-tools/SKILL.md"}'`，否则用 `skills/list` 按名称和描述选择。
2. 用 `resources/read --json '{"uri":"skill://local-mcp-tools/SKILL.md"}'` 读正文，核对原始字节数、SHA-256 及入口 YAML 元数据。相对链接按当前资源所在目录解析，去掉锚点，只读同一服务该 Skill 清单中的 URI。
3. 仅在需要浏览且扩展声明 `directoryRead: true` 时用 `resources/directory/read`，目录 URI 不加尾斜杠。发现或读取不代表安装、启用、执行或授权。
