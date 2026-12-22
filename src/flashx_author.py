"""flashx_author — AI-friendly authoring SDK over flashx_ir (rung018).

Clean-room authoring layer that makes invalid pixel_page documents
UNREPRESENTABLE (spec: docs/AUTHOR_SDK_SPEC.md, Tier 1). Every gate
below maps to an existing fail-closed law that previously surfaced only
at EMIT time (export_pixel_page) — here it fails at author time, where
the document is being written.

Gates (all enforced at author time):

  1. Naming — widget() takes structured args and GENERATES the
     `prefix__TEXT__action` contract name; authors never hand-build it.
     "____" inside text/action, non-ASCII text, unknown widget types,
     and actions outside ^(page|api):[A-Za-z0-9_.-]+$ are refused at
     the call. Dangling `page:<unknown>` targets are refused at
     write_spec() time (they need the full page inventory).
  2. Page law — Author.page() hands out page-scoped helpers; content
     is keyframe-REPLACE per page (one keyframe per page on one layer),
     so authors never hand-build frame-N deltas. The k-th DISTINCT
     first-tab rule is enforced: two pages sharing a first-tab
     `page:<t>` target are refused (the emitter would name both pages
     identically).
  3. Mailbox — rect is validated against the Author(w, h) bounds AND
     the 255 mailbox law at widget() call time (x >= 0, y >= 0, w > 0,
     h > 0, x + w <= min(w, 255), y + h <= min(h, 255)).
  4. Geometry — BUILT-IN pure-Python per-page AABB disjointness gate
     (exact for axis-aligned rects, zero deps, hermetic). Per-page,
     NEVER global: the global pass false-fails multi-page docs where
     distinct pages legitimately reuse the same footprint. OPTIONAL
     pluggable hook: FLASHX_SPATIAL_ORACLE env var ("module:attr" — a
     callable(pages_rects) that raises on violation) or the
     spatial_oracle ctor arg, for a future geometry_os subprocess
     contract. None is published today; when configured and unloadable,
     construction fails loudly (never a silent skip).
  5. Tenant caps — max 32 widgets per page, 16 distinct actions total,
     8 distinct api: endpoints total (compile-time overflow class).
  6. Color — optional additive pass-through: widget(color=(r, g, b))
     rides PlacedInstance.color (Optional[Color] = None, the exact
     PlacedInstance.name zero-churn idiom from rung013); omitted from
     to_dict() and the emitted widget dict when None. Wire format is
     PINNED: {"color": [r, g, b]}, ints 0-255. Shape.fill is NOT
     emitted (mandatory on every Shape — would break byte-parity of
     hand-built docs against the SWF route). Consumer rendering is the
     separate geometry_os_glyph cross-lane change.

write_spec() assembles the Document (one "pages" layer, keyframe
index k-1 = page k, frame_count = page count — the keyframe-REPLACE
layout that makes playhead_scrub(frame k) exactly page k's content)
and delegates emission to flashx_ir.export_pixel_page.write_spec, so
the SDK's bytes are pinned to the same deterministic emitter the
hand-built route uses (golden master).

Stdlib only; pure Python.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import inspect
import json
import os
import re
import sys
import tempfile
from typing import Dict, List, Optional, Sequence, Tuple

from flashx_ir import export_pixel_page as _export_pixel_page
from flashx_ir.export_pixel_page import TYPE_BY_PREFIX
from flashx_ir.export_pixel_page import write_spec as _emit_write_spec
from flashx_ir.model import (
    Color,
    Document,
    Keyframe,
    Layer,
    LibrarySymbol,
    PlacedInstance,
    QuadraticEdge,
    Shape,
    Timeline,
    TransformMatrix,
)

__all__ = [
    "AuthorError",
    "AuthorNamingError",
    "AuthorMailboxError",
    "AuthorPageError",
    "AuthorGeometryError",
    "AuthorCapError",
    "AuthorTargetError",
    "AuthorPoolError",
    "AuthorClearRectError",
    "Author",
    "Page",
    "Widget",
    "PREFIX_BY_TYPE",
    "MAILBOX_MAX",
    "MAX_WIDGETS_PER_PAGE",
    "MAX_WIDGETS_DOC_TOTAL",
    "budget_from_spec",
    "MAX_ACTIONS",
    "MAX_API_ENDPOINTS",
    "POOL_CAP",
    "WIN_W",
    "WIN_H",
    "row",
    "column",
    "grid",
    "NAV_BAR_Y",
    "NAV_BAR_H",
    "NAV_TAB_W",
    "NAV_TAB_X0",
    "NAV_TAB_DX",
    "describe_contract",
    "build_rts",
]

MAILBOX_MAX = 255
MAX_WIDGETS_PER_PAGE = 32
# rung034 compiler parity (geometry_os rung445, 9f079ef2): the
# compiler's PAGE_TABLE region is sized for 60 x 20 bytes for the
# WHOLE document (pixel_page_compile.py PAGE_TABLE), so MAX_WIDGETS
# is a DOC-TOTAL cap, not just per-page. Both caps hold (per-page
# stays 32); the 32 cap was conservative-only and measurably choked
# the 4-page dashboard class (40 widgets natural, squeezed to 30/32).
MAX_WIDGETS_DOC_TOTAL = 60
MAX_ACTIONS = 16
MAX_API_ENDPOINTS = 8
# rung023 compiler parity: combined ASCII bytes of all widget text +
# api: endpoint names fit the compiler's fixed text pool
# (pixel_page_compile.py:60/:253).
POOL_CAP = 1024
# rung023 compiler parity: the D-table window is 256x200
# (pixel_page_compile.py:75). Mailbox coords allow 0..255, but only
# y < 200 renders — a rect below y=200 compiles and then renders
# off-screen. WIN_W=256 / WIN_H=200.
WIN_W = 256
WIN_H = 200
# rung024 compiler parity: cross-page damage-clear cap. For each page,
# every widget rect on an OTHER page not contained in any rect of THIS
# page needs a clear rect; the compiler refuses a page needing more
# than 8 (pixel_page_compile.py:297-309).
MAX_CLR = 8

# ----------------------------------------------------------------------
# rung020 Tier 2 sugar constants (nav bar band; Y/size are SHARED so a
# label keeps the same slot geometry on every page of a document)
# ----------------------------------------------------------------------
NAV_BAR_Y = 8    # nav band top edge (y)
NAV_BAR_H = 14   # nav tab height
NAV_TAB_W = 24   # nav tab width
NAV_TAB_X0 = 8   # deterministic default band: leftmost slot x
NAV_TAB_DX = 26  # deterministic default band: slot pitch (24 + 2 gutter)

# prefixes whose widgets ARE the interactive surface: they must carry an
# explicit action (action=None is a static-widget convenience only).
# These are the CONTRACT prefixes (TYPE_BY_PREFIX keys): tab -> tab,
# btn -> button. The tenant types never reach the naming gate.
_INTERACTIVE_PREFIXES = ("tab", "btn")

# friendly alias -> contract prefix (inverse of the emitter's
# TYPE_BY_PREFIX: prefix -> tenant type)
PREFIX_BY_TYPE: Dict[str, str] = {v: k for k, v in TYPE_BY_PREFIX.items()}

# action whitelist regex (spec: ^(page|api):[A-Za-z0-9_.-]+$)
_ACTION_RE = re.compile(r"^(page|api):[A-Za-z0-9_.-]+$")


# ----------------------------------------------------------------------
# gate exceptions (one class per gate; all ValueError subclasses so the
# emit-time ValueError family stays the contract)
# ----------------------------------------------------------------------
class AuthorError(ValueError):
    """Base class: an authoring-time gate refused the document.

    rung031: structured, keyword-only fields for the AI self-correction
    loop — gate (which gate refused), constant (the named limit),
    actual vs allowed (measured vs permitted) and fix (a minimal
    remedy). All default to None; single-arg calls and the human
    phrasing in str() are unchanged. When fix is set, str() appends
    " (fix: ...)".
    """

    def __init__(self, *args, gate=None, constant=None, actual=None,
                 allowed=None, fix=None):
        super().__init__(*args)
        self.gate = gate
        self.constant = constant
        self.actual = actual
        self.allowed = allowed
        self.fix = fix

    def __str__(self):
        base = super().__str__()
        if self.fix:
            return f"{base} (fix: {self.fix})"
        return base


class AuthorNamingError(AuthorError):
    """A widget's structured args violate the naming contract."""


class AuthorMailboxError(AuthorError):
    """A rect (or the Author bounds) violates the mailbox law."""


class AuthorPageError(AuthorError):
    """A page-law violation (duplicate label / first-tab target / empty doc)."""


class AuthorGeometryError(AuthorError):
    """Two widgets overlap on the same page (per-page AABB gate)."""


class AuthorCapError(AuthorError):
    """A tenant cap is exceeded (widgets/page, actions, api endpoints)."""


class AuthorTargetError(AuthorError):
    """A page:<target> action names a page the document does not define."""


class AuthorPoolError(AuthorMailboxError):
    """The document's text-pool bytes exceed the compiler's POOL_CAP."""


