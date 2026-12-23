"""examples/process_monitor.py -- tabbed CPU/TILE/BOX monitor tile (rung042).

Arc 4 / R042 charter: a 3-page .rts.png tabbed monitor that aligns with
the SYSMON_FX wire envelope (rung023/024/034: per-page widgets <= 32,
doc-total <= 60, pool bytes <= 1024, clear rects <= MAX_CLR=8). The tile
SHIPS DETERMINISTIC SAMPLE METRICS (module constants below) -- it never
samples live process/system state at compile time or runtime, and the
only affordances are the tab actions (page:cpu / page:tile / page:box)
plus one api: sample endpoint per tab, mirroring the
system_monitor/rung028 example-app conventions:

- authored at the canonical visible window Author(255, 200);
- fixed non-jumping nav bar (CPU=8, TILE=34, BOX=60) on EVERY page --
  the shared dock/strip footprint keeps the cross-page damage-clear
  counts exactly [0, 0, 0];
- identical widget rect/color layout on all three pages (shared dock
  strip: header, 4 metric rows, sample button, footer band);
- a visible footer_band(16) strip on every page;
- tab actions page:<t> name each tab page deterministically.

Module-level build() returns the gated Author for
`python3 -m flashx_author check examples/process_monitor.py --json`.

Deliberately NOT implemented (ticket scope): live process/system
telemetry sampling (the tile ships deterministic sample values);
app_slot nesting of child VMs (rung447 / geometry_os scope -- static
tabs only here); scrolling primitives (pixel-page widgets have no
scroll -- paging is the three tab pages only).
"""

from flashx_author import Author

NAV_TABS = ["CPU", "TILE", "BOX"]

CANON_W = 255
CANON_H = 200
FOOTER_H = 16

# Deterministic SAMPLE metrics (FIXTURE VALUES, not live telemetry).
CPU_METRICS = ["LOAD 042", "TEMP 058C", "PROCS 0031", "UPTIME 0142H"]
TILE_METRICS = ["TILES 0009", "DIRTY 0002", "CLRQ 0000", "FRAMES 0127"]
BOX_METRICS = ["BOXES 0004", "LINKS 0003", "SYNC 0441", "ERRS 0000"]

HEADER_COLOR = (25, 42, 86)
ROW_COLORS = [(80, 80, 80), (60, 60, 60), (80, 80, 80), (60, 60, 60)]
SAMPLE_BTN_COLORS = {
    "cpu": (178, 34, 34),    # muted brick (rung028 CPU accent range)
    "tile": (25, 25, 112),   # muted midnight
    "box": (34, 139, 34),    # muted green
}
FOOTER_TEXT_COLOR = (220, 220, 220)

# Shared dock/strip geometry: 4 fixed metric rows, IDENTICAL on all
# three pages (this is what holds clear_rects at exactly [0, 0, 0]).
ROW_YS = (42, 58, 74, 90)
ROW_RECT = (8, 0, 150, 12)  # y patched per row
SAMPLE_BTN_RECT = (8, 140, 50, 16)
HEADER_RECT = (8, 26, 110, 12)
FOOTER_TEXT = "PROCESS MONITOR V1"

PAGE_SPECS = [
    ("cpu", "CPU", "CPU MONITOR", CPU_METRICS, "api:pm.cpu.sample"),
    ("tile", "TILE", "TILE MONITOR", TILE_METRICS, "api:pm.tile.sample"),
    ("box", "BOX", "BOX MONITOR", BOX_METRICS, "api:pm.box.sample"),
]


def build():
    author = Author(CANON_W, CANON_H)

    for (name, tab, header, metrics, sample_action) in PAGE_SPECS:
        page = author.page(name)
        # Fixed-slot nav bar: CPU x=8, TILE x=34, BOX x=60 on EVERY page.
        page.nav_bar(
            NAV_TABS, active=tab,
            active_color=(46, 139, 87),
            sibling_color=(105, 105, 105),
        )
        page.widget("header", header, rect=HEADER_RECT,
                    color=HEADER_COLOR)
        for y, text, color in zip(ROW_YS, metrics, ROW_COLORS):
            page.widget("card", text, rect=(8, y, 150, 12), color=color)
        page.widget("button", "SAMPLE", action=sample_action,
                    rect=SAMPLE_BTN_RECT,
                    color=SAMPLE_BTN_COLORS[name])
        band = page.footer_band(FOOTER_H)  # (0, 184, 255, 16)
        page.widget("text", FOOTER_TEXT,
                    rect=(8, band[1] + 2, 140, 12),
                    color=FOOTER_TEXT_COLOR)
    return author
