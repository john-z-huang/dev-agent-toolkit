# 配置 Git 钩子

1. 单独核实配置授权和目标仓库。确认 `.githooks/pre-commit` 与 `.githooks/commit-msg` 可信。缺文件时核实来源、内容和目标，获准后复制并验证，不覆盖已有文件。
2. 钩子用仓库相对路径调用版本化脚本。若已有 `core.hooksPath` 指向其他目录，保留现场。
3. 用 `configure_project_hooks_path` 启用并回读本地配置。新克隆需重新配置。保留[提交检查](../hooks/git-commit.md)，强制执行策略还需托管平台检查。
