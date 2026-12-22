# 创建与管理工作树

查询 Git 状态禁用可选锁、分页器和外部差异驱动。保留原工作区改动。已有远端、并行任务或 GitHub 交付均不自动触发新建工作树。

## 已有 checkout 原地建分支

1. 核实根目录、当前 HEAD 和授权。用 `create_repository_branch` 从当前 HEAD 建分支（含分离 HEAD），保留暂存及工作区内容。切换已有分支用 `switch_repository_branch`。
2. 创建或重命名前后用 `check_branch_names` 核对命名。可用 `feat/`、`fix/`、`docs/`、`refactor/` 或 `agent/` 加小写 ASCII 名称，避免空格和产品名。结果不明先回读分支、HEAD 和原改动。

## 创建前的同步门禁

1. 用 `audit_repository_state` 核实仓库、分支、跟踪状态和远端。另查 GitHub 账号、默认分支和 Fork parent。用户改动妨碍操作时停止，不自动暂存、移动、清理、重置或 stash。
2. 需携带未跟踪文件时，先用 `capture_untracked_file_manifest` 保存来源、范围和指纹。
3. 普通仓库用 `switch_repository_branch` 切到实际默认分支，再用 `pull_origin_branch_fast_forward` 快进。Fork 核实上游后仅快进同步上游镜像，基于最新个人维护分支开发。维护分支缺失时单独核对初始化、upstream 和跟踪配置，不能用原地建分支代替。
4. 同步失败时保留现场，禁止用旧引用或任意 SHA 代替。空远端、无默认分支或无 PR base 时，先获准最小初始化范围，回读基线后再同步。初始化不带需求改动。

## 创建与交付

1. 用 `list_repository_worktrees` 确认分支未被检出。用 `create_repository_worktree` 传准确仓库、未占用的绝对路径、合规新分支和已同步基线。原目录用于管理，改动、验证和提交在需求工作树完成。
2. 按原清单用 `copy_untracked_files_to_worktree` 复制所需文件。不得覆盖或移除源文件。部分成功时核对已复制项和源指纹，暂停失败项。忽略文件、链接和特殊文件另核实授权、类型与目标安全。复制不授权暂存。
3. 一个需求一个工作树和分支。只并行可独立审查的工作，同一基线依次集成。每次只[同步下一个工作树](worktree-base-sync.md)。
4. 默认保留已集成工作树和分支。明确要求且确认干净后用 `remove_repository_worktree`。删除分支另核实授权、合并证据、分支 OID 和占用状态。
