# Gather + review instructions (for the research agent)

Do not model anything. Do not edit files outside this folder. No user images are attached; every file in `reference/` was downloaded by this job.

## Order of work
1. Read `brief.md`, then inspect the **preview** images only (`reference/images/preview/`, 1400 px). Never open the full-size originals. Keep only photos of the pinned PCB; mark or move mismatches.
2. Fill gaps with web searches. Write `inventory.md`, `sources.md`, `REPORT.md`.
3. If the score is under 80 and the top gaps are searchable, do one more targeted pass, then stop after that second pass.
4. Write `review.md`. Update the score in `REPORT.md` if review changes it. Return that final number.

## Rules
- Downloads allowed into `reference/`. Record licence for every asset. Never claim images can be redistributed.
- Never fabricate dimensions or sources. Label estimates `estimated` with the method. Cross-check across two sources where possible; record conflicts.
- Wikimedia: User-Agent `Computeum/1.0 (https://olliemunday.co.uk)`. Commons URLs via API. One corrected retry on a blocked site, then record and move on. No browser spoofing, no proxies.
- Do not copy PCI/ISA geometry onto an AGP card. `../diamond-speedstar-pro-vlb/reference/NOTES.md` is an ISA/VLB card and only fixes project conventions.
- Prefer The Retro Web, FCC filings, Diamond manuals, S3 86C357 datasheet, AGP 1.0/2.0 mechanical drawings, Vogons, high-res photos.
- Try for an SVG Diamond / Stealth 3D logo. If none, say so and list attempts.
- Do not ask the user questions. Do not write `decisions.md`. Do not start a model.

## sources.md
Every source examined: URL or file, what it was, status `used` / `rejected` / `trimmed` / `failed` / `paywalled`, one-line reason, round. Also the queries run.

## inventory.md
Per item: id, category, URL/path, what it shows, quality, variant match (exact/close/different), licence, model areas covered. Dimensions table: measurement, value, unit, source id(s), verified (yes only if two sources agree).

## Scoring (0–100, game-ready)
Score each row, apply the lowest fitting cap, sum, explain each deduction in one line.

| Criterion | Max | Full marks when |
|---|---|---|
| Dimensional data | 25 | Overall dims plus key sub-dimensions cross-verified |
| Orthographic / technical drawings | 20 | Accurate dimension-consistent views |
| Reference photo coverage | 20 | All sides, 3/4 views, close-ups of every distinctive area, high-res, consistent variant |
| Detail & small-feature evidence | 10 | Fasteners, seams, ports, badges, silk, underside; SVG logos where the card has them |
| Materials, colours & textures | 10 | Materials/finishes, colour if known, texture refs |
| Mechanical / articulation | 5 | Full marks if nothing moves (a card does not articulate: N/A, give 5) |
| Source reliability & variant match | 10 | Authoritative sources, exact variant, conflicts resolved |

Caps: no dimensions at all → max 40; no orthographic/technical drawings AND fewer than 4 distinct-angle photos → max 35; variant unclear or mismatched → max 60; scope has areas with zero evidence → max 70.

Bands: 0–29 Not feasible · 30–49 Rough blockout only · 50–69 Workable with assumptions · 70–84 Good, minor gaps · 85–100 High confidence.

## REPORT.md
```
# 3D Gather Report: <subject>
Target fidelity | Scope | Intended use | Date (2026-11-24) | Round N

## Confidence: NN/100 — <band>
2–3 sentence verdict

### Score breakdown
| Criterion | Score | Max | Reason |
...

## What we have
## What's missing   (ranked by impact)
## How to raise the score
## Conflicts & caveats
## Source list
```

## review.md
Findings with id, severity (blocker/major/minor), what conflicts, sources involved, options, recommended option. Check: dimension consistency, variant consistency, drawing/photo agreement, scope coverage, licence, unverified or estimated values the model will depend on.
