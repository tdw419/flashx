"""flashx_shell.bridge — the JS<->Python command bridge (rung012).

PURE PYTHON: no gi import anywhere in this module, so the protocol and
dispatch are headless-testable. app.py wires them to the WebKit6
UserContentManager (guarded gi).

Wire format: one JSON object per message
    {"cmd": <name>, "args": {...}, "seq": <int>}
decode(raw) -> Command (malformed JSON / non-object / missing or bad
fields -> BridgeError carrying the offending command name).
encode_reply(doc, surface, seq, changed=True) -> the reply envelope
    {"seq", "changed", "state": <doc-json>, "surface": <html>}
as deterministic JSON bytes (sorted keys, compact separators).

EDIT-STATE CONTRACT (rung012 measured): selection and active-tool are
EDIT STATE, not IR state — EditState lives OUTSIDE the Document and the
IR never stores selection. Selection handlers DELEGATE to rung005's
flashx_shell.selection.Selection (click / shift semantics / marquee,
(layer_index, depth) identity, first-selected order) — no re-implemented
hit testing, no parallel identity scheme.

CHANGED-FLAG + EDGE SEMANTICS (rung012 measured, verbatim):
- select_click shift=false: Selection.click — topmost hit is the sole
  selection, empty area clears; changed iff the selected list differs.
  Clicking empty area with [] already selected is the noop case
  (changed=False); with [X] selected it clears (changed=True).
- select_click shift=true: Selection.shift_click — toggle hit
  membership preserving first-selected order; a shift-click on empty
  area toggles nothing (changed=False).
- select_marquee: Selection.marquee — every bbox-intersecting instance
  in STAGE ORDER; changed iff the selected list differs.
- Mutating handlers: changed iff the Document changed. Selection-only
  handlers: changed iff the EDIT STATE changed. encode_reply carries
  changed verbatim; same-value writes are NOT changes.

REPLY ENVELOPE CONTRACT (rung012 measured, FROZEN):
dispatch(doc, command, state) -> (doc', state', changed, reply) where
reply is a JSON STRING. SUCCESS envelope:
    {"seq": int, "changed": bool, "state": <doc-json dict>,
     "surface": <html str or null>}
ERROR envelope (unknown command / bad args / handler crash — the
no-mutation invariant; the doc and edit state are returned untouched):
    {"seq": int, "changed": false, "surface": null,
     "error": {"cmd": <command name>, "message": <human-readable>}}
"state" is ABSENT from error replies (never emit a stale doc state
alongside an error).

Every handler validates args (types/ranges) before touching the IR and
routes ONLY through public model APIs (same law as rung007) — flashx_
shell.timeline, flashx_shell.panels, flashx_shell.tools, rung005
selection, rung010 persistence.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from flashx_author import budget_from_spec
from flashx_author_preview import render_spec_ascii
from flashx_ir import Keyframe, LibrarySymbol, Timeline
from flashx_ir.export_pixel_page import (
    _DEFAULT_GLYPH_REPO,
    compile_rts as _compile_rts,
    export_pixel_page_spec,
)
from flashx_ir.export_svg import export_svg as _export_svg
from flashx_ir.persistence import canonical_text, load as _fx_load, save as _fx_save
from flashx_ir.model import Document
from flashx_shell import panels, timeline
from flashx_shell.selection import Selection
from flashx_shell.surface import BRIDGE_CLIENT_JS, surface_html
from flashx_shell.tools import (
    DRAG_TOOLS,
    TOOLS,
    DragState,
    begin_drag,
    end_drag,
    update_drag,
)

__all__ = [
    "BridgeError",
    "Command",
    "EditState",
    "decode",
    "encode_reply",
    "dispatch",
    "surface_args",
]


# ----------------------------------------------------------------------
# Protocol: errors + message + edit state
# ----------------------------------------------------------------------
class BridgeError(ValueError):
    """A bridge protocol or handler error, carrying the offending
    command name (``name``) and a human-readable ``message``."""

    def __init__(self, name: str, message: str) -> None:
        super().__init__(message)
        self.name = name
        self.message = message


@dataclass(frozen=True)
class Command:
    """One decoded page command: {"cmd", "args", "seq"}."""

    cmd: str
    args: Dict[str, Any]
    seq: int


@dataclass
class EditState:
    """Editor edit state OUTSIDE the IR (the Document never stores
    selection or the active tool)."""

    active_tool: str = "selection"
    selected: List[Tuple[int, int]] = field(default_factory=list)
    mixer: Dict[str, Any] = field(default_factory=panels.mixer_state)
    # rung016: the active fill/stroke well the mixer/swatch commits target
    # (rung009 commit rules). DEFAULTED field — fresh state stays "fill".
    active_well: str = "fill"
    # rung014: the in-flight drag gesture (a rung006 DragState) between
    # tool_drag_begin / tool_drag_update / tool_drag_end. SIMPLEST
    # CORRECT design: the gesture rides the EditState (one EditState ==
    # one editor session) instead of a bridge session dict — dispatch
    # handlers are pure (doc, command, state) functions, so any
    # cross-command gesture state must live on the state object to
    # survive the stateless dispatch loop.
    drag: Optional[DragState] = None


def decode(raw: Any) -> Command:
    """Decode one wire message (JSON text or UTF-8 bytes) -> Command.

    Malformed JSON, a non-object payload, a missing/invalid cmd, invalid
    args (not an object), or an invalid seq all raise BridgeError with
    the offending command name.
    """
    try:
        message = json.loads(raw)
    except Exception as exc:
        raise BridgeError("<decode>", f"malformed JSON: {exc}") from exc
    if not isinstance(message, dict):
        raise BridgeError("<decode>", f"message must be a JSON object, got {type(message).__name__}")
    cmd = message.get("cmd")
    if not isinstance(cmd, str) or not cmd:
        raise BridgeError("<decode>", f"missing or invalid cmd: {cmd!r}")
    args = message.get("args", {})
    if not isinstance(args, dict):
        raise BridgeError(cmd, f"args must be a JSON object, got {type(args).__name__}")
    seq = message.get("seq", 0)
    if not isinstance(seq, int) or isinstance(seq, bool):
        raise BridgeError(cmd, f"seq must be an int, got {seq!r}")
    return Command(cmd=cmd, args=args, seq=seq)


def encode_reply(
    doc: Document, surface: Optional[str], seq: int, changed: bool = True,
    extra: Optional[Dict[str, Any]] = None,
) -> str:
    """The success reply envelope as deterministic JSON bytes.

    {"seq", "changed", "state": <doc-json envelope dict>, "surface"}.
    rung038: `extra` merges ADDITIONAL top-level keys into the envelope
    (e.g. {"budget": {...}}); None (every existing caller) emits the
    envelope byte-identically to the pre-rung038 form.
    """
    envelope = json.loads(canonical_text(doc))
    reply = {
        "changed": bool(changed),
        "seq": seq,
        "state": envelope,
        "surface": surface,
    }
    if extra:
        reply.update(extra)
    return json.dumps(
        reply,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _error_reply(seq: int, name: str, message: str) -> str:
    """The FROZEN error envelope: surface present and null, state absent."""
    return json.dumps(
        {
            "changed": False,
            "error": {"cmd": name, "message": message},
            "seq": seq,
            "surface": None,
        },
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


# ----------------------------------------------------------------------
# arg-validation helpers (raise BridgeError with the command name)
# ----------------------------------------------------------------------
def _num(name: str, key: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BridgeError(name, f"{key} must be a number, got {value!r}")
    return float(value)


def _int(name: str, key: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BridgeError(name, f"{key} must be an int, got {value!r}")
    return value


def _str(name: str, key: str, value: Any, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value):
        raise BridgeError(name, f"{key} must be a non-empty str, got {value!r}")
    return value


def _layer_at(name: str, doc: Document, index: Any):
    i = _int(name, "layer", index)
    if not 0 <= i < len(doc.scene.layers):
        raise BridgeError(name, f"layer index {i} out of range")
    return doc.scene.layers[i]


# -- rung014: stage pointer/keyboard wiring ------------------------------
# Drawing tools (rung006 DRAG_TOOLS) run pointer gestures through
# begin_drag / update_drag / end_drag. begin/update are EDIT-STATE
# gestures only — no IR mutation, no live preview in v1 — so dispatch's
# default comparison reports changed=False (no full-surface reload per
# mousemove); end registers the constructed Shape and places the
# rung006 PlacedInstance, so the IR bytes change and changed=True.
#
# Registration rules (deterministic, no invented state): end_drag's
# returned symbol_name is the tool name — a PLACEHOLDER, since two
# drags of one tool must not share a library symbol (the second
# registration would clobber the first shape's geometry). The shape is
# registered under the tool name when free, else the first free
# "<tool>_2", "<tool>_3", ... suffix. The placement lands on the
# TOPMOST layer (scene.layers is bottom-to-top, so layers[-1]) at the
# next free depth slot (max(ordered_depths()) + 1, or 0 on an empty
# layer).
def _drag_tool(state: EditState, cmd: str) -> str:
    tool = state.active_tool
    if tool not in DRAG_TOOLS:
        raise BridgeError(cmd, f"active tool {tool!r} is not a drawing tool")
    return tool


def _h_tool_drag_begin(doc: Document, args: Dict[str, Any], state: EditState):
    x = _num("tool_drag_begin", "x", args.get("x"))
    y = _num("tool_drag_begin", "y", args.get("y"))
    tool = _drag_tool(state, "tool_drag_begin")
    if state.drag is not None:
        raise BridgeError(
            "tool_drag_begin", "a drag is already in flight (tool_drag_end first)"
        )
    state.drag = begin_drag(tool, x, y)
    return doc, state, False


def _h_tool_drag_update(doc: Document, args: Dict[str, Any], state: EditState):
    x = _num("tool_drag_update", "x", args.get("x"))
    y = _num("tool_drag_update", "y", args.get("y"))
    if state.drag is None:
        raise BridgeError(
            "tool_drag_update", "no drag in flight (tool_drag_begin first)"
        )
    update_drag(state.drag, x, y)
    return doc, state, False


def _register_drag_result(doc, drag: DragState, placed) -> None:
    """Register end_drag's shape per the rung014 registration rules."""
    if drag.shape is None:
        raise BridgeError("tool_drag_end", "drag produced no shape")
    name = drag.tool
    suffix = 2
    while name in doc.scene.library:
        name = f"{drag.tool}_{suffix}"
        suffix += 1
    doc.scene.library[name] = LibrarySymbol(
        name,
        Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[drag.shape])]),
    )
    placed.symbol_name = name
    layer = doc.scene.layers[-1]
    placed.depth = max(layer.ordered_depths()) + 1 if layer.slots else 0
    layer.place(placed)
    # rung017 (item 3, CRITICAL — dogfood split-brain): the slots entry
    # alone never renders or exports. fxRenderFrame (the surface tween
    # payload) and export_pixel_page_spec both read playhead_scrub,
    # which holds the NEAREST KEYFRAME AT OR BEFORE the playhead.
    # Registration therefore ALSO appends the placement to the layer's
    # CURRENT keyframe (index 0; created when the fresh layer timeline
    # has none) so a drawn instance renders in #stage-frame AND reaches
    # pixel_page_spec.json / .rts.png. Slots remain the edit identity
    # (selection / key_delete); the keyframe copy is the render truth.
    kf0 = next(
        (k for k in layer.timeline.keyframes if k.index == 0), None
    )
    if kf0 is None:
        layer.timeline.keyframes.append(
            Keyframe(index=0, placements=[placed])
        )
    else:
        kf0.placements.append(placed)


