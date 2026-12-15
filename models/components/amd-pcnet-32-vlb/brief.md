# Brief: AMD PCnet-32 (Am79C965A) VLB Ethernet card

- **Subject**: an Ethernet card with the **AMD Am79C965A PCnet-32** controller on the **VLB** bus. 86Box device `pcnetvlb` ("AMD PCnet-32", DEVICE_VLB). This is the only VLB network card 86Box offers, and VLB is the third bus in the builder (the ASUS PVI-486SP3's ISA1/VLB slot), so it completes networking coverage: PCI (RTL8029AS), ISA (RTL8019AS), VLB (this card).
- **How to pick the board**: pin **one** VLB card with an Am79C965A PCnet-32 chip. Candidates include the AMD PCnet-32 reference card, and OEM cards from the VLB era (Compex, Allied Telesis, D-Link, Racore, etc.). Prefer both-sides high-resolution photos and a real VLB edge (VLB fingers with the key notch plus the ISA 8-bit tab, as on `../diamond-speedstar-pro-vlb/`). Do not use PCI or ISA-only PCnet boards. Record vendor, model, PCB revision, year.
- **Not this card**: Am79C970/971/973 (PCI PCnet), Am79C961/961A (ISA16 PCnet-ISA+), Am79C960 ISA-only boards, DEC Tulip, 3Com 3C59x.
- **Fidelity target**: game-ready
- **Scope**: both PCB sides, VLB edge (VLB tab + ISA 8-bit tab + notch), ISA bracket, RJ-45/BNC/AUI as present, Am79C965A, boot ROM socket if present, crystal, magnetics, jumpers, silk.
- **Intended use**: Computeum museum exhibit in `3d-web`. ISA/VLB finger and bracket numbers are established in `../diamond-speedstar-pro-vlb/reference/NOTES.md` (VLB key notch, VLB tab, ISA A/B fingers). Use those, but take the card's own length and component layout from its own photos.
- **Downloads**: permitted into `reference/`. Record licences. No fabricated dimensions; label estimates with method.
- **Working directory**: `/Volumes/Extreme Pro/Projects/Virtual iMac/models/components/amd-pcnet-32-vlb/`
- **Wikimedia**: User-Agent `Computeum/1.0 (https://olliemunday.co.uk)`; Commons URLs via the API; one corrected retry on a blocked site. No browser spoofing.

## Pinned board (added during gather)
- **Vendor/model:** CNET Technology, Inc. CN10EBT/VL (UTP & BNC), as catalogued by The Retro Web.
- **Controller correction:** this VLB model is catalogued with **AMD Am79C965 PCnet-32**, not Am79C960. AMD identifies Am79C960 as PCnet-ISA. The task's target names `pcnetvlb` and Am79C960, but the VLB silicon/documentation evidence points to Am79C965; do not depict an Am79C960 chip marking on this card.
- **PCB revision/year/silk:** not verifiable from available evidence. The Micro House layout reproduces labels N1415/N1415A, CN1/CN2 and LEDS1&2, but is not a photograph and does not establish PCB revision or year. The Retro Web lists a 1999 reference/manual date, not a manufacturing year.
- **Pin confidence:** provisional model choice only; the requested high-resolution photographs of both sides were not found. Do not treat this as a fully photo-verified exact physical specimen.
