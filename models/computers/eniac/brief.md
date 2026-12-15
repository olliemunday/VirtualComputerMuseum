# Brief: ENIAC standard panel run ("main cabinet")

- **Subject:** ENIAC, Moore School 1946 configuration. The 40 standing panels (2 ft wide each) in 3 rack-unit runs around a U (see reference/drawings/px-3-202.pdf, px-1-302a.pdf). Panel order per PX-1-302a.
- **Variant:** 1946 Moore School. Not Aberdeen (core memory cabinet is a later addition).
- **Fidelity target:** game-ready (real-time, `3d-web` three.js scene).
- **Scope:** exterior: front, back, sides, top. Rear housing doors and tube racks visible from the rear. Not included: interior chassis wiring, portable function tables, IBM reader/punch, power supply and condenser cabinets.
- **Intended use:** real-time exhibit in `3d-web` (GLB, baked PBR textures, real holes, no coplanar faces; see project memory "3D model quality bar").
- **Modelling tool:** Blender via Blender MCP.
- **Downloads:** permitted (user approved 2026-11-21). Local state lives in `reference/` (drawings/, photos/), not `refs/`; this folder replaces the skill's `./3d-gather/<slug>/` per user request.
- **State files:** brief.md, REPORT.md, inventory.md, review.md, decisions.md here; model files go in `model/` (draft/, final/).
- **Existing facts:** panel width 2 ft; rack frame 102 in tall; 4 panels = 8 ft rack unit; depth ~24 in; feet finish "wrinkled black". Smithsonian Accumulator #2: 102 x 24 x 24 in (secondhand).
- **Project conventions:** models land in `models/<category>/<name>/`, script copies GLB to `3d-web/public/`, run `3d-web/build.sh` after GLB rebuild.
