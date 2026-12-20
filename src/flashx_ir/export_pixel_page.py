"""flashx_ir.export_pixel_page — pixel_page spec emitter (rung013).

Bridge: flashx_ir -> pixel_page_spec.json -> pixel_page_compile.py
(+ glyph_assemble_words --base-words) -> .rts.png. The spec compiler and
glyph toolchain are OUR code (geometry_os_glyph); FlashX stays
authoring-only — the booted page tenant is the runtime (authoring law).

Spec schema (parity with the SWF route, programs/swf_to_pixel_page.py):

    {"actions": ["page:status", ...],
     "pages": [{"name": "page1", "skipped": 0, "widgets": [...]}, ...]}

    widget = {"type", "x", "y", "w", "h", "text", "action"}

Pages: frame N of the root timeline = page N of the spec (1-based). A
page's content is the rung007 playhead-scrub snapshot at frame N —
nearest keyframe at or before the playhead per layer, blank keyframe
ends carried content — which IS the cumulative per-depth display list
(F6 copy-previous semantics). Page count = max frame_count across
layers; shorter layers simply hold their last keyframe content.

Naming contract (author -> compiler carrier, PlacedInstance.name):
`prefix__TEXT__action`, split on `__`; the first `_` in segment 3
becomes `:`. `tab__STATUS__page_status` -> type tab, text STATUS,
action page:status. Prefix -> tenant type mapping matches the SWF
route (TYPE_BY_PREFIX). Deviation from the SWF route, documented: the
IR has no text fields, so a widget's text always comes from the TEXT
segment (the SWF route takes it from DefineEditText when present).

Geometry law (pinned): a widget's bbox is the axis-aligned hull of the
TRANSFORMED edge endpoints AND quadratic control points of the placed
symbol's frame-0 shapes (flashx_shell.selection.placed_bbox). Exact
for axis-aligned rects/lines; a conservative upper bound on curves
(the hull contains the true Bezier extent). Float->int rounding:
round() on the transformed min/max per axis, then int(); w/h are the
differences of the rounded maxima/minima.

Fail-closed laws at EMIT time (the tenant refuses violations silently,
so the emitter must refuse loudly — no silent clipping):
  - MailboxError: x < 0 or y < 0; w <= 0 or h <= 0; x + w > 255 or
    y + h > 255 (mailbox law). The error names the offending widget
    and values.
  - WhitelistError: action class not in {page, api}.
  - NamingError: malformed contract name or unknown type prefix.

Layer semantics: layers with visible == False are SKIPPED entirely
(render gate, matching stage render semantics — their content is not
counted as skipped either). Widget emit order is deterministic across
layers: sorted by (layer_index, depth) — bottom-to-top layer order,
then depth, since two layers may both place depth 1. Unnamed
instances and keyframe shapes cannot become widgets; they are counted
in the page's "skipped" count for honesty, never silently dropped.
The snapshot dict from playhead_scrub is keyed by layer name; layer
names are assumed unique (Flash MX enforces unique layer names, and
flashx_shell.timeline.add_layer generates unique defaults).

write_spec() emits deterministic bytes: sorted keys, 2-space indent,
trailing newline, no timestamps.

compile_rts() shells out to the EXTERNAL toolchain — never imports it
— using the same three-step chain as programs/swf_watch.py (assembler
-> base words, compiler with --base-words; the SWF converter step is
replaced by this emitter). Raises ToolchainError when the binaries
are absent. NOT exercised by the hermetic suite except the absence
path; the success path is skipif-gated on toolchain presence.

Stdlib only; pure Python.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from flashx_ir.model import Document, PlacedInstance, Shape
from flashx_shell.selection import placed_bbox
from flashx_shell.timeline import playhead_scrub

__all__ = [
    "NamingError",
    "MailboxError",
    "WhitelistError",
    "ToolchainError",
    "TYPE_BY_PREFIX",
    "export_pixel_page_spec",
    "write_spec",
    "compile_rts",
]

# prefix -> tenant widget type (parity with programs/swf_to_pixel_page.py)
TYPE_BY_PREFIX = {
    "tab": "tab",
    "btn": "button",
    "txt": "text",
    "hdr": "header",
    "card": "card",
}

# Action whitelist: the tenant executes only these classes; anything
# else fails the emit (fail-closed).
_ACTION_CLASSES = ("page", "api")

_REPO_ROOT = Path(__file__).resolve().parents[2]
# rung017 (item 6, methodology §8 drift): the default toolchain repo
# resolves RELATIVE TO THIS REPOSITORY (override with the
# FLASHX_GLYPH_REPO env var) — never an absolute home path.
_DEFAULT_GLYPH_REPO = _REPO_ROOT / "external" / "geometry_os_glyph"


class NamingError(ValueError):
    """A widget name violates the prefix__TEXT__action contract."""


class MailboxError(ValueError):
    """A widget's geometry violates the mailbox law (fail-closed, no clipping)."""


