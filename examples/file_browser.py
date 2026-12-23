"""examples/file_browser.py -- read-only directory/file inspector tile (rung041).

Arc 4 / R041 charter: a 2-page .rts.png READ-ONLY inspector tile that
shows a static, deterministic directory/file listing per page. The tile
SHIPS FIXED FIXTURE ENTRIES (module constants below) -- it never reads
the live filesystem at compile time, has no write actions, and no
shell-outs: the only affordances are nav (UP / INTO) declared as api:
endpoints, mirroring the system_monitor/rung028 example-app conventions:

- authored at the canonical visible window Author(255, 200);
- fixed non-jumping nav bar (ROOT=8, DIR=34) on EVERY page;
- identical widget rect/color layout on both pages so the cross-page
  damage-clear counts stay exactly [0, 0] (charter R041);
- a visible footer_band(16) strip on every page;
- api: endpoints on the nav buttons only.

Module-level build() returns the gated Author for
`python3 -m flashx_author check examples/file_browser.py --json`.

Deliberately NOT implemented (ticket scope): live directory traversal at
runtime or in tests (read-only TILE ships deterministic fixture
entries); scrolling (pixel-page widgets have no scroll primitive --
paging is the two nav pages only).
"""

from flashx_author import Author

NAV_TABS = ["ROOT", "DIR"]

CANON_W = 255
CANON_H = 200
FOOTER_H = 16

# Static fixture entries (DETERMINISTIC -- not read from any live
# filesystem). Directories first, then files, per page. The two pages
# deliberately carry DIFFERENT entry texts (root listing vs. an "into"
# directory listing) while sharing one identical rect/color layout so
# the cross-page damage-clear counts stay exactly [0, 0].
ROOT_ENTRIES = [
    ("card", "DIR DOCS"),
    ("card", "DIR IMG"),
    ("card", "DIR SYS"),
    ("text", "FILE README.TXT"),
    ("text", "FILE BOOT.CFG"),
    ("text", "FILE APP.EXE"),
]
DIR_ENTRIES = [
    ("card", "DIR SRC"),
    ("card", "DIR INC"),
    ("text", "FILE MAIN.C"),
    ("text", "FILE DRAW.C"),
    ("text", "FILE NOTES.TXT"),
    ("text", "FILE MAKEFILE"),
]

HEADER = "FILE BROWSER"
FOOTER_TEXT = "FILE BROWSER V1 (READ-ONLY)"

# Era-safe palette (rung009 law: neutral grays + muted green, ranges
# never brand hex).
HEADER_COLOR = (25, 42, 86)
DIR_ROW_COLOR = (80, 80, 80)
FILE_ROW_COLOR = (60, 60, 60)
UP_BTN_COLOR = (105, 105, 105)
INTO_BTN_COLOR = (34, 139, 34)
FOOTER_TEXT_COLOR = (220, 220, 220)

# Row band: 6 fixed rows, identical on BOTH pages.
ROW_YS = (42, 58, 74, 90, 106, 122)
ROW_RECT = (8, 0, 150, 12)  # y is patched per row below


def _row_rects():
    return [(8, y, 150, 12) for y in ROW_YS]


def _page_rows(entries):
    """Zip the static entries onto the fixed row rects (both pages)."""
    rects = _row_rects()
    placed = []
    for i, (wtype, text) in enumerate(entries):
        color = DIR_ROW_COLOR if wtype == "card" else FILE_ROW_COLOR
        placed.append((wtype, text, rects[i], color))
    return placed


def build():
    author = Author(CANON_W, CANON_H)

    page_specs = [
        ("root", "ROOT", ROOT_ENTRIES, "api:fb.up", UP_BTN_COLOR),
        ("dir", "DIR", DIR_ENTRIES, "api:fb.into", INTO_BTN_COLOR),
    ]

    for (name, active_tab, entries, btn_action, btn_color) in page_specs:
        page = author.page(name)
        # Fixed-slot nav bar: ROOT x=8, DIR x=34 on EVERY page.
        page.nav_bar(
            NAV_TABS, active=active_tab,
            active_color=(46, 139, 87),
            sibling_color=(105, 105, 105),
        )
        page.widget("header", HEADER, rect=(8, 26, 110, 12),
                    color=HEADER_COLOR)
        for wtype, text, rect, color in _page_rows(entries):
            page.widget(wtype, text, rect=rect, color=color)
        # Read-only nav affordances only: api: endpoints, never write
        # actions. Same rects on both pages.
        page.widget("button", "UP", action="api:fb.up",
                    rect=(8, 140, 50, 16), color=UP_BTN_COLOR)
        page.widget("button", "INTO", action=btn_action,
                    rect=(62, 140, 50, 16), color=btn_color)
        band = page.footer_band(FOOTER_H)  # (0, 184, 255, 16)
        page.widget("text", FOOTER_TEXT,
                    rect=(8, band[1] + 2, 140, 12),
                    color=FOOTER_TEXT_COLOR)
    return author