def _h_tool_drag_end(doc: Document, args: Dict[str, Any], state: EditState):
    if state.drag is None:
        raise BridgeError("tool_drag_end", "no drag in flight (tool_drag_begin first)")
    # optional pointerup coords: one final update before the gesture
    # closes (shape tools take the last sample; freehand decimation is
    # rung006's, unchanged)
    if "x" in args or "y" in args:
        update_drag(
            state.drag,
            _num("tool_drag_end", "x", args.get("x")),
            _num("tool_drag_end", "y", args.get("y")),
        )
    drag = state.drag
    state.drag = None
    placed = end_drag(drag)
    _register_drag_result(doc, drag, placed)
    return doc, state, True


def _h_key_delete(doc: Document, args: Dict[str, Any], state: EditState):
    # Remove every selected instance from the IR display list; the
    # deleted ids cannot stay selected. Stale ids (a depth already gone,
    # e.g. after doc_load kept the EditState) are skipped, never a
    # crash; the library is untouched (Flash keeps library items).
    # changed reflects the SELECTION change (it empties), not the IR
    # delete count — stale ids still changed edit state.
    changed = bool(state.selected)
    for li, depth in state.selected:
        if 0 <= li < len(doc.scene.layers) and depth in doc.scene.layers[li].slots:
            del doc.scene.layers[li].slots[depth]
            # rung017: a drawn placement now ALSO lives in the layer's
            # keyframes (the render/export source of truth) — purge the
            # matching depth there too, or the deleted shape would keep
            # rendering (and exporting) as a ghost.
            for k in doc.scene.layers[li].timeline.keyframes:
                k.placements = [p for p in k.placements if p.depth != depth]
    state.selected = []
    return doc, state, changed


