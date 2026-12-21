FLASHX AUTHOR AGENT CONTRACT (rung033)
Generated LIVE from flashx_author.describe_contract() + inspect —
DO NOT hand-edit this file. Regenerate with:
    python3 -m flashx_author contract > docs/AGENT_CONTRACT.md

## Gate limits (live constants)
mailbox_max=255
win_w=256
win_h=200
max_widgets=60
max_widgets_per_page=32
max_actions=16
max_api_endpoints=8
pool_cap=1024
max_clr=8
color_format=[r, g, b]

## Widget type prefixes (live)
type_by_prefix: btn=button card=card hdr=header tab=tab txt=text
prefix_by_type: button=btn card=card header=hdr tab=tab text=txt

## Helper signatures (live via inspect)
Author(w: 'int', h: 'int', spatial_oracle=None)
Author.scaffold(pages, *, title=None, **author_kwargs) -> "'Author'"
author.page(name: 'str') -> 'Page'
author.plan(targets) -> "'Author'"
author.write_spec(path) -> 'str'
author.budget() -> 'dict'
page.widget(wtype: 'str', text: 'str', action: 'Optional[str]' = None, rect: 'Optional[Sequence[int]]' = None, color=None) -> 'Widget'
page.app_slot(app: 'str', rect, label: 'Optional[str]' = None, color=None) -> 'Tuple[Widget, Widget, Widget]'
page.nav_bar(tabs, active, x_slots=None, color=None, active_color=None, sibling_color=None)
page.footer_band(height) -> 'Tuple[int, int, int, int]'
row(items, x, y, gap=0) -> 'List[Tuple[int, int, int, int]]'
column(items, x, y, gap=0) -> 'List[Tuple[int, int, int, int]]'
grid(cols, rows, cell_w, cell_h, x, y, gap_x=0, gap_y=0) -> 'List[Tuple[int, int, int, int]]'

## Wire formats
name = prefix__TEXT__action  (TEXT ASCII, no '____' inside)
action = ^(page|api):[A-Za-z0-9_.-]+$
rect = (x, y, w, h) with 0 <= x, x + w <= min(win_w, mailbox_max)
                   and 0 <= y, y + h <= min(win_h, mailbox_max)
color = [r, g, b] ints 0-255, omitted from the wire when None
spec = one 'pages' layer, keyframe k-1 = page k (keyframe-REPLACE)

## Nesting sugar (rung035; rung447 nested-apps contract)
page.app_slot(app, rect, label=None, color=None) emits the whole
run of three widgets: btn 'OPEN <label>' -> api:wm.open.<app>, btn
'CLOSE <label>' -> api:wm.close.<app>, card 'SLOT:<app>' AT rect
(the dock slot; the per-page disjointness gate guards it). Buttons
share one strip directly above the dock (each half the dock width,
10px tall). <app> must be ascii ^[A-Za-z0-9_.-]+$ with no '__' and
is refused at call time (gate 'app_slot'). Child apps keep their
own VM budget; MAX_CLR applies to the added footprints as usual.

## Failure taxonomy (fail-closed; first failing gate wins)
AuthorNamingError: bad text/action/type/name
AuthorMailboxError: rect outside the mailbox/win bounds
AuthorPageError: page law / duplicate first-tab target
AuthorGeometryError: per-page AABB overlap
AuthorCapError: tenant caps exceeded
AuthorTargetError: dangling page:<unknown> at write_spec()
AuthorPoolError: text + endpoint pool overflow
AuthorClearRectError: clear_rect law violated
ToolchainError: external compile toolchain absent (build only)

## Worked example (pinned)
from flashx_author import Author

def build():
    a = Author(240, 240)
    page = a.page("status")
    page.nav_bar(tabs=["status"], active="status")
    page.widget("text", "hello", rect=(8, 40, 224, 14))
    return a

# python3 -m flashx_author check script.py  ->  OK 1/2
# python3 -m flashx_author build script.py --out out.rts.png
