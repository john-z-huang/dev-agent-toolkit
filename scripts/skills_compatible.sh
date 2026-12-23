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

# 仅查找现有系统 Python，查找失败时保留 uv 的退出码。
python="$(uv python find --system --no-python-downloads '>=3.11')"
# 使用本次检出的实现，原样转交选项，不加载用户包或生成字节码。
exec "$python" -B -I -S "${scripts}skill_installation.py" "$@"