def _h_key_escape(doc: Document, args: Dict[str, Any], state: EditState):
    # Clear the selection (edit state only); changed iff it was non-empty.
    changed = bool(state.selected)
    state.selected = []
    return doc, state, changed


# ----------------------------------------------------------------------
# handlers: (doc, args, state) -> (doc', state', changed)
# ----------------------------------------------------------------------
def _h_tool_select(doc: Document, args: Dict[str, Any], state: EditState):
    name = _str("tool_select", "name", args.get("name"))
    if name not in TOOLS:
        raise BridgeError("tool_select", f"unknown tool: {name!r} (TOOLS: {TOOLS})")
    changed = state.active_tool != name
    state.active_tool = name
    return doc, state, changed


def _sync_selection(doc: Document, state: EditState) -> Selection:
    """A rung005 Selection carrying the edit state's ids (delegation, not
    re-implementation: all hit testing lives in Selection)."""
    sel = Selection(doc)
    sel._ids = [(int(i[0]), int(i[1])) for i in state.selected]
    return sel


def surface_args(doc: Document, state: EditState) -> Dict[str, Any]:
    """surface_html kwargs for the current edit state: the rung005
    Selection carrying the selected (layer_index, depth) tuples (or None
    when the selection is empty), plus the active tool."""
    selection = _sync_selection(doc, state) if state.selected else None
    return {"selection": selection, "active_tool": state.active_tool}


