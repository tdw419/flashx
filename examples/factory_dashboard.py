"""Factory Fleet Dashboard — the factory's live status surface, authored
end-to-end through flashx_author. Expanded 2026-12-21 under rung034's
landed 60-widget doc-total (was squeezed 40 -> 30 under the old cap;
the restored per-lane detail panels double as the >32-widget colored
proof against geometry_os_glyph rung445).

Four pages via Author.scaffold (rung032): FLEET / QUEUE / HEALTH / APPS.
Budget arithmetic: 4 x 5 scaffold widgets = 20, 15 status-page content
widgets (identical rect footprints across pages -> low clear rects),
4 APPS-page widgets sharing the same skeleton -> 39/60 total. The APPS page carries the nested-app
lifecycle (api:wm.open / api:wm.close) and the reserved SLOT:pixel_calc
dock — pixel_calc itself is the NATIVE GPU app (rung247
pixel_calc.glyph), mounted by reference via rung447, never re-authored
as a pixel_page.

Validate:  PYTHONPATH=src python3 -m flashx_author check examples/factory_dashboard.py --json
Compile:   PYTHONPATH=src FLASHX_GLYPH_REPO=<geometry_os_glyph> \
           python3 -m flashx_author build examples/factory_dashboard.py --out dashboard.rts.png
"""
from flashx_author import Author

# era-safe semantic palette (rung009 law: ranges, never brand hex)
C_ACTIVE = (46, 139, 87)      # emerald  — healthy / running
C_PENDING = (205, 155, 29)    # amber    — pending / review
C_BLOCKED = (178, 34, 34)     # crimson  — blocked / down
C_INK = (25, 42, 86)          # header ink
C_PANEL = (60, 60, 60)        # detail panel
C_SLOT = (20, 24, 32)         # dock slot (near-black)
C_TEXT = (220, 220, 220)

TABS = ["FLEET", "QUEUE", "HEALTH", "APPS"]
SUMMARY_RECT = (8, 54, 186, 40)
ACTION_RECT = (198, 54, 54, 14)
DETAIL_A = (8, 100, 116, 36)
DETAIL_B = (132, 100, 116, 36)
DETAIL_C = (8, 142, 240, 36)


def build() -> Author:
    a = Author.scaffold(pages=["fleet", "queue", "health", "apps"])
    a.plan(["fleet", "queue", "health", "apps"])
    pages = {p.name: p for p in a.pages}

    # FLEET / QUEUE / HEALTH share one rect skeleton (zero-churn footprints;
    # only the text and semantic color change per page)
    fleet = [
        (SUMMARY_RECT, C_ACTIVE, "flashx 34 LANDED - streak 18 one-shot"),
        (DETAIL_A, C_PANEL, "FLASHX: idle - queue empty - cron armed"),
        (DETAIL_B, C_PANEL, "GEOS: rung447 WM hook queued"),
        (DETAIL_C, C_ACTIVE, "watchdog green - repo public at 34/34"),
    ]
    queue = [
        (SUMMARY_RECT, C_PENDING, "open 0 - held 0 - last land 02:00 UTC"),
        (DETAIL_A, C_ACTIVE, "FLASHX: all 34 rungs LANDED"),
        (DETAIL_B, C_PENDING, "GEOS: 446 census OPEN - 447 WM OPEN"),
        (DETAIL_C, C_ACTIVE, "parked none - lock clear - cap 1/3"),
    ]
    health = [
        (SUMMARY_RECT, C_ACTIVE, "suites 544 pass - 2 known skips"),
        (DETAIL_A, C_ACTIVE, "FLASHX: green - drift-pin held"),
        (DETAIL_B, C_ACTIVE, "GEOS: 9/9 green at rung445"),
        (DETAIL_C, C_BLOCKED, "max_widgets was the last wall - cleared"),
    ]
    for name, rows in (("fleet", fleet), ("queue", queue), ("health", health)):
        p = pages[name]
        for rect, color, text in rows:
            p.widget("card", text, rect=rect, color=color)
        p.widget("btn", name.upper(), action="api:" + name + ".refresh",
                 rect=ACTION_RECT, color=C_ACTIVE)

    # APPS — nested .rts.png lifecycle. Content lives INSIDE the shared rect
    # skeleton (same footprints as the status pages) so cross-page clear
    # rects stay within MAX_CLR=8; the disjointness gate still guards
    # SLOT:pixel_calc from any future overlap.
    ap = pages["apps"]
    ap.widget("btn", "OPEN CALC", action="api:wm.open.pixel_calc",
              rect=SUMMARY_RECT, color=C_ACTIVE)
    ap.widget("btn", "CLOSE CALC", action="api:wm.close.pixel_calc",
              rect=DETAIL_A, color=C_BLOCKED)
    ap.widget("card", "SLOT:pixel_calc", rect=DETAIL_B, color=C_SLOT)
    ap.widget("txt", "pixel_calc: native GPU app (rung247), mounted by"
                     " reference via rung447 - child keeps own VM budget",
              rect=DETAIL_C, color=C_TEXT)
    return a
