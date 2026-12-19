# 运行环境和桥接

<!-- 由 scripts/sync_cli_skill.py 按工具与参数原文生成。 -->

## get_mcp_server_build_info

无参数，快速返回当前处理此请求的 MCP 进程在启动时读取的 server_version 和 git_commit。git_commit 为构建源码 HEAD 的完整 Git hash；构建时无可核实记录则为 null。server_version 为安装包版本；缺少包元数据时为 null。运行中重装不会改变当前进程的结果。安装更新后通过 Client CLI 的单次调用或新会话核对。只读、离线，查询时不运行 Git、不读工作区或会话、不写文件。示例：{}。

无需传参。

## get_mcp_environment

返回本服务为联网调用所需的变量名称。可在仅有基础 STDIO 环境时调用。

无需传参。

## call_updated_local_mcp

供已使用桥接接口的调用方查询已安装包新进程中的离线只读工具。项目工具的常规请求通过 mcp-client-cli 发出。固定使用本服务所属 uv tool 环境内的标准 MCP stdio 入口；每次初始化并读取新 Schema，最多调用一个工具，20 秒请求预算后关闭进程，不重试、不修改宿主注册配置或已有连接。仅接受新服务显式开放的离线只读工具；不接受其他程序、进程内状态工具、写操作、联网、凭据或环境覆盖。先用 {} 发现，listed 返回 server_version 与 tools，再用目标短名和 arguments，例如 {"tool_name":"list_repository_worktrees","arguments":{"repo_path":"/workspace/example"}}。called 返回 MCP result；仍需核对目标业务字段。target_failed 保留目标结构化失败，其他失败只返回安全状态。拒绝或实际失败时停止，遵守宿主审批、沙箱和工具禁用规则。

- `tool_name`（string / null，可选，默认 `null`）省略或 null 时发现；调用时用新进程 tools/list 中的 MCP 短名，仅小写字母、数字、下划线，字母开头，最长 128 字符。
- `arguments`（object / null，可选，默认 `null`）调用时按新进程工具的 inputSchema 传 JSON 对象；省略或 null 等同于空对象。发现时省略或传 null。