def _h_select_click(doc: Document, args: Dict[str, Any], state: EditState):
    x = _num("select_click", "x", args.get("x"))
    y = _num("select_click", "y", args.get("y"))
    shift = args.get("shift", False)
    if not isinstance(shift, bool):
        raise BridgeError("select_click", f"shift must be a bool, got {shift!r}")
    sel = _sync_selection(doc, state)
    before = sel.selected_ids
    if shift:
        sel.shift_click(x, y)
    else:
        sel.click(x, y)
    after = sel.selected_ids
    changed = after != before
    state.selected = after
    return doc, state, changed


def _h_select_marquee(doc: Document, args: Dict[str, Any], state: EditState):
    x0 = _num("select_marquee", "x0", args.get("x0"))
    y0 = _num("select_marquee", "y0", args.get("y0"))
    x1 = _num("select_marquee", "x1", args.get("x1"))
    y1 = _num("select_marquee", "y1", args.get("y1"))
    sel = _sync_selection(doc, state)
    before = sel.selected_ids
    sel.marquee((x0, y0, x1, y1))
    after = sel.selected_ids
    changed = after != before
    state.selected = after
    return doc, state, changed


def _h_prop_commit(doc: Document, args: Dict[str, Any], state: EditState):
    field_name = _str("prop_commit", "field", args.get("field"))
    key = _str("prop_commit", "key", args.get("key"))
    value = args.get("value")
    if isinstance(value, bool) or not isinstance(value, (str, int, float)) and value is not None:
        raise BridgeError("prop_commit", f"value must be a str/number, got {value!r}")
    # target: the first-selected instance, or the document (no selection)
    target = None
    if state.selected:
        li, depth = tuple(state.selected[0])
        layer = _layer_at("prop_commit", doc, li)
        target = layer.slots[depth]
    pstate = panels.PropertiesState(target=target, doc=doc)
    try:
        panels.commit(pstate, field_name, value, key)
    except ValueError as exc:
        raise BridgeError("prop_commit", str(exc)) from exc
    changed = bool(pstate.events) and pstate.events[-1][0] == "commit"
    return doc, state, changed


