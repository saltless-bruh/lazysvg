#!/usr/bin/env python3
"""Fetch and prepare the svg-foundry reference library, once, on first use.

lazysvg ships no book text. The 120 reference chapters belong to the upstream
skill (and, before that, to five commercial books), so they are downloaded on
the user's machine instead of being redistributed. Neither a Claude Code plugin
install nor `npx skills add` runs a setup script, so this runs the first time
the skill is used and is a fast no-op afterwards.

What it does, the first time:

  1. download upstream's references/ and LICENSE at a pinned commit (a
     tarball over HTTPS; git is not required)
  2. verify the download against a content hash, so the pin means something
  3. drop the empty essentials-full-text.md placeholder
  4. clean_chapters    -- strip stylesheet residue from six animation chapters
  5. repair_toc_links  -- fix the 118 dead chapter-index links
  6. build_index       -- write INDEX.md, the complete chapter map
  7. move the result into place atomically and write a marker

Where the library goes, first match wins:

  --dest DIR                  explicit
  $LAZYSVG_LIBRARY            explicit, from the environment
  --plugin-data DIR           a Claude Code plugin's ${CLAUDE_PLUGIN_DATA};
                              the library goes in DIR/library and survives
                              plugin updates
  <skill dir>/references      everything else: npx installs, install.sh

The last line printed is always `LIBRARY=<path>` on success.

    setup_library.py                     # ensure the library, print its path
    setup_library.py --check             # report status, download nothing
    setup_library.py --force             # rebuild even if present
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True  # keep the installed skill directory free of __pycache__

import build_index  # noqa: E402
import clean_chapters  # noqa: E402
import repair_toc_links  # noqa: E402

UPSTREAM = "Zacklinkk/svg-foundry-skill"
PIN = "97d3ace2258cc451bee72e2511694a0acd2be9f9"
# sha256 over the sorted (name, sha256(bytes)) pairs of upstream's references/*.md
# at PIN, before any transformation. Recompute with --print-content-hash after
# moving the pin, and review the upstream diff first.
CONTENT_SHA256 = "65286ef728b9c2fc678dfedde5aa8f3dc026f20c5d2f0fcdd183f44538b00615"
# Bump when the transformation pipeline changes, so existing libraries rebuild.
PIPELINE_VERSION = 1
EXPECTED_CHAPTERS = 120
MARKER = ".lazysvg-library.json"
MAX_DOWNLOAD = 60 * 1024 * 1024


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def resolve_dest(args: argparse.Namespace) -> Path:
    if args.dest:
        return Path(args.dest).expanduser().resolve()
    env = os.environ.get("LAZYSVG_LIBRARY")
    if env:
        return Path(env).expanduser().resolve()
    data = (args.plugin_data or "").strip()
    # outside a plugin the placeholder is not substituted and arrives empty or
    # literal; treat both as "not a plugin"
    if data and "${" not in data:
        return Path(data).expanduser().resolve() / "library"
    return SKILL_DIR / "references"


def chapter_count(refs: Path) -> int:
    return len(list(refs.glob("*-ch*.md")))


def status(dest: Path) -> str:
    """ready | legacy | stale | missing"""
    if not (dest / "INDEX.md").is_file():
        return "missing"
    marker = dest / MARKER
    if marker.is_file():
        try:
            m = json.loads(marker.read_text())
        except ValueError:
            return "stale"
        ok = m.get("pin") == PIN and m.get("pipeline") == PIPELINE_VERSION
        return "ready" if ok and chapter_count(dest) == EXPECTED_CHAPTERS else "stale"
    # a library built by install.sh before the marker existed: complete, usable
    return "legacy" if chapter_count(dest) >= EXPECTED_CHAPTERS else "stale"


def content_hash(refs: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(refs.glob("*.md")):
        h.update(p.name.encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def download(into: Path) -> Path:
    """Extract upstream's references/ at PIN into `into`/references."""
    url = f"https://codeload.github.com/{UPSTREAM}/tar.gz/{PIN}"
    log(f"downloading the reference library ({UPSTREAM} @ {PIN[:7]}) ...")
    req = urllib.request.Request(url, headers={"User-Agent": "lazysvg-setup"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(MAX_DOWNLOAD + 1)
    if len(data) > MAX_DOWNLOAD:
        raise RuntimeError("download larger than expected; refusing to unpack it")
    out = into / "references"
    out.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for member in tar.getmembers():
            parts = Path(member.name).parts
            # upstream's licence travels with the material it covers
            if len(parts) == 2 and parts[1] == "LICENSE" and member.isfile():
                src = tar.extractfile(member)
                if src is not None:
                    (out / "UPSTREAM-LICENSE").write_bytes(src.read())
                continue
            # <repo>-<sha>/references/<file>.md -- flat files only, nothing else
            if len(parts) != 3 or parts[1] != "references" or not parts[2].endswith(".md"):
                continue
            if not member.isfile() or parts[2].startswith(".") or "/" in parts[2]:
                continue
            src = tar.extractfile(member)
            if src is not None:
                (out / parts[2]).write_bytes(src.read())
    return out


def prepare(refs: Path) -> dict:
    got = content_hash(refs)
    if got != CONTENT_SHA256:
        raise RuntimeError(
            f"downloaded content does not match the pinned hash\n  expected {CONTENT_SHA256}\n  got      {got}"
        )
    placeholder = refs / "essentials-full-text.md"
    if placeholder.is_file() and placeholder.stat().st_size == 0:
        placeholder.unlink()
    n = chapter_count(refs)
    if n != EXPECTED_CHAPTERS:
        raise RuntimeError(f"expected {EXPECTED_CHAPTERS} chapters, found {n}")
    removed = clean_chapters.clean(refs)
    seen, fixed = repair_toc_links.repair(refs)
    (refs / "INDEX.md").write_text(build_index.build(refs))
    return {
        "pin": PIN,
        "pipeline": PIPELINE_VERSION,
        "upstream": UPSTREAM,
        "content_sha256": got,
        "chapters": n,
        "residue_lines_removed": sum(removed.values()),
        "toc_links_repaired": fixed,
        "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def build(dest: Path) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    # build beside the destination so the final rename stays on one filesystem
    work = Path(tempfile.mkdtemp(prefix=".lazysvg-build-", dir=dest.parent))
    try:
        refs = download(work)
        meta = prepare(refs)
        (refs / MARKER).write_text(json.dumps(meta, indent=2) + "\n")
        old = None
        if dest.exists():
            old = dest.with_name(f".{dest.name}.old-{os.getpid()}")
            dest.rename(old)
        refs.rename(dest)
        if old is not None:
            shutil.rmtree(old, ignore_errors=True)
        return meta
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", help="where the library goes (overrides everything)")
    ap.add_argument("--plugin-data", default="", help="a Claude Code plugin's ${CLAUDE_PLUGIN_DATA}")
    ap.add_argument("--check", action="store_true", help="report status only; download nothing")
    ap.add_argument("--force", action="store_true", help="rebuild even if the library is present")
    ap.add_argument("--print-content-hash", metavar="DIR", help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.print_content_hash:
        print(content_hash(Path(args.print_content_hash)))
        return 0

    dest = resolve_dest(args)
    state = status(dest)

    if args.check:
        print(f"library: {dest}\nstatus:  {state}")
        if state in ("ready", "legacy"):
            print(f"LIBRARY={dest}")
            return 0
        return 1

    if state in ("ready", "legacy") and not args.force:
        print(f"LIBRARY={dest}")
        return 0

    try:
        meta = build(dest)
    except Exception as e:  # report plainly; the agent relays this to the user
        log(f"lazysvg: could not prepare the reference library: {e}")
        log("The skill still works without it, from SKILL.md alone. To retry: rerun this")
        log("script, or set LAZYSVG_LIBRARY to an existing library directory.")
        return 1
    log(
        f"library ready: {meta['chapters']} chapters, {meta['toc_links_repaired']} index links repaired, "
        f"{meta['residue_lines_removed']} residue lines removed"
    )
    print(f"LIBRARY={dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
