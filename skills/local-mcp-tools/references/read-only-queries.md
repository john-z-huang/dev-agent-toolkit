# Git 与 GitHub 只读查询

先按[入口选择规则](cli-fallback.md)确认能力缺口和目标。已授权范围内的补充查询无需逐次申请业务授权。只读仍受宿主、沙箱、联网和数据范围限制。

## 按完整操作判断

1. 核对子命令、参数、环境与配置。逐项检查重定向、管道、命令替换、下载、`tee` 和 `--output` 的实际效果。`--dry-run` 不能保证无写入。
2. 限定仓库、路径、字段和分页。避免别名、扩展、外部分页器、差异驱动和文本转换。核实 helper、文件监视器和 partial clone 隐式获取。缺本地对象或效果不明时停止，不改配置或自动下载。
3. 禁止输出认证头、令牌、完整敏感配置和含凭据的远端地址。只保留脱敏错误摘要。

| 查询 | 限制 |
|---|---|
| Git 状态 | 显式仓库根，禁用分页和可选锁，避免索引写回。 |
| 历史、提交和差异 | 限定范围，使用 `--no-ext-diff` 和 `--no-textconv`。`--cached` 查询不能代替暂存检查。 |
| 分支、标签、远端 | 用列表模式，只查所需名称。增删、移动、跟踪设置或刷新远端引用为写入。 |
| 仓库、Issue 和 PR | 显式指定仓库与 JSON 字段，排除浏览器、检出、下载、评论、编辑和合并。 |

`fetch`、拉取、切换、暂存、提交、重置、stash、配置和工作树增删会改变本地状态。推送与托管资源变更按写入处理。

## REST 与 GraphQL

- 先核实目标主机和端点，REST 显式指定 `--method GET`。`gh api` 带 `-f` 或 `-F` 时会默认改用 POST，查询参数也须保留显式 GET。
- GraphQL 可经 POST 承载只读请求。检查完整静态 query、变量、fragment 和所选 operation。排除 mutation、含混多操作或不可核实的动态拼接。

参考 [Git 状态刷新](https://git-scm.com/docs/git-status#_background_refresh)、[差异驱动](https://git-scm.com/docs/git-diff)和 [gh api](https://cli.github.com/manual/gh_api)。
