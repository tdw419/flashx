"""flashx_shell.panels — right-column panel models (rung009).

PURE PYTHON: no gi import anywhere in this module. Implements the panel
field sets of docs/UI_SPEC.md section 1 plus the Properties commit rules
(section 3, item 5):

- Color Mixer: mode dropdown (measured value "Solid"; the mode roster is
  a later capture), R/G/B triplet inputs, Alpha %, hex readout. Default
  values live in the era-gray/blue RANGE family — recorded as RANGES,
  never brand-identical hex (UI_SPEC §1 rule: clone records DEFAULT
  document behavior, not the vendor's palette identity).
- Color Swatches: a deterministic 8x6 grid (48 cells). The grid
  dimensions are a DOCUMENTED CHOICE — UI_SPEC §1 leaves the count TODO
  ("capture pass 2"); 8 columns x 6 rows is recorded here, not claimed
  from a capture. Cell values come from a fixed ramp formula (8-step red
  ramp x 6 web-safe green levels x web-safe blue level), not from any
  reference palette.
- Properties commit rules: Enter commits the edit immediately; focus-out
  commits only if the value CHANGED since last commit (focus-out with no
  edit is a no-op — the Flash behavior); Esc reverts and NEVER commits.
  Every committed value routes through the IR attributes — no invented
  state, no parallel model.

The commit event log ((kind, field, value) triples) is the emitted
surface's wiring data: the page script mirrors the same rules over the
same canonical text forms (surface.py renders this module's payload).
"""

from __future__ import annotations

import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple

from flashx_ir.model import Color, Document, PlacedInstance, Shape
from flashx_shell.properties import fields_for

__all__ = [
    "MIXER_MODES",
    "MIXER_DEFAULT_RANGES",
    "MIXER_DEFAULT_ALPHA_PCT",
    "mixer_state",
    "set_rgb",
    "set_alpha",
    "hex_of",
    "SWATCH_ROWS",
    "SWATCH_COLS",
    "SWATCHES",
    "swatch_at",
    "apply_swatch",
    "PropertiesState",
    "commit",
    "revert",
    "commit_payload",
]


# ----------------------------------------------------------------------
# Color Mixer
# ----------------------------------------------------------------------
# Mode dropdown: UI_SPEC §1 measured the fresh-doc value "Solid". The full
# mode roster is a later capture — emitting more modes would invent state.
MIXER_MODES: Tuple[str, ...] = ("Solid",)

# Era-gray/blue default ranges (UI_SPEC §1: recorded as range, never
# brand-identical hex). Blue-leaning gray: blue channel sits above the
# red channel by construction.
MIXER_DEFAULT_RANGES: Dict[str, Tuple[int, int]] = {
    "r": (96, 144),
    "g": (112, 160),
    "b": (144, 192),
}
MIXER_DEFAULT_ALPHA_PCT = 100


def mixer_state() -> Dict[str, Any]:
    """Fresh-doc mixer state: mode "Solid", channels at the midpoints of
    the recorded era-gray/blue ranges, Alpha 100%, fill well active."""
    return {
        "mode": MIXER_MODES[0],
        "r": (MIXER_DEFAULT_RANGES["r"][0] + MIXER_DEFAULT_RANGES["r"][1]) // 2,
        "g": (MIXER_DEFAULT_RANGES["g"][0] + MIXER_DEFAULT_RANGES["g"][1]) // 2,
        "b": (MIXER_DEFAULT_RANGES["b"][0] + MIXER_DEFAULT_RANGES["b"][1]) // 2,
        "alpha": MIXER_DEFAULT_ALPHA_PCT,
        "active_well": "fill",
    }


def _clamp_channel(v: Any) -> int:
    """Deterministic channel coercion: int, clamped to 0-255."""
    return max(0, min(255, int(v)))


def set_rgb(state: Dict[str, Any], r: Any, g: Any, b: Any) -> Dict[str, Any]:
    """Set the R/G/B triplet (each clamped to 0-255); returns the state."""
    state["r"] = _clamp_channel(r)
    state["g"] = _clamp_channel(g)
    state["b"] = _clamp_channel(b)
    return state


def set_alpha(state: Dict[str, Any], pct: Any) -> Dict[str, Any]:
    """Set Alpha % (clamped to 0-100); returns the state."""
    state["alpha"] = max(0, min(100, int(pct)))
    return state


def hex_of(state: Dict[str, Any]) -> str:
    """Hex readout: lowercase, 2 hex digits per channel, deterministic."""
    return f"#{state['r']:02x}{state['g']:02x}{state['b']:02x}"


