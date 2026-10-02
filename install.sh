#!/usr/bin/env bash
# Install svg-foundry with this overlay applied.
#
# Upstream carries the reference library; this repo carries the routing, the
# checker, and two repairs. Keeping them apart means the overlay never
# redistributes the upstream material -- it is fetched at install time and
# transformed in place.
set -euo pipefail

UPSTREAM="${SVG_FOUNDRY_UPSTREAM:-https://github.com/Zacklinkk/svg-foundry-skill.git}"
TARGET="${1:-$HOME/.claude/skills/svg-foundry}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

for dep in git python3; do
  command -v "$dep" >/dev/null || { echo "error: $dep is required" >&2; exit 1; }
done

if [ -e "$TARGET" ] && [ -n "$(ls -A "$TARGET" 2>/dev/null)" ]; then
  echo "error: $TARGET already exists and is not empty." >&2
  echo "       Move it aside, or pass a different path: ./install.sh <path>" >&2
  exit 1
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "==> fetching upstream reference library"
git clone --depth 1 --quiet "$UPSTREAM" "$TMP/upstream"

echo "==> installing to $TARGET"
mkdir -p "$TARGET/references" "$TARGET/scripts"
cp -r "$TMP/upstream/references/." "$TARGET/references/"
for extra in LICENSE assets; do
  [ -e "$TMP/upstream/$extra" ] && cp -r "$TMP/upstream/$extra" "$TARGET/" || true
done

# upstream ships this as a 0-byte file; it is not a reference, just a dead name
rm -f "$TARGET/references/essentials-full-text.md"

echo "==> applying overlay"
cp "$HERE/SKILL.md" "$TARGET/SKILL.md"
cp "$HERE/scripts/check_svg.py" "$TARGET/scripts/check_svg.py"
chmod +x "$TARGET/scripts/check_svg.py"

echo "==> repairing chapter-index links"
python3 "$HERE/scripts/repair_toc_links.py" "$TARGET/references"

echo "==> building the complete reference index"
python3 "$HERE/scripts/build_index.py" "$TARGET/references"

cat <<EOF

Installed. $(find "$TARGET/references" -name '*-ch*.md' | wc -l) chapters, overlay applied.

Check it works:
  python3 $TARGET/scripts/check_svg.py $TARGET/assets/banner.svg
EOF
