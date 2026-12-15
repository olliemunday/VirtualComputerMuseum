# Source registry — resolved Sound Blaster PCI 64 / ES1370

Checked 2026-11-24. Statuses are for this corrected target. `used` means relied upon; `rejected` means examined but not accepted as target evidence; `failed` means access/search did not yield usable evidence. Downloads and retained assets are under `reference/`.

## Queries run

- Creative CT4730 SB0150 ES1370; Creative CT4730/SB0150 model searches
- CT4730 ES1373 EV1938 AudioPCI 64V; CT4730 photos/FCC
- Sound Blaster PCI64 CTE370 SBE370 Rev A retail model/FCC
- Creative Sound Blaster PCI64 ES1370 CTE370 model number
- Sound Blaster PCI512 SB0150 model number
- Creative CT4730 vs CTE370/SBE370 board identity

## Sources examined

| ID | URL / path | Source / finding | Status and reason |
|---|---|---|---|
| S01 | `brief.md` | User scope; identity correction | used; controlling target definition, no modeling |
| S02 | https://ics.uci.edu/~iharris/ics216/pci/PCI_22.pdf | PCI 2.2 specification | used; generic slot/edge geometry, not board dimensions |
| S03 | https://theretroweb.com/expansioncard/documentation/cte370-6a6dce4d91125759198608.pdf | Creative CTE370 settings sheet | used; explicitly labels “Sound Blaster PCI64 ES1370 / CTE370” and connector set |
| S04 | https://theretroweb.com/expansioncards/s/creative-sound-blaster-pci64-cte370 | The Retro Web CTE370 record | used; CTE370, SBE370 alias, ES1370, AK4531 and two-sided images; secondary catalog, caveat noted |
| S05 | https://theretroweb.com/expansioncard/image/es1370-6a6dce30ac522384353622.gif | Creative press drawing | used; supplementary layout, low-res/no explicit reuse licence |
| S06 | https://theretroweb.com/expansioncard/image/cte370-front-6a6dce4db2e6b466932221.jpg | CTE370 component-side image | used; exact board face, high-res; CC BY-SA 4.0 per source record |
| S07 | https://theretroweb.com/expansioncard/image/cte370-back-6a6dce4d926ba870955739.jpg | CTE370 solder-side image | used; exact reverse, high-res; CC BY-SA 4.0 per source record |
| S08 | https://recycledgoods.com/creative-labs-sound-blaster-pci64-es1370-ensoniq-audiopci/ | Retail photo | rejected as exact evidence; low-res/sticker obscures chip, licence unknown |
| S09 | https://commons.wikimedia.org/wiki/File:Ensoniq_ES1370.jpg | Ensoniq AudioPCI 3000 Rev B top | used, close variant only; CC BY-SA 4.0 per Commons record; not CTE370 silk |
| S10 | https://commons.wikimedia.org/wiki/File:Ensoniq_ES1370_solder_side.jpg | Ensoniq AudioPCI 3000 Rev B reverse | used, close variant only; CC BY-SA 4.0; not exact PCB |
| S11 | https://commons.wikimedia.org/wiki/File:Soundkarte_Ensoniq_AudioPCI_1370.jpg | Related Ensoniq 3/4 view | used, close variant only; CC BY-SA 3.0; supplementary bracket context |
| S12 | https://dosdays.co.uk/media/ensoniq/AudioPCI/ES1370%20Prelim%20Info.PDF | Ensoniq ES1370 preliminary specification | used; chip context only, not a board mechanical drawing |
| S13 | http://bitsavers.informatik.uni-stuttgart.de/components/ensoniq/ES1371_199710.pdf | ES1371 specification | rejected for exact geometry; later/different chip proxy |
| S14 | https://dosdays.co.uk/media/ensoniq/AudioPCI/ES1373_datasheet.pdf | ES1373 datasheet | used for variant distinction only; not target chip |
| S15 | https://theretroweb.com/chip/documentation/4531-6916c93ec4645829873032.pdf | AK4531 datasheet | used; codec context, not board layout |
| S16 | https://dtsheet.com/doc/900780/etc-ak4531a-vq | AK4531A text | rejected as exact package evidence; related codec revision |
| S17 | https://partsplanai.com/en/parts/Asahi%20Kasei%20Micro/AK4531A-VQ | AK4531A part record | rejected as exact board evidence; component record only |
| S18 | https://en.wikipedia.org/wiki/Peripheral_Component_Interconnect | PCI overview | used, generic standard cross-check only |
| S19 | https://flylib.com/books/en/4.464.1.214/1/ | Hardware Bible PCI board dimensions | used, generic secondary cross-check only |
| S20 | https://en.wikipedia.org/wiki/Ensoniq_AudioPCI | AudioPCI history | used, secondary variant context; not board proof |
| S21 | https://dosdays.co.uk/topics/audiopci.php | DOS Days AudioPCI reference | used; maps Sound Blaster AudioPCI 64V CT4730 to ES1373/EV1938; page fetch yielded no readable content, search excerpt retained |
| S22 | https://www.vogons.org/viewtopic.php?t=72180 | Vogons AudioPCI variants thread | used, qualified; associates CT4730 with EV1938/64V; direct page blocked 403, search excerpt only |
| S23 | https://www.vogons.org/viewtopic.php?t=98876 | Vogons chip overview | rejected as direct identity proof; community context only |
| S24 | https://support.creative.com/products/ProductDetails.aspx?prodID=1865&prodName=Sound+Blaster+PCI+64 | Creative support product page | used, limited; confirms product name, no board number/chip details |
| S25 | https://www.infania.net/misc/Sound%20Blaster%20Product.html | Sound Blaster model-number index | used, secondary cross-reference: PCI512 = CT4790/SB0150; PCI 64 = SBE370 |
| S26 | https://www.wbparts.com/rfq/7025-01-506-9917.html | NSN part listing | used, corroboration only; identifies SBE370 and Sound Blaster PCI 64; not technical board evidence |
| S27 | https://commons.wikimedia.org/wiki/File:Sound_Blaster_logo.svg | Generic Sound Blaster logo | rejected for PCB artwork; not exact-era/product silkscreen |
| S28 | https://commons.wikimedia.org/wiki/File:Creative_Technology_logo.svg | Generic Creative logo | rejected for exact artwork; era/lockup not established |
| S29 | https://akiba-pc.watch.impress.co.jp/hotline/980411/sbpci64.html | Contemporary 1998 Akiba review/news | used; says PCI 64 is based on Ensoniq AudioPCI, sticker hides ES1370 and board retains Ensoniq silk; strong period product/chip corroboration |
| S30 | https://commons.wikimedia.org/w/index.php?search=Sound+Blaster+PCI+64 | Commons search | rejected; no product-specific SVG located |
| S31 | https://fccid.io/ | FCC search landing page | failed/unresolved; no exact CTE370 filing identified |
| S32 | https://dosdays.co.uk/media/ensoniq/AudioPCI/ES1370%20Prelim%20Info.PDF | Duplicate ES1370 PDF | trimmed; duplicate of S12 |
| S33 | Web search | SB0150-specific queries | failed as direct evidence; no primary board evidence returned |
| S34 | Web search | CT4730-specific queries | used, discovery only; returned CT4730/64V/ES1373 references, no exact card photos |
| S35 | https://www.dosdays.co.uk/topics/audiopci.php | DOS Days retry | used as S21; fetch yielded no readable page, search excerpt usable |
| S36 | https://support.creative.com/products/ProductDetails.aspx?prodID=1865&prodName=Sound+Blaster+PCI+64 | Creative official support page retry | used as S24; no extra identifier/chip detail |
| S37 | https://theretroweb.com/expansioncards?itemsPerPage=24&chipIds%5B0%5D=3588 | Retro Web ES1373 listing | rejected as exhaustive evidence; filtered listing cannot prove absence |
| S38 | https://www.vogons.org/viewtopic.php?t=72180&start=20 | Vogons retry | failed; HTTP 403; no spoofing or repeated retry |
| S39 | https://fccid.io/ | FCC database search attempt | failed/unresolved; no target-specific filing found |
| S40 | Commons API searches: CT4730, SB0150, Sound Blaster PCI 64V | Commons | failed/no exact photo recorded; no download |
| S41 | Web search, `Creative Labs CT4730 card photo sound card ES1373 listing` | Search excerpt | used, qualified; reinforces CT4730/64V/EV1938 association, no exact board image |
| S42 | https://support.creative.com/downloads/searchdownloads.aspx?nLanguageLocale=1033&filename=ct4700 | Creative download search result | used, limited; calls CT4730 a 2-channel audio card, no physical/chip identity |
| S43 | https://pc.watch.impress.co.jp/docs/article/980331/creative.htm | Contemporary 1998 Creative release report | used, product context; confirms launch/name/features, does not assign CTxxxx |
| S44 | https://www.manualslib.com/manual/1802711/Creative-Sound-Blaster-Pci64.html | Sound Blaster PCI64 instruction leaflet transcription | used, supporting retail name and connector/function context; third-party-hosted document, copyright remains Creative |
| S45 | https://www.oemdrivers.com/sound-creative-sound-blaster-pci-64 | Driver/manual page | rejected as primary identity source; broad and internally loose naming; only manual download lead |
| S46 | https://nomoregoatsoup.wordpress.com/model-index | Model-number index | used, secondary corroboration: PCI512 SB0150; PCI 64 SBE370 |
| S47 | https://retropc.net/yasuma/V2/PC/SOUND/es1370.html | Japanese ES1370 card notes | used, qualified context; distinguishes Ensoniq AudioPCI from later Creative-branded versions; not specific retail identifier proof |

