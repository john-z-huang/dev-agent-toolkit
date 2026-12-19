# 本地验证

## Python 代码格式化与静态检查

Code Agent 必须用 `ruff format` 处理 Python 代码格式，禁止通过 Edit、补丁或其他编辑工具手工修正格式。

从仓库根目录运行下列命令。Ruff 检查 `packages/`、`scripts/`、`skills/` 中的 Python 文件，包括各模块的测试。ty 检查四个工作区成员的源码和构建钩子。

```bash
/bin/bash -c 'cd packages && uv run --locked -- ruff format --config pyproject.toml . ../scripts ../skills'
/bin/bash -c 'cd packages && uv run --locked -- ruff format --check --config pyproject.toml . ../scripts ../skills'
/bin/bash -c 'cd packages && uv run --locked -- ruff check --no-fix --config pyproject.toml . ../scripts ../skills'
/bin/bash -c 'cd packages && uv run --locked -- ty check .'
```

`ruff format` 写入源码。其余命令用于检查。只格式化本次改动时，把目录参数换成目标文件。

## 离线测试

从仓库根目录运行全部测试。[统一入口](../scripts/run_tests.py) 用 unittest 分别发现各目录的用例，并汇总结果。

```bash
/bin/bash -c 'uv run --project packages --managed-python --locked -- python scripts/run_tests.py -v'
```

| 测试目录 | 覆盖范围 |
|---|---|
| [packages/dev-toolkits-cli/tests](../packages/dev-toolkits-cli/tests/) | 本地命令行、管道、同进程草稿、发行包和实际 stdio 子进程 |
| [packages/mcp-server-protocol-impl/tests](../packages/mcp-server-protocol-impl/tests/) | 独立协议包的隔离安装与 stdio、工具注册、结果和 Skills 扩展 |
| [packages/mcp-server-register/tests](../packages/mcp-server-register/tests/) | 工具注册、Schema、参数校验及进程内 MCP 调用 |
| [packages/mcp-server-tools/tests](../packages/mcp-server-tools/tests/) | 工具实现、离线 API 模拟和请求夹具 |
| [scripts/tests](../scripts/tests/) | 仓库脚本、Git Hooks、Skill 安装逻辑和文档链接 |
| [skills/tests](../skills/tests/) | Skill 交付内容和草稿脚本 |

单独验证一个模块时，将 `-s` 指向表中对应目录。保留 `-t .`，让 unittest 以仓库根目录解析 [packages/tests/](../packages/tests/) 中的共享夹具。

```bash
/bin/bash -c 'uv run --project packages --managed-python --locked -- python -m unittest discover -s packages/mcp-server-register/tests -t . -v'
```

构建测试在临时目录从 sdist 重建 wheel，核对模块、两个命令入口、服务标识和构建提交。Skill 脚本测试在独立临时目录验证安装和更新，不会写入现有用户 Skill 目录。

## OpenAI 官方 API 冒烟测试

[`openai_official_smoke.py`](../packages/mcp-server-tools/tests/openai_official_smoke.py) 使用统一客户端发起最小 Responses 请求，固定 `gpt-6.2-sol`、`medium` 推理强度和 512 token 输出上限，出站审核用 `gpt-6-luna`。只有显式传入 `--live` 才联网并产生实际 API 用量。不传参数输出 `skipped`，退出码为 2。常规离线测试验证该入口的行为。

先在终端中配置并导出所需的 API 和代理环境变量，再从仓库根目录运行以下命令。

```bash
/bin/bash -c 'uv run --project packages --frozen -- python packages/mcp-server-tools/tests/openai_official_smoke.py --live'
```

测试按原拼写读取 `OPENAI_API_KEY_OFFICAL` 和 `OPENAI_BASE_URL_OFFICAL`，任一缺失或为空就停止，不能回退到其他配置。入口只在调用期间将它们映射为统一客户端要求的 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL`，之后恢复原环境；生产客户端的配置规则保持不变。代理继续读取当前进程的标准代理变量，遵循 `NO_PROXY`。

输出仅含安全 JSON 状态、固定请求模型、成功时的 token 计数或失败分类，不输出真实配置、响应正文或原始异常。请求仅在超时时按统一配置重试，不切换模型；只有完整、未拒绝、模型匹配且结构正确的响应才返回 `success` 和退出码 0，失败退出码为 1。

## 宿主集成测试范围

[stdio 测试](../packages/dev-toolkits-cli/tests/test_stdio.py)验证进程启动和 MCP 初始化。[注册测试](../packages/mcp-server-register/tests/test_mcp_registration.py)核对工具发现和参数说明。测试范围不含具体宿主的集成验证。恢复条件与限制见 [MCP Server 开发原则](mcp-server-guidelines.md#宿主集成测试)。