# ----------------------------------------------------------------------
# Color Swatches
# ----------------------------------------------------------------------
# Grid dimensions: 8 columns x 6 rows = 48 cells. DOCUMENTED CHOICE —
# UI_SPEC §1 records the cell-grid dimensions as TODO ("count on capture
# pass 2"); this rung resolves that TODO to a fixed, commented grid, NOT
# to a capture claim. Cell colors come from a fixed ramp formula (see
# _swatch_hex), deterministic and reference-free.
SWATCH_COLS = 8
SWATCH_ROWS = 6


def _swatch_hex(row: int, col: int) -> str:
    """Fixed ramp formula per cell: red steps an 8-level ramp, green a
    web-safe 6-level ramp, blue a web-safe level picked deterministically
    from the cell coordinates. Every cell is a distinct color."""
    r = min(255, col * 36)
    g = min(255, row * 51)
    b = ((row * 5 + col * 3) % 6) * 51
    return f"#{r:02x}{g:02x}{b:02x}"


SWATCHES: Tuple[Tuple[str, ...], ...] = tuple(
    tuple(_swatch_hex(row, col) for col in range(SWATCH_COLS))
    for row in range(SWATCH_ROWS)
)


def swatch_at(row: int, col: int) -> str:
    """Hex color of the swatch cell at (row, col); IndexError outside the
    fixed grid (UI_SPEC documents the dimensions in this module)."""
    if not (0 <= row < SWATCH_ROWS) or not (0 <= col < SWATCH_COLS):
        raise IndexError(
            f"swatch_at: ({row}, {col}) outside the "
            f"{SWATCH_COLS}x{SWATCH_ROWS} grid"
        )
    return SWATCHES[row][col]


def apply_swatch(
    state: Dict[str, Any], row: int, col: int, well: str = "fill"
) -> Dict[str, Any]:
    """Click a swatch: applies its color to the active well (fill or
    stroke) and records the well; returns the state."""
    if well not in ("fill", "stroke"):
        raise ValueError(f"apply_swatch: unknown well {well!r}")
    value = swatch_at(row, col)
    state["r"] = int(value[1:3], 16)
    state["g"] = int(value[3:5], 16)
    state["b"] = int(value[5:7], 16)
    state["active_well"] = well
    return state


# ----------------------------------------------------------------------
# Properties inspector commit rules (UI_SPEC §3, item 5)
# ----------------------------------------------------------------------
def _fmt(v: float) -> str:
    """Fixed 2-decimal formatting, trailing zeros stripped, locale-free
    (same convention as flashx_ir.export_svg._fmt)."""
    s = f"{float(v):.2f}".rstrip("0").rstrip(".")
    if s in ("", "-", "-0"):
        return "0"
    return s


_COLOR_RE = re.compile(r"#([0-9a-fA-F]{6})")

_INT_FIELDS = {"stage-width", "stage-height", "frame-rate"}
_DOC_FIELDS = {
    "stage-width": "stage_width",
    "stage-height": "stage_height",
    "frame-rate": "frame_rate",
    "background": "background_color",
}
_SHAPE_FIELDS = {
    "fill": "fill",
    "stroke": "stroke_color",
    "stroke-width": "stroke_width",
}


def _parse(kind: str, text: str) -> Optional[object]:
    """Parse a field edit by kind. number -> finite float; color ->
    #rrggbb Color; anything else (or unparseable text) -> None."""
    if kind == "number":
        try:
            v = float(text)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(v):
            return None
        return v
    if kind == "color":
        m = _COLOR_RE.fullmatch(text)
        if m is None:
            return None
        h = m.group(1)
        return Color(r=int(h[0:2], 16), g=int(h[2:4], 16), b=int(h[4:6], 16))
    if kind == "text":
        # rung016: the PlacedInstance name field — the text itself is the
        # value; empty text no-ops (an empty name is "absent", never an
        # invented empty-string IR value).
        return text if text else None
    return None


def _canonical(kind: str, value: object) -> str:
    """Canonical committed TEXT for a field value: the form the emitted
    input carries and the form focus-out compares against."""
    if value is None:
        return ""
    if kind == "number":
        return _fmt(float(value))
    return str(value)


def _committed_value(kind: str, parsed: Any) -> Any:
    """Baseline value stored after a commit (float for numbers, lowercase
    hex text for colors)."""
    if kind == "color":
        c = parsed
        return f"#{c.r:02x}{c.g:02x}{c.b:02x}"
    if kind == "text":
        return str(parsed)
    return float(parsed)  # type: ignore[arg-type]


