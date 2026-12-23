#!/bin/bash
# 兼容版最低 Bash 3.2，可独立运行。
if (( BASH_VERSINFO[0] < 3 || (BASH_VERSINFO[0] == 3 && BASH_VERSINFO[1] < 2) )); then
    printf '%s\n' '需要 Bash 3.2 或更新版本。' >&2
    exit 2
fi
# 从脚本位置定位仓库，避免 CDPATH 影响目录或输出。
set -eu
location=$(dirname -- "${BASH_SOURCE[0]}")
scripts=$(CDPATH= cd -P -- "$location" && pwd -P)

# 固定工作区与产物目录，完整转交 uv 构建选项。
root=${scripts%/*}
exec uv build --managed-python "$root/packages/dev-toolkits" --out-dir "$root/dist" "$@"
