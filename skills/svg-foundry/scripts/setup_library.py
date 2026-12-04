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

Where the chapters come from, first match wins:

  --source SRC / $LAZYSVG_SOURCE   an https tarball URL, a local tarball, or a
                                   local checkout of upstream at the pinned
                                   commit: a backup or mirror, for when GitHub
                                   or the upstream repo is unavailable
  GitHub                           upstream's tarball at PIN (the default)

Every source is checked against the same content hash, so a mirror cannot
substitute different text.

The last line printed is always `LIBRARY=<path>` on success.

    setup_library.py                     # ensure the library, print its path
    setup_library.py --check             # report status, download nothing
    setup_library.py --force             # rebuild even if present
    setup_library.py --save-source FILE  # keep a verified backup of upstream
    LAZYSVG_SOURCE=FILE setup_library.py # build from that backup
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


DEFAULT_SOURCE = f"https://codeload.github.com/{UPSTREAM}/tar.gz/{PIN}"


def _wanted(parts: tuple[str, ...]) -> str | None:
    """Map an archive or checkout path to the name it is kept under, or None.

    Accepts `<root>/references/<name>.md` and `references/<name>.md` -- flat
    chapter files only -- plus the licence at `<root>/LICENSE` or `LICENSE`.
    """
    if parts and parts[-1] == "LICENSE" and len(parts) <= 2:
        return "UPSTREAM-LICENSE"
    if len(parts) in (2, 3) and parts[-2] == "references":
        name = parts[-1]
        if name.endswith(".md") and not name.startswith("."):
            return name
    return None


def _unpack_tarball(data: bytes, out: Path) -> None:
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tar:
        for member in tar.getmembers():
            name = _wanted(Path(member.name).parts)
            if name is None or not member.isfile():
                continue
            src = tar.extractfile(member)
            if src is not None:
                (out / name).write_bytes(src.read())


def _copy_checkout(root: Path, out: Path) -> None:
    """A git checkout or unpacked copy of upstream: <root>/references/*.md."""
    refs = root / "references" if (root / "references").is_dir() else root
    for p in refs.glob("*.md"):
        if p.is_file() and not p.is_symlink() and not p.name.startswith("."):
            shutil.copyfile(p, out / p.name)
    for lic in (root / "LICENSE", refs / "UPSTREAM-LICENSE"):
        if lic.is_file():
            shutil.copyfile(lic, out / "UPSTREAM-LICENSE")
            break


