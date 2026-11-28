#!/usr/bin/env python3
"""Build INDEX.md: a complete map of every chapter in the reference library.

Upstream's SKILL.md routes to 58 of the 120 chapter files. The rest are not
missing, just unaddressed -- among them the largest file in the library
(essentials-ch15: Generating SVG, ~5k words, plus appendices A-F, ~17k) and
nine of the eleven real Text Layout chapters. An agent can still grep its way
there, but it has no reason to look. This writes the index that gives it one.

The word count per row is the useful signal: upstream interleaves part dividers
and chapter title pages with the real chapters, and at a few dozen words those
are a wasted read. They get marked rather than hidden, so the numbering still
lines up with the book.

Generated, not hand-written, so it stays correct if upstream adds chapters.

    build_index.py ~/.claude/skills/svg-foundry/references
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TOPICS = {
    "essentials": ("SVG Essentials", "shapes, coordinates, paths, transforms, filters, generating SVG"),
    "text": ("SVG Text Layout", "text positioning, multiline, anchoring, i18n, fitting"),
    "colors": ("SVG Colors, Patterns & Gradients", "color, gradients, patterns, textures, painting text"),
    "animation": ("SVG Animations", "CSS animation, sprites, UI motion, data-viz motion"),
    "web": ("Using SVG with CSS3 and HTML5", "embedding, CSS, reuse, accessibility, interactivity, perf"),
    "modern": ("Modern SVG", "modern toolchain, advanced paths, modern color"),
}
JUNK = re.compile(r"^(\*+|untitled|\s*)$", re.I)
BARE = re.compile(r"^(CHAPTER|Chapter|Part|Appendix)\s*[0-9A-IVX]+\.?$")


def title_of(p: Path) -> str:
    lines = [l.strip() for l in p.read_text(errors="replace").splitlines() if l.strip()]
    if not lines:
        return ""
    t = re.sub(r"^#+\s*", "", lines[0]).strip()
    # "CHAPTER 12" or "Appendix A." alone -- the name is on the next line
    if BARE.match(t) and len(lines) > 1:
        t = f"{t} {re.sub(r'^#+\s*', '', lines[1]).strip()}"
    t = re.sub(r"\s+", " ", t)
    # running heads appear twice: "Chapter 2. The Big PictureChapter 2. SVG and the Web"
    t = re.sub(r"(Chapter \d+\. )(.*?)(Chapter \d+\. )", r"\1\2 / ", t)
    return t[:88]


# Upstream's split occasionally leaves two book sections in one file, and the
# second heading is often glued to the end of a footnote line:
#   "...setting the overflow style property to visible .CHAPTER 10"
#   "Clipping and Masking"
# Uppercase only: mixed-case "Chapter 10: ..." is the running page footer in
# these books and would repeat on every page.
SECTION = re.compile(r"(CHAPTER \d+|APPENDIX [A-Z])\s*$")


def later_sections(p: Path) -> list[str]:
    """Headings of book sections that start partway through a file."""
    lines = [l.strip() for l in p.read_text(errors="replace").splitlines()]
    lines = [l for l in lines if l]  # the name may sit after a blank line
    found = []
    for i in range(2, len(lines) - 1):  # lines 0-1 are the file's own title
        m = SECTION.search(lines[i])
        if m:
            found.append(f"{m.group(1)} {lines[i + 1]}")
    return found


def build(refs: Path) -> str:
    out = [
        "# Complete reference index",
        "",
        "Every chapter file in `references/`, with its real title and word count.",
        "",
        "SKILL.md lists the chapters needed most often. Come here when that table does",
        "not cover what you need — for instance multiline text, text anchoring,",
        "international text, interactivity, or generating SVG programmatically, none of",
        "which fit in a short table.",
        "",
        "Word counts are the honest signal of substance: entries under ~200 words are",
        "part dividers or chapter title pages with no body, so read the neighbouring",
        "numbered file instead. Book indexes and front matter are marked and are not",
        "worth loading.",
        "",
        "Regenerate with `scripts/build_index.py <references dir>`.",
        "",
    ]
    for topic, (book, scope) in TOPICS.items():
        files = sorted(
            refs.glob(f"{topic}-ch*.md"),
            key=lambda p: int(re.search(r"ch(\d+)", p.name).group(1)),
        )
        if not files:
            continue
        out += [f"## {topic} — {book}", "", f"*{scope}*", "",
                "| File | Words | Chapter |", "|------|-------|---------|"]
        prev = ""
        for p in files:
            w = len(p.read_text(errors="replace").split())
            t = title_of(p)
            if JUNK.match(t) or len(t) < 4:
                t = f"{prev} — body text" if prev else "(continuation)"
            else:
                prev = re.sub(r" / .*", "", t)
            if re.match(r"^Index", t):
                tag = " `book index — skip`"
            elif re.match(r"^(Preface|Colophon|About the Author)", t):
                tag = " `front/back matter — skip`"
            elif w < 200:
                tag = " `title page — skip`"
            else:
                tag = ""
            also = later_sections(p)
            if also:
                t += " · also contains: " + "; ".join(also)
            out.append(f"| `{p.name}` | {w:,} | {t}{tag} |")
        out += ["", f"Full chapter listing with the book's own numbering: `{topic}-toc.md`", ""]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("references", type=Path, help="the skill's references/ directory")
    ap.add_argument("-o", "--output", type=Path, help="default: <references>/INDEX.md")
    args = ap.parse_args()

    if not args.references.is_dir():
        print(f"not a directory: {args.references}", file=sys.stderr)
        return 2
    chapters = list(args.references.glob("*-ch*.md"))
    if not chapters:
        print(f"no chapter files in {args.references}", file=sys.stderr)
        return 2

    dest = args.output or args.references / "INDEX.md"
    dest.write_text(build(args.references))
    print(f"indexed {len(chapters)} chapters -> {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
