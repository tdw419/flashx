# flashx_author — worked examples (rung021)

Every fenced `python` block in this document is EXECUTABLE: it is an
authoring script ending in a module-level `build()` that returns an
`Author`, and it runs clean through the check CLI:

    python3 -m flashx_author check <script.py>

    -> OK <pages>/<widgets>     (exit 0; every gate green)
    -> FAIL <Gate>: <error>     (exit 1; the first failing gate)

The blocks marked `python expect-error=<GateClass>` are intentionally
broken and MUST exit 1 naming that gate. The test suite lints every
block through the CLI, so this document cannot drift from the SDK.

All gates live in `src/flashx_author.py` (spec: docs/AUTHOR_SDK_SPEC.md);
`check` runs write_spec() against a temp file, so nothing is "approved"
that the pinned emitter would later refuse.

## 1. Single-page status card

One page, a `nav_bar`, static widgets (action=None defaults to the
self-referencing `page:<own page>` action), and a `footer_band`.

```python
from flashx_author import Author


def build():
    a = Author(240, 240)
    page = a.page("status")
    page.nav_bar(tabs=["status"], active="status")
    page.widget("text", "All systems nominal", rect=(8, 40, 224, 14))
    band = page.footer_band(12)
    page.widget("text", "build 2026.12", rect=(8, band[1], 96, 12))
    return a
```

## 2. Multi-page tab bar with fixed slots (the rung019 pattern)

THE DEPTH-ORDER RULE: `nav_bar` always emits the ACTIVE tab FIRST
(depth 1), siblings after. This is not cosmetic — the emitter names
each page after that page's first-tab target (`page:<label.lower()>`),
and the k-th DISTINCT first-tab rule refuses two pages that claim the
same target. Place the active tab at depth 1 and every page gets a
distinct name and a stable first tab.

The x slots are FIXED: with the default band, tab i sits at
`NAV_TAB_X0 + i * NAV_TAB_DX` on EVERY page (pass `x_slots={label: x}`
to override), so the nav bar never jumps between pages.

```python
from flashx_author import Author

TABS = ["overview", "zones", "settings"]


def build():
    a = Author(240, 240)
    for active in TABS:
        page = a.page(active)
        # Active tab first (depth order / page-naming law); fixed slots
        # keep tab k at the same x on every page.
        page.nav_bar(tabs=TABS, active=active)
        page.widget("text", "showing " + active, rect=(8, 40, 224, 14))
    return a
```

## 3. Colored widgets and the pinned color wire contract

`widget(..., color=(r, g, b))` passes through to the emitted widget
dict as the PINNED wire shape `{"color": [r, g, b]}` with int channels
0-255. When color is omitted the key is omitted entirely, so colored
and uncolored docs stay byte-parity with the hand-built route.

```python
from flashx_author import Author


def build():
    a = Author(240, 240)
    page = a.page("dashboard")
    page.nav_bar(
        tabs=["dashboard"], active="dashboard", active_color=(0, 120, 215)
    )
    page.widget(
        "btn", "Refresh", action="api:refresh",
        rect=(8, 40, 64, 14), color=(16, 160, 64),
    )
    page.widget("text", "Ready", rect=(80, 40, 64, 14))
    return a
```

## 4. Caps and dedup errors — what the CLI prints when a gate refuses

Tenant caps are compile-time overflow classes: at most 32 widgets per
page, 16 distinct actions, 8 distinct `api:` endpoints. The 33rd
widget below is refused at the CALL (no residue — the document is
never half-built past the gate), and `check` exits 1. The script:

```text
# overflow.py
from flashx_author import Author


def build():
    a = Author(255, 255)
    page = a.page("overflow")
    for i in range(33):
        page.widget("text", "row", rect=(0, i * 7, 200, 6))
    return a
```

```python expect-error=AuthorCapError
from flashx_author import Author


def build():
    a = Author(255, 255)
    page = a.page("overflow")
    for i in range(33):
        page.widget("text", "row", rect=(0, i * 7, 200, 6))
    return a
```

and the CLI output is the failing gate's error, verbatim:

```text
$ python3 -m flashx_author check overflow.py
FAIL AuthorCapError: page 'overflow' already holds 32 widgets (cap 32)
```

The dedup leg is the k-th DISTINCT first-tab rule: two pages whose
first tab targets the SAME `page:<t>` would be named identically by
the emitter, so the second claim is refused:

```python expect-error=AuthorPageError
from flashx_author import Author


def build():
    a = Author(240, 240)
    first = a.page("one")
    first.nav_bar(tabs=["home"], active="home")
    second = a.page("two")
    second.nav_bar(tabs=["home"], active="home")  # same target again
    return a
```

```text
$ python3 -m flashx_author check dup_tabs.py
FAIL AuthorPageError: page 'two': first-tab target page:home is already claimed by another page (k-th DISTINCT first-tab rule)
```
