# 堆叠 PR

1. 核实仓库、Fork、实际依赖和当前 head。依赖未合并或用户指定基础分支时，以该分支为 base，不默认选 `main`。已有 checkout 不另建工作树。
2. 只提交子需求自己的变化。按[推送与 PR](github.md#推送与-pr)检查 Issue、推送和定稿。传 `repo_path`、`repo`、`base_branch`、`head_branch`、`issue_number`、`title_file` 和 `body_file`。已有 PR 直接审计，未知编号用已授权的 Connector 或 `gh pr list` 查明。
3. 父 PR 合并后，核实实际结果、旧父分支边界、发布状态和独立同步授权。尤其在 squash 后，未发布分支只按已证实的旧边界重放子需求，已发布分支合并。仍混入父需求时报告并等待决定，不改写公开历史或强推。
4. 本地同步与修改远端 PR base 分开。后者须由用户确认确切 PR 和新目标，再评估差异。服务不自动改目标、关闭错误 PR、revert 或 cherry-pick。目标不明、拓扑冲突或查询失败时保留现场。