def _h_tl_add_layer(doc: Document, args: Dict[str, Any], state: EditState):
    name = args.get("name")
    if name is not None:
        name = _str("tl_add_layer", "name", name)
    timeline.add_layer(doc, name)
    return doc, state, True


def _h_tl_delete_layer(doc: Document, args: Dict[str, Any], state: EditState):
    layer = _layer_at("tl_delete_layer", doc, args.get("layer"))
    try:
        timeline.delete_layer(doc, layer)
    except ValueError as exc:
        raise BridgeError("tl_delete_layer", str(exc)) from exc
    return doc, state, True


def _h_tl_rename_layer(doc: Document, args: Dict[str, Any], state: EditState):
    layer = _layer_at("tl_rename_layer", doc, args.get("layer"))
    name = _str("tl_rename_layer", "name", args.get("name"))
    changed = layer.name != name
    timeline.rename_layer(layer, name)
    return doc, state, changed


def _h_tl_set_visible(doc: Document, args: Dict[str, Any], state: EditState):
    layer = _layer_at("tl_set_visible", doc, args.get("layer"))
    visible = args.get("visible")
    if not isinstance(visible, bool):
        raise BridgeError("tl_set_visible", f"visible must be a bool, got {visible!r}")
    changed = layer.visible != visible
    timeline.set_visible(layer, visible)
    return doc, state, changed


def _h_tl_set_locked(doc: Document, args: Dict[str, Any], state: EditState):
    layer = _layer_at("tl_set_locked", doc, args.get("layer"))
    locked = args.get("locked")
    if not isinstance(locked, bool):
        raise BridgeError("tl_set_locked", f"locked must be a bool, got {locked!r}")
    changed = layer.locked != locked
    timeline.set_locked(layer, locked)
    return doc, state, changed


def _h_tl_insert_frame(doc: Document, args: Dict[str, Any], state: EditState):
    layer = _layer_at("tl_insert_frame", doc, args.get("layer"))
    frame = _int("tl_insert_frame", "frame", args.get("frame"))
    before = layer.timeline.frame_count
    timeline.insert_frame(layer.timeline, frame)
    return doc, state, layer.timeline.frame_count != before


