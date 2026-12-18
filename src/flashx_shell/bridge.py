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
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from flashx_ir.persistence import canonical_text, load as _fx_load, save as _fx_save
from flashx_ir.model import Document
from flashx_shell import panels, timeline
from flashx_shell.selection import Selection
from flashx_shell.surface import BRIDGE_CLIENT_JS, surface_html
from flashx_shell.tools import TOOLS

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
    doc: Document, surface: Optional[str], seq: int, changed: bool = True
) -> str:
    """The success reply envelope as deterministic JSON bytes.

    {"seq", "changed", "state": <doc-json envelope dict>, "surface"}.
    """
    envelope = json.loads(canonical_text(doc))
    return json.dumps(
        {"changed": bool(changed), "seq": seq, "state": envelope, "surface": surface},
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
    well = args.get("well", "fill")
    if not isinstance(well, str):
        raise BridgeError("swatch_pick", f"well must be a str, got {well!r}")
    before = (state.mixer["r"], state.mixer["g"], state.mixer["b"], state.mixer["active_well"])
    try:
        panels.apply_swatch(state.mixer, row, col, well)
    except IndexError as exc:
        raise BridgeError("swatch_pick", str(exc)) from exc
    after = (state.mixer["r"], state.mixer["g"], state.mixer["b"], state.mixer["active_well"])
    return doc, state, after != before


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
    "doc_save": _h_doc_save,
    "doc_load": _h_doc_load,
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
        doc2, state2, changed = handler(doc, dict(command.args), state)
    except BridgeError as exc:
        return doc, state, False, _error_reply(command.seq, name, exc.message)
    except Exception as exc:  # handler crash: no-mutation invariant
        return doc, state, False, _error_reply(command.seq, name, f"{type(exc).__name__}: {exc}")
    if changed:
        surface = surface_html(doc2, **surface_args(doc2, state2))
    else:
        surface = None
    return doc2, state2, bool(changed), encode_reply(doc2, surface, command.seq, changed=bool(changed))


def decode_and_dispatch(doc: Document, raw: Any, state: EditState):
    """Convenience for app.py: decode one raw message then dispatch it.
    Malformed/unknown messages produce the error envelope, never a raise."""
    try:
        command = decode(raw)
    except BridgeError as exc:
        return doc, state, False, _error_reply(0, exc.name, exc.message)
    return dispatch(doc, command, state)
