#!/usr/bin/env python3
"""Check an SVG for the mistakes that are easy to make and hard to see.

Hand-written and generated SVG fails in quiet ways: a gradient referenced before
it is defined, two elements sharing an id so `url(#x)` picks the wrong one, a
missing viewBox that breaks scaling only once the thing is embedded. None of
these raise an error -- the file opens, and looks subtly wrong or doesn't scale.
Running this before handing an SVG over catches them in one pass.

Usage:
    check_svg.py FILE...            # report problems
    check_svg.py FILE --optimize    # also minify via svgo, if installed
    check_svg.py FILE --json
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SVG_NS = "http://www.w3.org/2000/svg"
# namespaces editors leave behind; they bloat the file and mean nothing to a browser
EDITOR_NS = ("inkscape", "sodipodi", "adobe", "illustrator", "graph", "dc", "cc", "rdf")


def localname(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def check(path: Path) -> dict:
    report: dict = {"file": str(path), "errors": [], "warnings": [], "info": {}}
    err, warn = report["errors"], report["warnings"]

    raw = path.read_text(errors="replace")
    report["info"]["bytes"] = len(raw.encode())

    # 1. well-formedness. everything else depends on parsing, so stop here if broken.
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        err.append(f"not well-formed XML: {e}")
        return report

    if localname(root.tag) != "svg":
        err.append(f"root element is <{localname(root.tag)}>, expected <svg>")
        return report

    # 2. namespace. without it browsers render nothing, though editors often tolerate it.
    if "}" not in root.tag or root.tag.split("}")[0].strip("{") != SVG_NS:
        err.append(f'missing or wrong SVG namespace; add xmlns="{SVG_NS}"')

    elements = [el for el in root.iter()]
    counts: dict[str, int] = {}
    for el in elements:
        counts[localname(el.tag)] = counts.get(localname(el.tag), 0) + 1
    report["info"]["elements"] = len(elements)
    report["info"]["element_counts"] = dict(sorted(counts.items(), key=lambda kv: -kv[1]))

    # 3. duplicate ids. url(#x) resolves to the first match, so a duplicate silently
    #    paints the wrong gradient or clips with the wrong shape.
    ids: dict[str, int] = {}
    for el in elements:
        i = el.get("id")
        if i:
            ids[i] = ids.get(i, 0) + 1
    dupes = sorted(i for i, n in ids.items() if n > 1)
    if dupes:
        err.append(f"duplicate id(s): {', '.join(dupes)} — url(#id) will pick the first")

    # 4. dangling internal references. the single most common generation bug:
    #    a fill="url(#grad)" whose <linearGradient id="grad"> was never emitted.
    referenced = set(re.findall(r"url\(\s*#([^)\s\"']+)\s*\)", raw))
    referenced |= {h[1:] for h in re.findall(r'(?:xlink:)?href\s*=\s*"(#[^"]+)"', raw)}
    dangling = sorted(r for r in referenced if r not in ids)
    if dangling:
        err.append(
            f"reference(s) to undefined id(s): {', '.join(dangling)}"
            " — define them in <defs> or the paint/clip silently does nothing"
        )
    report["info"]["ids"] = len(ids)
    report["info"]["internal_refs"] = len(referenced)

    # 5. scaling. viewBox is what lets the graphic resize; fixed width/height without
    #    one pins it to a single size wherever it is embedded.
    if not root.get("viewBox"):
        warn.append("no viewBox — the graphic will not scale with its container")
    elif len(root.get("viewBox", "").split()) != 4:
        err.append(f'viewBox needs 4 numbers, got "{root.get("viewBox")}"')
    # width/height next to a viewBox is not a fault by itself -- it sets the
    # intrinsic size, which is exactly what an <img>-embedded graphic needs (a
    # GitHub README badge renders at a browser fallback size without it), and CSS
    # can still override it. What does break is a ratio that disagrees with the
    # viewBox: preserveAspectRatio then letterboxes the art inside the box, so it
    # sits off-centre or smaller than the author intended. Only warn about that.
    vb = (root.get("viewBox") or "").replace(",", " ").split()
    if len(vb) == 4:
        def px(v: str | None):
            if not v:
                return None
            m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(?:px)?\s*", v)
            return float(m.group(1)) if m else None
        w, h = px(root.get("width")), px(root.get("height"))
        try:
            vw, vh = float(vb[2]), float(vb[3])
        except ValueError:
            vw = vh = 0.0
        if w and h and vw > 0 and vh > 0:
            want, got = vw / vh, w / h
            if abs(got - want) / want > 0.01:
                warn.append(
                    f'width="{root.get("width")}" height="{root.get("height")}"'
                    f" is {got:.3f}:1 but the viewBox is {want:.3f}:1 — the art will be"
                    " letterboxed inside the box rather than filling it; match the"
                    " ratio, or drop width/height to size it from CSS"
                )

    # 6. accessibility. a graphic with no accessible name is invisible to a screen
    #    reader; decorative art should say so rather than be read out.
    has_title = any(localname(el.tag) == "title" for el in elements)
    if not has_title and root.get("aria-hidden") != "true":
        warn.append('no <title> and not aria-hidden="true" — screen readers get nothing')
    if has_title and not root.get("role"):
        warn.append('has <title> but no role="img" on <svg>')

    # 7. multiline text. SVG collapses newlines to a space, so "line one\nline two"
    #    inside one <text> renders as a single line. Indentation around a single
    #    line is fine; two or more non-blank lines of content in the same text
    #    run is the mistake. Lines must be positioned <tspan>s or separate <text>s.
    for el in elements:
        if localname(el.tag) not in ("text", "tspan"):
            continue
        runs = [el.text] + [c.tail for c in el]
        if any(len([l for l in (r or "").splitlines() if l.strip()]) > 1 for r in runs):
            snippet = " ".join((el.text or "").split())[:40]
            warn.append(
                f'<{localname(el.tag)}> holds several lines of text ("{snippet}…") —'
                " SVG collapses newlines, so they render as one line; use <tspan"
                ' x="…" dy="1.2em"> per line or separate <text> elements'
            )

    # 8. editor cruft
    cruft = sorted({p for p in re.findall(r"<(\w+):", raw) if p.lower() in EDITOR_NS})
    if cruft:
        warn.append(f"editor metadata present ({', '.join(cruft)}:) — strip before shipping")

    # 9. filters are the usual cause of slow SVG on mobile
    if counts.get("filter", 0) > 2:
        warn.append(f"{counts['filter']} filters — these are expensive to composite")

    return report


def optimize(path: Path) -> str:
    """Minify with svgo. It is the de facto tool and ships no Python equivalent."""
    if shutil.which("svgo"):
        cmd = ["svgo", str(path), "-o", "-"]
    elif shutil.which("npx"):
        cmd = ["npx", "-y", "svgo", str(path), "-o", "-"]
    else:
        return "svgo not available — install with `npm i -g svgo`, or skip minification"
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except Exception as e:
        return f"svgo failed to run: {type(e).__name__}"
    if r.returncode != 0:
        return f"svgo error: {(r.stderr or '').strip()[:300]}"
    before = len(path.read_bytes())
    after = len(r.stdout.encode())
    pct = (1 - after / before) * 100 if before else 0
    out = path.with_suffix(".min.svg")
    out.write_text(r.stdout)
    return f"optimized: {before:,} -> {after:,} bytes ({pct:.0f}% smaller) -> {out}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--optimize", action="store_true", help="also minify via svgo")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    reports = []
    for f in args.files:
        if not f.exists():
            reports.append({"file": str(f), "errors": ["file not found"], "warnings": [], "info": {}})
            continue
        reports.append(check(f))

    if args.json:
        print(json.dumps(reports, indent=2))
    else:
        for r in reports:
            i = r["info"]
            print(f"\n{r['file']}")
            if i:
                print(
                    f"  {i.get('bytes', 0):,} bytes · {i.get('elements', 0)} elements"
                    f" · {i.get('ids', 0)} ids · {i.get('internal_refs', 0)} internal refs"
                )
            for e in r["errors"]:
                print(f"  ERROR    {e}")
            for w in r["warnings"]:
                print(f"  warning  {w}")
            if not r["errors"] and not r["warnings"]:
                print("  clean — well-formed, refs resolve, scalable, accessible")

    if args.optimize:
        for f in args.files:
            if f.exists():
                print(f"\n{optimize(f)}")

    return 1 if any(r["errors"] for r in reports) else 0


if __name__ == "__main__":
    raise SystemExit(main())
