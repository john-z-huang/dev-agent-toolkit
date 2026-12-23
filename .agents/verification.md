# 本地验证

## Python 格式化与静态检查

格式化会改写文件。局部修改时，将目录参数换成相对 `packages/` 的目标路径。

```bash
/bin/bash -s -- <<'BASH'
# 仅在需要格式化这些目录时执行
set -e
cd packages
uv run --locked -- ruff format --config pyproject.toml . ../scripts ../skills
BASH
```

以下检查不改写源码。ty 检查工作区成员的源码和构建钩子。

```bash
/bin/bash -s -- <<'BASH'
# 检查格式、静态规则和类型，任何一步失败即停止
set -e
cd packages
uv run --locked -- ruff format --check --config pyproject.toml . ../scripts ../skills
uv run --locked -- ruff check --no-fix --config pyproject.toml . ../scripts ../skills
uv run --locked -- ty check .
BASH
```

## 离线测试

按调用入口放置测试。同一成员内使用相对导入，跨成员共享夹具放在 [packages/tests/](../packages/tests/)。

| 测试目录 | 验证范围 |
|---|---|
| [packages/dev-toolkits/tests](../packages/dev-toolkits/tests/) | CLI、管道、进程内草稿、发行包和真实 stdio 子进程 |
| [packages/mcp-server-protocol-impl/tests](../packages/mcp-server-protocol-impl/tests/) | 隔离安装、协议注册、结果和 Skills 扩展 |
| [packages/mcp-server-register/tests](../packages/mcp-server-register/tests/) | 服务组装、发现、Schema、参数校验和进程内调用 |
| [packages/mcp-server-tools/tests](../packages/mcp-server-tools/tests/) | 业务函数、本地校验和模拟 API |
| [scripts/tests](../scripts/tests/) | 仓库脚本、Git 钩子、Skill 安装和文档链接 |
| [skills/tests](../skills/tests/) | Skill 资源及草稿脚本 |

运行单个模块时替换 `-s` 后的目录，保留 `-t .` 以解析共享夹具。

```bash
/bin/bash -s -- <<'BASH'
# 以服务注册模块为例，按仓库根目录发现测试
uv run --project packages --managed-python --locked -- python -m unittest discover -s packages/mcp-server-register/tests -t . -v
BASH
```

运行[全部离线测试](../scripts/run_tests.py)时，核对汇总结果和退出码。

```bash
/bin/bash -s -- <<'BASH'
# 运行工作区、脚本和 Skill 的测试
uv run --project packages --managed-python --locked -- python scripts/run_tests.py -v
BASH
```

### 双版本 Bash 验证

测试读取 `BASH_MODERN` 和 `BASH32` 指定的解释器，默认分别为 `bash` 和 `/bin/bash`。先用各自的 `--version` 核实实际版本。若默认解释器相同，只能验证两份脚本在当前版本的行为。要验证兼容性，请将这两个环境变量分别设为 Bash 4.4 以上和真实 Bash 3.2 的绝对路径，再运行上述测试。修改时先维护原名现代版，再同步同目录的 `_compatible` 版。

## OpenAI 官方 API 冒烟测试

仅在获准发送最小真实请求时使用 `--live`，会产生 API 用量。

导出 `OPENAI_API_KEY_OFFICAL` 和 `OPENAI_BASE_URL_OFFICAL`，保留 `OFFICAL` 拼写。缺失或空值时停止。[测试脚本](../packages/mcp-server-tools/tests/openai_official_smoke.py)仅在调用期间映射这两个变量，结束后恢复环境。代理遵循 `NO_PROXY`。

使用[统一客户端](mcp-server-guidelines.md#openai-客户端)完成审核和最小 Responses 请求，推理强度为 `medium`，输出上限为 512 token。

```bash
/bin/bash -s -- <<'BASH'
# 仅在确认真实请求授权与环境配置后执行
uv run --project packages --frozen -- python packages/mcp-server-tools/tests/openai_official_smoke.py --live
BASH
```

只核对脱敏 JSON 中的状态、模型、用量或失败类别。响应完整、未拒绝、模型与结构正确时返回 `success` 和退出码 0。请求失败退出 1，省略 `--live` 时返回 `skipped` 并退出 2。

## 宿主集成测试

默认只验证标准 MCP，不启动特定宿主。用户明确要求恢复宿主集成测试时，依次执行以下步骤。

1. 先通过其他适用测试。在授权范围内更新并核对 uv 工具路径和版本，使用隔离的测试客户端与独立宿主服务实例。
2. 固定 `gpt-6-luna` 和 `medium`，禁止回退。只做初始化、状态、发现、Schema 检查及最小合成输入的只读调用。禁止复杂任务、写入、自动批准、委派或绕过校验。
3. 真实请求须获授权，核对本轮完成事件。缺少配置、拒绝、失败或结果不明时停止。
