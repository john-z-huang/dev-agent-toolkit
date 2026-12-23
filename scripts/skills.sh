#!/usr/bin/env bash
# 现代版最低 Bash 4.4（inherit_errexit）。
# 从脚本位置定位仓库，避免 CDPATH 影响目录或输出。
set -eu
location=$(dirname -- "${BASH_SOURCE[0]}")
# 仅在业务开始前选版，保留实际解释器、参数边界和退出状态。
if (( BASH_VERSINFO[0] < 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 4) )); then
    exec "$BASH" "$location/skills_compatible.sh" "$@"
fi
# 目录切换失败时，命令替换必须立即停止，不得使用调用者的目录。
shopt -s inherit_errexit
scripts=$(
    CDPATH= cd -P -- "$location"
    pwd -P
)

# 仅查找现有系统 Python，查找失败时保留 uv 的退出码。
python="$(uv python find --system --no-python-downloads '>=3.11')"
# 使用本次检出的实现，原样转交选项，不加载用户包或生成字节码。
exec "$python" -B -I -S "$scripts/skill_installation.py" "$@"