## Identity conclusion

- **Retail product:** Creative Sound Blaster PCI 64, launched 1998 (period coverage S29, S43; Creative manual S44).
- **Board identifier:** CTE370 / SBE370. Creative's own settings sheet explicitly couples CTE370 with Sound Blaster PCI64 and ES1370 (S03); S04 and S06–S07 document the board and Rev A photographs. No primary source in this search establishes a CTxxxx retail model number.
- **Chip:** Ensoniq ES1370; AKM AK4531 codec also documented (S03–S04, S29).
- **CT4730:** later Sound Blaster AudioPCI 64V, associated with ES1373/EV1938, not this ES1370 board (S14, S21–S22, S41–S42).
- **SB0150:** Sound Blaster PCI512 / CT4790, not PCI 64 (S25, S46).
- **Strength:** strong product/board/chip resolution. Exact CT retail number and an FCC filing remain unestablished; no model blocker for the CTE370 Rev A reference target.

## Access and licensing caveats

Vogons blocked direct access with HTTP 403; DOS Days page returned no readable body, but search excerpts were retained. FCC search did not identify a filing. No exact-target Commons asset was found. Wikimedia assets, where used, have their per-file CC licences; The Retro Web images are recorded as CC BY-SA 4.0 in the source page/inventory. Creative diagrams/manual are copyright reference material, not permission to redistribute. Retail seller image licence is unknown. No browser spoofing used; no downloads outside `reference/`.
