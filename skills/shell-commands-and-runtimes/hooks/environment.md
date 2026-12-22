# 核实执行环境

## 进入条件

生成、展示或运行命令时按实际目标选择下列步骤。普通 Shell 查询无需探测无关语言环境。

## 执行条件

1. 确认目标主机、工作目录、解释器、输入来源和[读写权限](../references/environment.md)。本机、容器和远端分别按[Shell 规则](../references/shell-environment.md)执行。
2. 涉及项目运行时，查[Python](../references/python-environment.md)或[Node.js](../references/node-environment.md)的版本、成员关系和依赖。内联代码按[解释器传参](../references/shell-environment.md#在终端运行-javascript-和-python)处理。
3. 本地安装或调整 Modal 且需要代理时查[代理依赖](../references/python-environment.md#modal-代理依赖)。
4. 只用项目格式化命令调整格式，禁止手工编辑或用补丁修正。记录工作目录、范围及各项退出码。工具不可用时先核对环境和开发依赖。

## 离开条件

以目标环境的实际结果为准。版本、依赖归属、项目根或 Shell 不明时报告缺口，不擅改约束。

## 重新进入条件

平台、解释器、项目或依赖变化时重查。引号错位时先核实已执行步骤和副作用，检查正文边界，禁止盲目重放写入。
