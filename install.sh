#!/usr/bin/env bash
# Manual install: copy the skill, then fetch its reference library.
#
# Most people want one of the other routes, which need no clone:
#   Claude Code plugin:  /plugin marketplace add saltless-bruh/lazysvg
#                        /plugin install lazysvg@lazysvg
#   skills CLI:          npx skills add saltless-bruh/lazysvg -g
# With those, the library downloads the first time the skill is used. This
# script does the same download up front.
#
# The library is never stored in this repo: setup_library.py fetches upstream's
# chapters at a pinned commit, verifies them, and transforms them in place.
set -euo pipefail

TARGET="${1:-$HOME/.claude/skills/svg-foundry}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="$HERE/skills/svg-foundry"

command -v python3 >/dev/null || { echo "error: python3 is required" >&2; exit 1; }

if [ -e "$TARGET" ] && [ -n "$(ls -A "$TARGET" 2>/dev/null)" ]; then
  echo "error: $TARGET already exists and is not empty." >&2
  echo "       Move it aside, or pass a different path: ./install.sh <path>" >&2
  exit 1
fi

echo "==> installing the skill to $TARGET"
mkdir -p "$TARGET"
cp "$SKILL/SKILL.md" "$TARGET/"
cp -r "$SKILL/scripts" "$TARGET/"
rm -rf "$TARGET/scripts/__pycache__"

echo "==> preparing the reference library"
python3 "$TARGET/scripts/setup_library.py" --dest "$TARGET/references"

cat <<EOF

Installed. Check it works:
  python3 $TARGET/scripts/check_svg.py --help
EOF
