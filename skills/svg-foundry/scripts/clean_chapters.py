#!/usr/bin/env python3
"""Strip word-processor stylesheet residue from the reference chapters.

Six of upstream's animation chapters carry lines like

    p.p1 {margin: 0.0px 0.0px 12.8px 0.0px; line-height: 15.0px; font: 18.0px Times}
    span.s1 {font-kerning: none}

left behind by the export that produced the source text: 112 lines in all. They
are not part of any example (no chapter uses a p1/s1 class), but they look like
CSS, which is exactly what an agent reading an animation chapter is looking for.
Removing them stops that residue being mistaken for guidance.

The match is deliberately narrow -- a whole line consisting of one `p.pN` or
`span.sN` rule -- so real CSS in code samples is never touched. Idempotent.

    clean_chapters.py <references dir> [--check]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RESIDUE = re.compile(r"^[ \t]*(?:p\.p|span\.s)\d+[ \t]*\{[^{}\n]*\}[ \t]*$")


def clean(refs: Path, write: bool = True) -> dict[str, int]:
    """Return {chapter file: lines removed} for every file that had residue."""
    removed: dict[str, int] = {}
    for chapter in sorted(refs.glob("*-ch*.md")):
        text = chapter.read_text(errors="replace")
        lines = text.split("\n")
        kept = [l for l in lines if not RESIDUE.match(l)]
        if len(kept) != len(lines):
            removed[chapter.name] = len(lines) - len(kept)
            if write:
                chapter.write_text("\n".join(kept))
    return removed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("references", type=Path, help="the library's references directory")
    ap.add_argument("--check", action="store_true", help="report only, change nothing")
    args = ap.parse_args()
    if not args.references.is_dir():
        print(f"not a directory: {args.references}", file=sys.stderr)
        return 2
    removed = clean(args.references, write=not args.check)
    verb = "would remove" if args.check else "removed"
    print(f"{verb} {sum(removed.values())} residue line(s) from {len(removed)} chapter(s)")
    for name, n in removed.items():
        print(f"  {n:4}  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
