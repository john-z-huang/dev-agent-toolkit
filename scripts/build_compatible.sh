#!/bin/bash
# 兼容版最低 Bash 3.2，可独立运行。
if (( BASH_VERSINFO[0] < 3 || (BASH_VERSINFO[0] == 3 && BASH_VERSINFO[1] < 2) )); then
    printf '%s\n' '需要 Bash 3.2 或更新版本。' >&2
    exit 2
fi
set -eu

# 直接拆分脚本路径，避免 dirname 的命令替换吞掉目录名末尾的换行。
entry=${BASH_SOURCE[0]}
[[ $entry == */* ]] || entry=./$entry
location=${entry%/*}/
scripts=$(CDPATH= cd -P -- "$location" && printf '%s/' "$PWD")

# 固定工作区与产物目录，完整转交 uv 构建选项。
root=${scripts%/*/}
exec uv build --managed-python "$root/packages/dev-toolkits" --out-dir "$root/dist" "$@"
