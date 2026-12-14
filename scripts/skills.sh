#!/bin/bash
set -eu

scripts="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
python="$(uv python find --system --no-python-downloads '>=3.11')"
# Forward --name, --all and the single-directory --target unchanged.
exec "$python" -B -I -S "$scripts/skill_installation.py" "$@"
