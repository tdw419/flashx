"""Factory Fleet Dashboard — first real app authored end-to-end through
flashx_author (operator dogfood, 2026-12-20).

Four pages via Author.scaffold (rung032): FLEET / QUEUE / HEALTH / APPS.
Budget arithmetic (rung023 doc-total cap): 4 x 5 scaffold widgets = 20,
9 content widgets -> 29 of 32 total. fleet/queue/health share ONE
summary-row footprint (identical rects -> low cross-page clear rects);
APPS carries the nested-app lifecycle (api:wm.open / api:wm.close) and
the reserved dock slot for pixel_calc — ready for geometry_os_glyph's
WM hook from day one.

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
C_SLOT = (20, 24, 32)         # dock slot (near-black)
C_TEXT = (220, 220, 220)

TABS = ["FLEET", "QUEUE", "HEALTH", "APPS"]
SUMMARY_RECT = (8, 54, 186, 40)
ACTION_RECT = (198, 54, 54, 14)


def build() -> Author:
    a = Author.scaffold(pages=["fleet", "queue", "health", "apps"])
    a.plan(["fleet", "queue", "health", "apps"])
    pages = {p.name: p for p in a.pages}

    # FLEET / QUEUE / HEALTH share one summary footprint (zero-churn rects)
    pages["fleet"].widget(
        "card",
        "flashx 29 LANDED streak 16 - geos rung445 widening 44-60",
        rect=SUMMARY_RECT, color=C_ACTIVE)
    pages["fleet"].widget("btn", "REFRESH", action="api:fleet.refresh",
                          rect=ACTION_RECT, color=C_ACTIVE)

    pages["queue"].widget(
        "card",
        "open rung033 - geos blocked 319/392/435 - held rung034 for 60",
        rect=SUMMARY_RECT, color=C_PENDING)
    pages["queue"].widget("btn", "POLL NOW", action="api:queue.poll",
                          rect=ACTION_RECT, color=C_ACTIVE)

    pages["health"].widget(
        "card",
        "suites green - skips 2 known - lock clear - park cap 1/3",
        rect=SUMMARY_RECT, color=C_ACTIVE)
    pages["health"].widget("btn", "RECHECK", action="api:health.check",
                           rect=ACTION_RECT, color=C_ACTIVE)

    # APPS — nested .rts.png lifecycle; reserved dock slot guarded by the
    # disjointness gate (nothing else may overlap where pixel_calc docks)
    ap = pages["apps"]
    ap.widget("btn", "OPEN CALC", action="api:wm.open.pixel_calc",
              rect=(8, 54, 60, 14), color=C_ACTIVE)
    ap.widget("btn", "CLOSE CALC", action="api:wm.close.pixel_calc",
              rect=(8, 74, 60, 14), color=C_BLOCKED)
    ap.widget("card", "SLOT:pixel_calc", rect=(76, 54, 172, 120),
              color=C_SLOT)
    ap.widget("txt", "nest by reference - child keeps its own VM budget",
              rect=(8, 182, 240, 10), color=C_TEXT)
    return a
