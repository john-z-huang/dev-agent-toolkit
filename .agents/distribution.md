# 交付边界与发行包

## MCP Server

从仓库根目录运行 `/bin/bash ./dev-toolkits-helper mcp build`，在 `dist/` 中生成一个 sdist 和一个 wheel。uv 安装的发行包名为 `dev-toolkits`，默认同时安装 `dev-toolkits-cli` 和 `dev-toolkits-mcp-server-cli`。前者直接调用工具，后者无参数启动 stdio 服务，握手标识与命令同名。构建钩子记录构建时的 Git 提交，从 sdist 重建 wheel 时沿用该记录。

仓库助手的 `mcp install` 支持 `--cli-only`、`--mcp-only` 和 `--both`（默认）。单选时，[入口选择脚本](../scripts/select_wheel_entry.py) 在 `dist/.install/<命令名>/` 为 uv 保留安装副本，只调整 `entry_points.txt` 和 `RECORD`。原始双入口 wheel 仍是发布产物。切换模式由 uv 替换该包的命令集合，验证时核对实际安装路径和所选入口。

[工作区根配置](../packages/pyproject.toml) 声明四个成员。开发时 CLI 通过开发依赖使用注册模块，注册模块依赖工具库，两者共用协议模块。可编辑安装直接加载四个成员的源码。

[发行包配置](../packages/dev-toolkits/pyproject.toml) 声明可执行入口和发布所需的第三方依赖。[构建钩子](../packages/dev-toolkits/hatch_build.py) 按成员目录和 Python 包名的显式映射，将注册模块、工具库及 `mcp_server_protocol_impl` 打进同一份发行包。新增内部包时同步维护映射、wheel 的包清单、`dev-mode-dirs` 和发行测试。sdist 自带五个 Python 包的源码及运行资源，可在没有工作区的目录中重建 wheel。安装 wheel 时无需查找内部发行包。

修改内部库的第三方依赖时同步核对 CLI 运行依赖。构建钩子将八个 `skills/<name>/` 的只读快照放入服务包的 `_skills/<name>/` 目录。从 sdist 重建 wheel 时沿用该快照。发行包不包含仓库级脚本、测试或开发文档。

## Skill

`scripts/skills.sh` 调用 `scripts/skill_installation.py`，按 `--name` 或 `--all` 从独立目录读取 Markdown 和按 Skill 列出的脚本。Git Skill 仅附带只读的 `scripts/commit-review.sh`，两个草稿脚本只随 GitHub Skill 交付。安装器从 `packages/dev-toolkits/pyproject.toml` 读取版本。默认只安装到 `~/.agents/skills/dev-agent-toolkit/local-mcp-tools/`。父级 `SKILL.md` 由安装器按已安装的子项生成，仅用于本地导航。更新 MCP Server 不会更新已安装的 Skill。

开发文档可以链接交付内容。Skill 的相对链接须限于自身目录且目标存在，不得引用仓库的 `.agents/` 开发文档。

## 交付验证

运行[离线测试](verification.md#离线测试)。[`test_mcp_distribution.py`](../packages/dev-toolkits/tests/test_mcp_distribution.py) 在临时仓库构建服务端，检查构建提交、两个入口、依赖及快照内容，并隔离安装从 sdist 重建的 wheel。[`test_skills_stdio.py`](../packages/dev-toolkits/tests/test_skills_stdio.py) 核对能力、文件、目录和摘要。[`test_skill_distribution.py`](../skills/tests/test_skill_distribution.py) 使用临时目标验证独立脚本、快照清单和链接。[`test_skill_installation.py`](../scripts/tests/test_skill_installation.py) 覆盖用户修改、原子更新和中断恢复。