def _insert_keyframe(doc, args, state, cmd: str, blank: bool):
    layer = _layer_at(cmd, doc, args.get("layer"))
    frame = _int(cmd, "frame", args.get("frame"))
    index0 = frame - 1
    existed = any(k.index == index0 for k in layer.timeline.keyframes)
    try:
        if blank:
            timeline.insert_blank_keyframe(layer.timeline, frame)
        else:
            timeline.insert_keyframe(layer.timeline, frame)
    except ValueError as exc:
        raise BridgeError(cmd, str(exc)) from exc
    return doc, state, not existed


def _h_tl_insert_keyframe(doc: Document, args: Dict[str, Any], state: EditState):
    return _insert_keyframe(doc, args, state, "tl_insert_keyframe", blank=False)


def _h_tl_insert_blank_keyframe(doc: Document, args: Dict[str, Any], state: EditState):
    return _insert_keyframe(doc, args, state, "tl_insert_blank_keyframe", blank=True)


def _h_tl_scrub(doc: Document, args: Dict[str, Any], state: EditState):
    frame = _int("tl_scrub", "frame", args.get("frame"))
    # a query: validate through the rung007 public API, never mutate
    timeline.playhead_scrub(doc, frame)
    return doc, state, False


def _h_mixer_set_rgb(doc: Document, args: Dict[str, Any], state: EditState):
    r = _num("mixer_set_rgb", "r", args.get("r"))
    g = _num("mixer_set_rgb", "g", args.get("g"))
    b = _num("mixer_set_rgb", "b", args.get("b"))
    before = (state.mixer["r"], state.mixer["g"], state.mixer["b"])
    panels.set_rgb(state.mixer, r, g, b)
    changed = (state.mixer["r"], state.mixer["g"], state.mixer["b"]) != before
    return doc, state, changed


def _h_mixer_set_alpha(doc: Document, args: Dict[str, Any], state: EditState):
    alpha = _num("mixer_set_alpha", "alpha", args.get("alpha"))
    before = state.mixer["alpha"]
    panels.set_alpha(state.mixer, alpha)
    return doc, state, state.mixer["alpha"] != before


def _h_swatch_pick(doc: Document, args: Dict[str, Any], state: EditState):
    row = _int("swatch_pick", "row", args.get("row"))
    col = _int("swatch_pick", "col", args.get("col"))
    # rung016: a swatch click without an explicit well applies to the
    # EditState's active well (the rung009 well rules); an explicit well
    # still wins and re-syncs the edit state.
    well = args.get("well", state.active_well)
    if not isinstance(well, str) or well not in ("fill", "stroke"):
        raise BridgeError("swatch_pick", f"unknown well: {well!r}")
    before = (state.mixer["r"], state.mixer["g"], state.mixer["b"], state.mixer["active_well"])
    try:
        panels.apply_swatch(state.mixer, row, col, well)
    except IndexError as exc:
        raise BridgeError("swatch_pick", str(exc)) from exc
    state.active_well = well
    after = (state.mixer["r"], state.mixer["g"], state.mixer["b"], state.mixer["active_well"])
    return doc, state, after != before


def _h_well_select(doc: Document, args: Dict[str, Any], state: EditState):
    """rung016: the fill/stroke well toggle — sets EditState.active_well
    (and mirrors it into the mixer payload the surface reads)."""
    well = args.get("well")
    if not isinstance(well, str) or well not in ("fill", "stroke"):
        raise BridgeError("well_select", f"well must be 'fill' or 'stroke', got {well!r}")
    changed = state.active_well != well
    state.active_well = well
    if state.mixer.get("active_well") != well:
        state.mixer["active_well"] = well
    return doc, state, changed


def _h_doc_save(doc: Document, args: Dict[str, Any], state: EditState):
    path = _str("doc_save", "path", args.get("path"))
    _fx_save(doc, path)  # persistence never mutates the IR
    return doc, state, False


def _h_doc_load(doc: Document, args: Dict[str, Any], state: EditState):
    path = _str("doc_load", "path", args.get("path"))
    try:
        loaded = _fx_load(path)
    except (OSError, ValueError) as exc:
        raise BridgeError("doc_load", f"cannot load {path!r}: {exc}") from exc
    changed = canonical_text(loaded) != canonical_text(doc)
    return loaded, state, changed


