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

import importlib
import os
import re
from typing import Dict, List, Optional, Sequence, Tuple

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
    "Author",
    "Page",
    "Widget",
    "PREFIX_BY_TYPE",
    "MAILBOX_MAX",
    "MAX_WIDGETS_PER_PAGE",
    "MAX_ACTIONS",
    "MAX_API_ENDPOINTS",
]

MAILBOX_MAX = 255
MAX_WIDGETS_PER_PAGE = 32
MAX_ACTIONS = 16
MAX_API_ENDPOINTS = 8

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
    """Base class: an authoring-time gate refused the document."""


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


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _overlap(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int]) -> bool:
    """Exact AABB overlap for axis-aligned integer rects."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def _check_color(color) -> Optional[Color]:
    """color=None or (r, g, b) ints 0-255 -> Color (alpha 255)."""
    if color is None:
        return None
    if not isinstance(color, (tuple, list)) or len(color) != 3:
        raise AuthorError(
            f"color must be None or an (r, g, b) triple, got {color!r}"
        )
    for ch in color:
        if not isinstance(ch, int) or isinstance(ch, bool) or not 0 <= ch <= 255:
            raise AuthorError(
                f"color channels must be ints 0-255, got {color!r}"
            )
    r, g, b = color
    return Color(r=r, g=g, b=b, a=255)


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
    def widget(self, wtype: str, text: str, action: str,
               rect: Sequence[int], color=None) -> Widget:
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
                f"{sorted(TYPE_BY_PREFIX)})"
            )

        # -- gate 1b: TEXT segment ------------------------------------
        if not isinstance(text, str) or not text:
            raise AuthorNamingError(f"widget text must be a non-empty str, got {text!r}")
        if not text.isascii():
            raise AuthorNamingError(
                f"widget text {text!r} must be ASCII (compiler embeds it verbatim)"
            )
        if "__" in text:
            raise AuthorNamingError(
                f"widget text {text!r} must not contain '__' (contract separator)"
            )

        # -- gate 1c: action segment ----------------------------------
        if not isinstance(action, str) or not action:
            raise AuthorNamingError(f"widget action must be a non-empty str, got {action!r}")
        if "__" in action:
            raise AuthorNamingError(
                f"widget action {action!r} must not contain '__' (contract separator)"
            )
        if not _ACTION_RE.match(action):
            raise AuthorNamingError(
                f"widget action {action!r} violates ^(page|api):[A-Za-z0-9_.-]+$"
            )

        # -- gate 3: mailbox at call time ------------------------------
        if not isinstance(rect, (tuple, list)) or len(rect) != 4:
            raise AuthorMailboxError(
                f"rect must be an (x, y, w, h) 4-tuple, got {rect!r}"
            )
        for v in rect:
            if not isinstance(v, int) or isinstance(v, bool):
                raise AuthorMailboxError(f"rect values must be ints, got {rect!r}")
        x, y, w, h = rect
        if x < 0 or y < 0:
            raise AuthorMailboxError(
                f"rect {rect!r}: negative origin (mailbox law: x, y >= 0)"
            )
        if w <= 0 or h <= 0:
            raise AuthorMailboxError(
                f"rect {rect!r}: degenerate size (mailbox law: w, h > 0)"
            )
        if x + w > author.w or y + h > author.h:
            raise AuthorMailboxError(
                f"rect {rect!r} exceeds Author({author.w}, {author.h}) bounds"
            )
        if x + w > MAILBOX_MAX or y + h > MAILBOX_MAX:
            raise AuthorMailboxError(
                f"rect {rect!r} exceeds the {MAILBOX_MAX} mailbox law"
            )

        # -- gate 4: per-page AABB disjointness (built-in, call time) --
        for existing in self.widgets:
            if _overlap(existing.rect, (x, y, w, h)):
                raise AuthorGeometryError(
                    f"widget {text!r} rect {(x, y, w, h)!r} overlaps "
                    f"{existing.name!r} rect {existing.rect!r} on page {self.name!r} "
                    f"(per-page disjointness gate)"
                )

        # -- gate 5: tenant caps (call time) ---------------------------
        if len(self.widgets) >= MAX_WIDGETS_PER_PAGE:
            raise AuthorCapError(
                f"page {self.name!r} already holds {MAX_WIDGETS_PER_PAGE} widgets "
                f"(cap {MAX_WIDGETS_PER_PAGE})"
            )
        if action not in author._actions and len(author._actions) >= MAX_ACTIONS:
            raise AuthorCapError(
                f"action {action!r} would exceed the {MAX_ACTIONS} distinct-action cap "
                f"(document currently has {len(author._actions)})"
            )
        if (action.startswith("api:") and action not in author._api_endpoints
                and len(author._api_endpoints) >= MAX_API_ENDPOINTS):
            raise AuthorCapError(
                f"endpoint {action!r} would exceed the {MAX_API_ENDPOINTS} "
                f"api: endpoint cap"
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
                    f"claimed by another page (k-th DISTINCT first-tab rule)"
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


class Author:
    """Authoring entry point: Author(w, h) -> page() -> widget() -> write_spec()."""

    def __init__(self, w: int, h: int, spatial_oracle=None):
        for label, v in (("w", w), ("h", h)):
            if not isinstance(v, int) or isinstance(v, bool):
                raise AuthorMailboxError(f"Author {label} must be an int, got {v!r}")
            if not 0 < v <= MAILBOX_MAX:
                raise AuthorMailboxError(
                    f"Author {label}={v} violates the {MAILBOX_MAX} mailbox law "
                    f"(bounds must be 1..{MAILBOX_MAX})"
                )
        self.w = w
        self.h = h
        self.pages: List[Page] = []
        self._doc = Document(stage_width=w, stage_height=h)
        self._layer = Layer(name="pages")
        self._doc.scene.layers.append(self._layer)
        self._tab_targets: set = set()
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
                    f"'module:attr' string, got {self._oracle_spec!r}"
                )

    # ------------------------------------------------------------------
    def page(self, name: str) -> Page:
        """Create a page; the page law (distinct labels + first-tab rule) applies."""
        if not isinstance(name, str) or not name:
            raise AuthorPageError(f"page name must be a non-empty str, got {name!r}")
        if any(p.name == name for p in self.pages):
            raise AuthorPageError(f"page label {name!r} already exists")
        page = Page(self, name)
        self.pages.append(page)
        return page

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
                f"FLASHX_SPATIAL_ORACLE must be 'module:attr', got {spec!r}"
            )
        try:
            mod = importlib.import_module(mod_name)
            fn = getattr(mod, attr)
        except (ImportError, AttributeError) as exc:
            raise AuthorError(
                f"spatial oracle {spec!r} is configured but unloadable: {exc}"
            ) from exc
        if not callable(fn):
            raise AuthorError(f"spatial oracle {spec!r} is not callable")
        return fn

    def _run_gates(self) -> None:
        """Every gate, re-run over the finished document (write_spec leg)."""
        if not self.pages:
            raise AuthorPageError("refusing to write a document with no pages")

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
                        f"page:{page.first_tab_target}"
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
                            f"overlap ({rects[i]!r} vs {rects[j]!r})"
                        )
            oracle = self._oracle()
            if oracle is not None and rects:
                oracle(rects)

        # gate 5: tenant caps (document-level)
        for page in self.pages:
            if len(page.widgets) > MAX_WIDGETS_PER_PAGE:
                raise AuthorCapError(
                    f"page {page.name!r} holds {len(page.widgets)} widgets "
                    f"(cap {MAX_WIDGETS_PER_PAGE})"
                )
        if len(self._actions) > MAX_ACTIONS:
            raise AuthorCapError(
                f"{len(self._actions)} distinct actions exceed cap {MAX_ACTIONS}"
            )
        if len(self._api_endpoints) > MAX_API_ENDPOINTS:
            raise AuthorCapError(
                f"{len(self._api_endpoints)} api: endpoints exceed cap "
                f"{MAX_API_ENDPOINTS}"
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
                            f"page:{target} (defined pages: {sorted(emitted_names)})"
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
