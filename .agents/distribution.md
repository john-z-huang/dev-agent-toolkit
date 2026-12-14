# 交付边界与发行包

本文件记录哪些内容随 wheel/sdist 交付、哪些只存在于源码仓库，以及修改交付内容后必须核对的路径。

## 实际交付内容

- wheel/sdist 使用显式白名单：`mcp-server/pyproject.toml` 的 wheel `packages` 与 sdist `include`。
- Skill：打包与源码安装共用 `load_skill_source`。快照只包含 `skills/dev-agent-toolkit/**` 中的 Markdown 和 `scripts/github_draft.py`、`scripts/validate_github_draft.py`，并校验相对链接的存在性和范围。
- Skill 默认安装到 `~/.agents/skills/dev-agent-toolkit`。

## 不交付内容

`.agents/`、根 `README.md`、`AGENTS.md`、`INSTALL.md`、`docs/`、`archive/`、`tests/`、`scripts/` 与根启动器 `dev-agent-toolkit` 都不进入 wheel/sdist。

## 禁止随意移动的路径

- `dev-agent-toolkit` 启动器向 Python 传入 checkout 根目录，Python 据此查找 Skill。
- `mcp-server/hatch_build.py` 从同级的 `skills/dev-agent-toolkit/` 读取 Skill。移动 `skills/` 或 `mcp-server/` 时须同步修改构建钩子、启动器和相关测试。

## 修改交付内容后的核对

1. 构建 sdist 与 wheel，确认两者均不含 `.agents/`、全局指令模板或其管理模块。sdist 应含 `skill-source/SKILL.md`，wheel 应含 `skill_bundle/SKILL.md`。
2. 运行 [本地验证](verification.md) 中的离线测试。发布测试会在临时目录从 sdist 重建 wheel，并核对构建提交、Skill 快照和安装行为。

## 单向引用规则

开发文档（本目录、根 `AGENTS.md`）可以链接交付内容；交付内容不得链接或引用 `.agents/`。Skill 构建会拒绝越出 Skill 目录的相对链接，`tests/test_skill_distribution.py` 检查发布的 Skill 文本，`tests/test_agents_docs.py` 保证开发文档自身的相对链接和锚点可解析。