class WhitelistError(ValueError):
    """A widget's action class is outside the page:/api: whitelist."""


class ToolchainError(RuntimeError):
    """The external pixel_page toolchain is missing or failed."""


def _parse_widget_name(name: str) -> Tuple[str, str, str]:
    """Parse `prefix__TEXT__action` -> (tenant_type, text, action).

    Raises NamingError for a malformed name or unknown prefix and
    WhitelistError for an action class outside the whitelist.
    """
    parts = name.split("__")
    if len(parts) != 3 or not all(parts):
        raise NamingError(
            f"widget name {name!r} violates the naming contract "
            f"prefix__TEXT__action (3 non-empty __-separated segments)"
        )
    # rung017 (item 6): the TEXT segment must be ASCII (the compiler
    # embeds it verbatim into the .rts.png payload — non-ASCII bytes
    # there are undefined behavior). Explicit, fail-closed.
    if not parts[1].isascii():
        raise NamingError(
            f"widget {name!r}: TEXT segment {parts[1]!r} must be ASCII"
        )
    wtype = TYPE_BY_PREFIX.get(parts[0])
    if wtype is None:
        raise NamingError(
            f"widget {name!r}: unknown type prefix {parts[0]!r}; "
            f"contract prefixes: {sorted(TYPE_BY_PREFIX)}"
        )
    segment = parts[2]
    u = segment.find("_")
    action = (segment[:u] + ":" + segment[u + 1:]) if u > 0 else segment
    cls, _, rest = action.partition(":")
    if cls not in _ACTION_CLASSES or not rest:
        raise WhitelistError(
            f"widget {name!r}: action {action!r} is outside the whitelist "
            f"(allowed classes: page:<x>, api:<endpoint>)"
        )
    return wtype, parts[1], action


def _widget_geometry(doc: Document, inst: PlacedInstance) -> Tuple[int, int, int, int]:
    """Transformed bbox as mailbox-law-compliant ints (x, y, w, h)."""
    x0, y0, x1, y1 = placed_bbox(doc, inst)
    xi, yi, xi1, yi1 = (int(round(v)) for v in (x0, y0, x1, y1))
    w, h = xi1 - xi, yi1 - yi
    name = inst.name
    if xi < 0 or yi < 0:
        raise MailboxError(
            f"widget {name!r}: negative origin x={xi}, y={yi} "
            f"(mailbox law: coords must be >= 0)"
        )
    if w <= 0 or h <= 0:
        raise MailboxError(
            f"widget {name!r}: degenerate size w={w}, h={h} (mailbox law)"
        )
    if xi + w > 255 or yi + h > 255:
        raise MailboxError(
            f"widget {name!r}: mailbox law violation x+w={xi + w}, "
            f"y+h={yi + h} > 255 (no silent clipping)"
        )
    return xi, yi, w, h


def _emit_widget(doc: Document, inst: PlacedInstance) -> dict:
    wtype, text, action = _parse_widget_name(inst.name)
    x, y, w, h = _widget_geometry(doc, inst)
    d = {
        "type": wtype,
        "x": x,
        "y": y,
        "w": w,
        "h": h,
        "text": text,
        "action": action,
    }
    # rung018: optional additive color pass-through — omitted when None
    # (zero-churn: hand-built docs without color emit byte-identically).
    # PINNED wire format: {"color": [r, g, b]} ints 0-255. Shape.fill is
    # deliberately NOT emitted (would break byte-parity vs the SWF
    # route); consumer rendering is the geometry_os_glyph cross-lane
    # change.
    if getattr(inst, "color", None) is not None:
        d["color"] = [inst.color.r, inst.color.g, inst.color.b]
    return d


