# Sources examined

Subject pin: Diamond Multimedia Stealth64 Video 2001, PCI, S3 Trio64V+ (86C765), FCC ID FTUPCI765TV, 86Box ROM `stealth64v_2001_pci` = "Stealth64 Video 2001 Vers. 1.06" dated 03/14/96. Not Stealth64 Video VRAM, Stealth 3D 2000, Stealth64 Graphics 2001, Stealth64 Video 2120, or a VLB Stealth64.

## Queries

Round 1:
- Diamond Stealth64 Video 2001 PCI S3 Trio64V+ PCB photos
- FTUPCI765TV FCC ID Diamond Stealth64
- S3 Trio64V+ 86C765 datasheet package outline PQFP height
- PCI card mechanical dimensions bracket height PCB length PCI 2.1 specification mm
- 86box stealth64v_2001_pci Diamond Stealth64 Video 2001 BIOS version memory
- site:commons.wikimedia.org Diamond Stealth64 Video 2001
- vgamuseum diamond stealth64 video trio64vp PCB rev
- PCI Local Bus Specification revision 2.2 figure 5-1 add-in card dimensions
- Diamond Multimedia logo SVG stealth64 wordmark wikimedia
- Diamond Stealth64 Video 2001 PCB revision 2210 2303 part number
- "Stealth64 Video 2001" "2210" OR "23030093" OR "PCB" "REV" Diamond
- "PCI raw card" "106.68" OR "4.200" bracket specification
- Diamond Stealth 64 Video 2001 manual PDF site:archive.org

Round 2 (targeted; web search quota was exhausted, so only direct fetches):
- Commons API: File:S3 Graphics logo old.svg
- DOS Days stealth64 video 2001 page (curl)
- Wayback Diamond Stealth64 Video 2001 online user's guide index and card-layout page
- Samsung KM416C254 PDF (datasheetcatalog host did not resolve)
- Assmann HD-15 PDF (404)
- archive.org search for KM416C254 datasheet (empty)
- bitsavers PCI 2.1 PDF HEAD/GET (403 in webfetch; the same file had already been saved from archive.org in round 1)

## Registry

