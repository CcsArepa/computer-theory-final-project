#!/usr/bin/env sh
# Usage: scripts/run.sh out.tac [-o output.txt]
exec python3 "$(dirname "$0")/run.py" "$@"