def export_pixel_page_spec(doc: Document) -> dict:
    """Export the document as a pixel_page spec dict (see module docstring)."""
    if not isinstance(doc, Document):
        raise TypeError(
            f"export_pixel_page_spec expects a flashx_ir Document, got {type(doc)!r}"
        )
    scene = doc.scene
    page_count = max((l.timeline.frame_count for l in scene.layers), default=0)
    built: List[Tuple[object, dict]] = []  # (tab_target_or_None, page)
    all_actions: List[str] = []
    for frame in range(1, page_count + 1):
        snap = playhead_scrub(doc, frame)
        widgets: List[Tuple[Tuple[int, int], dict]] = []
        skipped = 0
        for li, layer in enumerate(scene.layers):
            # move-merge at equal depth within a keyframe: the later
            # entry wins, then depths emit in ascending order
            placed: Dict[int, PlacedInstance] = {}
            for entry in snap.get(layer.name, []):
                if isinstance(entry, Shape) or not entry.name:
                    skipped += 1
                    continue
                placed[entry.depth] = entry
            for depth in sorted(placed):
                widgets.append(((li, depth), _emit_widget(doc, placed[depth])))
        # deterministic across layers: (layer_index, depth)
        widgets.sort(key=lambda kv: kv[0])
        page_widgets = [w for _, w in widgets]
        for w in page_widgets:
            if w["action"] not in all_actions:
                all_actions.append(w["action"])
        # page naming (parity with the SWF route): a tab targeting
        # page:<t> self-identifies its page; the k-th DISTINCT tab
        # target names the k-th page, pageN fallback otherwise
        tab_target = None
        for w in page_widgets:
            if w["type"] == "tab" and w["action"].startswith("page:"):
                tab_target = w["action"][len("page:"):]
                break
        built.append((tab_target, {"skipped": skipped, "widgets": page_widgets}))
    page_targets: List[str] = []
    for tab_target, _page in built:
        if tab_target and tab_target not in page_targets:
            page_targets.append(tab_target)
    pages: List[dict] = []
    for fi, (_tab_target, page) in enumerate(built):
        pname = page_targets[fi] if fi < len(page_targets) else f"page{fi + 1}"
        pages.append({"name": pname, **page})
    return {"pages": pages, "actions": all_actions}


def write_spec(doc: Document, path) -> str:
    """Write the spec as deterministic JSON bytes; return the text.

    Sorted keys, 2-space indent, trailing newline, no timestamps.
    """
    spec = export_pixel_page_spec(doc)
    text = json.dumps(spec, sort_keys=True, indent=2, allow_nan=False) + "\n"
    with open(os.fspath(path), "w", encoding="utf-8") as f:
        f.write(text)
    return text


def compile_rts(spec_path, out_path) -> str:
    """Compile a pixel_page spec to a self-contained .rts.png.

    External toolchain (never imported), same three-step chain as
    programs/swf_watch.py with the SWF converter step replaced by this
    module's emitter:

      1. glyph_assemble_words pixel_page.glyph -> base words JSON
      2. pixel_page_compile.py --spec ... --program pixel_page.glyph
         --base-words ... --out ... --manifest ...
      3. (the compiler embeds assembly + pixels into the .rts.png)

    Returns the output path. Raises ToolchainError when the binaries
    are absent or any step fails.

    Assembler resolution (rung023): the explicit FLASHX_GLYPH_ASSEMBLER
    env override wins; otherwise the release build is probed first, then
    the debug build (removes the scratch-mirror workaround).
    """
    repo = Path(
        os.environ.get("FLASHX_GLYPH_REPO", str(_DEFAULT_GLYPH_REPO))
    )
    compiler = repo / "programs" / "pixel_page_compile.py"
    page_glyph = repo / "programs" / "pixel_page.glyph"
    override = os.environ.get("FLASHX_GLYPH_ASSEMBLER")
    if override:
        assembler = Path(override)
    else:
        assembler_candidates = [
            repo / "systems" / "infinite_map_rs" / "target" / "release"
            / "glyph_assemble_words",
            repo / "systems" / "infinite_map_rs" / "target" / "debug"
            / "glyph_assemble_words",
        ]
        assembler = next(
            (c for c in assembler_candidates if c.exists()),
            assembler_candidates[0],
        )
    missing = [str(p) for p in (compiler, page_glyph, assembler) if not p.exists()]
    if missing:
        raise ToolchainError(f"pixel_page toolchain missing: {missing}")

    spec_path = Path(os.fspath(spec_path))
    out_path = Path(os.fspath(out_path))
    manifest = out_path.with_name(out_path.stem + "_manifest.json")
    words = out_path.with_name(out_path.stem + "_base_words.json")

    r = subprocess.run(
        [str(assembler), str(page_glyph), str(words)],
        capture_output=True, text=True, timeout=120,
    )
    if r.returncode != 0:
        raise ToolchainError(
            f"glyph_assemble_words rc={r.returncode}: {r.stderr[-400:]}"
        )
    r = subprocess.run(
        [sys.executable, str(compiler),
         "--spec", str(spec_path),
         "--program", str(page_glyph),
         "--base-words", str(words),
         "--out", str(out_path),
         "--manifest", str(manifest)],
        capture_output=True, text=True, timeout=300,
    )
    if r.returncode != 0:
        raise ToolchainError(
            f"pixel_page_compile rc={r.returncode}: {r.stderr[-400:]}"
        )
    if not out_path.exists():
        raise ToolchainError("pixel_page_compile did not emit .rts.png")
    return str(out_path)
