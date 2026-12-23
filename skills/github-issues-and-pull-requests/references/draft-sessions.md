# Issue 与 PR 草稿的多轮修订

纯 CLI 接口见 `local-cli-tools` 的 `references/drafts.md`。纯 CLI 每行收发一个 JSON 对象。MCP 用 `mcp-client-cli session open "$server"`，在同一服务和注册表上用 `call "$server" 工具名 --session "$id" --stdin`，结束用 `session close`。终端、MCP 连接、草稿 ID 不通用。

下例用已核实的本机 Homebrew Bash 5.x 的 `coproc` 和 `jq` 收发。只启动一次，保留 `exec_command` 返回的 `session_id`。无输出时用空 `chars` 继续读取，不重发。首参 `issue` 或 `pr`，次参事实文件。每轮读完摘要再用 `write_stdin` 发一行，路径含空格也不加引号。起草和修订均联网，每次先审阅输入文件并核实外发授权。

- 启动前确认进程环境已配置 `OPENAI_API_KEY`、`OPENAI_BASE_URL`。凭据不得写入事实文件、参数或日志。
- Issue 写复现步骤、实际与预期行为。PR 写关联 Issue、范围、已验证及未验证项。示例只传文本，不自动读 Git。需补比较范围时在本地核对 base、head、合并基点、提交清单和完整补丁，审阅获准后用 `facts 范围.txt` 补入。不能外发则停止。
- `facts 补证.txt` 只追加新事实，`feedback 意见.txt` 只传修改要求，不重传旧稿。短稿缺事实或返回 `missing_facts` 时用 `facts`，反馈不能代替证据。
- 版本 0 也可能有效，沿用最新回执版本。冲突或结果不明时先用 `get` 回读，禁止盲重发。过期或进程退出后旧 ID 失效。
- 仅 `adoptable=true` 时审阅私有目录 `reply.json` 中的候选、`review_notes`、引用事实和 PR 的 Issue 关联。核实后发 `save`，放弃用 `quit`。
- 只提取一次。保存不发布，按[正文草稿](github.md#正文草稿)检查并回读定稿后，用 `title.txt`、`body.md` 的绝对路径传 `title_file`、`body_file`。发布另需明确授权，用后清理任务副本。

```bash
/opt/homebrew/bin/bash -s -- issue facts.txt 3<&0 <<'BASH'
# 长文本走协程管道，终端只传短指令
set -euo pipefail
umask 077
# 先检查启动参数和配置，不打印凭据
[[ $# == 2 && ( $1 == issue || $1 == pr ) && -f $2 && -r $2 && -s $2 ]] || exit 2
: "${OPENAI_API_KEY:?缺少 API Key}" "${OPENAI_BASE_URL:?缺少服务地址}"
dir=$(mktemp -d "${TMPDIR:-/tmp}/draft.XXXXXXXX")
printf '审阅目录 %s\n' "$dir"
coproc dev-toolkits-cli session
pid=$COPROC_PID
writer=${COPROC[1]}
reader=${COPROC[0]}

# 在父 Shell 中一问一答，标准错误独立保留
exchange() {
  printf '%s\n' "$1" >&"$writer"
  IFS= read -r -u "$reader" reply
}
state='{}'
kind=$1
send_round() {
  # 版本来自回执，长文本只读取本轮文件
  request=$(jq -ec --arg op "$1" --arg kind "$kind" --arg id "draft-$EPOCHREALTIME" --rawfile text "$2" '
    # 回读只需草稿 ID，revision 保持数字类型
    if $op == "get" then {tool:"get_issue_pr_draft", arguments:{draft_session_id} }
    else
      (if $op == "start" then {draft:{kind:$kind, facts:$text} }
       else {draft_session_id, expected_revision:.revision, ($op):$text} end) as $args |
      {tool:(if $op == "start" then "start_issue_pr_draft" else "revise_issue_pr_draft" end),
       arguments:{request:($args + {request_id:$id})} }
    end' <<< "$state")
  exchange "$request"
  # 回执留在本地，冲突时保留已有 ID；缺证也可能推进版本
  printf '%s\n' "$reply" > "$dir/reply.json"
  jq -c '
    # 只回显本轮决策所需字段
    (.result // .) as $draft |
    {revision, status, error_code:(.error_code // $draft.error_code),
     missing_facts:(.missing_facts // $draft.missing_facts // []),
     adoptable:($draft.adoptable == true)} |
    with_entries(select(.value != null and .value != []))
  ' <<< "$reply"
  state=$(jq -ec --argjson old "$state" '
    # 不自行递增版本
    if .draft_session_id and .revision != null then {draft_session_id,revision}
    elif $old.draft_session_id then $old else error("未建立草稿") end
  ' <<< "$reply")
}
send_round start "$2"
# 错误指令只提示，保留当前会话
while read -r action file <&3
do
  case "$action" in
    facts|feedback)
      if [[ -f $file && -r $file && -s $file ]]
      then
        send_round "$action" "$file"
        continue
      fi ;;
    get)
      send_round get /dev/null
      continue ;;
    quit) break ;;
    save)
      # 回读结果多一层 result，拒绝未通过或处理中的候选
      if candidate=$(jq -ec '
        # 取已审阅的同一版标题和正文
        select(.ok == true and (.status // "idle") == "idle") |
        (.result // .) | select(.ok == true and .adoptable == true) | .candidate |
        select((.title | test("^[^\\r\\n]+$")) and (.content | test("\\S")))
      ' <<< "$reply")
      then
        jq -ej '
          # 标题不附加换行
          .title
        ' <<< "$candidate" > "$dir/title.txt"
        jq -ej '
          # 保留 Markdown 正文原有换行
          .content
        ' <<< "$candidate" > "$dir/body.md"
        break
      fi ;;
  esac
  printf '请检查指令、输入文件或草稿状态\n' >&2
done
# 先释放草稿，再关闭协程写端并等待退出
request=$(jq -ec '
  # 关闭请求只需草稿 ID
  {tool:"close_issue_pr_draft",arguments:{draft_session_id} }
' <<< "$state")
exchange "$request"
jq -e '
  # 确认已释放
  .ok == true and .status == "closed"
' <<< "$reply" >/dev/null
exec {writer}>&-
wait "$pid"
BASH
```