| id | URL or file | what it was | status | reason | round |
|---|---|---|---|---|---|
| trw-page | https://theretroweb.com/expansioncards/s/diamond-stealth-64-video-2001-pci | TRW card 6849: FCC ID, chips, ports, 12 images, docs | used | Primary photo and identity index. Audio-chip list does not match the photographed base card. | 1 |
| trw-yargoro-f | reference/images/yargoro-front.jpg | Component side, 4x IBM 256Kx16, BIOS sticker V1.03, FCC FTUPCI765TV | used | Exact product, fab 22030093-004 (see back). 2 MB soldered. | 1 |
| trw-yargoro-b | reference/images/yargoro-back.jpg | Solder side, etch FAB# 22030093-004, 94V-0 | used | Fab number. | 1 |
| trw-douglar-f | reference/images/douglar-rev004-front.jpg | Component side, 4x IBM 256Kx16, Rev G sticker, no BIOS sticker | used | Same silk family, fab -004. TRW caption "PCB rev 004". | 1 |
| trw-douglar-b | reference/images/douglar-rev004-back.jpg | Solder side FAB# 22030093-004 | used | Confirms fab -004. | 1 |
| trw-oerg-f | reference/images/oerg866-rev003-front.jpg | Component side, BIOS sticker V1.06, 2x SEC KM416C254BJ + 2 empty SOJ sockets | used | Only photo with the 86Box BIOS version. Fab -003. | 1 |
| trw-oerg-b | reference/images/oerg866-rev003-back.jpg | Solder side FAB# 22030093-003 | used | Pins the BIOS 1.06 board. | 1 |
| trw-vga-f | reference/images/vgamuseum-front.jpg | Studio component side, V1.03, 1 MB + sockets, most orthogonal | used | Scale photo. Fab -002, so close not exact. | 1 |
| trw-vga-b | reference/images/vgamuseum-back.jpg | Solder side FAB# 22030093-002, assembled in Hong Kong | used | Third fab revision. | 1 |
| trw-vga-side | reference/images/vgamuseum-side.jpg | 3/4 with MVP 1100 daughterboard, bracket, DE-15, 3.5 mm jack | used | Only side view. Daughterboard is out of scope. | 1 |
| trw-vga-mvp | reference/images/vgamuseum-mvp.jpg | Same card with MVP 1100 fitted | trimmed | Shows the optional decoder, not the base card to model. | 1 |
| trw-mvp-only | TRW image 11 diamond-mvp-1100 | MVP 1100 decoder alone | rejected | Different board. Not downloaded. | 1 |
| trw-svg | reference/images/microhouse-layout.svg | Micro House / th99 layout, code V2092 | used | Connector names only. Not to scale (canvas 76.45 x 61.40 mm). | 1 |
| trw-jumper | reference/extracted/mtl-jumper-manual.pdf | Micro House one-page jumper sheet | used | Same drawing as the SVG. DRAM amount "unidentified". Mislabels the card as a capture card. | 1 |
| s3-ds | reference/extracted/trio64vplus-datasheet.pdf | S3 DB018-A Trio64V+ datasheet, July 1995, 320 pp. | used | PQFP-208 figure 2-1 and 1/2 MB DRAM table 7-1. | 1 |
| s3-fig | reference/images/s3-pqfp-p15-015.png | Render of datasheet p.15, figure 2-1 | used | Package outline. | 1 |
| s3-ov | reference/extracted/trio64vplus-overview.pdf | S3 PO022-D product overview, Feb 1996 | used | Confirms 208-pin PQFP, 1/2/4 MB, PCI 2.0. No mechanical drawing. | 1 |
| pci21 | reference/extracted/pci-local-bus-spec-2.1.pdf | PCI Local Bus Specification rev 2.1, 1 June 1995, from archive.org os-dev-manuals | used | Chapter 5 mechanical. Cited instead of the SpeedStar ISA/VLB notes. | 1 |
| pci-figs | reference/images/pci21-fig5-*.png | Renders of figures 5-1, 5-8, 5-12, 5-24, 5-30 | used | Dimensioned standard drawings. | 1 |
| pci22-bitsavers | https://bitsavers.org/pdf/pciSIG/PCI_Local_Bus_Specification_2.2_199812.pdf | PCI 2.2 | rejected | Not fetched. 2.1 is the era of this card (DOS Days says PCI v2.1). Do not re-fetch unless a 2.1/2.2 conflict must be checked. | 1 |
| wiki-pci | https://en.wikipedia.org/wiki/Peripheral_Component_Interconnect | Physical-dimensions table and key positions | used | Secondary. Key figure 104.41 mm disagrees slightly with spec fig 5-1 (104.47) and uses a different datum from fig 5-8 (106.25 from the outside of the bracket). | 1 |
| fccid | https://fccid.io/FTUPCI765TV | Grant 1996-06-05, model PCI765TV, Class II permissive change, no exhibits | used | Identity only. No internal photos in the digitized record. | 1 |
| fcc-report | https://fcc.report/FCC-ID/FTUPCI765TV | Mirror of the grant | rejected | Same grant, no photos. Not fetched in full. | 1 |
| dosdays | https://dosdays.co.uk/topics/Manufacturers/diamond/diamond_stealth64_video2001.php | Series page | used | 2121XL = 1 MB expandable, 2201XL = 2 MB; "identical aside from the onboard memory"; FCC FTUPCI765TV; PCI v2.1. First webfetch returned empty; curl succeeded in round 2. | 2 |
| stason | https://stason.org/TULARC/pc/graphics-cards/C-D/DIAMOND-MULTIMEDIA-XVGA-STEALTH-64-VIDEO-2001-SERI.html | TULARC jumper page | used | Same Micro House sheet. DRAM unidentified. | 1 |
| rom | external-sources/86boxroms/video/s3/Diamond Stealth64 Video 2001 (S3 Trio64V+ PCI).bin | 32 KB BIOS | used | String "Stealth64 Video 2001 Vers. 1.06 (c) Diamond Multimedia Systems, Inc." and "03/14/96" and "S3 Incorporated. Trio64V+". 86Box flags BIOS_LIMIT_MAX_MEMORY 2 MB. | 1 |
| 86box-src | external-sources/86Box/src/video/vid_s3.c | Device entry stealth64v_2001_pci | used | Confirms ROM filename and 2 MB cap. | 1 |
| commons-pci-cat | https://commons.wikimedia.org/wiki/Category:Diamond_Multimedia_PCI_video_cards | Category | rejected | No Stealth64 Video 2001 file. Nearby files are ViRGE, Vision968, or other Diamond cards. | 1 |
| commons-vlb | https://commons.wikimedia.org/wiki/File:Dstealth64video.jpg | Commons file | rejected | Category text says VLB. Not this PCI card. Not downloaded. | 1 |
| commons-vision968 | File:S3 Vision968 (Diamond Multimedia Stealth 64 Video).jpg | Vision968 card | rejected | Wrong chip. Not downloaded. | 1 |
| logo-diamond | reference/logos/diamond-multimedia-logo.svg | Commons File:Diamond_Multimedia_logo.svg, uploaded 2010 | used | Corporate wordmark. Not the 1995 card silk. PD-textlogo, trademarked. | 1 |
| logo-s3 | reference/logos/s3-graphics-logo-old.svg | Commons File:S3_Graphics_logo_old.svg | used | S3 mark used 1989 to mid-1990s, matching the chip print. PD-textlogo, trademarked. | 2 |
| logo-stealth | Wikimedia, Brandsoftheworld, Vectorseek (search hits only) | Stealth64 Video badge | failed | No SVG of the card's "STEALTH64 VIDEO 2001" silk or BIOS sticker. Brandsoftheworld and Vectorseek were search hits only; pages not fetched. | 1 |
| ebay-pn | search snippets for 23030093-203 / -209 / -303 and "v:1.06, rev p" | Retail assembly numbers | trimmed | Pages not opened (search quota). Do not treat the rev-P / 1.06 pairing as verified. | 1 |
| wayback-guide | http://web.archive.org/web/19990203201002/http://www.diamondmm.com/products/manuals/stealth64vid-2001/ | Diamond online user's guide, 1998-99 capture | used | Confirms the series name and that a card-layout page existed. | 2 |
| wayback-index | http://web.archive.org/web/19990223221332/http://www.diamondmm.com/products/manuals/stealth64vid-2001/onlngdindex.html | Guide index: 2121, 2201, card layout, DB-15, DRAM, LPB | used | Names the retail pages. No dimensions in the index text. | 2 |
| wayback-layout | onlngdStealth64_Video_2001_Card_Layout.html | Clickable layout GIF onlngd00000001.gif | failed | HTML fetched. GIF download returned 404. CDX API returned no rows. Needs a manual download. | 2 |
| wayback-2121 | onlngd2201.html (mis-titled in the capture as Stealth64 Video 2121, "1MB DRAM") | Retail 1 MB page | trimmed | Image was a 6x16 spacer. Text only says 1 MB DRAM. | 2 |
| wayback-dram | onlngdDRAM_Memory_Chips.html | DRAM blurb | used | "maximum of 2MB of memory." No package drawing. | 2 |
| recycled | https://recycledgoods.com/diamond-stealth-64-video-multimedia-feature-mpeg-connectio | Listing, BIOS V1.03 | rejected | No extra mechanical data. Page not fetched in full. | 1 |
| vgamuseum-ru | TRW credits vgamuseum.ru for the studio set | Original host of the -002 photos | trimmed | TRW already hosts the files. Do not re-fetch. | 1 |
| old-vgamuseum-pdf | http://old.vgamuseum.info/images/stories/doc/s3/86c765_trio64vplus.pdf | Same Trio64V+ datasheet | rejected | TRW copy used instead. | 1 |
| speedstar-notes | ../diamond-speedstar-pro-vlb/reference/NOTES.md | Project seating note | used | PCI cards face the opposite way from ISA cards. Outline numbers in that file are VLB/ISA and were not copied. | 1 |