def _h_export_svg(doc: Document, args: Dict[str, Any], state: EditState):
    """rung016: Export-SVG action — the rung002 byte-deterministic
    exporter run on the CURRENT doc, written verbatim to path (no
    native file dialogs; v1 fixed default path from the shell)."""
    path = _str("export_svg", "path", args.get("path"))
    svg = _export_svg(doc)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg)
    return doc, state, False


def _h_budget(doc: Document, args: Dict[str, Any], state: EditState):
    """rung038: live capacity report for the shell chrome indicator.

    budget_from_spec(export_pixel_page_spec(doc)) on the LIVE edited
    Document — READ-ONLY: the doc and edit state are returned untouched
    (changed=False), the budget rides the reply as the additive
    top-level "budget" key (locked contract 2).
    """
    if args:
        raise BridgeError("budget", f"budget takes no args, got {sorted(args)!r}")
    budget = budget_from_spec(export_pixel_page_spec(doc))
    return doc, state, False, {"budget": budget}


# ----------------------------------------------------------------------
# rung039: one-click Export -> .rts.png + live ASCII preview hook.
#
# Locked contract 2 (Arc 3 batch rung038/039/040). The export pipeline
# is FAIL-CLOSED: the spec is staged in a temp dir, gated through the
# canonical compiler (--verify, then --census as a SEPARATE invocation —
# lane law), compiled with compile_rts, and ONLY THEN placed at the
# user-visible path. On any gate/compile failure the handler replies
# {"ok": false, "error": ...} via the additive `extra` envelope and
# writes nothing at the user path.
# ----------------------------------------------------------------------
def _compiler_pass(compiler: Path, spec_path: Path, mode: str):
    """ONE pixel_page_compile.py invocation for gate `mode` ("verify" or
    "census"). Lane law: --verify and --census are ALWAYS separate
    invocations, never chained into one run. Module-level so tests can
    monkeypatch a recorder."""
    return subprocess.run(
        [sys.executable, str(compiler), "--spec", str(spec_path), f"--{mode}"],
        capture_output=True, text=True, timeout=120,
    )


def _h_export_rts(doc: Document, args: Dict[str, Any], state: EditState):
    path = _str("export_rts", "path", args.get("path"))
    spec = export_pixel_page_spec(doc)
    repo = Path(os.environ.get("FLASHX_GLYPH_REPO", str(_DEFAULT_GLYPH_REPO)))
    compiler = repo / "programs" / "pixel_page_compile.py"
    if not compiler.exists():
        return doc, state, False, {
            "ok": False,
            "error": f"pixel_page toolchain missing: {compiler}",
        }
    try:
        with tempfile.TemporaryDirectory(prefix="flashx_fuzz_") as td:
            tdir = Path(td)
            spec_path = tdir / "export_spec.json"
            spec_path.write_text(
                json.dumps(spec, sort_keys=True, indent=2, allow_nan=False)
                + "\n",
                encoding="utf-8",
            )
            for mode in ("verify", "census"):
                run = _compiler_pass(compiler, spec_path, mode)
                if run.returncode != 0:
                    tail = ((run.stderr or "") + (run.stdout or "")).strip()[-400:]
                    return doc, state, False, {
                        "ok": False,
                        "error": f"{mode} gate failed (rc={run.returncode}): {tail}",
                    }
            staged = tdir / "staged.rts.png"
            _compile_rts(spec_path, staged)
            if not staged.exists() or staged.stat().st_size == 0:
                return doc, state, False, {
                    "ok": False,
                    "error": "compile_rts produced no .rts.png bytes",
                }
            shutil.copyfile(staged, path)
    except Exception as exc:
        return doc, state, False, {
            "ok": False,
            "error": f"export_rts failed: {type(exc).__name__}: {exc}",
        }
    return doc, state, False, {
        "ok": True, "out": path, "verify": "pass", "census": "pass",
    }


