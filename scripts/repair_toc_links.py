#!/usr/bin/env python3
"""Repair the chapter-index links in an svg-foundry install.

Upstream ships six `*-toc.md` files whose links point at the filenames the
chapters had before packaging renamed them -- `ch05-Chapter-1.-Graphics-from-
VectorsChapter-1.-An-Overview-of-SV.md` where the installed file is actually
`web-ch05.md`. All 118 links are therefore dead, and an agent following one gets
a missing file rather than a chapter. The chapter number in the old target is
enough to rebuild the real name.

Idempotent: links already pointing at installed files are left alone.

    repair_toc_links.py ~/.claude/skills/svg-foundry/references
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def repair(refs: Path, write: bool = True) -> tuple[int, int]:
    have = {p.name for p in refs.glob("*.md")}
    seen = fixed = 0

    for toc in sorted(refs.glob("*-toc.md")):
        topic = toc.name[: -len("-toc.md")]
        text = toc.read_text(errors="replace")
        counts = {"fixed": 0}

        def repl(m: re.Match) -> str:
            label, target = m.group(1), m.group(2)
            if target in have:  # already correct
                return m.group(0)
            cm = re.match(r"ch(\d+)", target)
            if not cm:
                return m.group(0)
            cand = f"{topic}-ch{int(cm.group(1)):02d}.md"
            if cand in have:
                counts["fixed"] += 1
                return f"[{label}]({cand})"
            return m.group(0)

        new = re.sub(r"\[([^\]]*)\]\(([^)]+\.md)\)", repl, text)
        seen += len(re.findall(r"\]\([^)]+\.md\)", text))
        fixed += counts["fixed"]

        # the heading is Chinese-only upstream; an English line makes the file
        # scannable for an agent looking for the right chapter
        if "chapter index" not in new.lower():
            new = new.replace(
                "# 章节目录",
                f"# {topic} — chapter index (章节目录)\n\n"
                "Each entry links to the installed file. Short entries are part or\n"
                "title pages with no body; the long ones are the real chapters.",
                1,
            )
        if write and new != text:
            toc.write_text(new)

    return seen, fixed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("references", type=Path, help="the skill's references/ directory")
    ap.add_argument("--check", action="store_true", help="report only, change nothing")
    args = ap.parse_args()

    if not args.references.is_dir():
        print(f"not a directory: {args.references}", file=sys.stderr)
        return 2

    seen, fixed = repair(args.references, write=not args.check)
    have = {p.name for p in args.references.glob("*.md")}
    broken = sum(
        1
        for toc in args.references.glob("*-toc.md")
        for l in re.findall(r"\]\(([^)]+\.md)\)", toc.read_text(errors="replace"))
        if l not in have
    )
    verb = "would repair" if args.check else "repaired"
    print(f"{seen} links seen, {verb} {fixed}, {broken} still unresolved")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
