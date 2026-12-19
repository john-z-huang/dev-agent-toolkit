#!/bin/bash
set -eu

root="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
exec uv build --managed-python "$root/packages/dev-toolkits-cli" --out-dir "$root/dist" "$@"
