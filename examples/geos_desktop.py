"""GeOS Desktop — the Geometry OS flagship shell tile: one pixel-native
canvas that nests the four landed FlashX apps as rung447 child slots.

Desktop analogy: this is the GeOS "desktop" — every system app lives as a
dockable tile on ONE canvas, mounted through the rung447 nested-apps
contract (OPEN/CLOSE buttons above each SLOT:<app> dock card; children are
.rts.png programs mounted at runtime via the app_slot mechanism, rung035).

Slots (2x2 grid, all four authored examples exist in this repo):
  STUDIO    glyph_studio   — prompt -> glyph -> assemble -> run IDE (Stage 1.5
                             declared: ASSEMBLE + SYNTHESIZE, 8/8 endpoints)
  ZONES     zone_manager   — spatial zone inspector backed by the Z7 hybrid
                             door (Eval B v2 PASS 4427270: B 199/200, A 40/40)
  MONITOR   system_monitor — live substrate/system stats
  MISSIONS  ghow_missions  — The Game to Help Our World mission board

Endpoint accounting (measured law: scaffold contributes ZERO wm endpoints
-- those come from app_slot children, verified live on vm_manager):
4 app_slots x 2 (wm.open.<app> + wm.close.<app>) = 8/8 endpoints. Compile
cap reached exactly; a fifth slot would be refused by the checker.

Child mounting is the runtime's job (rung447 contract + rung035 slot
mechanism); this tile only declares the docks. Amendment A A1 (zero-copy
WGSL compositor, chartered) is what makes the children composite in-door
on the RTX 5090 at refresh rate.

Budget (flashx_author check --json, authoritative): 1 page, 18/60
widgets, 9/16 actions, 8/8 api endpoints, 0 clear rects (single page).

Validate:  PYTHONPATH=src python3 -m flashx_author check examples/geos_desktop.py --json
Compile:   PYTHONPATH=src FLASHX_GLYPH_REPO=<geometry_os_glyph> \\
           python3 -m flashx_author build examples/geos_desktop.py --out geos_desktop.rts.png
"""
from flashx_author import Author

# era-safe palette (rung009 law: ranges, never brand hex)
C_DOCK = (20, 24, 32)        # near-black dock card
C_CAP = (120, 140, 160)      # slate captions
C_ACTIVE = (46, 139, 87)     # emerald OPEN buttons

# (app name, slot caption, dock rect). Button strips sit 11px above each
# dock by construction (BTN_H=10 + GAP=1) — deterministic, gate-checked.
SLOTS = [
    ("glyph_studio", "STUDIO: prompt -> glyph -> assemble -> run",
     (8, 58, 116, 48)),
    ("zone_manager", "ZONES: Z7 hybrid door spatial inspector",
     (132, 58, 116, 48)),
    ("system_monitor", "MONITOR: live substrate stats",
     (8, 140, 116, 48)),
    ("ghow_missions", "MISSIONS: GHOW mission board",
     (132, 140, 116, 48)),
]
CAPTION_Y = {0: 108, 1: 108, 2: 189, 3: 189}


def build() -> Author:
    a = Author.scaffold(pages=["desktop"])
    a.plan(["desktop"])
    page = a.pages[0]

    for i, (app, cap, rect) in enumerate(SLOTS):
        page.app_slot(app, rect=rect, label=app.split("_")[0].upper(),
                      color=C_DOCK)
        page.widget("txt", cap, rect=(rect[0], CAPTION_Y[i], rect[2], 10),
                    color=C_CAP)
    return a
