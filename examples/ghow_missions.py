"""examples/ghow_missions.py -- The Game to Help Our World mission deck.

12-mission honor-system deck from the-game-to-help-our-world (missions.md,
3-30 pt idiom), authored for the GeOS page tenant.

Wire contract (THE cursor pattern -- this docstring is the pump rung's spec):
  api:ghow.prev   cursor to previous mission on the active page (host-side)
  api:ghow.next   cursor to next mission on the active page (host-side)
  api:ghow.log    log the cursor-selected mission at its canonical cap,
                  dated today, through the pure points ledger (status only;
                  TWO-LEDGER LAW: no fiat surface exists anywhere)

All 12 missions fit max_api_endpoints=8 because the three endpoints are
SHARED: prev/next move a per-page host cursor over that page's 4 cards and
log commits the selected one. The pump routes for ghow.* do NOT exist yet
(proven class today: api:host_status) -- until the geometry_os rung lands,
these buttons render and are dead (fail-closed tenant law, by design).

Budget arithmetic (live caps via describe --json):
  pages=3, scaffold = 3 x (3 tabs + 1 header) = 12
  4 mission cards x 3 pages              = 12
  3 cursor buttons x 3 pages             =  9
  1 hint text x 3 pages                  =  3
  doc total                              = 36 / 60
  per page                               = 12 / 32
  endpoints                              =  3 / 8
  card/button/hint rects IDENTICAL on every page -> cross-page clear-rects 0
"""

from flashx_author import Author

NAV_TABS = ["NATURE", "PEOPLE", "BUILD"]

CANON_W = 255
CANON_H = 200
FOOTER_H = 14

# 4 missions per page, cursor order = list order. ASCII text only (pool law).
PAGES = [
    (
        "nature",
        "NATURE",
        "ANIMAL AND WILDLIFE CARE",
        [
            "REPORT INJURED WILDLIFE 3PT",
            "CLEAN UP NATURE DEBRIS 8PT",
            "VOLUNTEER ANIMAL SHELTER 15PT",
            "CREATE WILDLIFE GARDEN 15PT",
        ],
        (34, 100, 62),
    ),
    (
        "people",
        "PEOPLE",
        "MIND AND ACCESSIBILITY",
        [
            "SHARE MENTAL HEALTH RESOURCES 5PT",
            "CHECK IN ON SOMEONE STRUGGLING 8PT",
            "ADD ALT TEXT TO IMAGES 3PT",
            "LEARN SIGN LANGUAGE 8PT",
        ],
        (70, 86, 130),
    ),
    (
        "build",
        "BUILD",
        "SKILLS AND INNOVATION",
        [
            "ADVOCATE WHEELCHAIR ACCESS 10PT",
            "DOCUMENT FAILURE LESSONS 10PT",
            "LEARN CPR OR FIRST AID 30PT",
            "CREATE HELPING TOOLS 30PT",
        ],
        (110, 84, 48),
    ),
]

# Identical footprints on every page -> zero cross-page clear-rect damage.
CARD_RECTS = [
    (8, 40, 239, 22),
    (8, 68, 239, 22),
    (8, 96, 239, 22),
    (8, 124, 239, 22),
]
CURSOR_BTN_RECTS = [(8, 152, 60, 18), (72, 152, 60, 18), (136, 152, 60, 18)]
HINT_RECT = (8, 174, 200, 10)

CARD_NEUTRAL = (60, 60, 60)
BTN_COLOR = (46, 139, 87)


def build():
    author = Author(CANON_W, CANON_H)
    for name, tab, header, missions, accent in PAGES:
        page = author.page(name)
        page.nav_bar(
            NAV_TABS, active=tab,
            active_color=accent,
            sibling_color=(105, 105, 105),
        )
        page.widget("header", header, rect=(8, 26, 180, 12), color=accent)
        for rect, text in zip(CARD_RECTS, missions):
            page.widget("card", text, rect=rect, color=CARD_NEUTRAL)
        page.widget("button", "PREV", action="api:ghow.prev",
                    rect=CURSOR_BTN_RECTS[0], color=BTN_COLOR)
        page.widget("button", "NEXT", action="api:ghow.next",
                    rect=CURSOR_BTN_RECTS[1], color=BTN_COLOR)
        page.widget("button", "LOG", action="api:ghow.log",
                    rect=CURSOR_BTN_RECTS[2], color=BTN_COLOR)
        page.widget("text", "CURSOR SELECTS - LOG COMMITS HONOR SYSTEM",
                    rect=HINT_RECT, color=(220, 220, 220))
    return author
