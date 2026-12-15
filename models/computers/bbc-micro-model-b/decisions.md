# Decisions (user answers 2026-11-21 + defaults)
- B1 Ports: model rear plate (UHF out, video BNC, RGB, RS423, cassette, analogue-in D15, Econet hole, 2 vent slots) PLUS underside recessed strip under front lip (Tube, 1MHz bus, user port, printer, disc drive) as dark labelled strip. Mains inlet position undocumented: estimate, flag.
- B2 Drive: Cumana flat dual. Form traced from ch_cumana_flat_dual_drive.jpg (I09); size 320 W x 51 H x 312 L mm (S09, single source). AND01 is a different design (BBC microcomputer 100 label); not used. Mislabelled items: ca_bbc_b_dual_drives_6502_copro.jpg shows boxed machine and manuals (no drive); I20/Cumana Floppy Disk System photos are the disk interface board, not a drive.
- M1 Width: W 415, D 345, H 73 incl feet (service manual; ±5 mm band on width). Round 1 W/D table superseded (was swapped).
- M2 Height/wedge: rear 73 mm; front height estimated from service-manual drawings (S35) and left photos, flag ±8 mm. Remove S36 key plane ~79 mm (impossible). Re-measure a real machine later.
- M3 Variant: early Type 1 (Futaba) Model B, BBC fascia "British Broadcasting Corporation / Microcomputer System" + owl; no Acorn logo on front, Acorn only as text on rear plate. Drop issue 7 and Acorn badge. brief.md typo: function keys red, other keys black.
- M4 Licence (default, user may object): hand-painted/baked textures; photos only for measurement and colour sampling (CC0/PD only for colour). CC BY-SA, copyright and Science Museum (BY-NC-SA) photos not projected into textures. Owl and legends re-traced as vector. Create credits.txt with per-source author/licence, MIT notice for dbhq key data (Dominic Beesley), reference-only list, trademark disclaimer (BBC, Acorn, Cumana).
- Minor defaults: 7 vent slots; ribbed left block = plain ribbed block; 4 feet (height 5 mm estimate); keycap widths from photos, key centres from CSV (74 keys, 6 rows, pitch 19.05); base colour lid #c7b094 estimate, f-keys #c02c24, black keys #100e0f.

## Removed material (Condense pass)
Originals extracted then deleted (text verified in reference/extracted/): acorn_service_manual_oct85_sec2_modelBplus.pdf -> S27_service_manual_sec2_modelBplus.md (relevant pages only); cumana_dual_drive_datasheet_microuser_1985-05.pdf -> S09_cumana_dual_drive_datasheet.md plus images/cumana_datasheet_p1_dual_drive_photo.png; logos/domesday86_Acorn-BBC-Owl-Logo-PDF.pdf (SVG conversion kept). S35 page PNGs moved to images/ with descriptive names.
Deleted from reference/images/:
- wc_Bumble_Bee_BBC_Micro_Model_B_-_Flickr_-_Delmonti.jpg, wc_Computer_Section_6_-_Retrosystems_2010.jpg: 0-byte failed downloads.
- wc_UMI_2B_sequencer_..._(1984-85)_...jpg (4608 px) and wc_UMI_2B_sequencer_interface_1984-85_...jpg (1920 px): context-only museum shot, no usable side or detail; duplicate pair.
- wc_Cumana_Floppy_Disk_System_(front|front-1|front-2|front-3|back|open).jpg: disk interface board, not a drive (B2, mislabelled).
- wc_Acorn_AND01_100K_Floppy_Disc_Drive_(front|back|right).jpg, wc_Acorn_AND01_Floppy_Disc_Drive_with_top_cover_removed.jpg: different design, single drive, not used (B2).
- ca_bbc_b_dual_drives_6502_copro.jpg: shows boxed machine and manuals, no drive (B2).
- ch_bbc_micro_badges.jpg: promo badge scan, not the case badge.
- wc_BBC_Micro_owl.jpg: 172x52, too small, superseded by the fascia crops and owl SVG.
- wc_BBC_Micro_SMK_keyboard_--_switches_and_keycap.jpg: Type 2+ SMK, wrong variant (M3).
- wc_BBC_Micro_Type_1_--_Acorn_branding.jpg: bare PCB corner, not a case badge (M3).
- ca_bbc_iss4.jpg, ca_bbc_iss7.jpg: PCB photos, issue 7 dropped (M3).
- wc_Acorn_BBC_B_microcomputer_-_keyboard_(cropped).jpg: derived crop of the kept full image.
- wc_KBD_BBCMicro.jpg: modified yellowed machine, lowercase fascia text, wrong variant.
- wc_BBC_Micro_Type_1_--_connectors.jpg, wc_BBC_Micro_Type_1_--_speaker.jpg: interior only, out of scope (exterior only).
- wc_Beeb_30_BBC_Micro_and_BBC_Master_Compact.jpg: far-field exhibition shot with a Master Compact.
- wc_Atari-600xl-and-bbc-model-b.jpg: Atari in frame, partial machine, adds nothing over kept views.
Superseded values (dropped from inventory.md and sources.md): round 1 W/D table (410 depth / 345 width, swapped); round 3 key plane ~79 mm (S36, impossible); round 3 width 400/425 conflict table; S01 "H x D x W" and S02 "L410 W345" labels.
Kept despite possible doubt: wc_BBC_Micro_Left_Modified.jpg and left.jpeg (different 3/4 angles, only profile evidence), wc_Acorn_BBC_Model_B_with_peripherals (flat peripheral boxes beside machine), wc_BBC_Micro_Type_1_--_LEDs.jpg (LED detail).
Resolved by this pass: mains is a fixed lead at the right end of the rear (wc_BBC_Micro_rear.jpeg); recorded in model-brief.md as an estimate.
- user_cumana_rear_ref.webp: user-supplied photo of Cumana dual drive rear (2026-11-21). Licence: user-supplied, reference only (measurement/layout, no photo pixels in textures).
