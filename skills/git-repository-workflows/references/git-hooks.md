# 版本化校验脚本与 Git Hook

配置 Hook 需单独授权。先确认目标仓库已有可信的 `.githooks/pre-commit` 和 `.githooks/commit-msg`，再用 `configure_project_hooks_path` 启用并回读本地配置。若已有配置指向其他目录，保留现场。

缺少资产时，按[补充规则](../SKILL.md#项目-mcp-调用)核实脚本来源、内容和目标，获准后再复制并验证，不覆盖已有文件。不得换用其他入口绕过工具拒绝。

Hook 脚本应通过目标项目内的相对路径调用版本化校验脚本，不依赖开发者机器上的 Skill 绝对路径。提交到 Git 的 Hook 可以随仓库共享；`core.hooksPath` 配置保存在本地 Git 配置中，新克隆或新开发者需要再次配置。保留原生 Hook，强制执行策略还需托管平台检查。

交互式操作见[暂存与提交](../hooks/git-commit.md)。
