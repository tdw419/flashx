"""examples/system_monitor.py -- 2-page dashboard showcase (rung028).

CPU/MEM dashboard authored at the canonical visible window
Author(255, 200): fixed non-jumping nav bar (CPU=8, MEM=34), a 2x2
grid() of metric cards, a visible footer_band(16) strip, api:
endpoints on the page buttons, static action=None defaults, and a
full RGB color palette. Module-level build() returns the gated Author
for `python3 -m flashx_author check examples/system_monitor.py`.
"""

from flashx_author import Author, grid

NAV_TABS = ["CPU", "MEM"]

CANON_W = 255
CANON_H = 200
FOOTER_H = 16

CARD_COLORS = [(60, 60, 60), (80, 80, 80), (60, 60, 60), (80, 80, 80)]


def build():
    author = Author(CANON_W, CANON_H)

    # 2x2 metric-card grid (row-major rects), identical on both pages so
    # the cross-page damage-clear counts stay [0, 0].
    cards = grid(2, 2, 40, 30, x=8, y=42, gap_x=4, gap_y=4)

    page_specs = [
        ("cpu", "CPU", "CPU DASHBOARD",
         ["LOAD", "TEMP", "PROCS", "UPTIME"],
         "SAMPLE", "api:cpu.sample", (178, 34, 34)),
        ("mem", "MEM", "MEM DASHBOARD",
         ["USED", "FREE", "SWAP", "BUFFERS"],
         "SAMPLE", "api:mem.sample", (25, 25, 112)),
    ]

    for (name, tab, header, card_texts,
         btn_text, btn_action, btn_color) in page_specs:
        page = author.page(name)
        # Fixed-slot nav bar: CPU x=8, MEM x=34 on EVERY page.
        page.nav_bar(
            NAV_TABS, active=tab,
            active_color=(46, 139, 87),
            sibling_color=(105, 105, 105),
        )
        page.widget("header", header, rect=(8, 26, 110, 12),
                    color=(25, 42, 86))
        for rect, text, color in zip(cards, card_texts, CARD_COLORS):
            page.widget("card", text, rect=rect, color=color)
        page.widget("button", btn_text, action=btn_action,
                    rect=(8, 130, 50, 16), color=btn_color)
        band = page.footer_band(FOOTER_H)  # (0, 184, 255, 16)
        page.widget("text", "SYSTEM MONITOR V1",
                    rect=(8, band[1] + 2, 120, 12),
                    color=(220, 220, 220))
    return author
