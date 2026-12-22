# 仓库兼容脚本

下列路径相对源码根目录，安装后的 Skill 不包含这些脚本。按[补充条件](cli-fallback.md)核实来源、输入、实现和副作用，保留原生钩子。安装钩子和改写历史分别需要授权。

| 兼容资产 | 用途 / 对应 MCP 工具 |
|---|---|
| `scripts/check-branch-name.py` | Hook 分支名检查，对应 `check_branch_names` |
| `scripts/check-commit-message.py` | Hook 提交标题检查，对应 `check_commit_message` |
| `scripts/check-staged-changes.py` | Hook 暂存区空白检查，对应 `check_staged_changes`（不运行测试） |
| `scripts/check-pr-policy.py` | 历史兼容脚本，对应 `audit_issue_pr_policy` |
| `scripts/pr-merge-cleanup.py` | 旧清理入口，对应 `cleanup_merged_pr_local_branch` |
| `scripts/rewrite_commit_subjects.py` | 通用提交标题映射兼容脚本，当前 MCP 服务不提供对应的交互式工具 |
