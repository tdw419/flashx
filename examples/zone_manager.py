"""examples/zone_manager.py -- canonical 3-page showcase app (rung028).

Zone-manager UI authored at the canonical visible window Author(255,
200): fixed non-jumping nav bar (STATUS=8, ZONES=34, LOG=60 on every
page), row() panels, a visible footer_band(16) strip at y=184..200,
static action=None defaults for non-interactive widgets, and a full
RGB color palette. Module-level build() returns the gated Author for
`python3 -m flashx_author check examples/zone_manager.py`.
"""

from flashx_author import Author, row

NAV_TABS = ["STATUS", "ZONES", "LOG"]

CANON_W = 255
CANON_H = 200
FOOTER_H = 16


def build():
    author = Author(CANON_W, CANON_H)

    # Shared skeleton rects: identical on every page, so every widget on
    # one page is contained in an identical rect on the others and the
    # cross-page damage-clear counts stay [0, 0, 0].
    panels = row([(60, 80), (60, 80)], x=8, y=42, gap=4)

    page_specs = [
        ("status", "STATUS", "STATUS OVERVIEW", "PANEL A", "PANEL B",
         "REFRESH", "api:status.refresh", (178, 34, 34)),
        ("zones", "ZONES", "ZONES LIST", "ZONE ALPHA", "ZONE BETA",
         "SCAN", "api:zones.scan", (34, 139, 34)),
        ("log", "LOG", "LOG TAIL", "LOG WINDOW", "LOG FILTER",
         "EXPORT", "api:log.export", (25, 25, 112)),
    ]

    for (name, tab, header, card_a, card_b,
         btn_text, btn_action, btn_color) in page_specs:
        page = author.page(name)
        # Fixed-slot nav bar: default band NAV_TAB_X0 + i * NAV_TAB_DX
        # -> STATUS x=8, ZONES x=34, LOG x=60 on EVERY page.
        page.nav_bar(
            NAV_TABS, active=tab,
            active_color=(46, 139, 87),
            sibling_color=(105, 105, 105),
        )
        page.widget("header", header, rect=(8, 26, 110, 12),
                    color=(25, 42, 86))
        page.widget("card", card_a, rect=panels[0], color=(60, 60, 60))
        page.widget("card", card_b, rect=panels[1], color=(80, 80, 80))
        page.widget("button", btn_text, action=btn_action,
                    rect=(8, 130, 50, 16), color=btn_color)
        band = page.footer_band(FOOTER_H)  # (0, 184, 255, 16)
        page.widget("text", "ZONE MANAGER V1",
                    rect=(8, band[1] + 2, 120, 12),
                    color=(220, 220, 220))
    return author