def fetch(into: Path, source: str) -> Path:
    """Put upstream's references/ (and LICENSE) at PIN into `into`/references.

    `source` is an https URL of a tarball, a local tarball, or a local checkout
    of upstream at the pinned commit. Whatever it is, the content hash checked
    in prepare() decides whether it is accepted: a mirror cannot substitute
    different text.
    """
    out = into / "references"
    out.mkdir(parents=True)
    if source.startswith(("https://", "http://")):
        where = "GitHub" if source == DEFAULT_SOURCE else source
        log(f"downloading the reference library ({UPSTREAM} @ {PIN[:7]}) from {where} ...")
        req = urllib.request.Request(source, headers={"User-Agent": "lazysvg-setup"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(MAX_DOWNLOAD + 1)
        if len(data) > MAX_DOWNLOAD:
            raise RuntimeError("download larger than expected; refusing to unpack it")
        _unpack_tarball(data, out)
        return out
    path = Path(source).expanduser()
    if path.is_dir():
        log(f"reading the reference library from {path} ...")
        _copy_checkout(path, out)
    elif path.is_file():
        if path.stat().st_size > MAX_DOWNLOAD:
            raise RuntimeError(f"{path} is larger than expected; refusing to unpack it")
        log(f"reading the reference library from {path} ...")
        _unpack_tarball(path.read_bytes(), out)
    else:
        raise RuntimeError(f"source not found: {path}")
    return out


def prepare(refs: Path, source: str = DEFAULT_SOURCE) -> dict:
    got = content_hash(refs)
    if got != CONTENT_SHA256:
        raise RuntimeError(
            f"the source's content does not match the pinned hash\n  expected {CONTENT_SHA256}\n  got      {got}\n"
            f"  It must be upstream's references/ exactly as at commit {PIN[:7]}, untransformed."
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
        "source": "github" if source == DEFAULT_SOURCE else source,
        "content_sha256": got,
        "chapters": n,
        "residue_lines_removed": sum(removed.values()),
        "toc_links_repaired": fixed,
        "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def build(dest: Path, source: str = DEFAULT_SOURCE) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    # build beside the destination so the final rename stays on one filesystem
    work = Path(tempfile.mkdtemp(prefix=".lazysvg-build-", dir=dest.parent))
    try:
        refs = fetch(work, source)
        meta = prepare(refs, source)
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


def save_source(dest_file: Path, source: str) -> int:
    """Save a verified copy of the pinned upstream tarball, for use as a backup source.

    The copy is upstream's own archive, byte for byte. It is checked against the
    content hash before it is written, so a saved backup is known to be usable.
    """
    if source.startswith(("https://", "http://")):
        log(f"downloading {UPSTREAM} @ {PIN[:7]} ...")
        req = urllib.request.Request(source, headers={"User-Agent": "lazysvg-setup"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(MAX_DOWNLOAD + 1)
    else:
        src = Path(source).expanduser()
        if not src.is_file():
            log(f"--save-source needs a tarball or URL as its source, not {src}")
            return 2
        data = src.read_bytes()
    if len(data) > MAX_DOWNLOAD:
        log("source larger than expected; not saving it")
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "references"
        out.mkdir()
        _unpack_tarball(data, out)
        got = content_hash(out)
    if got != CONTENT_SHA256:
        log(f"not saved: content does not match the pinned hash ({got[:12]}… != {CONTENT_SHA256[:12]}…)")
        return 1
    dest_file.parent.mkdir(parents=True, exist_ok=True)
    part = dest_file.with_name(dest_file.name + ".part")
    part.write_bytes(data)
    part.replace(dest_file)
    log(f"saved {len(data):,} bytes, verified against the pinned hash")
    print(f"SOURCE={dest_file}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", help="where the library goes (overrides everything)")
    ap.add_argument("--plugin-data", default="", help="a Claude Code plugin's ${CLAUDE_PLUGIN_DATA}")
    ap.add_argument("--check", action="store_true", help="report status only; download nothing")
    ap.add_argument("--force", action="store_true", help="rebuild even if the library is present")
    ap.add_argument(
        "--source",
        help="where to get upstream's chapters: an https tarball URL, a local tarball, or a local "
        "checkout, at the pinned commit (default: $LAZYSVG_SOURCE, else GitHub)",
    )
    ap.add_argument("--save-source", metavar="FILE", help="save the pinned upstream tarball to FILE, verified, and exit")
    ap.add_argument("--print-content-hash", metavar="DIR", help=argparse.SUPPRESS)
    args = ap.parse_args()
    source = args.source or os.environ.get("LAZYSVG_SOURCE") or DEFAULT_SOURCE

    if args.save_source:
        return save_source(Path(args.save_source).expanduser(), source)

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
        meta = build(dest, source)
    except Exception as e:  # report plainly; the agent relays this to the user
        log(f"lazysvg: could not prepare the reference library: {e}")
        log("The skill still works without it, from SKILL.md alone. To retry: rerun this")
        log("script. If upstream is unreachable, point LAZYSVG_SOURCE (or --source) at a")
        log(f"saved copy of upstream at commit {PIN[:7]}: a tarball, or a checkout.")
        return 1
    log(
        f"library ready: {meta['chapters']} chapters, {meta['toc_links_repaired']} index links repaired, "
        f"{meta['residue_lines_removed']} residue lines removed"
    )
    print(f"LIBRARY={dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
