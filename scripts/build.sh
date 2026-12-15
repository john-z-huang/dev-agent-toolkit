#!/bin/bash
set -eu

root="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
exec uv build --managed-python "$root/packages/mcp-server-cli" --out-dir "$root/dist" "$@"
