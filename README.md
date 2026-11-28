# svg-foundry-plus

An overlay for [svg-foundry-skill](https://github.com/Zacklinkk/svg-foundry-skill),
an Agent Skill that puts a 120-chapter SVG reference library behind an agent.

The library is excellent. What sat on top of it had gaps: roughly half the
chapters had nothing pointing at them, every chapter-index link was dead, and a
skill advertising "optimize SVG" shipped no tooling. This repository is the
routing, the tooling, and the repairs — about 600 lines, all original.

It contains **none** of the upstream reference material. `install.sh` fetches
that at install time and transforms it in place, which is why this repo stays
small and why it redistributes nothing. See [NOTICE](NOTICE).

## Install

```bash
git clone https://github.com/saltless-bruh/lazysvg.git
cd lazysvg
./install.sh                     # -> ~/.claude/skills/svg-foundry
./install.sh /some/other/path    # or anywhere else
```

Needs `git` and `python3`. It refuses to overwrite a non-empty target.

## What it changes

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

`scripts/build_index.py` generates `references/INDEX.md`, a complete map with
real titles and word counts. Word count is the useful signal: upstream
interleaves part dividers and chapter title pages with the real chapters, and at
a few dozen words those are a wasted read. They are marked rather than hidden,
so the numbering still matches the books.

Counting carefully matters here. A naive diff suggests 62 unrouted files, but in
the `web` topic the odd-numbered files are 4 KB title pages — upstream selecting
even numbers was correct. The real gap was 22 files, and ~19k of those words are
book indexes and prefaces, which the generator marks `skip` rather than routing.

### All 118 chapter-index links were dead

The six `*-toc.md` files link to the filenames chapters had *before* packaging
renamed them — `ch05-Chapter-1.-Graphics-from-Vectors….md` where the installed
file is `web-ch05.md`. An agent following any link got a missing file.

`scripts/repair_toc_links.py` rebuilds every target from the chapter number.
Idempotent, and `--check` reports without writing.

### No validation tooling

`scripts/check_svg.py` catches the ways SVG fails without raising an error:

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

216 lines, down from 325.

Also removes `references/essentials-full-text.md`, which upstream ships as a
0-byte file.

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
installs: the 118 dead toc links and the 0-byte reference file both originate
upstream.

## Licence

Apache-2.0, matching upstream. `SKILL.md` is a derivative of upstream's; the
scripts and `INDEX.md` are original. Read [NOTICE](NOTICE) before redistributing
anything from an *installed* copy — the reference chapters are commercial book
text and are not Apache-licensed.
