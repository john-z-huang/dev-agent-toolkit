# GitHub 交付条件

## 进入条件

访问 GitHub、创建或修改 Issue、推送、创建或修改 PR、合并及清理。

## 执行条件

1. 调用 gh、MCP 或 Connector 前先按[多账号核验](../references/github.md#多账号核验)运行 `gh auth status --active`，确认目标主机、仓库和实际权限。真实 Fork 查[维护基线](../references/fork-maintenance.md)。
2. 按[草稿流程](../references/github.md#正文草稿)分别校验并回读标题与正文。只发布定稿。交付已有改动须核对[全部提交和净差异](../references/github.md#提交证据)。
3. 用户明确要求推送时，默认包括补建缺失的[开放 Issue](../references/github.md#issue)及创建[关联 PR](../references/github.md#推送与-pr)，不包括关闭或合并。用户另有限定时遵守限定，缺必需条件时说明缺口，不擅自补建。
4. 识别[堆叠 PR](../references/stacked-pr.md)的实际目标。[合并与清理](../references/merge-cleanup.md)分别要求明确授权。保留 Git 原生校验，配置钩子或重写历史另需授权。
5. 交付 MCP Server 的实质改动时，合并前对照实际目标分支和最终差异核对版本。开发者指定的版本或规则优先，默认仅将 `X.Y.Z` 的 `Z` 加 1。关联 Issue 和 PR 只计一次，已更新则直接复用，合并后不再递增。

## 离开条件

逐项回读远端状态、标签、指派、分支和关联。推送、建 PR、合并分别验收。`created=true, ok=false` 时先核实已创建资源，禁止重复创建。

## 重新进入条件

资源、分支、账号、检查或授权范围变化。