class PropertiesState:
    """Commit-rule state for one Properties inspector target.

    `baseline` holds the LAST COMMITTED value per field (from the IR —
    never invented); `events` is the deterministic commit log. The target
    is either None/a Document (document-level field set) or a Shape.
    PlacedInstance geometry (x/y/width/height) is DERIVED from the symbol
    bbox — read-only this rung; edits there no-op rather than invent a
    scaling transform.
    """

    def __init__(self, target: Optional[object] = None, doc: Optional[Document] = None):
        self.target = target
        self.doc = doc
        self.kinds: Dict[str, str] = {}
        self.baseline: Dict[str, object] = {}
        for name, kind, value in fields_for(target, doc):
            self.kinds[name] = kind
            self.baseline[name] = value
        self.events: List[Tuple[str, str, object]] = []


def _apply(state: PropertiesState, field: str, parsed: object) -> bool:
    """Route a parsed commit value through the IR attributes. Returns
    False (-> no-op event) for unknown fields and derived targets."""
    target = state.target
    doc = state.doc
    if target is None or isinstance(target, Document):
        if doc is None and isinstance(target, Document):
            doc = target
        if doc is None:
            return False
        if field in _INT_FIELDS:
            setattr(doc, _DOC_FIELDS[field], int(round(parsed)))  # type: ignore[arg-type]
            return True
        if field == "background":
            doc.background_color = parsed  # type: ignore[assignment]
            return True
        return False
    if isinstance(target, Shape):
        attr = _SHAPE_FIELDS.get(field)
        if attr is None:
            return False
        setattr(target, attr, parsed)
        return True
    if isinstance(target, PlacedInstance):
        # rung016: the name field is the one editable PlacedInstance
        # attribute (rung013 author->compiler naming contract); the bbox-
        # derived geometry fields stay read-only — refusing to invent a
        # scaling transform.
        if field == "name" and isinstance(parsed, str):
            target.name = parsed
            return True
        return False
    # Unknown target: refusing to invent state.
    return False


def commit(
    state: PropertiesState, field: str, value: object, key: str
) -> PropertiesState:
    """Commit-rule model (UI_SPEC §3 item 5).

    key == "enter": the edit commits IMMEDIATELY (even if identical to
    the last committed value).
    key == "focus-out": commits ONLY if the edited text differs from the
    canonical text of the last committed value; focus-out with no edit is
    a no-op (the Flash behavior).
    Esc is NOT a commit key — use revert(); commit() rejects any other
    key with ValueError so an escaped edit can never land through this
    path.

    Unparseable values and unknown fields no-op with an event (determin-
    istic; edge-response rules are a later capture). Every committed
    value routes through the IR attributes (_apply) — no invented state.
    """
    if key not in ("enter", "focus-out"):
        raise ValueError(
            f"commit: unknown key {key!r} (expected 'enter' or 'focus-out'; "
            "Esc reverts via revert(), it never commits)"
        )
    text = "" if value is None else str(value)
    kind = state.kinds.get(field)
    if kind is None:
        state.events.append(("noop", field, text))
        return state
    if key == "focus-out" and text == _canonical(kind, state.baseline.get(field)):
        state.events.append(("noop", field, text))
        return state
    parsed = _parse(kind, text)
    if parsed is None or not _apply(state, field, parsed):
        state.events.append(("noop", field, text))
        return state
    state.baseline[field] = _committed_value(kind, parsed)
    state.events.append(("commit", field, state.baseline[field]))
    return state


def revert(state: PropertiesState, field: str) -> PropertiesState:
    """Esc: revert the edit to the last committed text. NEVER commits —
    the event log only records ("revert", field, committed_text)."""
    kind = state.kinds.get(field, "")
    state.events.append(
        ("revert", field, _canonical(kind, state.baseline.get(field)))
    )
    return state


def commit_payload(target: Optional[object] = None, doc: Optional[Document] = None) -> str:
    """Commit-rules data for the emitted page script: per field the name,
    kind and canonical last-committed text. Deterministic JSON (sorted
    keys, compact). The JS mirror (surface.py) applies the same rules to
    this payload."""
    data = {
        "fields": [
            {"field": name, "kind": kind, "committed": _canonical(kind, value)}
            for name, kind, value in fields_for(target, doc)
        ]
    }
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
