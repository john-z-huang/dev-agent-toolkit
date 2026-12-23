# 打包与交付检查

## 维护发行包

变更内部库的第三方依赖时，同步[发行包运行依赖](../packages/dev-toolkits/pyproject.toml)。新增内部包还要更新[工作区成员](../packages/pyproject.toml)、[构建钩子](../packages/dev-toolkits/hatch_build.py)的 `_BUNDLED_PACKAGES`、wheel 的 `packages`、`dev-mode-dirs` 和发行测试。

更新锁文件并审阅 `packages/uv.lock` 的差异。

```bash
/bin/bash -s -- <<'BASH'
# 按工作区依赖声明更新共享锁文件
uv lock --project packages
BASH
```

按[构建步骤](../INSTALL.md#构建与升级)生成 `dev-toolkits` 的 sdist 和原始双入口 wheel。只发布这两份产物。单选安装副本位于 `dist/.install/`，[选择脚本](../scripts/select_wheel_entry.py)只能改 `entry_points.txt` 和 `RECORD`。

## 维护 Skill 交付清单

- 在 [skill_files.py](../packages/mcp-server-register/src/mcp_server_register/skill_files.py) 维护 `SKILL_NAMES` 和 `SKILL_SCRIPTS`。只交付各入口的 Markdown 及获准脚本。Git Skill 仅带 `commit-review.sh` 和 `commit-review_compatible.sh`，GitHub Skill 仅带 `github_draft.py` 和 `validate_github_draft.py`。
- 禁止符号链接。相对链接必须指向同一 Skill 内实际交付的文件。开发文档可链接交付内容，交付内容不得引用仓库的 `.agents/`。
- 核对服务端包内的 `mcp_server_register/_skills/<名称>/` 快照。[独立安装器](../scripts/skill_installation.py)从源码读取资源和发行版本，父级导航只在本地生成。

## 交付验证

运行[离线测试](verification.md#离线测试)，按改动核对相应结果。

| 测试 | 通过条件 |
|---|---|
| [发行包](../packages/dev-toolkits/tests/test_mcp_distribution.py) | 在工作区外从 sdist 重建 wheel，保留构建提交与 Skill 快照。隔离安装无需解析内部发行包，两个入口可用。产物不含仓库级脚本、测试或开发文档。 |
| [命令选择](../scripts/tests/test_dev_toolkits_helper.py) | 三种安装模式下实际命令与选择一致，原始 wheel 不变。 |
| [Skill 资源](../packages/dev-toolkits/tests/test_skills_stdio.py) | 核对扩展能力、文件、目录和摘要。 |
| [Skill 内容](../skills/tests/test_skill_distribution.py) | 核对脚本归属、生成内容、快照清单和链接。 |
| [独立安装](../scripts/tests/test_skill_installation.py) | 在临时目录验证用户修改保护、原子更新及中断恢复。 |
