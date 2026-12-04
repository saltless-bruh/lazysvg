# lazysvg

<p align="center">
  <img src="docs/showcase/night.svg" width="800" height="300"
       alt="Night landscape: layered mountain ridges under a starry indigo sky, a crescent moon, and its rippled reflection in a lake">
</p>

An overlay for [svg-foundry-skill](https://github.com/Zacklinkk/svg-foundry-skill),
an Agent Skill that puts a 120-chapter SVG reference library behind an agent.

The library is excellent. What sat on top of it had gaps: roughly half the
chapters had nothing pointing at them, every chapter-index link was dead, and a
skill advertising "optimize SVG" shipped no tooling. This repository is the
routing, the tooling, and the repairs — about 600 lines, all original.

It contains **none** of the upstream reference material. The skill fetches the
library the first time it is used, at a pinned upstream commit checked against
a content hash, and transforms it on your machine. That is why this repo stays
small and redistributes nothing. See [NOTICE](NOTICE).

## What it makes

Everything on this page is a single hand-written SVG file produced by an agent
using this skill. There are no raster images, JavaScript, or external fonts.
Every file passes the skill's `check_svg.py`, apart from the deliberately broken
"before" input in the repair example. The animations run straight from the
`<img>` tag.

### Showcase pieces

Four pieces commissioned for this README, each chosen to exercise the parts of
SVG that are easy to get quietly wrong. Each is one agent run, checked by
rendering in headless Chrome. The pipeline diagram had two hand edits after
review. Its moving dots now stay hidden until their animation starts, instead
of waiting in the top-left corner. Its labels were also updated when
installation moved to first-use setup.

<p align="center">
  <img src="docs/showcase/pipeline.svg" width="760" height="360"
       alt="Animated diagram of this project: on first use, setup_library.py fetches the upstream library at a pinned commit, repairs its links, builds INDEX.md and strips stylesheet residue into a cached reference library; an agent then reads INDEX.md, writes out.svg, and check_svg.py validates it, looping back to fix and recheck">
</p>

**This repo's own pipeline.** Cubic-Bézier connectors with
`orient="auto-start-reverse"` arrowheads on the two-way edge. Dots travel along
the real connector paths through SMIL `<animateMotion>` + `<mpath>`, and the
feedback loop has marching-ants dashes. With reduced motion, the dots hide and
the diagram stays complete.

<table>
<tr>
<td width="62%"><img src="docs/showcase/chart-card.svg" width="640" height="320" alt="Dark analytics card: Weekly active users 48.2k, up 12.4%, with a smooth 12-week line chart and gradient area fill"></td>
<td><img src="docs/showcase/seal.svg" width="360" height="360" alt="Brass engraved seal reading LAZYSVG · VECTOR FOUNDRY · 120 CHAPTERS around a pen nib"></td>
</tr>
<tr>
<td><b>Analytics card.</b> A monotone cubic line that cannot overshoot its data. It draws itself in using <code>pathLength="1"</code>, the gradient area fades in after it, and the latest point pulses. The final frame is the static default, so reduced motion and non-animating renderers still get the whole chart.</td>
<td><b>Engraved seal.</b> Ring text on a <code>&lt;textPath&gt;</code>, closed exactly with <code>textLength</code>, and an upright bottom arc. The bevel uses <code>feSpecularLighting</code> and the grain uses <code>feTurbulence</code>. The ring turns in place with <code>transform-box: fill-box</code>.</td>
</tr>
</table>

**Night landscape** (top of page): a six-stop sky gradient, and two star
`<pattern>`s with their own `patternTransform`s, faded toward the horizon by a
gradient mask. The crescent moon is cut out with a `<mask>` (not painted over
in sky colour) and given a blurred glow. Four ridges get lighter with distance,
and the lake reflection is a mirrored `<use>` run through
`feTurbulence` + `feDisplacementMap`.

### Everyday requests

Unedited outputs from the skill's test runs. Each task hides a trap that is
easy to miss.

| Output | Request, and the trap it avoids |
|:---:|---|
| <img src="docs/showcase/gear-header.svg" width="300" height="90" alt="Navy header bar reading Lumen with a white settings gear on the right"> | **Dashboard header, gear rotating on the right.** `transform-origin: center` alone spins an SVG child around the *canvas* centre. Adding `transform-box: fill-box` turns the gear in place. |
| <img src="docs/showcase/coverage-badge.svg" alt="coverage 94% badge"> | **README coverage badge.** `width`/`height` kept at the viewBox ratio, so `<img>` gets an intrinsic size instead of a browser fallback |
| <img src="docs/showcase/multiline-badge.svg" width="220" alt="Badge with three stacked lines: custom_GH_Profile, v0.3.0 - MIT, built with claude code"> | **Three-line status badge.** SVG collapses newlines, so each line is its own positioned element |
| <img src="docs/showcase/trilingual-sign.svg" width="300" height="100" alt="Cream sign: Fresh Bakery on the left, Arabic مخبز طازج on the right, Japanese 焼きたてパン centred below"> | **Kiosk sign in English, Arabic and Japanese.** `direction="rtl"` would flip what `text-anchor="end"` means, so the Arabic is anchored without it, tagged `lang="ar"`, and set in a font stack with Arabic and CJK fallbacks |
| <img src="docs/showcase/play-pause-morph.svg" width="48" height="48" alt="Play icon that morphs into pause"> | **Play ↔ pause icon that works inside `<img>`.** SMIL morph on `d`. Every keyframe has the same command structure, so the shapes actually interpolate instead of snapping. |
| <img src="docs/showcase/repair-before.svg" width="48" height="48" alt="Broken alert icon: empty outline"> → <img src="docs/showcase/repair-after.svg" width="48" height="48" alt="Fixed alert icon: filled orange triangle with exclamation mark"> | **"This alert icon renders blank, fix it."** The input referenced an undefined gradient and reused one `id` for a gradient and a clip path. Both are silent failures, both are caught by `check_svg.py`, and both are fixed. |

The Arabic and Japanese text use the viewer's installed fonts, as all text in an
`<img>`-embedded SVG does.

## Install

**Claude Code plugin** (recommended). Run these inside Claude Code:

```
/plugin marketplace add saltless-bruh/lazysvg
/plugin install lazysvg@lazysvg
```

On Claude Code 2.1.275 or later, one line does both:
`/plugin install lazysvg --marketplace saltless-bruh/lazysvg`. The skill then
appears as `/lazysvg:svg-foundry`.

**skills CLI** works with Claude Code and other agents that read `SKILL.md`:

```bash
npx skills add saltless-bruh/lazysvg -g    # -g: for every project, not just this one
```

**Manual**, if you'd rather have the library downloaded up front:

```bash
git clone https://github.com/saltless-bruh/lazysvg.git
cd lazysvg
./install.sh                     # -> ~/.claude/skills/svg-foundry
./install.sh /some/other/path    # or anywhere else
```

With the plugin or the CLI, the **reference library downloads the first time the
skill needs it**: under 1 MB to download (3 MB unpacked), a few seconds, then
cached. Plugins keep it in the plugin's data directory, so it survives updates.
Everything else keeps it next to the skill. The download is upstream's `references/` at a pinned commit,
checked against a content hash before anything is unpacked into place, with
upstream's licence alongside. It needs `python3` and network access once; `git`
is not required. If it can't download, the skill still works from `SKILL.md`
alone and says so.

Already installed with an older `install.sh`? That copy keeps working as it is.

### Updating

None of these update on their own. Claude Code leaves auto-update off for
third-party marketplaces like this one, so pull in fixes yourself:

| Installed with | Update with |
|---|---|
| plugin | `claude plugin marketplace update lazysvg`, then `claude plugin update lazysvg@lazysvg`, then restart Claude Code |
| skills CLI | `npx skills update svg-foundry -g` |
| `install.sh` | `git pull`, move the old install aside, then `./install.sh` again |

The library rebuilds itself after an update only when the pinned upstream
commit or the cleanup steps changed. Otherwise the cached copy is kept.

### If upstream becomes unavailable

New installs download the chapters from
[Zacklinkk/svg-foundry-skill](https://github.com/Zacklinkk/svg-foundry-skill).
lazysvg doesn't control that repository and doesn't redistribute its contents.
Installs that already have the library keep working. To be able to build new
ones without it, keep your own copy of upstream at the pinned commit:

```bash
# save a verified copy now, while upstream is reachable
python3 skills/svg-foundry/scripts/setup_library.py --save-source ~/backups/svg-foundry-skill-97d3ace.tar.gz

# later, build from it instead of GitHub
LAZYSVG_SOURCE=~/backups/svg-foundry-skill-97d3ace.tar.gz python3 skills/svg-foundry/scripts/setup_library.py
```

`LAZYSVG_SOURCE` (or `--source`) also accepts an https URL of a tarball, or a
local checkout of upstream. Whatever the source, it must match the pinned
content hash, so a stale or altered copy is refused rather than used. Keep your
copy private: it contains the book text.

## What it changes

The scripts named below live in [`skills/svg-foundry/scripts/`](skills/svg-foundry/scripts/).

### The index routed to 58 of 120 chapters

22 substantive files, ~94,000 words, had nothing addressing them — including
`essentials-ch15`, the largest file in the library at ~22k words. Only ~5k of
those are *Generating SVG*, the chapter most relevant to an agent emitting SVG;
the rest are the book's six appendices (XML, stylesheets, programming concepts,
matrix algebra, fonts, arc conversion), which upstream's split left in the same
file. Also unaddressed: *Animating SVG*, *Adding Interactivity*, and nine of
the eleven real *Text Layout* chapters.
Multiline text, text anchoring and international text — three things models
reliably get wrong in SVG — were all unaddressed.

`build_index.py` generates `INDEX.md` in the library, a complete map with
real titles and word counts. Word count is the useful signal: upstream
interleaves part dividers and chapter title pages with the real chapters, and at
a few dozen words those are a wasted read. They are marked rather than hidden,
so the numbering still matches the books. A copy is published at
[docs/INDEX.md](docs/INDEX.md).

Counting carefully matters here. A naive diff suggests 62 unrouted files, but in
the `web` topic the odd-numbered files are 4 KB title pages — upstream selecting
even numbers was correct. The real gap was 22 files, and ~19k of those words are
book indexes and prefaces, which the generator marks `skip` rather than routing.

### All 118 chapter-index links were dead

The six `*-toc.md` files link to the filenames chapters had *before* packaging
renamed them — `ch05-Chapter-1.-Graphics-from-Vectors….md` where the installed
file is `web-ch05.md`. An agent following any link got a missing file.

`repair_toc_links.py` rebuilds every target from the chapter number.
Idempotent, and `--check` reports without writing.

### Stylesheet residue in six animation chapters

112 lines like `p.p1 {margin: 0.0px …; font: 18.0px Times}` and
`span.s1 {font-kerning: none}` are left over from the export that produced the
animation book's text. They aren't part of any example, but they look like CSS,
which is exactly what an agent reading an animation chapter is looking for.
`clean_chapters.py` removes them. It only matches whole lines of that exact
shape, so real CSS in code samples is never touched.

### No validation tooling

`check_svg.py` catches the ways SVG fails without raising an error:

| Check | Why it bites |
|---|---|
| unresolved `url(#…)` | the commonest generation bug — the shape renders unpainted, silently |
| duplicate `id` | `url(#x)` takes the first match, so you get the wrong gradient or clip |
| malformed XML | with the parse error's line and column |
| missing `viewBox` | the graphic will not scale with its container |
| width/height vs viewBox | only when the **ratio disagrees** and the art gets letterboxed |
| no accessible name | no `<title>` and not `aria-hidden` |
| multiline text in one run | SVG collapses newlines — two lines render as one |
| editor metadata | leftover Inkscape/Illustrator namespaces |
| filter count | more than two is expensive to composite on mobile |

Exits non-zero on real faults. `--optimize` minifies via `svgo` (through `npx`
if it is not installed globally) and reports the saving. `--json` for scripting.

That `width`/`height` row is deliberately narrow. The obvious heuristic — warn
whenever fixed dimensions sit beside a `viewBox` — is wrong: those attributes set
the *intrinsic* size, which is exactly what a README badge served through `<img>`
needs, and CSS can still override them. Only a ratio mismatch actually breaks
anything. I shipped the naive version first and an eval caught it.

### SKILL.md rewrite

- **Infers instead of interrogating.** Upstream opens by requiring
  `AskUserQuestion` for task type and output format before any SVG is written.
  That costs a round-trip on "draw me a gear icon". It now asks only when the
  answer would change the markup and context gives no hint.
- **Routing comes first**, because the library is the asset. A 40-row table of
  the chapters needed most often, then `INDEX.md` for everything else.
- **Cheat-sheet trimmed to what is actually easy to get wrong** —
  `gradientUnits` vs `patternContentUnits`, clip-versus-mask, marker
  `orient="auto-start-reverse"`, `vector-effect`, `transform-origin` on non-root
  elements — rather than restating that `<circle>` takes a centre and a radius.
- **Closes the loop**: a verification step that runs the checker before delivery.
- **Brings over upstream's later guidance** from its `97d3ace` rewrite:
  - `alt` text for SVG used through `<img>`;
  - rendering the result at its real size and saying which checks actually ran;
  - no promise of GPU acceleration;
  - plain `href` over `xlink:href`;
  - decorative graphics kept out of keyboard focus.

303 lines, against upstream's 325.

Also drops `essentials-full-text.md`, which upstream ships as a 0-byte file.

## Honest limits

I benchmarked this against upstream: three tasks, two arms, 16 machine-checked
assertions. **The pass rate was identical — 16/16 both ways, delta +0.00.**

Both arms share the same reference library and the same model, and a capable
agent routes around a weak index: the upstream arm found the multiline-text
chapter by grepping even though nothing pointed at it. What did differ was
measured behaviour — 2 of 3 upstream runs stopped to ask a clarifying question
before producing anything; 0 of 3 did here. Timing was too noisy to call, with
one arm ranging 225s to 868s across three runs.

So: this fixes real defects — dead links are dead whether or not a benchmark
notices — and removes friction. It does not make the skill measurably smarter at
SVG. If you want that claim tested properly it needs tasks the upstream index
genuinely cannot reach (RTL/CJK text, SMIL path morphing, programmatic
generation) and more than one run per cell.

## Upstream

Worth reporting there, and not fixed by this overlay since it only patches
installs: the 118 dead toc links, the 0-byte reference file and the stylesheet
residue all originate upstream.

Upstream's own `SKILL.md` still sends viewBox questions to `essentials ch03`,
which is *Using SVG in Web Pages*. Coordinates are in `essentials-ch04`, one of
the four routing errors corrected here.

## Releasing

- **Ship a change to plugin users:** bump `version` in
  `.claude-plugin/plugin.json`. `claude plugin update` compares versions, so a
  commit without a bump is invisible to installed copies.
- **Move the upstream pin:** review upstream's diff, then update `PIN` in
  `setup_library.py` and set `CONTENT_SHA256` to the output of
  `setup_library.py --print-content-hash <upstream>/references`.
- **Change a cleanup step:** bump `PIPELINE_VERSION`, so existing libraries
  rebuild once.

## Licence

Apache-2.0, matching upstream. `SKILL.md` is a derivative of upstream's; the
scripts and `INDEX.md` are original. Read [NOTICE](NOTICE) before redistributing
anything from an *installed* copy — the reference chapters are commercial book
text and are not Apache-licensed.
