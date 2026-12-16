# 暂存与提交

## 进入条件

准备修改 Git index 或创建 commit 时适用；仅编辑文件或分析不触发。

## 执行条件

1. 核实授权、改动归属和已有暂存内容。整文件用 `stage_repository_paths`，混合修改按[补充规则](../SKILL.md#项目-mcp-调用)精确选择 hunk。审阅完整 staged diff。
2. 用户已给完整提交信息时保留原文。需起草时暂存后用 `generate_git_commit_message`，默认只传 `repo_path`。在已核实的仓库根目录且登记配置齐全时运行：

   ```bash
   /bin/bash -c 'exec mcp-client-cli call dev-agent-toolkit-tools generate_git_commit_message --arg repo_path "$PWD"'
   ```

   其他目录传已核实的仓库绝对根路径。复用登记配置，只补缺少的必要环境变量名。无需重写差异或预拟正文。已核实路径且需要缩短工具返回时才选用 `compact=true`。仅在 `ok` 和 `adoptable` 均为真时审阅，核对标题和正文是否准确说明暂存改动的实际效果，保留同次返回的快照。缺事实时先补证，不反复请求相同草稿。
3. 提交前分别通过 `check_branch_names`、`check_staged_changes` 和 `check_commit_message`。检查完整消息，标题为 `<type>: 中文说明`，类型限 feat、fix、docs、refactor、test、chore、perf、build 或 ci，禁止署名和生成声明。空白检查不能代替项目测试。
4. 确认提交授权及项目检查通过后，用 `commit_repository_changes` 提交已核实的路径与消息，保留[原生 Git Hooks](../references/git-hooks.md)。采用草稿时原样传 `snapshot` 给 `expected_snapshot`，无需重复传文件列表。无快照时必须传已审阅的精确 `expected_paths`。

## 离开条件

核对暂存范围，提交后回读 OID、消息、改动和工作区。检查失败或范围不符时暂停。已提交但回读不全时先[核实现场](recovery.md)，不重复提交。

## 重新进入条件

暂存内容、目标分支、HEAD、提交信息或相关验证依据变化时重查。草稿快照改变时重新起草和审阅。
