#!/bin/bash
set -eu

root="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
# 从同一个工作区成员构建带有两个命令的发行包
exec uv build --managed-python "$root/packages/dev-toolkits" --out-dir "$root/dist" "$@"
