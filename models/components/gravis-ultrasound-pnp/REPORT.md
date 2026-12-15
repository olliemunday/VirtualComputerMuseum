# 3D Gather Report: Gravis UltraSound PnP (ISA sound card)
Target fidelity: game-ready | Scope: both PCB sides, ISA16 fingers/bracket, connectors, major components and silk | Intended use: Computeum museum exhibit in `3d-web` | Date: 2026-11-24 | Round 2

## Confidence: 35/100 — Rough blockout only

The exact target is pinned to a retail Gravis UltraSound Plug & Play PCB revision 3.0, marked `ULTRASOUND PLUG & PLAY VERSION 3.0`, with FCC ID HYN412-0066-AA and 1995 silk. A high-resolution near-orthographic component-side photo gives strong evidence for the visible board, connectors, ISA edge, major chips and markings; the exact rev-3 solder side and independently verified dimensions remain unavailable. One targeted second pass searched revision-3 backside photos, FCC material, Vogons and Commons without closing those gaps.

### Score breakdown

| Criterion | Score | Max | Reason |
|---|---:|---:|---|
| Dimensional data | 7 | 25 | TRW reports 209 × 107 mm, but there is no independent corroboration, mechanical drawing, thickness, hole spacing or height data. |
| Orthographic / technical drawings | 3 | 20 | No dimensioned drawing; the exact top photo is near orthographic but does not substitute for a drawing. |
| Reference photo coverage | 13 | 20 | Exact rev-3 top is excellent; exact rev-3 back, true side/depth and underside connector/bracket views are missing. |
| Detail & small-feature evidence | 8 | 10 | Top-side chips, sockets, jacks, headers, crystals, jumpers and silk are readable; underside and some depth details are unverified. |
| Materials, colours & textures | 8 | 10 | Red PCB, plated gold fingers, black connectors, metal bracket and component finishes are well supported visually. |
| Mechanical / articulation | 5 | 5 | Fixed ISA card; articulation is N/A. |
| Source reliability & variant match | 8 | 10 | Exact revision and base-PnP population are well pinned; some family sources are secondary and dimensions are unresolved. |
| **Uncapped subtotal** | **52** | **100** | |

**Caps applied:** no dimensioned drawing and fewer than four distinct-angle photos of the exact pinned rev-3 board cap the score at **35**. The scope also includes the solder side with zero exact-revision evidence (cap **70**), but the 35 cap is lower. A reported overall size exists, so the no-dimensions cap does not apply; the variant is clear, so the variant cap does not apply. **Final score: 35/100.**

## What we have

- Exact retail revision: **PCB rev 3.0**, 1995, `PCB PN. 906-0087-02`, FCC ID `HYN412-0066-AA`, `MADE IN TAIWAN`, silk `ULTRASOUND PLUG & PLAY VERSION 3.0`.
- Exact top-side photo at `reference/trw_gus_pnp_rev3_top.jpg`: 2000 px wide, near orthographic, with AMD AM78C201KC InterWave, wavetable ROM, two empty SIMM sockets, IDE, CD/audio headers, three 3.5 mm audio jacks, DA-15 game/MIDI connector, ISA16 fingers and bracket.
- Family cross-checks: rev 1.0 and Pro photos, Gravis PnP manual, AMD InterWave datasheet, FCC grant, The Retro Web, DOS Days, retronn, Vogons and archive references.
- Base PnP choice is supported by the empty rev-3 SIMM sockets and absence of the Pro's factory onboard RAM population. The Pro distinction is recorded explicitly.
- Project ISA edge/bracket convention is available from the adjacent Diamond reference; its card length/layout was not copied.
- `reference/advanced_gravis_logo.svg` was downloaded as an attempted logo asset but rejected for late-1990s era mismatch.

## What's missing

1. Clean, straight-on, high-resolution solder-side photo or scan of the exact **rev 3.0** retail board.
2. Independent overall dimensions and mechanical measurements: PCB thickness, bracket, mounting-hole spacing, connector depth and component heights.
3. Dimensioned orthographic/mechanical drawing and true side/depth photos.
4. Era-matched SVG or close-up source for the 1995 `ULTRASOUND PLUG & PLAY` / Gravis silk mark.

## How to raise the score

- Obtain a clean rev-3.0 board and photograph both sides with a scale and straight-on camera: likely +10–15, resolving R-01.
- Measure the physical card or locate a dimensioned manufacturer/FCC mechanical exhibit: likely +8–12, resolving R-02.
- Capture bracket and connector side/depth close-ups: likely +3–5.
- Trace the exact visible 1995 silk from I01 only if close-up text/decal fidelity is required; no suitable SVG was found after Commons, WorldVectorLogo, TheAlmightyGuru and category searches.

## Conflicts & caveats

- The Retro Web uses one family record for standard PnP and PnP Pro, and the FCC ID is shared. Use the pinned rev-3 photo and empty sockets for base `gus_pnp`; do not copy populated RAM from rev-1 Pro photos.
- The reported 209 × 107 mm dimensions are not independently verified and orientation labels are ambiguous. They are recorded as reported, not presented as measured truth.
- The only downloaded exact backside-like image is rev 1.0 with an aftermarket memory adapter and is rejected for layout transfer.
- Datasheet/manual downloads are retained for research; redistribution permissions are not established. TRW photos have CC BY-SA 4.0 attribution data on the source page. Commons logo has a public-domain text/logo claim with trademark caveat.
- A requested exact-era SVG mark was not found. The later Advanced Gravis SVG is retained only as an attempted asset and is not recommended for the model.

## Source list

See [`sources.md`](sources.md) for the complete registry, query log, statuses, download/licence notes and the targeted second-pass result. See [`inventory.md`](inventory.md) for per-item modelling coverage and the dimensions table. See [`review.md`](review.md) for findings R-01 through R-07.
