# Brief: Gravis UltraSound PnP (ISA sound card)

- **Subject**: **Gravis UltraSound PnP** (GUS PnP, AMD InterWave), an **ISA** sound card. 86Box device `gus_pnp` ("Gravis UltraSound PnP", DEVICE_ISA16, DEVICE_AUDIO_IN). This complements the ISA Sound Blaster 16 as the era's other important ISA sound card, and covers the GF1/InterWave wavetable card family.
- **How to pick the board**: pin the exact Gravis UltraSound PnP PCB. Confirm the silks (Gravis, UltraSound, PnP, FCC ID) and that the photo is the PnP (InterWave) board, not the classic GUS / GUS MAX / GUS ACE. Choose the retail Gravis board, not an OEM variant, unless the OEM is better documented and is the common retail card.
- **Not this card**: Gravis UltraSound classic (rev 3.4 / 3.7), GUS MAX, GUS ACE, GUS Extreme, GUS ViperMAX, Sound Blaster 16 / AWE32, Roland MIDI cards. If needed, 86Box's `gus_pnp_new` differs from `gus_pnp` - model `gus_pnp`, not the new variant.
- **Fidelity target**: game-ready
- **Scope**: both PCB sides, ISA 16-bit edge fingers and bracket, the three audio jacks (line in / line out / mic as the board has), MIDI connector if any, InterWave, RAM sockets if populated, boot EPROM, crystal, jumpers, silk.
- **Intended use**: Computeum museum exhibit in `3d-web`. Real-world millimetres. ISA cards face the CPU; use the ISA finger and bracket numbers from `../diamond-speedstar-pro-vlb/reference/NOTES.md`. Do not reuse that card's length.
- **Downloads**: permitted into `reference/`. Record licences. No fabricated dimensions; label estimates with method.
- **Working directory**: `/Volumes/Extreme Pro/Projects/Virtual iMac/models/components/gravis-ultrasound-pnp/`
- **Logos**: Gravis / UltraSound mark as printed on the card. Try SVG.
- **Wikimedia**: User-Agent `Computeum/1.0 (https://olliemunday.co.uk)`; Commons URLs via the API; one corrected retry on a blocked site. No browser spoofing.

## Pinned board (added during gather)

- **Board**: retail Gravis UltraSound Plug & Play, PCB revision **3.0**, marked `ULTRASOUND PLUG & PLAY VERSION 3.0`; silk also reads `PCB PN. 906-0087-02`, `FCC ID HYN412-0066-AA`, `MADE IN TAIWAN`, and copyright 1995. The photo confirms AMD `AM78C201KC` InterWave, the 1 MB wavetable ROM, two empty 30-pin SIMM sockets, and no factory RAM chips: the standard PnP rather than PnP Pro. FCC filing identifies model 412-0066-AA and original equipment, filed/granted in 1995.
- **Identity photo**: `reference/trw_gus_pnp_rev3_top.jpg` (The Retro Web / Ltning; revision 3.0 label). This is the selected photo board. Retain empty SIMM sockets for base `gus_pnp`.
- **Do not merge** revision 1.0 imagery into the component layout. It is a useful family cross-check only. The available revision 1 rear photo includes an aftermarket memory adapter, not a clean stock reverse-side reference.
- **Scope status**: both sides remain in scope, but the exact revision 3 solder-side layout is not documented adequately; use only the revision 3 top photo for board identity/components. Do not infer missing backside components from rev 1/OEM/adapter images.
