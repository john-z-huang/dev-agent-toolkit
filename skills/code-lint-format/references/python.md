# Python 格式化与静态检查

离线只读检查已有文件时，直接用已安装的 `ruff check --no-cache --no-fix -- <文件>`。Ruff 本地检查无需联网，不传 `--offline`。不确定参数时先查对应子命令的 `--help`。

获准配置时按项目约定将 Ruff、ty 加入开发依赖并同步锁文件。`ruff format` 仅改指定文件。下例适用于已同步的 uv 项目 `dev` 组，使用 `--no-sync` 避免检查时改动环境，其他管理器在项目环境内用同组工具。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 从项目根依次检查格式、规则和类型
set -e
uv run --no-sync --group dev -- ruff format --check
uv run --no-sync --group dev -- ruff check --no-fix
uv run --no-sync --group dev -- ty check
BASH
```

按项目最低版本设置 `pyproject.toml`，沿用已有规则及排除范围。以下为 Python 3.11 示例。独立配置见 [Ruff](https://docs.astral.sh/ruff/configuration/) 和 [ty](https://docs.astral.sh/ty/configuration/)。

```toml
[tool.ruff]
target-version = "py311"
line-length = 88
include = ["*.py", "*.pyi", "*.pyw"]

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F"]

[tool.ty.environment]
python-version = "3.11"
```
