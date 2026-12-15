# 3D Gather Report: Creative Sound Blaster 16 CT1740

Target fidelity: game-ready | Scope: card in an open case (both PCB sides, ISA fingers, bracket, jacks, game port, major ICs, crystal, jumpers, empty Wave Blaster header, identifying silk) | Intended use: Computeum museum exhibit, real-world millimetres | Date: 2026-11-24 | Round 2

## Confidence: 65/100 — Workable with assumptions

(previous: 65 after round 1 estimates, change: 0. Round 2 added Yamaha and DA-15 drawings and confirmed no published card length. Review did not change the score: the 7 mm length conflict is still unresolved.)

A game-ready card can be built. Silk, both PCB sides, the bracket, and the big chips are photographed on real CT1740 boards, and the ISA fingers and bracket should be taken from the numbers already used in this repo. Overall length is only an estimate from two photos, and those estimates disagree by 7 mm. There is no Creative drawing of the board. Expect to trace placement off the photos and to leave QFP outlines and jack bodies slightly generic.

### Score breakdown

| Criterion | Score | Max | Reason |
|---|---|---|---|
| Dimensional data | 16 | 25 | ISA pitch is cross-checked. Bracket and finger offsets are cited from the repo notes, not re-measured. Yamaha and DA-15 outlines are drawn. Card length and height are photo estimates and do not agree. |
| Orthographic / technical drawings | 8 | 20 | TH99 is a jumper diagram, not a scale view. Chip and DA-15 drawings exist. No dimensioned card outline. |
| Reference photo coverage | 16 | 20 | High-res both sides, several revisions, a bracket 3/4. No calibrated edge-on side, no jack macro. |
| Detail & small-feature evidence | 7 | 10 | Silk, jumpers, and era SVGs are in hand. QFP pin counts and the volume-wheel part are not. |
| Materials, colours & textures | 6 | 10 | Green mask, gold fingers, black jacks, bright bracket are visible. No paint code. |
| Mechanical / articulation | 5 | 5 | N/A. A card does not articulate. The volume wheel is a fixed thumbwheel, not a modelled mechanism. |
| Source reliability & variant match | 7 | 10 | Main photos are CT1740. FCC sticker on one board says CT1730; two fab numbers; mixer suffix disagrees with one write-up. |
| **Total** | **65** | **100** | |

Caps: none applied. Dimensions exist (so not the 40 cap). A technical diagram plus more than four angles exist (so not the 35 cap). The variant is identified as CT1740; the CT1730 sticker is a conflict, not an unknown board (60 cap not applied). Every scoped area has at least one photo (70 cap not applied).

## What we have

- **Identity.** Non-PnP CT1740, FCC ID IBACT-SB16, Panasonic CD header (not IDE), YMF262-M, CT1741, CT1745A on the photographed boards, CT1746B, Wave Blaster 2×13, gold jacks, DA-15, volume wheel. Empty ASP socket is the common photographed non-ASP card. Soldered CT1748A is the ASP retail of the same silk.
- **Photos.** yargoro front/back (049251, fab CT409F), Commons and DOS Days overheads (059334), bracket 3/4, soldered-ASP example, second solder side (fab CT413L, sticker CT1740), ASP box for the logo.
- **ISA.** Finger pitch 2.54 mm, tab depth 7.62 mm, bracket inner face to A1 26.0 mm, to tab end 23.6 mm, bracket 0.7 × 18.4 × 120 mm, from `../diamond-speedstar-pro-vlb/reference/NOTES.md`. Do not copy that card's length or part placement.
- **Chip outlines.** YMF262-M and YAC512-M from Yamaha drawings. TEA2025B is a PowerDIP-16, body about 20 × 8.5 mm. DA-15 shell 39.1 × 12.6 mm.
- **Logos.** Era SVG of the Sound Blaster badge and the CREATIVE wordmark. Trademarked. The badge is on the box, not printed as that artwork on the PCB.

## What's missing (ranked by impact)

1. A published or scanned CT1740 length. The two photo estimates are 202 mm and 209 mm to the bracket inner face. Placement of every part shifts if the wrong one is used.
2. A flat, both-sides scan of one board (same fab) so component positions can be traced at finger pitch without perspective.
3. An edge-on or side photo for jack stick-out, wheel, crystal can, and electrolytic heights.
4. Package drawings for CT1745A, CT1746B, and the CT1741 PLCC (looks like a 44-pin PLCC; pins not counted).
5. The 3.5 mm jack part number and the volume-wheel body. Bracket hole positions are only in the oblique photo.
6. Creative operation manual (DOS Days lists it missing) and any FCC internal photos (1992 grant, none online).

## How to raise the score

1. Measure one physical CT1740: left edge to bracket inner face, top to finger bottom, thickness. That is the highest-gain item. Estimated +8, projected ~73, if it also settles the 202 vs 209 conflict.
2. Flatbed scan of both sides of that same card, with a ruler. Estimated +6 on drawings/placement.
3. One side photo of the bracket and jacks, in focus. Estimated +3.
4. Datasheets for the Creative QFPs and the PLCC socket. Estimated +2. Still under 80 without a real measurement or a scan.

## Conflicts & caveats

- Card length: 202 mm from the Commons photo vs 209 mm from DOS Days `ct1740_1.jpg`. Method in `reference/extracted/measurements.md`. Neither is verified. Prefer 209 mm only as a working estimate because that photo's height (106 mm) matches the generic 4.2 in ISA height; say so in the model notes. Do not call it a specification.
- YMF262-M: Yamaha drawing 16.0 × 8.5 × 2.1 typ. Two distributor listings say 15.5 × 8.4, seated height 2.5. Use the drawing.
- yargoro solder side is silkscreened CT1740 rev 049251 but the FCC sticker says MODEL No. CT1730, fab CT409F. Another card (fab CT413L) has a sticker that says CT1740. TH99 treats CT1730 and CT1740 as one layout. Model the CT1740 silk.
- DOS Days text says rev 49251 has a CT1745 mixer. The 049251 photograph shows CT1745A. Trust the photograph.
- ASP socket empty vs CT1748A soldered are both real CT1740s. Empty socket is the common photographed non-ASP board.
- TH99 diagram is not to scale.
- Vogons wiki underside file was not retrieved (guessed URL 404). qsl.net CT1740 spec page 404. ST TEA2025 PDF fetch timed out; body size is from the published extract of that datasheet, not a local file.
- Images and SVGs are reference only. Do not redistribute them. Creative marks are trademarks.

## Source list

The Retro Web CT1740 page and yargoro photos; TH99 PDF; Wikimedia Commons SB16 CT1740.JPG and the two logo SVGs; DOS Days CT1740 page and the photos listed in `inventory.md`; retronn gallery; FCC ID IBACT-SB16; Yamaha YMF262 (1991.10) and YAC512 drawings; JAE DA-15 drawing SJ103075; ST TEA2025 datasheet extract; repo ISA notes. Full registry: `sources.md`.
