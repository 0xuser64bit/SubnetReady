#!/usr/bin/env bash
# PostToolUse hook: format changed Python files with Ruff.
# Deterministic, local, silent. Never tests, builds, commits, or accesses network.
set -u

input="$(cat)"

file_path="$(printf '%s' "$input" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
    path = data.get("tool_input", {}).get("file_path", "")
    print(path if isinstance(path, str) else "")
except (ValueError, AttributeError):
    print("")
')"

case "$file_path" in
  *.py) ;;
  *) exit 0 ;;
esac

# Skip paths outside a normal project file location and sensitive directories.
case "$file_path" in
  */.git/*|*/node_modules/*|*/.venv/*) exit 0 ;;
esac

[ -f "$file_path" ] || exit 0

ruff_bin=""
if command -v ruff >/dev/null 2>&1; then
  ruff_bin="$(command -v ruff)"
elif [ -x ".venv/bin/ruff" ]; then
  ruff_bin=".venv/bin/ruff"
else
  # Ruff unavailable: stay silent, CI remains the verification gate.
  exit 0
fi

"$ruff_bin" format "$file_path" >/dev/null 2>&1
exit 0
