# Git Worktree 开发与交付

仅当用户明确要求 worktree 时使用。Git 仓库、remote、GitHub 交付或并行任务本身不触发该模式。按[项目 MCP 调用](../SKILL.md#项目-mcp-调用)核实工具与授权。功能未覆盖时保留创建前的同步检查。查询 Git 状态时禁用可选锁、分页器和外部差异驱动。

## 工作区边界

- 一个完整需求使用独立 worktree 和工作分支；仅可独立审查的拆分工作项才并行。
- 原始工作区用于基线同步、查看和管理 worktree；代码、测试、配置、文档、暂存与提交都在需求 worktree 完成。
- worktree 不授权 GitHub 写入或提交。保留原始工作区现有文件和用户改动。

## 已有 checkout 原地建分支

只需从现有 HEAD 创建分支时（包括 detached worktree），核实当前根目录、授权和起点，用 `create_repository_branch`，保留工作区与暂存内容。切换已有分支用 `switch_repository_branch`。两者都无需另建目录。

创建或重命名前后用 `check_branch_names` 核对命名，工作分支可用 `feat/`、`fix/`、`docs/`、`refactor/` 或 `agent/` 加小写 ASCII 名称，避免空格和产品名。若创建结果不明，先回读分支、HEAD 和原改动，不能直接重试。

## 创建前的同步门禁

用 `audit_repository_state` 核实仓库、分支、tracked 状态和 remote。涉及 GitHub 时另核实账号、默认分支和 Fork parent，本地审计成功不代表托管信息已核实。已跟踪改动妨碍切换或同步时，先停止；不得暂存、清理、移动或覆盖用户内容。

- 普通仓库：`switch_repository_branch` 切换到实际默认分支，`pull_origin_branch_fast_forward` 同步同名远端分支。
- Fork：核实上游和个人维护分支，仅快进同步上游 `main`，再基于个人维护分支创建需求 worktree。
- 只有同步成功后才能创建需求 worktree；remote-tracking 引用、SHA 或旧本地分支不能代替成功同步。
- 网络、认证、权限、非快进或文件冲突失败时，保留现场并按恢复条件处理。

## 保留未跟踪文件

先用 `capture_untracked_file_manifest` 保存来源清单，标明哪些文件属于需求。基线冲突时原地保留，不自动 reset、clean、stash、移动或覆盖。

目标建立后，按原清单用 `copy_untracked_files_to_worktree` 复制所需文件。部分成功时核对已复制项和源指纹，保留原副本，暂停失败项。复制不授权暂存或提交。跨工作树恢复或携带 ignored 文件、链接、特殊文件须单独核实授权、源类型和目标安全。不得绕过工具拒绝。

## 创建与使用条件

- 创建要求分支名合规、目标分支未被其他 worktree 检出；`check_branch_names`、`list_repository_worktrees` 提供这些观测。
- `create_repository_worktree` 需要准确原仓库、未占用绝对目标路径、新分支和已同步基线。授权仅覆盖原地建分支或已有 checkout 时，不适用新目录创建。
- 文件携带只在确有需要时执行，要求目标 worktree 已存在且来源清单有效。需求实现和验证位于选定 checkout；不因进入 worktree 规则自动复制、暂存或提交。

若 Fork 的个人维护分支缺失，先核对初始化方案：`create_repository_branch` 只允许以当前 HEAD 原地建分支，不能代替首次添加 `upstream`、确认维护基线或配置 tracking；未封装步骤按 CLI 补充规约在既有授权内完成。维护基线不明时停止，不自行猜测。

## 并行工作与串行交付

同一基线依次集成。每次合入后，只在下一个待交付的 checkout [核查基线并同步](worktree-base-sync.md)，冲突时按[恢复条件](worktree-recovery.md)处理。

已集成的工作树默认保留。仅在明确要求移除且确认干净时用 `remove_repository_worktree`。分支清理需另查已合并证据、分支 OID、工作树占用和删除授权。

## 空远端

空远端、无默认分支或无 PR base 时，标准同步门禁不成立。先核实最小 bootstrap 范围与授权；当前 MCP 未覆盖的步骤按 CLI 补充规约执行，回读确认默认分支/PR base 后再恢复同步条件，不要把需求内容混入初始化操作。
