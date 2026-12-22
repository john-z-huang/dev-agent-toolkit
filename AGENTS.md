# Dev Toolkits 开发入口

## 任务导航

从仓库根目录执行文档中的命令。按本次改动选择下列步骤。

| 任务 | 操作指南 |
|---|---|
| 准备 uv 工作区、定位代码或同步 Skill | [开发流程](.agents/development.md) |
| 完成 Issue 或 PR、复核合并版本 | [自动更新 MCP Server 版本](skills/code-analysis-and-editing/hooks/project-change.md#自动更新-mcp-server-版本) |
| 新增或修改 MCP 方法、模型指令或本地桥接 | [MCP 开发规范](.agents/mcp-server-guidelines.md) |
| 格式化、静态检查、选择和运行测试 | [本地验证](.agents/verification.md) |
| 修改依赖、构建发行包或调整 Skill 交付内容 | [打包与交付检查](.agents/distribution.md) |
| 维护用户文档 | [安装与配置](INSTALL.md)、[工具用法与 Skill 导航](README.md) |

## 开发要求

- 每次完成一项改变程序或随包交付内容的 Issue/PR，默认授权 Code Agent 在最终验证前自动将 `X.Y.Z` 的 `Z` 加 1，无需另行确认。按同一次交付只更新一次，多次提交和后续合并均不重复递增。开发者指定的版本或规则优先。
- 以 [dev-toolkits 的项目版本](packages/dev-toolkits/pyproject.toml) 为准，将 [工作区](packages/pyproject.toml) 四个成员的 `[project].version` 设为同一目标值，按[打包指南](.agents/distribution.md#维护发行包)同步并审阅 [uv.lock](packages/uv.lock)。用[发行测试](packages/dev-toolkits/tests/test_mcp_distribution.py)核对锁文件、两个命令和服务端报告的版本。
- Python 代码格式只能用 `ruff format` 修正，禁止手工编辑或用补丁调整格式。
- 所有新增或修改的 MCP 方法必须遵守对应版本的协议和[类型、返回值及客户端测试要求](.agents/mcp-server-guidelines.md#定义接口)。仅验证 Python 返回值不足以验收。
- 按[任务选择 Skill](README.md#按任务选择-skill)，遵守[宿主审批和授权要求](skills/_shared/contract.md#宿主审批兼容)。修改源码不自动授权安装、更新本地 Skill 或重启服务。