def _h_preview_ascii(doc: Document, args: Dict[str, Any], state: EditState):
    """rung039: live ASCII preview hook — the EXISTING public
    flashx_author_preview.render_spec_ascii entry point on the emitted
    spec; no preview re-implementation in the shell. READ-ONLY."""
    if args:
        raise BridgeError(
            "preview_ascii", f"preview_ascii takes no args, got {sorted(args)!r}"
        )
    ascii_text = render_spec_ascii(export_pixel_page_spec(doc))
    return doc, state, False, {"ascii": ascii_text}


_HANDLERS: Dict[str, Callable] = {
    "tool_select": _h_tool_select,
    "select_click": _h_select_click,
    "select_marquee": _h_select_marquee,
    "prop_commit": _h_prop_commit,
    "tl_add_layer": _h_tl_add_layer,
    "tl_delete_layer": _h_tl_delete_layer,
    "tl_rename_layer": _h_tl_rename_layer,
    "tl_set_visible": _h_tl_set_visible,
    "tl_set_locked": _h_tl_set_locked,
    "tl_insert_frame": _h_tl_insert_frame,
    "tl_insert_keyframe": _h_tl_insert_keyframe,
    "tl_insert_blank_keyframe": _h_tl_insert_blank_keyframe,
    "tl_scrub": _h_tl_scrub,
    "mixer_set_rgb": _h_mixer_set_rgb,
    "mixer_set_alpha": _h_mixer_set_alpha,
    "swatch_pick": _h_swatch_pick,
    "well_select": _h_well_select,
    "doc_save": _h_doc_save,
    "doc_load": _h_doc_load,
    "export_svg": _h_export_svg,
    "tool_drag_begin": _h_tool_drag_begin,
    "tool_drag_update": _h_tool_drag_update,
    "tool_drag_end": _h_tool_drag_end,
    "key_delete": _h_key_delete,
    "key_escape": _h_key_escape,
    "budget": _h_budget,
    "export_rts": _h_export_rts,
    "preview_ascii": _h_preview_ascii,
}


def dispatch(doc: Document, command: Command, state: EditState):
    """The loop body: decode happens upstream; here a Command is executed
    against (doc, state).

    Returns (doc', state', changed, reply) where reply is a JSON STRING.
    Unknown/bad commands leave doc and state UNCHANGED and return the
    error envelope (the page keeps running).
    """
    name = command.cmd
    handler = _HANDLERS.get(name)
    if handler is None:
        return doc, state, False, _error_reply(command.seq, name, f"unknown command: {name}")
    try:
        result = handler(doc, dict(command.args), state)
    except BridgeError as exc:
        return doc, state, False, _error_reply(command.seq, name, exc.message)
    except Exception as exc:  # handler crash: no-mutation invariant
        return doc, state, False, _error_reply(command.seq, name, f"{type(exc).__name__}: {exc}")
    # rung038: handlers may return an optional 4th element — an `extra`
    # dict merged into the reply envelope's top level (e.g. "budget").
    if len(result) == 4:
        doc2, state2, changed, extra = result
    else:
        doc2, state2, changed = result
        extra = None
    if changed:
        surface = surface_html(doc2, **surface_args(doc2, state2))
    else:
        surface = None
    return (
        doc2,
        state2,
        bool(changed),
        encode_reply(doc2, surface, command.seq, changed=bool(changed), extra=extra),
    )


def decode_and_dispatch(doc: Document, raw: Any, state: EditState):
    """Convenience for app.py: decode one raw message then dispatch it.
    Malformed/unknown messages produce the error envelope, never a raise."""
    try:
        command = decode(raw)
    except BridgeError as exc:
        return doc, state, False, _error_reply(0, exc.name, exc.message)
    return dispatch(doc, command, state)
