# Brief: Realtek RTL8019AS ISA Ethernet card (NE2000 PnP)

- **Subject**: one exact **ISA** Ethernet card with a **Realtek RTL8019AS** controller. 86Box device `ne2kpnp` ("Realtek RTL8019AS", DEVICE_ISA, PnP). This fills the ISA network slot that the PCI RTL8029AS card leaves open: a 486 or Pentium machine that still has ISA needs this card, not the PCI one.
- **How to pick the board**: pin **one** PCB with both-sides high-resolution photos, and prefer a card that is visibly an RTL8019AS (not a relabelled NE2000 clone). RJ-45 is preferred; BNC/AUI only if the pinned board has them. Record vendor, model, PCB revision, and year in a "Pinned board" section. Do not average several RTL8019AS cards, and do not use an RTL8029/8139 board.
- **Not this card**: Realtek RTL8029AS PCI (already modelled in `../realtek-rtl8029as/`), RTL8139 PCI, NE2000 (Novell-branded), 3Com 3C509, Intel EtherExpress.
- **Fidelity target**: game-ready
- **Scope**: both PCB sides, ISA 16-bit edge fingers and bracket, RJ-45/BNC/AUI as present, RTL8019AS, boot ROM socket if present, magnetics, crystal, jumpers/EEPROM, silk.
- **Intended use**: Computeum museum exhibit in `3d-web`. Real-world millimetres. ISA cards face the CPU; use the ISA finger and bracket numbers already established in `../diamond-speedstar-pro-vlb/reference/NOTES.md`. Do not reuse that card's length.
- **Downloads**: permitted into `reference/`. Record licences. Do not fabricate dimensions; label estimates with method.
- **Working directory**: `/Volumes/Extreme Pro/Projects/Virtual iMac/models/components/realtek-rtl8019as-pnp/`
  - `brief.md`, `inventory.md`, `sources.md`, `REPORT.md`, `review.md` here; downloads in `reference/`.
- **Wikimedia**: User-Agent `Computeum/1.0 (https://olliemunday.co.uk)`; Commons URLs via the API; one corrected retry on a blocked site. Do not spoof a browser.

## Pinned board (added during gather)

**No exact board pinned.** Vendor, model, PCB revision, year, and complete silk are unverified. The gathered evidence supports the target class only: an ISA NE2000-compatible card using the Realtek RTL8019AS; 86Box names its emulated device `ne2kpnp`. Searches did not locate both-sides high-resolution photos of one identifiable card. Do not treat another RTL8019AS board, an RTL8029AS PCI board, or a generic NE2000 card as this pinned physical board. A physical board identity remains a blocker before modeling.
