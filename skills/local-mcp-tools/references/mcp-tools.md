# local-mcp-tools 工具参考

通过本地 MCP Client 调用 `dev-agent-toolkit-tools`，仓库工具传入目标 checkout 的绝对 Git 根路径 `repo_path`。

## 正在运行的 MCP 构建信息

通过 CLI 调用 `get_mcp_server_build_info`，不传参数。返回处理请求的进程启动时读取的 `server_version`（包版本）和 `git_commit`（构建时源码 HEAD 的完整 Git hash）。无法取得相应记录时返回 `null`。从 sdist 重建 wheel 时沿用 sdist 记录的 hash。同一提交上的未提交改动不反映在 hash 中，同版本重装应结合发行包来源和实际工具 Schema 核对。详见 [调用已更新的本地 MCP](../hooks/updated-local-mcp.md)。

## 明确未封装的操作

首次添加 `upstream` remote、初始化维护基线与 tracking、GitHub branch protection/rulesets、复制 Hook 资产、空远端 bootstrap、跨 worktree 恢复未跟踪文件、部分 hunk 暂存、revert 及 Serena uv 工具的检查或升级，均按 [CLI 补充边界](cli-fallback.md) 处理。

同样不封装代码编辑、项目自定义测试、任意脚本和需要产品/架构判断的冲突解决。