class AuthorClearRectError(AuthorGeometryError):
    """A page needs more cross-page damage-clear rects than MAX_CLR."""


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _overlap(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int]) -> bool:
    """Exact AABB overlap for axis-aligned integer rects."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


# ----------------------------------------------------------------------
# rung024: exact mirror of the compiler's subset rule
# (pixel_page_compile.py:297-309). Boundary equality COUNTS as covered
# (>= / <=); rects are never deduplicated or merged — every rect r in
# `others` not contained in any rect s in `mine` is one clear rect.
# ----------------------------------------------------------------------
def _subset(r, s) -> bool:
    """True iff rect r is contained in rect s (compiler subset semantics)."""
    return (r["x"] >= s["x"] and r["y"] >= s["y"]
            and r["x"] + r["w"] <= s["x"] + s["w"]
            and r["y"] + r["h"] <= s["y"] + s["h"])


# ----------------------------------------------------------------------
# rung038: shared pool / clear-rect helpers at MODULE level — ONE
# implementation consumed by BOTH Author.budget() (live counters) and
# budget_from_spec() (spec export). Duplicated literals are a gate
# failure (locked contract 1).
# ----------------------------------------------------------------------
def _pool_bytes_from(widget_texts, api_endpoints) -> int:
    """Combined ASCII pool bytes: every widget text (NO dedup) plus
    every api: endpoint stripped of the prefix (deduped) — the rung026
    _pool_bytes formula, extracted to module level (rung038)."""
    return (
        sum(len(t.encode("ascii")) for t in widget_texts)
        + sum(len(ep[len("api:"):].encode("ascii")) for ep in api_endpoints)
    )


def _clear_rect_counts_from(records: List[dict], n_pages: int) -> List[int]:
    """Per-page cross-page damage-clear counts (compiler parity).

    Mirrors pixel_page_compile.py:297-309 EXACTLY via the _subset rule:
    for page pi, a record is a widget rect dict (x, y, w, h, page); the
    clear rects of pi are every record r on an OTHER page that is not
    contained (subset) in any record s of page pi. No dedup, no merge —
    one integer per page index 0..n_pages-1. Extracted from
    Author.clear_rect_counts (rung038) so both callers share ONE body.
    """
    counts: List[int] = []
    for pi in range(n_pages):
        mine = [r for r in records if r["page"] == pi]
        others = [r for r in records if r["page"] != pi]
        counts.append(
            len([r for r in others if not any(_subset(r, s) for s in mine)])
        )
    return counts


def budget_from_spec(spec: dict) -> dict:
    """Capacity report from a pixel_page spec dict (rung038).

    Input: the dict emitted by
    flashx_ir.export_pixel_page.export_pixel_page_spec(doc)
    ({"pages": [{"name", "skipped", "widgets": [...]}, ...],
    "actions": [...]}).  Output: EXACTLY the Author.budget() dict shape.
    REPORTS capacity — never raises on over-cap input (used > max is
    correct output).  Additive: Author.budget() and every gate threshold
    are unchanged; this reads, it never gates.
    """
    pages = list(spec.get("pages", []))
    widgets = [w for page in pages for w in page.get("widgets", [])]
    actions = set(spec.get("actions", []))
    # same startswith("api:") rule as the Author endpoint gate
    api_endpoints = {a for a in actions if a.startswith("api:")}
    records = [
        {"x": w["x"], "y": w["y"], "w": w["w"], "h": w["h"], "page": pi}
        for pi, page in enumerate(pages)
        for w in page.get("widgets", [])
    ]
    return {
        "pages": len(pages),
        "widgets": {"used": len(widgets), "max": MAX_WIDGETS_DOC_TOTAL},
        "actions": {"used": len(actions), "max": MAX_ACTIONS},
        "api_endpoints": {
            "used": len(api_endpoints),
            "max": MAX_API_ENDPOINTS,
        },
        "pool_bytes": {
            "used": _pool_bytes_from(
                [w["text"] for w in widgets], api_endpoints
            ),
            "max": POOL_CAP,
        },
        "clear_rects_per_page": _clear_rect_counts_from(records, len(pages)),
        "max_clear_rects": MAX_CLR,
    }


def _check_color(color) -> Optional[Color]:
    """color=None or (r, g, b) ints 0-255 -> Color (alpha 255)."""
    if color is None:
        return None
    if not isinstance(color, (tuple, list)) or len(color) != 3:
        raise AuthorError(
            f"color must be None or an (r, g, b) triple, got {color!r}",
            gate="color",
            fix="pass color=None or an (r, g, b) tuple of ints 0-255",
        )
    for ch in color:
        if not isinstance(ch, int) or isinstance(ch, bool) or not 0 <= ch <= 255:
            raise AuthorError(
                f"color channels must be ints 0-255, got {color!r}",
                gate="color",
                fix="clamp every channel to an int in 0..255",
            )
    r, g, b = color
    return Color(r=r, g=g, b=b, a=255)


# ----------------------------------------------------------------------
# rung020 flow layout: pure deterministic arithmetic that RETURNS rect
# tuples for widget(...). No general solver this rung — the per-page
# disjointness gate (and every other gate inside widget()) stays the
# referee; the helpers only compute candidates.
# ----------------------------------------------------------------------
def _check_flow_args(items, gap) -> None:
    if (not isinstance(items, (list, tuple)) or not items):
        raise AuthorError(
            f"flow items must be a non-empty sequence of (w, h) int "
            f"pairs, got {items!r}",
            gate="flow",
            fix="pass a non-empty sequence of (w, h) int pairs",
        )
    for item in items:
        if (not isinstance(item, (list, tuple)) or len(item) != 2
                or not all(
                    isinstance(v, int) and not isinstance(v, bool)
                    for v in item
                )):
            raise AuthorError(
                f"flow items must be (w, h) int pairs, got {item!r}",
                gate="flow",
                fix="pass (w, h) int pairs",
            )
    if not isinstance(gap, int) or isinstance(gap, bool) or gap < 0:
        raise AuthorError(
            f"flow gap must be a non-negative int, got {gap!r}",
            gate="flow",
            fix="pass gap as a non-negative int",
        )


def row(items, x, y, gap=0) -> List[Tuple[int, int, int, int]]:
    """Lay (w, h) items LEFT-TO-RIGHT from (x, y) with `gap` px gutters.

    Returns one rect per item, x advancing by w + gap; y and h are the
    caller's (single-band rows). Zero deps, fully deterministic.
    """
    _check_flow_args(items, gap)
    rects: List[Tuple[int, int, int, int]] = []
    cx = x
    for w, h in items:
        rects.append((cx, y, w, h))
        cx += w + gap
    return rects


def column(items, x, y, gap=0) -> List[Tuple[int, int, int, int]]:
    """Lay (w, h) items TOP-TO-BOTTOM from (x, y) with `gap` px gutters.

    Returns one rect per item, y advancing by h + gap; x and w are the
    caller's (single-band columns). Zero deps, fully deterministic.
    """
    _check_flow_args(items, gap)
    rects: List[Tuple[int, int, int, int]] = []
    cy = y
    for w, h in items:
        rects.append((x, cy, w, h))
        cy += h + gap
    return rects


# ----------------------------------------------------------------------
# rung026: grid — deterministic 2D placement (row/column's 2D sibling).
# Pure arithmetic, zero deps; widget()'s gates remain the referee —
# grid() only COMPUTES rects, it never places anything.
# ----------------------------------------------------------------------
def grid(cols, rows, cell_w, cell_h, x, y,
         gap_x=0, gap_y=0) -> List[Tuple[int, int, int, int]]:
    """Lay a cols x rows grid of cell_w x cell_h rects from (x, y).

    Returns exactly cols * rows rects in ROW-MAJOR order: for r in
    range(rows), for c in range(cols):
      (x + c * (cell_w + gap_x), y + r * (cell_h + gap_y), cell_w, cell_h)
    Zero deps, fully deterministic; as with row()/column() the rects are
    suggestions — widget() gates still referee every placement.
    """
    for name, value, minimum in (
        ("cols", cols, 1), ("rows", rows, 1),
        ("cell_w", cell_w, 1), ("cell_h", cell_h, 1),
        ("gap_x", gap_x, 0), ("gap_y", gap_y, 0),
        ("x", x, None), ("y", y, None),
    ):
        if not isinstance(value, int) or isinstance(value, bool):
            raise AuthorError(
                f"grid {name} must be an int (not bool), got {value!r}",
                gate="grid",
                fix=f"pass {name} as an int (not bool)",
            )
        if minimum is not None and value < minimum:
            raise AuthorError(
                f"grid {name} must be >= {minimum}, got {value!r}",
                gate="grid",
                fix=f"pass {name} >= {minimum}",
            )
    rects: List[Tuple[int, int, int, int]] = []
    for r in range(rows):
        for c in range(cols):
            rects.append((
                x + c * (cell_w + gap_x),
                y + r * (cell_h + gap_y),
                cell_w, cell_h,
            ))
    return rects


class Widget:
    """Author-time record of one placed widget (page-scoped)."""

    def __init__(self, wtype: str, prefix: str, text: str, action: str,
                 rect: Tuple[int, int, int, int], name: str,
                 inst: PlacedInstance, color: Optional[Color]):
        self.type = wtype
        self.prefix = prefix
        self.text = text
        self.action = action
        self.rect = rect
        self.name = name
        self.inst = inst
        self.color = color

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"Widget({self.name!r}, rect={self.rect})"


class Page:
    """Page-scoped authoring helper (keyframe-REPLACE semantics).

    One Page owns exactly one keyframe of the document's single content
    layer; its widgets are that keyframe's placements. Authors never
    hand-build frame-N deltas: every widget() call lands in THIS page's
    keyframe and replaces nothing (pages are independent by layout).
    """

    def __init__(self, author: "Author", name: str):
        self._author = author
        self.name = name
        self.widgets: List[Widget] = []
        self.first_tab_target: Optional[str] = None
        # this page's keyframe on the content layer (keyframe-REPLACE:
        # page k owns keyframe index k-1 exclusively)
        self._keyframe = Keyframe(index=len(author.pages))
        author._layer.timeline.keyframes.append(self._keyframe)
        author._layer.timeline.frame_count = len(author.pages) + 1

    # ------------------------------------------------------------------
    def widget(self, wtype: str, text: str, action: Optional[str] = None,
               rect: Optional[Sequence[int]] = None, color=None) -> Widget:
        """Add a widget to this page; every gate runs at THIS call."""
        author = self._author

        # -- gate 1a: type alias -> contract prefix -------------------
        if isinstance(wtype, str) and wtype in PREFIX_BY_TYPE:
            prefix = PREFIX_BY_TYPE[wtype]
        elif isinstance(wtype, str) and wtype in TYPE_BY_PREFIX:
            prefix = wtype
        else:
            raise AuthorNamingError(
                f"widget type {wtype!r} unknown; accepted aliases: "
                f"{sorted(PREFIX_BY_TYPE)} (or contract prefixes "
                f"{sorted(TYPE_BY_PREFIX)})",
                gate="naming",
                fix="use one of the accepted aliases listed in this "
                    "error, or a contract prefix",
            )

        # -- gate 1b: TEXT segment ------------------------------------
        if not isinstance(text, str) or not text:
            raise AuthorNamingError(
                f"widget text must be a non-empty str, got {text!r}",
                gate="naming",
                fix="pass text as a non-empty ASCII str",
            )
        if not text.isascii():
            raise AuthorNamingError(
                f"widget text {text!r} must be ASCII (compiler embeds it verbatim)",
                gate="naming",
                fix="use ASCII text only (the compiler embeds it verbatim)",
            )
        if "__" in text:
            raise AuthorNamingError(
                f"widget text {text!r} must not contain '__' (contract separator)",
                gate="naming",
                fix="remove '__' from the text (it is the contract separator)",
            )

        # -- gate 1c: action segment ----------------------------------
        if action is None:
            # rung020: static widgets default to the self-referencing
            # page:<own page target> boilerplate the 3-segment naming
            # law requires; tab/btn ARE the interactive surface and
            # still require an explicit action. No new action class:
            # the auto-filled value is an ordinary whitelisted page:
            # action, and explicit action always wins over the default.
            if prefix in _INTERACTIVE_PREFIXES:
                raise AuthorNamingError(
                    f"widget type {wtype!r} requires an explicit action "
                    f"(tab/btn are the interactive surface; action=None "
                    f"is only a default for static widget types)",
                    gate="naming",
                    fix="pass an explicit action='page:<t>' or 'api:<e>' "
                        "for tab/btn widgets",
                )
            action = "page:" + self._own_page_target()
        if not isinstance(action, str) or not action:
            raise AuthorNamingError(
                f"widget action must be a non-empty str, got {action!r}",
                gate="naming",
                fix="pass action as a non-empty str",
            )
        if "__" in action:
            raise AuthorNamingError(
                f"widget action {action!r} must not contain '__' (contract separator)",
                gate="naming",
                fix="remove '__' from the action (it is the contract separator)",
            )
        if not _ACTION_RE.match(action):
            raise AuthorNamingError(
                f"widget action {action!r} violates ^(page|api):[A-Za-z0-9_.-]+$",
                gate="naming",
                fix="match ^(page|api):[A-Za-z0-9_.-]+$",
            )

        # -- gate 1d (rung032): planned-target early warning -----------
        # plan() declares the page:<target> set the document WILL
        # contain; once declared, a page:<x> action whose target is
        # neither planned nor already-defined fails HERE — the earliest
        # error — instead of at write_spec. write_spec's dangling-target
        # gate stays active and fail-closed (plan() is an early warning,
        # never a bypass: a planned page never built still fails at
        # write_spec). No plan declared -> this check is a no-op and
        # documents behave exactly as before rung032.
        if action.startswith("page:") and author._plan_targets is not None:
            target = action[len("page:"):]
            if (target not in author._plan_targets
                    and target not in author._defined_page_targets()):
                raise AuthorTargetError(
                    f"widget {text!r}: target page:{target} is neither "
                    f"in the declared plan "
                    f"{sorted(author._plan_targets)} nor an "
                    f"already-defined page "
                    f"({sorted(author._defined_page_targets())})",
                    gate="target",
                    fix="declare the target in plan() or point "
                        "page:<t> at a planned/defined page",
                )

        # -- gate 3: mailbox at call time ------------------------------
        if not isinstance(rect, (tuple, list)) or len(rect) != 4:
            raise AuthorMailboxError(
                f"rect must be an (x, y, w, h) 4-tuple, got {rect!r}",
                gate="mailbox",
                fix="pass rect=(x, y, w, h) as four ints",
            )
        for v in rect:
            if not isinstance(v, int) or isinstance(v, bool):
                raise AuthorMailboxError(
                    f"rect values must be ints, got {rect!r}",
                    gate="mailbox",
                    fix="pass rect values as ints (no bools)",
                )
        x, y, w, h = rect
        if x < 0 or y < 0:
            raise AuthorMailboxError(
                f"rect {rect!r}: negative origin (mailbox law: x, y >= 0)",
                gate="mailbox",
                fix="use x >= 0 and y >= 0",
            )
        if w <= 0 or h <= 0:
            raise AuthorMailboxError(
                f"rect {rect!r}: degenerate size (mailbox law: w, h > 0)",
                gate="mailbox",
                fix="use w > 0 and h > 0",
            )
        if x + w > author.w or y + h > author.h:
            raise AuthorMailboxError(
                f"rect {rect!r} exceeds Author({author.w}, {author.h}) bounds",
                gate="mailbox",
                actual=(x + w, y + h),
                allowed=(author.w, author.h),
                fix="shrink the rect or enlarge the Author bounds",
            )
        if x + w > MAILBOX_MAX or y + h > MAILBOX_MAX:
            raise AuthorMailboxError(
                f"rect {rect!r} exceeds the {MAILBOX_MAX} mailbox law",
                gate="mailbox",
                constant="MAILBOX_MAX",
                actual=max(x + w, y + h),
                allowed=MAILBOX_MAX,
                fix=f"keep x + w and y + h within {MAILBOX_MAX}",
            )

        # -- gate 4: per-page AABB disjointness (built-in, call time) --
        for existing in self.widgets:
            if _overlap(existing.rect, (x, y, w, h)):
                raise AuthorGeometryError(
                    f"widget {text!r} rect {(x, y, w, h)!r} overlaps "
                    f"{existing.name!r} rect {existing.rect!r} on page {self.name!r} "
                    f"(per-page disjointness gate)",
                    gate="geometry",
                    fix="move or resize one widget so the rects are disjoint",
                )

        # -- gate 5: tenant caps (call time) ---------------------------
        if len(self.widgets) >= MAX_WIDGETS_PER_PAGE:
            raise AuthorCapError(
                f"page {self.name!r} already holds {MAX_WIDGETS_PER_PAGE} widgets "
                f"(cap {MAX_WIDGETS_PER_PAGE})",
                gate="caps",
                constant="MAX_WIDGETS_PER_PAGE",
                actual=len(self.widgets) + 1,
                allowed=MAX_WIDGETS_PER_PAGE,
                fix="remove widgets or split them across pages",
            )
        if action not in author._actions and len(author._actions) >= MAX_ACTIONS:
            raise AuthorCapError(
                f"action {action!r} would exceed the {MAX_ACTIONS} distinct-action cap "
                f"(document currently has {len(author._actions)})",
                gate="caps",
                constant="MAX_ACTIONS",
                actual=len(author._actions) + 1,
                allowed=MAX_ACTIONS,
                fix="reuse an existing action instead of a new distinct one",
            )
        if (action.startswith("api:") and action not in author._api_endpoints
                and len(author._api_endpoints) >= MAX_API_ENDPOINTS):
            raise AuthorCapError(
                f"endpoint {action!r} would exceed the {MAX_API_ENDPOINTS} "
                f"api: endpoint cap",
                gate="caps",
                constant="MAX_API_ENDPOINTS",
                actual=len(author._api_endpoints) + 1,
                allowed=MAX_API_ENDPOINTS,
                fix="reuse an existing api: endpoint instead of a new one",
            )

        # -- gate 2: k-th DISTINCT first-tab rule ----------------------
        # validate color FIRST: a failing gate must leave no residue
        # (validation-before-mutation; a bad first-tab color used to
        # leave the target permanently claimed on author._tab_targets).
        color_obj = _check_color(color)
        if prefix == "tab" and action.startswith("page:") and self.first_tab_target is None:
            target = action[len("page:"):]
            if target in author._tab_targets:
                raise AuthorPageError(
                    f"page {self.name!r}: first-tab target page:{target} is already "
                    f"claimed by another page (k-th DISTINCT first-tab rule)",
                    gate="page",
                    fix="give this page a distinct first-tab target",
                )
            self.first_tab_target = target
            author._tab_targets.add(target)

        # -- build the contract name + IR placement --------------------
        name = f"{prefix}__{text}__{action.replace(':', '_', 1)}"
        sym_name = f"ax_w{author._sym_seq}"
        author._sym_seq += 1
        author._doc.scene.library[sym_name] = LibrarySymbol(
            name=sym_name,
            timeline=Timeline(
                frame_count=1,
                keyframes=[
                    Keyframe(
                        index=0,
                        shapes=[
                            Shape(
                                fill=Color(255, 255, 255),
                                outline=[
                                    QuadraticEdge(control=(0, 0), end=(w, 0)),
                                    QuadraticEdge(control=(w, 0), end=(w, h)),
                                    QuadraticEdge(control=(w, h), end=(0, h)),
                                    QuadraticEdge(control=(0, h), end=(0, 0)),
                                ],
                            )
                        ],
                    )
                ],
            ),
        )
        inst = PlacedInstance(
            symbol_name=sym_name,
            transform=TransformMatrix(a=1.0, b=0.0, c=0.0, d=1.0,
                                      tx=float(x), ty=float(y)),
            depth=len(self.widgets) + 1,
            name=name,
            color=color_obj,
        )
        widget = Widget(
            wtype=TYPE_BY_PREFIX[prefix], prefix=prefix, text=text,
            action=action, rect=(x, y, w, h), name=name, inst=inst,
            color=color_obj,
        )
        self.widgets.append(widget)
        # keyframe-REPLACE layout: this page's keyframe IS its widget
        # list (page k = keyframe index k-1; no cross-page carry)
        self._keyframe.placements.append(inst)
        author._actions.add(action)
        if action.startswith("api:"):
            author._api_endpoints.add(action)
        return widget

    # ------------------------------------------------------------------
    # rung020 Tier 2 sugar (all of it lands through widget(), so every
    # rung018 gate applies unchanged — no gate is bypassed or relaxed)
    # ------------------------------------------------------------------
    def _own_page_target(self) -> str:
        """This page's own page:<target> name per the emitter's law.

        With a claimed first-tab target, that IS the page name. Without
        one, the emitter's pageN fallback applies; the fallback is
        computed against the author state AT THIS CALL, so a page that
        claims a first-tab target only AFTER placing action=None static
        widgets would shift the fallback naming — the dangling-target
        gate at write_spec() remains the backstop for that ordering.
        """
        if self.first_tab_target is not None:
            return self.first_tab_target
        author = self._author
        page_targets: List[str] = []
        for p in author.pages:
            if (p.first_tab_target is not None
                    and p.first_tab_target not in page_targets):
                page_targets.append(p.first_tab_target)
        fi = author.pages.index(self)
        if fi < len(page_targets):
            return page_targets[fi]
        return f"page{fi + 1}"

    def nav_bar(self, tabs, active, x_slots=None, color=None,
                active_color=None, sibling_color=None):
        """Fixed-slot nav bar: same x slot per tab label on every page.

        tabs: non-empty sequence of tab labels; each tab's action is
        derived deterministically as page:<label.lower()> (so a wrong
        active claim still raises AuthorPageError via the normal k-th
        distinct first-tab path in widget()). active must be one of the
        labels and is emitted FIRST in depth order (page-naming law);
        siblings follow in tabs order regardless of x. x_slots is an
        explicit {label: x} mapping covering every label, or None for
        the deterministic default band NAV_TAB_X0 + i * NAV_TAB_DX.
        Y/size come from the shared NAV_BAR_* constants. Returns the
        placed widgets (active first).

        active_color / sibling_color override color for the active /
        sibling tabs respectively (rung018 color gate runs unchanged).
        """
        if (not isinstance(tabs, (list, tuple)) or not tabs
                or not all(isinstance(t, str) and t for t in tabs)):
            raise AuthorPageError(
                f"nav_bar tabs must be a non-empty sequence of non-empty "
                f"str labels, got {tabs!r}",
                gate="page",
                fix="pass tabs as a non-empty sequence of non-empty str labels",
            )
        if not isinstance(active, str) or active not in tabs:
            raise AuthorPageError(
                f"nav_bar active {active!r} must be one of the tab "
                f"labels {list(tabs)!r}",
                gate="page",
                fix="pass active as one of the tab labels",
            )
        if x_slots is None:
            slots = {
                label: NAV_TAB_X0 + i * NAV_TAB_DX
                for i, label in enumerate(tabs)
            }
        else:
            if not isinstance(x_slots, dict):
                raise AuthorPageError(
                    f"nav_bar x_slots must be a {{label: x}} dict or "
                    f"None, got {x_slots!r}",
                    gate="page",
                    fix="pass x_slots as a {label: x} dict or None",
                )
            missing = [t for t in tabs if t not in x_slots]
            if missing:
                raise AuthorPageError(
                    f"nav_bar x_slots missing entries for labels {missing!r}",
                    gate="page",
                    fix="add x_slots entries for every tab label",
                )
            slots = {label: x_slots[label] for label in tabs}

        # ATOMICITY pre-check (validation-before-mutation): validate
        # duplicates, mailbox bounds, slot overlap, and colors BEFORE the
        # first placement — a failing sibling must leave no residue (no
        # placed active tab, no claimed first_tab_target).
        if len(set(tabs)) != len(tabs):
            raise AuthorPageError(
                f"nav_bar tabs contain duplicate labels: {list(tabs)!r}",
                gate="page",
                fix="use distinct tab labels",
            )
        rects = {
            label: (slots[label], NAV_BAR_Y, NAV_TAB_W, NAV_BAR_H)
            for label in tabs
        }
        author = self._author
        for label, r in rects.items():
            x, y, w, h = r
            if (x < 0 or y < 0 or w <= 0 or h <= 0
                    or x + w > author.w or y + h > author.h):
                raise AuthorMailboxError(
                    f"nav_bar slot for {label!r} {r!r} exceeds "
                    f"Author({author.w}, {author.h}) bounds",
                    gate="mailbox",
                    actual=(x + w, y + h),
                    allowed=(author.w, author.h),
                    fix="shrink the nav bar slots or enlarge the Author bounds",
                )
        labels = list(rects)
        for i in range(len(labels)):
            for j in range(i + 1, len(labels)):
                if _overlap(rects[labels[i]], rects[labels[j]]):
                    raise AuthorGeometryError(
                        f"nav_bar slots for {labels[i]!r} and "
                        f"{labels[j]!r} overlap ({rects[labels[i]]!r} vs "
                        f"{rects[labels[j]]!r})",
                        gate="geometry",
                        fix="widen the x_slots spacing so tabs do not overlap",
                    )
        _check_color(active_color if active_color is not None else color)
        _check_color(sibling_color if sibling_color is not None else color)

        placed = []
        placed.append(self.widget(
            "tab", active, "page:" + active.lower(),
            rect=(slots[active], NAV_BAR_Y, NAV_TAB_W, NAV_BAR_H),
            color=(active_color if active_color is not None else color),
        ))
        for label in tabs:
            if label == active:
                continue
            placed.append(self.widget(
                "tab", label, "page:" + label.lower(),
                rect=(slots[label], NAV_BAR_Y, NAV_TAB_W, NAV_BAR_H),
                color=(sibling_color if sibling_color is not None else color),
            ))
        return placed

    def footer_band(self, height) -> Tuple[int, int, int, int]:
        """Full-width bottom strip rect on this page's surface.

        Pure arithmetic: (0, author.h - height, author.w, height).
        Rejects (AuthorMailboxError) a height that would push the band
        above the surface origin — the mailbox gate governs everything
        placed inside the band.
        """
        author = self._author
        if (not isinstance(height, int) or isinstance(height, bool)
                or height <= 0):
            raise AuthorMailboxError(
                f"footer_band height must be a positive int, got {height!r}",
                gate="mailbox",
                fix="pass height as a positive int",
            )
        y = author.h - height
        if y < 0:
            raise AuthorMailboxError(
                f"footer_band height {height} exceeds Author({author.w}, "
                f"{author.h}) bounds (mailbox law)",
                gate="mailbox",
                actual=height,
                allowed=author.h,
                fix="use a height that fits inside the Author bounds",
            )
        return (0, y, author.w, height)

    # ------------------------------------------------------------------
    # rung035 (Deliverable 2): rung447 nesting contract in ONE call.
    # Every placement routes through widget(), so the full gate stack
    # (naming, mailbox, per-page AABB disjointness, caps, pool) applies
    # unchanged — this is pure sugar, no gate is bypassed or relaxed.
    # ------------------------------------------------------------------
    _APP_SLOT_BTN_H = 10   # button strip height above the dock
    _APP_SLOT_GAP = 1      # gap between the strip and the dock rect

    def app_slot(self, app: str, rect, label: Optional[str] = None,
                 color=None) -> Tuple[Widget, Widget, Widget]:
        """Emit the rung447 nested-app contract for <app> at dock rect.

        Places exactly the three widgets the geometry_os rung447
        nested-apps contract requires:

        - btn  'OPEN <label>'   action api:wm.open.<app>
        - btn  'CLOSE <label>'  action api:wm.close.<app>
        - card 'SLOT:<app>'     AT rect (the dock slot; the per-page
          disjointness gate guards it from any future overlap)

        The two buttons share one strip directly ABOVE the dock: each is
        half the dock width, _APP_SLOT_BTN_H tall, separated by
        _APP_SLOT_GAP — deterministic, and disjoint from the dock by
        construction (still re-validated by widget()'s overlap gate).

        label defaults to <app>. <app> must be ASCII and match the
        action-regex tail rules ^[A-Za-z0-9_.-]+$ with no '__' (the
        contract separator) — refused at CALL time (AuthorError,
        gate='app_slot') so a typo that would silently do nothing at
        runtime never reaches the wire. Returns (open_btn, close_btn,
        slot_card).
        """
        if (not isinstance(app, str) or not app or not app.isascii()
                or not re.fullmatch(r"[A-Za-z0-9_.-]+", app)
                or "__" in app):
            raise AuthorNamingError(
                f"app_slot app name {app!r} violates the action-regex "
                f"tail rules: ascii ^[A-Za-z0-9_.-]+$ with no '__' "
                f"(it names api:wm.open.<app>, api:wm.close.<app> and "
                f"the SLOT:<app> widget text verbatim)",
                gate="app_slot",
                fix="use an ascii app name of [A-Za-z0-9_.-] with no '__'",
            )
        if label is None:
            label = app
        if (not isinstance(rect, (tuple, list)) or len(rect) != 4
                or not all(isinstance(v, int) and not isinstance(v, bool)
                           for v in rect)):
            raise AuthorMailboxError(
                f"app_slot rect must be an (x, y, w, h) int 4-tuple, got "
                f"{rect!r}",
                gate="app_slot",
                fix="pass rect=(x, y, w, h) as four ints",
            )
        x, y, w, h = rect
        strip_y = y - self._APP_SLOT_BTN_H - self._APP_SLOT_GAP
        if strip_y < 0:
            raise AuthorMailboxError(
                f"app_slot dock rect {rect!r} leaves no room for the "
                f"{self._APP_SLOT_BTN_H}px button strip above it "
                f"(strip would start at y={strip_y})",
                gate="app_slot",
                fix=f"place the dock rect at y >= "
                    f"{self._APP_SLOT_BTN_H + self._APP_SLOT_GAP} or "
                    f"move it down",
            )
        left_w = w // 2
        open_rect = (x, strip_y, left_w, self._APP_SLOT_BTN_H)
        close_rect = (x + w - (w - left_w), strip_y, w - left_w,
                      self._APP_SLOT_BTN_H)
        # ATOMICITY pre-check (nav_bar pattern; validation-before-
        # mutation): all three derived rects must clear this page BEFORE
        # the first placement — a failing card must leave no residue.
        # widget()'s own gates still run on every placement (no bypass).
        planned = (
            ("OPEN " + label, open_rect),
            ("CLOSE " + label, close_rect),
            ("SLOT:" + app, (x, y, w, h)),
        )
        for text, (px, py, pw, ph) in planned:
            if px < 0 or py < 0 or pw <= 0 or ph <= 0:
                raise AuthorMailboxError(
                    f"app_slot widget {text!r} rect {(px, py, pw, ph)!r} "
                    f"violates the mailbox law (x, y >= 0, w, h > 0)",
                    gate="app_slot",
                    fix="move the dock rect so the button strip and the "
                        "dock itself stay inside the surface",
                )
            if (px + pw > self._author.w
                    or py + ph > self._author.h):
                raise AuthorMailboxError(
                    f"app_slot widget {text!r} rect {(px, py, pw, ph)!r} "
                    f"exceeds Author({self._author.w}, {self._author.h}) "
                    f"bounds",
                    gate="app_slot",
                    fix="shrink the dock rect or enlarge the Author bounds",
                )
            for existing in self.widgets:
                if _overlap(existing.rect, (px, py, pw, ph)):
                    raise AuthorGeometryError(
                        f"app_slot widget {text!r} rect "
                        f"{(px, py, pw, ph)!r} overlaps "
                        f"{existing.name!r} rect {existing.rect!r} on "
                        f"page {self.name!r} (per-page disjointness gate)",
                        gate="app_slot",
                        fix="move or resize one widget so the rects are "
                            "disjoint",
                    )
        for i in range(len(planned)):
            for j in range(i + 1, len(planned)):
                if _overlap(planned[i][1], planned[j][1]):
                    raise AuthorGeometryError(
                        f"app_slot widgets {planned[i][0]!r} and "
                        f"{planned[j][0]!r} overlap "
                        f"({planned[i][1]!r} vs {planned[j][1]!r})",
                        gate="app_slot",
                        fix="widen the dock rect so the button halves and "
                            "the dock stay disjoint",
                    )
        open_w = self.widget(
            "btn", "OPEN " + label, "api:wm.open." + app,
            rect=open_rect, color=color,
        )
        close_w = self.widget(
            "btn", "CLOSE " + label, "api:wm.close." + app,
            rect=close_rect, color=color,
        )
        slot_w = self.widget(
            "card", "SLOT:" + app, rect=rect, color=color,
        )
        return open_w, close_w, slot_w


class Author:
    """Authoring entry point: Author(w, h) -> page() -> widget() -> write_spec()."""

    def __init__(self, w: int, h: int, spatial_oracle=None):
        for label, v in (("w", w), ("h", h)):
            if not isinstance(v, int) or isinstance(v, bool):
                raise AuthorMailboxError(
                    f"Author {label} must be an int, got {v!r}",
                    gate="mailbox",
                    fix=f"pass Author {label} as an int",
                )
            if not 0 < v <= MAILBOX_MAX:
                raise AuthorMailboxError(
                    f"Author {label}={v} violates the {MAILBOX_MAX} mailbox law "
                    f"(bounds must be 1..{MAILBOX_MAX})",
                    gate="mailbox",
                    constant="MAILBOX_MAX",
                    actual=v,
                    allowed=MAILBOX_MAX,
                    fix=f"use a {label} in 1..{MAILBOX_MAX}",
                )
        self.w = w
        self.h = h
        self.pages: List[Page] = []
        self._doc = Document(stage_width=w, stage_height=h)
        self._layer = Layer(name="pages")
        self._doc.scene.layers.append(self._layer)
        self._tab_targets: set = set()
        # rung032: declared plan targets (page:<t> names the document
        # WILL contain) — None means NO plan was declared and the
        # widget() call-time target check is a no-op.
        self._plan_targets: Optional[set] = None
        self._actions: set = set()
        self._api_endpoints: set = set()
        self._sym_seq = 0
        # gate 4 optional hook: ctor arg wins over FLASHX_SPATIAL_ORACLE
        self._oracle_spec = (
            spatial_oracle
            if spatial_oracle is not None
            else os.environ.get("FLASHX_SPATIAL_ORACLE") or None
        )
        if self._oracle_spec is not None and not isinstance(self._oracle_spec, str):
            if not callable(self._oracle_spec):
                raise AuthorError(
                    f"spatial_oracle must be None, a callable, or a "
                    f"'module:attr' string, got {self._oracle_spec!r}",
                    gate="oracle",
                    fix="pass None, a callable, or a 'module:attr' string",
                )

    # ------------------------------------------------------------------
    def page(self, name: str) -> Page:
        """Create a page; the page law (distinct labels + first-tab rule) applies."""
        if not isinstance(name, str) or not name:
            raise AuthorPageError(
                f"page name must be a non-empty str, got {name!r}",
                gate="page",
                fix="pass a non-empty str page name",
            )
        if any(p.name == name for p in self.pages):
            raise AuthorPageError(
                f"page label {name!r} already exists",
                gate="page",
                fix="use a distinct page label",
            )
        page = Page(self, name)
        self.pages.append(page)
        return page

    # ------------------------------------------------------------------
    def _defined_page_targets(self) -> set:
        """Page targets the emitter has named SO FAR (rung032).

        Mirror of the emitter's page-naming law, evaluated against the
        CURRENT author state: the k-th distinct claimed first-tab target
        names the k-th page; every page additionally carries its pageN
        fallback name. Used by the widget() call-time plan check; the
        write_spec dangling-target gate re-derives its own list and
        remains the fail-closed backstop.
        """
        targets = set()
        for fi, page in enumerate(self.pages):
            targets.add(
                page.first_tab_target
                if page.first_tab_target is not None
                else f"page{fi + 1}"
            )
        return targets

    # ------------------------------------------------------------------
    def plan(self, targets) -> "Author":
        """Declare the page:<target> set this document WILL contain.

        targets: non-empty sequence of non-empty str page targets. Once
        declared, widget() rejects (AuthorTargetError, at CALL time) a
        page:<x> action whose target is neither planned nor an
        already-defined page — the earliest error instead of a
        write_spec surprise. plan() is an early warning ONLY: the
        write_spec dangling-target gate stays active and fail-closed,
        so a planned page that is never built still fails at
        write_spec. Calling plan() is optional; without it, behavior is
        exactly as before rung032. Returns self.
        """
        if (not isinstance(targets, (list, tuple, set, frozenset))
                or not targets
                or not all(isinstance(t, str) and t for t in targets)):
            raise AuthorTargetError(
                f"plan targets must be a non-empty sequence of non-empty "
                f"str page targets, got {targets!r}",
                gate="target",
                fix="pass plan([...]) the page target names you will build",
            )
        self._plan_targets = set(targets)
        return self

    # ------------------------------------------------------------------
    @classmethod
    def scaffold(cls, pages, *, title=None, **author_kwargs) -> "Author":
        """Multi-page skeleton factory (rung032): nav_bar + hdr per page.

        pages: non-empty sequence of distinct non-empty str page names.
        For each page the scaffold emits nav_bar(tabs=pages,
        active=name) plus ONE hdr widget (its text is `title`, or the
        page name when title is None). Guardrail (relay-pinned):
        defaults to Author(255, WIN_H) with WIN_H=200 — NOT (255, 255)
        — so scaffolded footer_band() calls never trip rung023's
        visible-window gate; w/h may still be overridden explicitly via
        author_kwargs. Everything lands through the normal widget()
        path, so every cap and gate applies unchanged (no bypass).
        Returns the Author for further edits.
        """
        if (not isinstance(pages, (list, tuple)) or not pages
                or not all(isinstance(p, str) and p for p in pages)):
            raise AuthorPageError(
                f"scaffold pages must be a non-empty sequence of non-empty "
                f"str page names, got {pages!r}",
                gate="page",
                fix="pass a non-empty sequence of distinct page names",
            )
        if title is not None and (not isinstance(title, str) or not title):
            raise AuthorNamingError(
                f"scaffold title must be None or a non-empty str, "
                f"got {title!r}",
                gate="naming",
                fix="pass title as a non-empty str or leave it None",
            )
        w = author_kwargs.pop("w", 255)
        h = author_kwargs.pop("h", WIN_H)
        author = cls(w, h, **author_kwargs)
        hdr_rect = (NAV_TAB_X0, NAV_BAR_Y + NAV_BAR_H + 4, 80, 12)
        for name in pages:
            page = author.page(name)
            page.nav_bar(pages, name)
            page.widget(
                "hdr", title if title is not None else name, rect=hdr_rect
            )
        return author

    # ------------------------------------------------------------------
    def _oracle(self):
        """Resolve the optional geometry oracle hook (lazy)."""
        spec = self._oracle_spec
        if spec is None:
            return None
        if callable(spec):
            return spec
        mod_name, _, attr = spec.partition(":")
        if not mod_name or not attr:
            raise AuthorError(
                f"FLASHX_SPATIAL_ORACLE must be 'module:attr', got {spec!r}",
                gate="oracle",
                fix="set FLASHX_SPATIAL_ORACLE to a 'module:attr' string",
            )
        try:
            mod = importlib.import_module(mod_name)
            fn = getattr(mod, attr)
        except (ImportError, AttributeError) as exc:
            raise AuthorError(
                f"spatial oracle {spec!r} is configured but unloadable: {exc}",
                gate="oracle",
                fix="install/import the oracle module and verify the "
                    "attribute exists",
            ) from exc
        if not callable(fn):
            raise AuthorError(
                f"spatial oracle {spec!r} is not callable",
                gate="oracle",
                fix="make the oracle attribute callable",
            )
        return fn

    # ------------------------------------------------------------------
    def clear_rect_counts(self) -> List[int]:
        """Per-page cross-page damage-clear counts (compiler parity).

        Mirrors pixel_page_compile.py:297-309 EXACTLY: for page pi, a
        record is a widget rect dict (x, y, w, h, page); the clear rects
        of pi are every record r on an OTHER page that is not contained
        (subset) in any record s of page pi. No dedup, no merge — one
        integer per page, len(pages) entries, pure and deterministic.
        """
        records = [
            {"x": wd.rect[0], "y": wd.rect[1], "w": wd.rect[2], "h": wd.rect[3],
             "page": pi}
            for pi, page in enumerate(self.pages)
            for wd in page.widgets
        ]
        return _clear_rect_counts_from(records, len(self.pages))

    # ------------------------------------------------------------------
    # rung035 (Deliverable 1): WHICH rects cause the MAX_CLR failure.
    # Same records/`_subset` logic as clear_rect_counts() (ONE source of
    # truth, no second validator), but returns the actual uncovered
    # footprints: deduped by (x, y, w, h), grouped by the tuple of source
    # pages that carry them, rects sorted, page tuples in document order
    # (deterministic — error messages must be reproducible for golden
    # tests and the AI self-correction loop).
    # ------------------------------------------------------------------
    def clear_rect_uncovered(self, pi: int) -> List[
            Tuple[Tuple[str, ...], List[Tuple[int, int, int, int]]]]:
        """Distinct uncovered rects threatening page pi, by source pages.

        For page pi, a record r on an OTHER page is "uncovered" when it
        is not contained in any record s of page pi (compiler parity,
        pixel_page_compile.py:297-309). Returns [(pages, rects), ...]
        where pages is the ordered tuple of page names carrying the
        grouped footprints, and rects are the distinct (x, y, w, h)
        footprints sorted ascending. Identical footprints on different
        pages dedupe into ONE entry citing every carrying page.
        """
        records = [
            {"x": wd.rect[0], "y": wd.rect[1], "w": wd.rect[2], "h": wd.rect[3],
             "page": pi}
            for pi, page in enumerate(self.pages)
            for wd in page.widgets
        ]
        mine = [r for r in records if r["page"] == pi]
        others = [r for r in records if r["page"] != pi]
        clr = [r for r in others if not any(_subset(r, s) for s in mine)]
        by_pages: Dict[Tuple[int, int, int, int], set] = {}
        for r in clr:
            key = (r["x"], r["y"], r["w"], r["h"])
            by_pages.setdefault(key, set()).add(r["page"])
        groups: Dict[Tuple[int, ...], List[Tuple[int, int, int, int]]] = {}
        for rect in sorted(by_pages):
            idxs = tuple(sorted(by_pages[rect]))
            groups.setdefault(idxs, []).append(rect)
        return [
            (tuple(self.pages[i].name for i in idxs), groups[idxs])
            for idxs in sorted(groups)
        ]

    def _clear_rect_detail(self, pi: int) -> str:
        """Rendered 'from <pages>: (rects)' lines for the MAX_CLR error.

        Appended AFTER the stable one-line summary (tests assert its
        prefix) and BEFORE the fix hint (AuthorError.__str__ appends
        '(fix: ...)' last). Pure information — no gate semantics.
        """
        groups = self.clear_rect_uncovered(pi)
        if not groups:
            return ""
        lines = ["  uncovered rects (deduped; source pages -> footprint):"]
        for pnames, rects in groups:
            src = ",".join(f"'{n}'" for n in pnames)
            rs = ", ".join(f"({x},{y},{w},{h})" for x, y, w, h in rects)
            lines.append(f"    from {src}: {rs}")
        return "\n" + "\n".join(lines)

    # ------------------------------------------------------------------
    # rung026: the EXACT pool-byte formula of the rung023 POOL_CAP gate
    # (gate 5c), extracted so budget() and the gate share ONE helper —
    # no text dedup, api: endpoints stripped of the prefix and deduped
    # (pixel_page_compile.py:196-198/:253, POOL_CAP=1024).
    # ------------------------------------------------------------------
    def _pool_bytes(self) -> int:
        """Combined ASCII pool bytes: all widget text + api: names."""
        return _pool_bytes_from(
            (wd.text for page in self.pages for wd in page.widgets),
            self._api_endpoints,
        )

    # ------------------------------------------------------------------
    def budget(self) -> dict:
        """Live capacity report across every compiler limit (rung026).

        Built DIRECTLY from the live counters and the same helpers the
        gates enforce (widget counts, action/endpoint sets, _pool_bytes,
        clear_rect_counts) — never duplicated literals — so an author or
        AI agent sees exact headroom BEFORE hitting any cap.
        """
        total_widgets = sum(len(page.widgets) for page in self.pages)
        return {
            "pages": len(self.pages),
            "widgets": {"used": total_widgets, "max": MAX_WIDGETS_DOC_TOTAL},
            "actions": {"used": len(self._actions), "max": MAX_ACTIONS},
            "api_endpoints": {
                "used": len(self._api_endpoints),
                "max": MAX_API_ENDPOINTS,
            },
            "pool_bytes": {"used": self._pool_bytes(), "max": POOL_CAP},
            "clear_rects_per_page": self.clear_rect_counts(),
            "max_clear_rects": MAX_CLR,
        }

    def _run_gates(self) -> None:
        """Every gate, re-run over the finished document (write_spec leg)."""
        if not self.pages:
            raise AuthorPageError(
                "refusing to write a document with no pages",
                gate="page",
                fix="call author.page(...) at least once before write_spec()",
            )

        # gate 2: keyframe completeness is structural (one keyframe per
        # page); the k-th distinct first-tab rule was enforced at
        # page().widget() time. Re-check the invariants defensively.
        claimed: Dict[str, str] = {}
        for page in self.pages:
            if page.first_tab_target is not None:
                if page.first_tab_target in claimed:
                    raise AuthorPageError(
                        f"pages {claimed[page.first_tab_target]!r} and "
                        f"{page.name!r} share first-tab target "
                        f"page:{page.first_tab_target}",
                        gate="page",
                        fix="give each page a distinct first-tab target",
                    )
                claimed[page.first_tab_target] = page.name

        # gate 4: built-in per-page AABB disjointness (never global)
        for page in self.pages:
            rects = [wd.rect for wd in page.widgets]
            for i in range(len(rects)):
                for j in range(i + 1, len(rects)):
                    if _overlap(rects[i], rects[j]):
                        raise AuthorGeometryError(
                            f"page {page.name!r}: widgets {i + 1} and {j + 1} "
                            f"overlap ({rects[i]!r} vs {rects[j]!r})",
                            gate="geometry",
                            fix="move or resize one widget so the rects "
                                "are disjoint",
                        )
            oracle = self._oracle()
            if oracle is not None and rects:
                oracle(rects)

        # gate 5: tenant caps (document-level)
        for page in self.pages:
            if len(page.widgets) > MAX_WIDGETS_PER_PAGE:
                raise AuthorCapError(
                    f"page {page.name!r} holds {len(page.widgets)} widgets "
                    f"(cap {MAX_WIDGETS_PER_PAGE})",
                    gate="caps",
                    constant="MAX_WIDGETS_PER_PAGE",
                    actual=len(page.widgets),
                    allowed=MAX_WIDGETS_PER_PAGE,
                    fix="remove widgets or split them across pages",
                )
        if len(self._actions) > MAX_ACTIONS:
            raise AuthorCapError(
                f"{len(self._actions)} distinct actions exceed cap {MAX_ACTIONS}",
                gate="caps",
                constant="MAX_ACTIONS",
                actual=len(self._actions),
                allowed=MAX_ACTIONS,
                fix="reuse existing actions instead of new distinct ones",
            )
        if len(self._api_endpoints) > MAX_API_ENDPOINTS:
            raise AuthorCapError(
                f"{len(self._api_endpoints)} api: endpoints exceed cap "
                f"{MAX_API_ENDPOINTS}",
                gate="caps",
                constant="MAX_API_ENDPOINTS",
                actual=len(self._api_endpoints),
                allowed=MAX_API_ENDPOINTS,
                fix="reuse existing api: endpoints instead of new ones",
            )

        # gate 5b (rung023/rung034): DOC-TOTAL widget cap. The
        # compiler's PAGE_TABLE region is sized for 60 x 20 bytes for
        # the WHOLE document (geometry_os rung445) — a doc over that
        # passed the per-page cap and crashed the compiler. Both
        # caps hold.
        total_widgets = sum(len(page.widgets) for page in self.pages)
        if total_widgets > MAX_WIDGETS_DOC_TOTAL:
            raise AuthorCapError(
                f"document holds {total_widgets} widgets across "
                f"{len(self.pages)} pages (doc-total cap "
                f"{MAX_WIDGETS_DOC_TOTAL}; the per-page cap "
                f"{MAX_WIDGETS_PER_PAGE} also applies)",
                gate="caps",
                constant="MAX_WIDGETS_DOC_TOTAL",
                actual=total_widgets,
                allowed=MAX_WIDGETS_DOC_TOTAL,
                fix="remove widgets or split the document across runs",
            )

        # gate 3b (rung023): visible-window law. Mailbox coords allow
        # 0..255 on both axes, but the D-table window is 256x200
        # (pixel_page_compile.py:75): a rect extending below y=200 or
        # beyond x=256 COMPILES and then renders OFF-SCREEN.
        for page in self.pages:
            for wd in page.widgets:
                x, y, w, h = wd.rect
                if x + w > WIN_W or y + h > WIN_H:
                    raise AuthorMailboxError(
                        f"widget {wd.name!r} rect {wd.rect!r} extends past "
                        f"the visible window WIN_W={WIN_W} x WIN_H={WIN_H} "
                        f"(pixel_page_compile.py:75): mailbox coords allow "
                        f"0..{MAILBOX_MAX} but only y < {WIN_H} renders — "
                        f"content below y={WIN_H} compiles and then renders "
                        f"off-screen",
                        gate="visible-window",
                        constant="WIN_H" if y + h > WIN_H else "WIN_W",
                        actual=y + h if y + h > WIN_H else x + w,
                        allowed=WIN_H if y + h > WIN_H else WIN_W,
                        fix=f"keep x + w <= {WIN_W} and y + h <= {WIN_H}",
                    )

        # gate 5c (rung023): compiler text-pool parity. The compiler's
        # pool_add has NO widget-text dedup (pool.extend per call), and
        # api: endpoints are stripped of the "api:" prefix and
        # deduplicated BEFORE pool_add (pixel_page_compile.py:196-198);
        # the formula below matches that EXACTLY (POOL_CAP=1024,
        # pixel_page_compile.py:60/:253).
        pool_bytes = self._pool_bytes()
        if pool_bytes > POOL_CAP:
            raise AuthorPoolError(
                f"document text pool is {pool_bytes} bytes, exceeding "
                f"POOL_CAP={POOL_CAP} by {pool_bytes - POOL_CAP} bytes "
                f"(all widget text + 'api:' endpoint names; "
                f"pixel_page_compile.py:60/:253)",
                gate="pool",
                constant="POOL_CAP",
                actual=pool_bytes,
                allowed=POOL_CAP,
                fix="shorten widget text or api: endpoint names",
            )

        # gate 5d (rung024): cross-page damage-clear cap. The compiler
        # refuses a page whose widgets need more than MAX_CLR clear
        # rects over other pages' rects (pixel_page_compile.py:297-309)
        # — a 3-page doc with distinct footprints passed every earlier
        # gate and crashed the compiler with e.g. "10 > 8".
        for pi, count in enumerate(self.clear_rect_counts()):
            if count > MAX_CLR:
                raise AuthorClearRectError(
                    f"page {pi} ({self.pages[pi].name!r}): {count} clear "
                    f"rects from other pages exceed MAX_CLR={MAX_CLR} "
                    f"(pixel_page_compile.py:297-309)"
                    # rung035: name the culprits — deduped uncovered
                    # footprints grouped by source page, so one retry
                    # suffices (the detail lines land BEFORE the fix
                    # hint, which AuthorError.__str__ appends last).
                    + self._clear_rect_detail(pi),
                    gate="clear-rects",
                    constant="MAX_CLR",
                    actual=count,
                    allowed=MAX_CLR,
                    fix="align widget footprints across pages so fewer "
                        "clear rects are needed",
                )

        # gate 1 (write_spec leg): dangling page:<unknown> targets.
        # Mirror the emitter's page-naming EXACTLY: the k-th distinct
        # first-tab target names the k-th page; otherwise pageN fallback.
        page_targets: List[str] = []
        for page in self.pages:
            if (page.first_tab_target is not None
                    and page.first_tab_target not in page_targets):
                page_targets.append(page.first_tab_target)
        emitted_names = set()
        for fi in range(len(self.pages)):
            emitted_names.add(
                page_targets[fi] if fi < len(page_targets) else f"page{fi + 1}"
            )
        for page in self.pages:
            for wd in page.widgets:
                if wd.action.startswith("page:"):
                    target = wd.action[len("page:"):]
                    if target not in emitted_names:
                        raise AuthorTargetError(
                            f"widget {wd.name!r}: dangling target "
                            f"page:{target} (defined pages: {sorted(emitted_names)})",
                            gate="target",
                            fix="point page:<t> at one of the defined "
                                "pages listed in this error",
                        )

    # ------------------------------------------------------------------
    def build_doc(self) -> Document:
        """Run every gate over the live Document and return it.

        The Document is maintained incrementally (one "pages" layer;
        page k is keyframe index k-1, frame_count = page count), so
        playhead_scrub(frame k) is exactly page k's widgets at any
        point; write_spec just gates + emits.
        """
        self._run_gates()
        return self._doc

    def write_spec(self, path) -> str:
        """Run every gate, then emit via the pinned deterministic emitter.

        Refuses (AuthorError family) unless EVERY gate is green; the
        emit-time fail-closed laws in export_pixel_page remain as the
        backstop.
        """
        doc = self.build_doc()
        return _emit_write_spec(doc, path)


# ----------------------------------------------------------------------
# rung021: check CLI — package the SDK gates for actual use.
# Stdlib argparse only; no network, no geometry_os toolchain import;
# writes ONLY to the --out path and the system temp dir.
# ----------------------------------------------------------------------
def check(script_path, out=None) -> Tuple[bool, str]:
    """Gate an authoring script; return (ok, one-line verdict message)."""
    ok, message, _budget = _check(script_path, out, want_budget=False)
    return ok, message


def _check(script_path, out=None,
           want_budget=False) -> Tuple[bool, str, Optional[dict]]:
    """Shared check engine (rung026): gates an authoring script.

    (rung031 keeps the (ok, message, budget) contract byte-for-byte;
    _check_detailed adds the structured JSON verdict payload that
    `check --json` prints.)
    """
    ok, message, budget, _info = _check_detailed(
        script_path, out, want_budget
    )
    return ok, message, budget


def _error_info(exc) -> dict:
    """rung031: structured verdict fields for a failed check.

    Non-AuthorError failures (SyntaxError in the script, missing
    build(), wrong return type) report gate="script" — an AI parser
    never falls back to prose on exit 1.
    """
    info = {
        "ok": False,
        "gate": "script",
        "constant": None,
        "actual": None,
        "allowed": None,
        "fix": None,
        "error": str(exc),
    }
    if isinstance(exc, AuthorError):
        info["gate"] = exc.gate or type(exc).__name__
        info["constant"] = exc.constant
        info["actual"] = exc.actual
        info["allowed"] = exc.allowed
        info["fix"] = exc.fix
    return info


def _check_detailed(script_path, out=None,
                    want_budget=False) -> Tuple[bool, str,
                                                Optional[dict], dict]:
    """Shared check engine (rung026): gates an authoring script.

    Returns (ok, message, budget, info) — budget is None unless want_budget is
    True AND the check succeeded; then it is author.budget(), the live
    capacity report for `check --budget`.

    script_path must be a Python file defining a module-level build()
    returning an Author. EVERY gate is enforced: the call-time gates run
    during build(), and the full write_spec() leg (page law, geometry,
    caps, dangling targets, pinned emitter) runs against a temp file.

    Verdict:
      (True,  "OK <pages>/<widgets>")  — every gate green
      (False, "FAIL <Gate>: <error>")  — the first failing gate's error

    out (the --out path) receives the emitted spec bytes; when omitted
    the temp emission is discarded.
    """
    script_path = str(script_path)
    try:
        script_spec = importlib.util.spec_from_file_location(
            "_flashx_check_script", script_path
        )
        if script_spec is None or script_spec.loader is None:
            return False, (
                f"FAIL ScriptError: cannot load script {script_path!r}"
            ), None, {
                "ok": False, "gate": "script",
                "constant": None, "actual": None, "allowed": None,
                "fix": "pass the path of an existing Python file",
                "error": f"cannot load script {script_path!r}",
            }
        module = importlib.util.module_from_spec(script_spec)
        script_spec.loader.exec_module(module)
        build = getattr(module, "build", None)
        if not callable(build):
            return False, (
                "FAIL ScriptError: script must define a module-level "
                "build() returning an Author"
            ), None, {
                "ok": False, "gate": "script",
                "constant": None, "actual": None, "allowed": None,
                "fix": "define build() at module level returning an Author",
                "error": ("script must define a module-level build() "
                          "returning an Author"),
            }
        author = build()
        if not isinstance(author, Author):
            return False, (
                f"FAIL ScriptError: build() returned "
                f"{type(author).__name__}, expected Author"
            ), None, {
                "ok": False, "gate": "script",
                "constant": None, "actual": None, "allowed": None,
                "fix": "make build() return an Author",
                "error": (f"build() returned {type(author).__name__}, "
                          f"expected Author"),
            }
    except Exception as exc:
        return False, f"FAIL {type(exc).__name__}: {exc}", None, \
            _error_info(exc)

    handle_fd, tmp_path = tempfile.mkstemp(
        prefix="flashx_check_", suffix=".json"
    )
    os.close(handle_fd)
    try:
        author.write_spec(tmp_path)
        with open(tmp_path, "rb") as handle:
            spec_bytes = handle.read()
    except Exception as exc:
        return False, f"FAIL {type(exc).__name__}: {exc}", None, \
            _error_info(exc)
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)

    if out is not None:
        with open(str(out), "wb") as handle:
            handle.write(spec_bytes)
    pages = len(author.pages)
    widgets = sum(len(page.widgets) for page in author.pages)
    budget = author.budget() if want_budget else None
    info = {"ok": True, "pages": pages, "widgets": widgets}
    if budget is not None:
        info["budget"] = budget
    return True, f"OK {pages}/{widgets}", budget, info


def _compile_rts(spec_path, out_path) -> str:
    """Compile seam (rung025): late-binding wrapper around the emitter's
    external-toolchain compiler. The attribute is resolved at CALL time
    from flashx_ir.export_pixel_page, so monkeypatching EITHER
    flashx_author._compile_rts OR
    flashx_ir.export_pixel_page.compile_rts is visible here. The
    toolchain is never imported — compile_rts shells out (rung023).
    """
    return _export_pixel_page.compile_rts(spec_path, out_path)


# ----------------------------------------------------------------------
# rung025: describe — live gate introspection; build — one-command
# author-to-.rts.png. Stdlib only; writes ONLY to --out and the system
# temp dir; every failure is fail-closed (no partial output).
# ----------------------------------------------------------------------
def describe_contract() -> dict:
    """Return the live authoring contract as a deterministic dict.

    Built DIRECTLY from this module's live constants (never duplicated
    literals), so the CLI always reports what the gates actually
    enforce right now.
    """
    return {
        "mailbox_max": MAILBOX_MAX,
        "win_w": WIN_W,
        "win_h": WIN_H,
        "max_widgets": MAX_WIDGETS_DOC_TOTAL,
        "max_widgets_per_page": MAX_WIDGETS_PER_PAGE,
        "max_actions": MAX_ACTIONS,
        "max_api_endpoints": MAX_API_ENDPOINTS,
        "pool_cap": POOL_CAP,
        "max_clr": MAX_CLR,
        "type_by_prefix": dict(TYPE_BY_PREFIX),
        "prefix_by_type": dict(PREFIX_BY_TYPE),
        "color_format": "[r, g, b]",
    }


def render_agent_contract() -> str:
    """Render the docs/AGENT_CONTRACT.md content (rung033).

    Generated LIVE from describe_contract() (never duplicated
    literals), inspect.signature() over the helper methods, the
    fail-closed error taxonomy and one pinned worked example whose
    verdict is re-verified against the live gates. Hermetic: stdlib
    only, no toolchain, no network. Ends with exactly one trailing
    newline so

        python3 -m flashx_author contract > docs/AGENT_CONTRACT.md

    regenerates the byte-exact file; the drift-pin test asserts the
    file EQUALS this render, so regeneration is a command and a hand
    edit always fails the suite.
    """
    contract = describe_contract()
    lines: List[str] = []
    add = lines.append
    add("FLASHX AUTHOR AGENT CONTRACT (rung033)")
    add("Generated LIVE from flashx_author.describe_contract() + inspect —")
    add("DO NOT hand-edit this file. Regenerate with:")
    add("    python3 -m flashx_author contract > docs/AGENT_CONTRACT.md")
    add("")
    add("## Gate limits (live constants)")
    for key in (
        "mailbox_max", "win_w", "win_h", "max_widgets",
        "max_widgets_per_page", "max_actions", "max_api_endpoints",
        "pool_cap", "max_clr", "color_format",
    ):
        add(f"{key}={contract[key]}")
    add("")
    add("## Widget type prefixes (live)")
    for key in ("type_by_prefix", "prefix_by_type"):
        items = " ".join(
            f"{name}={value}" for name, value in sorted(contract[key].items())
        )
        add(f"{key}: {items}")
    add("")
    add("## Helper signatures (live via inspect)")
    for label, obj in (
        ("Author", Author),
        ("Author.scaffold", Author.scaffold),
        ("author.page", Author.page),
        ("author.plan", Author.plan),
        ("author.write_spec", Author.write_spec),
        ("author.budget", Author.budget),
        ("page.widget", Page.widget),
        ("page.app_slot", Page.app_slot),
        ("page.nav_bar", Page.nav_bar),
        ("page.footer_band", Page.footer_band),
        ("row", row),
        ("column", column),
        ("grid", grid),
    ):
        sig = inspect.signature(obj)
        text = f"{label}{sig}"
        if label.startswith("author.") or label.startswith("page."):
            text = text.replace("(self, ", "(", 1).replace("(self)", "()", 1)
        add(text)
    add("")
    add("## Wire formats")
    add("name = prefix__TEXT__action  (TEXT ASCII, no '____' inside)")
    add("action = ^(page|api):[A-Za-z0-9_.-]+$")
    add("rect = (x, y, w, h) with 0 <= x, x + w <= min(win_w, mailbox_max)")
    add("                   and 0 <= y, y + h <= min(win_h, mailbox_max)")
    add("color = [r, g, b] ints 0-255, omitted from the wire when None")
    add("spec = one 'pages' layer, keyframe k-1 = page k (keyframe-REPLACE)")
    add("")
    add("## Nesting sugar (rung035; rung447 nested-apps contract)")
    add("page.app_slot(app, rect, label=None, color=None) emits the whole")
    add("run of three widgets: btn 'OPEN <label>' -> api:wm.open.<app>, btn")
    add("'CLOSE <label>' -> api:wm.close.<app>, card 'SLOT:<app>' AT rect")
    add("(the dock slot; the per-page disjointness gate guards it). Buttons")
    add("share one strip directly above the dock (each half the dock width,")
    add("10px tall). <app> must be ascii ^[A-Za-z0-9_.-]+$ with no '__' and")
    add("is refused at call time (gate 'app_slot'). Child apps keep their")
    add("own VM budget; MAX_CLR applies to the added footprints as usual.")
    add("")
    add("## Failure taxonomy (fail-closed; first failing gate wins)")
    for name, note in (
        ("AuthorNamingError", "bad text/action/type/name"),
        ("AuthorMailboxError", "rect outside the mailbox/win bounds"),
        ("AuthorPageError", "page law / duplicate first-tab target"),
        ("AuthorGeometryError", "per-page AABB overlap"),
        ("AuthorCapError", "tenant caps exceeded"),
        ("AuthorTargetError", "dangling page:<unknown> at write_spec()"),
        ("AuthorPoolError", "text + endpoint pool overflow"),
        ("AuthorClearRectError", "clear_rect law violated"),
        ("ToolchainError", "external compile toolchain absent (build only)"),
    ):
        if name != "ToolchainError" and not isinstance(
            globals().get(name), type
        ):
            raise RuntimeError(f"stale agent-contract taxonomy: {name}")
        add(f"{name}: {note}")
    add("")
    add("## Worked example (pinned)")
    add("from flashx_author import Author")
    add("")
    add("def build():")
    add("    a = Author(240, 240)")
    add('    page = a.page("status")')
    add('    page.nav_bar(tabs=["status"], active="status")')
    add('    page.widget("text", "hello", rect=(8, 40, 224, 14))')
    add("    return a")
    add("")
    add("# python3 -m flashx_author check script.py  ->  OK 1/2")
    add("# python3 -m flashx_author build script.py --out out.rts.png")
    return "\n".join(lines) + "\n"


def _render_script_preview(script_path) -> str:
    """Hermetic preview engine behind the rung033 --preview flags.

    The emitted spec is produced IN-PROCESS via Author.write_spec() to
    a temp file and rendered by flashx_author_preview.render_spec_ascii
    — the external toolchain seam (_compile_rts /
    flashx_ir.export_pixel_page.compile_rts) is NEVER touched, so
    `check --preview` works on a machine with no Rust toolchain at all.
    """
    script_path = str(script_path)
    script_spec = importlib.util.spec_from_file_location(
        "_flashx_preview_script", script_path
    )
    if script_spec is None or script_spec.loader is None:
        raise ValueError(f"cannot load script {script_path!r}")
    module = importlib.util.module_from_spec(script_spec)
    script_spec.loader.exec_module(module)
    build = getattr(module, "build", None)
    if not callable(build):
        raise TypeError("script must define a module-level build()")
    author = build()
    if not isinstance(author, Author):
        raise TypeError(
            f"build() returned {type(author).__name__}, expected Author"
        )
    handle_fd, tmp_path = tempfile.mkstemp(
        prefix="flashx_preview_", suffix=".json"
    )
    os.close(handle_fd)
    try:
        author.write_spec(tmp_path)
        with open(tmp_path, "r", encoding="utf-8") as handle:
            spec = json.load(handle)
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
    import flashx_author_preview

    return flashx_author_preview.render_spec_ascii(spec)


def build_rts(script_path, out_path) -> Tuple[bool, str]:
    """Gate an authoring script and compile it to a .rts.png.

    One-command author-to-.rts.png: rung021 gates first (check against
    a temp spec), then the external toolchain via the _compile_rts
    seam. Fail-closed: on gate failure out_path is never touched; on
    compile failure (including ToolchainError when the external
    binaries are absent) no partial output is kept and the temp spec is
    always cleaned up.

    Verdict:
      (True,  "OK <pages>/<widgets> -> <out_path>")  — every gate green
      (False, "FAIL <Gate>: <error>")                — first failure
    """
    out_path_str = str(out_path)
    handle_fd, tmp_spec = tempfile.mkstemp(
        prefix="flashx_build_", suffix=".json"
    )
    os.close(handle_fd)
    try:
        ok, message = check(script_path, out=tmp_spec)
        if not ok:
            return False, message
        try:
            _compile_rts(tmp_spec, out_path_str)
        except Exception as exc:
            # fail-closed: ToolchainError (absent binaries) and any
            # compile step failure land here; nothing partial remains.
            return False, f"FAIL {type(exc).__name__}: {exc}"
        match = re.match(r"^OK (\d+)/(\d+)$", message)
        if match is None:
            return False, (
                f"FAIL InternalError: unexpected check verdict {message!r}"
            )
        pages, widgets = match.group(1), match.group(2)
        return True, f"OK {pages}/{widgets} -> {out_path_str}"
    finally:
        if os.path.exists(tmp_spec):
            os.unlink(tmp_spec)


def main(argv=None) -> int:
    """Entry point for `python3 -m flashx_author`; returns the exit code."""
    parser = argparse.ArgumentParser(
        prog="flashx_author",
        description=(
            "flashx_author authoring SDK (rung018 gates, rung021 check CLI)"
        ),
    )
    subparsers = parser.add_subparsers(dest="command")
    parser_check = subparsers.add_parser(
        "check", help="gate an authoring script (build() -> Author)"
    )
    parser_check.add_argument("script", help="path to an authoring script")
    parser_check.add_argument(
        "--out", default=None,
        help="also write the emitted spec bytes to this path",
    )
    parser_check.add_argument(
        "--budget", action="store_true",
        help="after a successful check, print a second line with the "
             "deterministic JSON capacity report (author.budget())",
    )
    parser_check.add_argument(
        "--json", action="store_true",
        help="emit a structured JSON verdict on stdout in BOTH outcomes "
             "(rung031: an AI parser never falls back to prose on exit 1)",
    )
    parser_check.add_argument(
        "--preview", action="store_true",
        help="after a successful check, print the deterministic ASCII "
             "preview of every page (rung033: HERMETIC — rendered from "
             "the in-process spec, never from compile_rts, so it works "
             "with no Rust toolchain)",
    )
    parser_contract = subparsers.add_parser(
        "contract",
        help="print the generated agent contract (rung033)",
    )
    parser_contract.add_argument(
        "--out", default=None,
        help="also write the contract bytes to this path (e.g. "
             "docs/AGENT_CONTRACT.md); stdout always gets the bytes",
    )
    parser_describe = subparsers.add_parser(
        "describe",
        help="print the live authoring contract (limits, prefixes)",
    )
    parser_describe.add_argument(
        "--json", action="store_true",
        help="emit sorted deterministic JSON (indent=2) instead of "
             "readable key=value lines",
    )
    parser_build = subparsers.add_parser(
        "build",
        help="gate an authoring script and compile it to a .rts.png",
    )
    parser_build.add_argument("script", help="path to an authoring script")
    parser_build.add_argument(
        "--out", required=True,
        help="path of the .rts.png to write (fail-closed: never a "
             "partial output)",
    )
    parser_build.add_argument(
        "--preview", action="store_true",
        help="after a successful compile, print the deterministic ASCII "
             "preview of every page (rung033)",
    )
    args = parser.parse_args(argv)
    if args.command == "check":
        ok, message, budget, info = _check_detailed(
            args.script, out=args.out, want_budget=args.budget
        )
        if args.json:
            payload = dict(info)
            if ok and args.budget and budget is not None:
                payload["budget"] = budget
            print(json.dumps(payload, sort_keys=True))
        else:
            print(message)
            if ok and args.budget:
                print(json.dumps(budget, sort_keys=True))
        if ok and args.preview:
            sys.stdout.write(_render_script_preview(args.script))
        return 0 if ok else 1
    if args.command == "contract":
        rendered = render_agent_contract()
        sys.stdout.write(rendered)
        if args.out is not None:
            with open(str(args.out), "w", encoding="utf-8") as handle:
                handle.write(rendered)
        return 0
    if args.command == "describe":
        contract = describe_contract()
        if args.json:
            print(json.dumps(contract, indent=2, sort_keys=True))
        else:
            for key in sorted(contract):
                value = contract[key]
                if isinstance(value, dict):
                    value = json.dumps(value, sort_keys=True)
                print(f"{key}={value}")
        return 0
    if args.command == "build":
        ok, message = build_rts(args.script, args.out)
        print(message)
        if ok and args.preview:
            sys.stdout.write(_render_script_preview(args.script))
        return 0 if ok else 1
    parser.print_usage()
    return 2


if __name__ == "__main__":
    # `python -m flashx_author` executes this file as __main__ — a module
    # object DISTINCT from sys.modules["flashx_author"]. Delegating to the
    # module's own main() keeps ONE Author class shared with the authoring
    # scripts loaded by check(), so isinstance stays meaningful.
    from flashx_author import main as _module_main

    sys.exit(_module_main())
