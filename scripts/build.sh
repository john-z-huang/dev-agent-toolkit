#!/usr/bin/env bash
# 现代版最低 Bash 4.4（inherit_errexit）。
# 从脚本位置定位仓库，避免 CDPATH 影响目录或输出。
set -eu
location=$(dirname -- "${BASH_SOURCE[0]}")
# 仅在业务开始前选版，保留实际解释器、参数边界和退出状态。
if (( BASH_VERSINFO[0] < 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 4) )); then
    exec "$BASH" "$location/build_compatible.sh" "$@"
fi
# 目录切换失败时，命令替换必须立即停止，不得使用调用者的目录。
shopt -s inherit_errexit
scripts=$(
    CDPATH= cd -P -- "$location"
    pwd -P
)

# 固定工作区与产物目录，完整转交 uv 构建选项。
root=${scripts%/*}
exec uv build --managed-python "$root/packages/dev-toolkits" --out-dir "$root/dist" "$@"
