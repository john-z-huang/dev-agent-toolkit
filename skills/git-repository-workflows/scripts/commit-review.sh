#!/usr/bin/env bash
# 现代版最低 Bash 4.0（mapfile）。旧解释器必须在调用方 Shell 内加载兼容库。
if (( BASH_VERSINFO[0] < 4 )); then
    # 只信任当前文件的同目录副本，不按 PATH 查找兼容库。
    if [[ ${BASH_SOURCE[0]} == */* ]]; then
        source "${BASH_SOURCE[0]%/*}/commit-review_compatible.sh"
    else
        source ./commit-review_compatible.sh
    fi
    return $?
fi

# 由受信的本地 Bash 脚本加载。只核对状态和回执，不调用业务工具，不执行暂存、提交或联网。
# 调用方启用 set -euo pipefail，按步骤直接调用函数，不能在条件表达式或子 Shell 中加载状态。

_cr_error() {
    # 不泄露输入、凭据或文件正文。
    printf '%s\n' "$1" >&2
    return 1
}

_cr_confirm() {
    # 确认只来自终端，不能被上游业务数据替代。
    local answer
    printf '%s\n输入 %s 继续，其他输入停止 > ' "$2" "$1" >/dev/tty
    IFS= read -r answer </dev/tty
    if [[ $answer != "$1" ]]
    then
        _cr_error '未确认，保留现场。'
    fi
}

_cr_git() {
    # 只读 Git 查询，禁止可选索引写回和按需取回缺失对象。
    git --no-pager --no-optional-locks --no-lazy-fetch --no-replace-objects -C "$CR_REPO" "$@"
}

_cr_plan() {
    # 固定一次读入的原始清单字节，拒绝 NUL、摘要不符、遗漏同仓库批次或路径重叠。
    local raw digest selected
    selected=$3
    # 赋值中的命令替换可能关闭 errexit，每条失败路径都显式返回。
    if [[ ! -f $1 || ! -r $1 ]]
    then
        _cr_error '无法读取清单。'
        return 1
    fi
    if IFS= read -r -d '' raw <"$1"
    then
        _cr_error '清单中含 NUL。'
        return 1
    fi
    if ! digest=$(printf '%s' "$raw" | shasum -a 256)
    then
        _cr_error '无法计算清单摘要。'
        return 1
    fi
    if [[ ${digest%% *} != "$2" ]]
    then
        _cr_error '清单摘要不符。'
        return 1
    fi
    shift 3
    printf '%s' "$raw" | jq -esc --arg selected "$selected" --args '
        # 一份清单只允许一个 JSON 对象，避免多份结果拼接成同一审阅状态。
        select(length == 1 and (.[0] | type == "object")) | .[0] |
        # 使用调用方提供的批次次序。目标集合只用于暂存，前后集合用于核对工作树。
        $ARGS.positional as $order | .[$selected] as $s |
        ($order | index($selected)) as $i |
        select($i != null and ($s.repo | startswith("/")) and ($s.base | test("^[0-9a-f]{40}([0-9a-f]{24})?$"))) |
        select(($order | sort) == ([to_entries[] | select(.value.repo == $s.repo) | .key] | sort)) |
        [.[$order[]]] as $groups |
        select(all($groups[]; .base == $s.base and (.files | type == "object" and length > 0))) |
        [$groups[].files] as $maps |
        [$maps[] | keys[]] as $paths |
        select(($paths | length) == ($paths | unique | length)) |
        select(all($paths[]; test("^[A-Za-z0-9_./-]+$") and
            (split("/") | all(.[]; . != "" and . != "." and . != ".." and . != ".git")))) |
        select(all($maps[][]; test("^(-|[0-9a-f]{64})$"))) |
        {repo:$s.repo, base:$s.base, prior:$maps[:$i], target:$s.files,
         before:($maps[$i:] | add), after:($maps[$i+1:] | add // {})}
    ' "$@"
}

_cr_value() {
    # 仅执行本库固定的 jq 选择器。
    printf '%s\n' "$_CR_PLAN" | jq -erc "$1"
}

_cr_contents() {
    # 对简单相对路径批量核对原始字节。删除项由状态和路径集另行核对。
    local lines
    lines=$(printf '%s\n' "$1" | jq -r '
        # 生成校验行，不将文件内容传给调用者。
        to_entries[] | select(.value != "-") | "\(.value)  \(.key)"')
    if [[ -n $lines ]]
    then
        (
            cd "$CR_REPO"
            printf '%s\n' "$lines" | shasum -a 256 --check >/dev/null
        )
    fi
}

_cr_tree() {
    # 直接在管道中处理 NUL 分隔的状态。仅接受无暂存、无冲突的预期改动。
    _cr_git status --porcelain=v1 --no-renames --untracked-files=all -z |
        jq -Rse --argjson files "$1" '
            # 路径集合和删除状态必须全部相符，空对象只接受干净工作树。
            split("\u0000") | map(select(length > 0)) |
            (map(.[3:]) | sort) == ($files | keys) and
            all(.[]; if $files[.[3:]] == "-" then startswith(" D ")
                     else startswith(" M ") or startswith("?? ") end)' >/dev/null
    _cr_contents "$1"
}

_cr_ref() {
    # 分支或基线变更即停止。
    local current branch
    current=$(_cr_git rev-parse --verify HEAD)
    branch=$(_cr_git branch --show-current)
    [[ $current == "$1" && $branch == "$_CR_BRANCH" ]]
}

_cr_commit() {
    # 从 Git 核实唯一父提交、实际路径及仍在工作树的已提交内容。
    local parent
    parent=$(_cr_git log -1 --format=%P "$1")
    [[ $parent == "$2" ]]
    _cr_git diff-tree --no-commit-id --name-only --no-renames -r -z "$1" |
        jq -Rse --argjson files "$3" '
            # 比较集合，不接受同名批次或相同数量的其他改动。
            split("\u0000") | map(select(length > 0)) | sort == ($files | keys)' >/dev/null
    _cr_contents "$3"
}

_cr_before() {
    # 从当前 HEAD 逐笔回查前批，直到清单内的初始提交。
    local oid previous files prior
    local -a batches=()
    _cr_ref "$_CR_HEAD"
    _cr_tree "$_CR_BEFORE"
    oid=$_CR_HEAD
    # 一次取出逆序的紧凑 JSON，先检查 jq 成功，再逐批核实父提交。
    # 空历史应成功且无输出，因此不用 jq -e。
    prior=$(printf '%s\n' "$_CR_PLAN" | jq -c '.prior | reverse[]')
    if [[ -n $prior ]]; then
        mapfile -t batches <<< "$prior"
        for files in "${batches[@]}"; do
            previous=$(_cr_git rev-parse --verify "$oid^")
            _cr_commit "$oid" "$previous" "$files"
            oid=$previous
        done
    fi
    [[ $oid == "$_CR_BASE" ]]
}

_cr_fingerprint() {
    # 保持与工具快照相同的原始 Git 字节及选项。
    LC_ALL=C _cr_git diff --no-ext-diff --no-textconv --no-color --no-renames \
        --submodule=short --ignore-submodules=dirty --src-prefix=a/ --dst-prefix=b/ \
        --no-abbrev --full-index --patch-with-raw --unified=0 -z --cached -- |
        shasum -a 256 | cut -d ' ' -f 1
}

_cr_reviewed() {
    # 交互等待或工具返回后，在下一次外发或提交前重查。
    local now
    _cr_ref "$_CR_HEAD"
    now=$(_cr_fingerprint)
    [[ $now == "$_CR_SHA" ]]
}

_cr_passed() {
    # 只接受工具最终业务结论。
    printf '%s\n' "$1" | jq -e '
        # 不回显完整诊断或输入。
        if .passed == true then true else error(.error_code // "检查未通过") end' >/dev/null
}

review_start() {
    # 参数依次为清单、独立摘要、分支、当前批次和本仓库全部批次的先后顺序。
    local file=$1 digest=$2 batch=$4 root count
    _CR_BRANCH=$3
    shift 4
    [[ $- == *e* && $- == *u* && -o pipefail ]]
    [[ -n ${OPENAI_API_KEY:-} && -n ${OPENAI_BASE_URL:-} ]]
    _CR_PLAN=$(_cr_plan "$file" "$digest" "$batch" "$@")
    CR_REPO=$(_cr_value '.repo')
    _CR_BASE=$(_cr_value '.base')
    _CR_BEFORE=$(_cr_value '.before')
    _CR_AFTER=$(_cr_value '.after')
    CR_PATHS=$(_cr_value '.target | keys')
    root=$(_cr_git rev-parse --show-toplevel)
    [[ $root == "$CR_REPO" ]]
    _CR_HEAD=$(_cr_git rev-parse --verify HEAD)
    _cr_before
    count=$(_cr_value '.target | length')
    printf '仓库 %s，分支 %s，HEAD %s，批次 %s，路径数 %s\n' "$CR_REPO" "$_CR_BRANCH" "$_CR_HEAD" "$batch" "$count"
    _cr_confirm STAGE '已审阅清单和改动归属，确认项目检查已通过，授权只暂存本批。'
    _cr_before
}

review_staged() {
    # 校验精确暂存回执，固定供人工审阅的指纹。
    printf '%s\n' "$1" | jq -e --argjson paths "$CR_PATHS" '
        # 折叠重命名或多暂存均视为不符。
        if .ok == true and (.staged_paths | sort) == $paths then true
        else error("暂存失败或路径不符，保留并核实现场") end' >/dev/null
    _cr_ref "$_CR_HEAD"
    _CR_SHA=$(_cr_fingerprint)
}

review_diff() {
    # 检查空白结果，完整差异仅送往本地分页器。确认后才可联网。
    _cr_passed "$1"
    _cr_reviewed
    _cr_git diff --cached --no-ext-diff --no-textconv --no-color --no-renames --full-index -- |
        LESSSECURE=1 LESSHISTFILE=- LESS= less -F
    _cr_confirm REVIEW '已完整审阅暂存差异，无凭据或无关内容。确认端点，授权纯 CLI 发出必要的分支名、差异摘录和消息用于审核、起草及检查。'
    _cr_reviewed
}

review_branch() {
    # 分支检查通过并且指纹未变化，方可请求起草。
    _cr_passed "$1"
    _cr_reviewed
}

review_draft() {
    # 绑定同一次起草的消息和快照，不经过原始文本命令替换。
    local count
    count=$(_cr_value '.target | length')
    CR_PAYLOAD=$(printf '%s\n' "$1" | jq -ec --arg branch "$_CR_BRANCH" \
        --arg head "$_CR_HEAD" --arg sha "$_CR_SHA" --argjson count "$count" '
        # 所有条件同时成立才可采用。
        if .ok == true and .adoptable == true and .staged_path_count == $count
           and .snapshot.branch == $branch and .snapshot.head_oid == $head
           and .snapshot.staged_sha256 == $sha and (.message | type == "string" and length > 0)
        then {message,expected_snapshot:.snapshot}
        else error(.error_code // "草稿不可采用或快照不符") end')
    CR_MESSAGE=$(printf '%s\n' "$CR_PAYLOAD" | jq -ec '
        # 保留末尾换行和引号。
        .message')
    printf '%s\n' "$1" | jq -r '
        # 候选与审阅注意事项只展示一次。
        .message, (.review_notes[]? | "审阅提示 " + .)'
    _cr_confirm MESSAGE '已确认消息符合提交规范和实际差异，同意检查此版本的完整消息。'
    _cr_reviewed
}

review_message() {
    # 只在消息检查通过后申请本地提交授权。
    _cr_passed "$1"
    _cr_confirm COMMIT '已核实项目检查、暂存内容、分支和完整消息，授权本批本地提交，保留原生钩子，不推送。'
    _cr_reviewed
}

review_result() {
    # 提交已发生而回读不全时必须单独报告，绝不自动重试。
    local oid files count left
    oid=$(printf '%s\n%s\n' "$CR_PAYLOAD" "$1" | jq -ers --argjson paths "$CR_PATHS" '
        # 比较实际提交消息与路径，Git 回读时已去除消息末尾换行。
        .[0] as $request | .[1] |
        if .committed == true and .ok != true then error("提交已发生，回读不完整，停止并核实现场")
        elif .ok != true or .committed != true then error(.error_code // "提交结果未确认，先核实现场")
        elif (.paths | sort) != $paths or .message != ($request.message | sub("\\n+$";""))
             or (.status | type) != "array" then error("提交已发生，回执与预期不符")
        else .commit_oid end')
    _cr_ref "$oid"
    # 与工具使用相同的状态格式和本地语言，再独立核对实际剩余路径和内容。
    _cr_git status --short --branch --untracked-files=all |
        jq -Rse --argjson receipt "$1" '
            # 状态回读包括分支行，空工作树也必须有该行。
            if (split("\n") | map(select(length > 0))) == $receipt.status and ($receipt.status | length) > 0
            then true else error("提交已发生，状态与回执不一致") end' >/dev/null
    files=$(_cr_value '.target')
    _cr_commit "$oid" "$_CR_HEAD" "$files"
    _cr_tree "$_CR_AFTER"
    count=$(_cr_value '.target | length')
    left=$(_cr_value '.after | length')
    printf '提交 %s，路径数 %s，剩余 %s\n' "$oid" "$count" "$left"
}
