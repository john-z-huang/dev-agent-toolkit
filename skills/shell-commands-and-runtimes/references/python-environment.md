# Python 环境与执行

## 选择环境

1. 核对用户和项目指定的环境、解释器、`.python-version`、`requires-python`、PEP 723 元数据和依赖。冲突时报告具体要求，不提高最低版本或静默切换。禁止向全局解释器安装依赖。
2. 从当前任务目录向上核实可发现的 `pyproject.toml`。单项目以实际项目根为准。uv 工作区查 `[tool.uv.workspace]` 的 `members` 和 `exclude`，独立项目和排除目录分别处理。Git 根目录不一定是项目根。
3. 核实已激活环境、`UV_PROJECT_ENVIRONMENT`、`sys.prefix` 和 `sys.executable`。不要用 `--active`、`--isolated` 或 `--no-project` 绕过项目环境。`--managed-python` 不覆盖明确指定的解释器。

## 使用项目环境

- 在已核实的根目录复用兼容的 `.venv`。未指定其他管理方式时默认使用 uv，仅在环境缺失时创建。路径占用或版本不兼容时先停止，禁止自动清空或重建。
- 工作区所有成员共用根环境，所选版本须兼容全部成员。在根目录用 `uv run --package <成员名>` 选择成员。按锁定策略用 `uv sync` 或 `uv run` 同步依赖。
- 运行和测试使用项目解释器。需要路径时用 `.venv/bin/python`，Windows 用 `.venv\Scripts\python.exe`。明确要求独立运行的 PEP 723 脚本按元数据隔离。

```bash
/bin/bash -s -- <<'BASH'
# 仅在已核实的项目根目录缺少虚拟环境时创建
uv venv .venv
BASH
```

## 无项目时执行

没有适用项目且未指定其他管理方式时用 uv。默认选择托管的 CPython 3.14，版本文件或脚本约束优先。不要默认用 Conda、Homebrew 或全局解释器。uv 可能自动下载缺失版本，禁止下载时加 `--no-python-downloads`。

```bash
/bin/bash -s -- 'script.py' 'arg1' <<'BASH'
# 独立脚本没有额外约束且兼容默认版本时使用
uv run --no-project --managed-python --python 3.14 -- "$@"
BASH
```

| 场景 | 调整 |
|---|---|
| PEP 723 脚本 | 由 uv 按元数据隔离，省略 `--no-project`。约束排除 3.14 时去掉默认版本参数。 |
| 临时依赖 | 在 `--` 前重复 `--with` 或用 `--with-requirements`。复用脚本优先声明依赖。 |
| 运行模块 | 将 `--` 后的脚本换为 `python -m <模块名>` 及参数。内联代码见[终端传参](shell-environment.md#在终端运行-javascript-和-python)。 |

`--no-project` 不保证排除已激活或父目录中的虚拟环境，仍须核实实际解释器。

## 代码格式化与静态检查

按项目约定将 Ruff 和 ty 加入开发依赖并同步锁文件。记录运行目录、路径和检查范围。用 `ruff format` 格式化指定文件，避免改写无关源码。以下为 uv 项目 `dev` 组的只读检查，其他管理器在已确认的项目环境内运行同一组工具。

```bash
/bin/bash -s -- <<'BASH'
# 从项目根依次检查格式、规则和类型
set -e
uv run --group dev -- ruff format --check
uv run --group dev -- ruff check --no-fix
uv run --group dev -- ty check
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

## Modal 代理依赖

仅当本地环境需要通过代理访问 Modal 平台，且正在安装、添加、升级或修复该依赖时适用。

1. 声明 `modal[api-proxy-support]`。已有普通 `modal` 声明时替换它，保留兼容版本约束，不重复声明。升级仍保留 extra。
2. 依照目标包的管理器执行。在 uv 项目中用下例，升级时加 `--upgrade`。只有明确由 pip 管理的项目环境才用其安装方式。Shell 中保留包名引号。

```bash
/bin/bash -s -- <<'BASH'
# 在确认的 uv 项目根添加包含代理支持的依赖
uv add 'modal[api-proxy-support]'
BASH
```

3. 核实声明和锁文件，使用实际环境导入 Modal。导入成功只证明包可加载。失败时核对安装命令、解释器与代理设置，不移除 extra 或擅改代理。
