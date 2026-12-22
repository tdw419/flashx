"""flashx_shell.surface — editor surface HTML emitter (rung004, render-only).

PURE PYTHON: no gi import anywhere in this module. Emits the single HTML
document the GTK4 shell loads into a WebKit 6.0 WebView via load_html
(see app.py). Layout is the probe-measured docked grid from
docs/SHELL_PROBE.md, verbatim dimensions:

  columns: 64px tools | 1fr stage | 220px panels
  rows:    140px timeline | 1fr stage row | 64px properties

  #tools    grid-column: 1; grid-row: 1 / 4   (full height, rung011)
  #timeline grid-column: 2; grid-row: 1
  #stage    grid-column: 2; grid-row: 2
  #props    grid-column: 2; grid-row: 3      (col 2 only, rung011)
  #panels   grid-column: 3; grid-row: 1 / 4 (full height, rung011)

The stage cell embeds the rung003 canvas bundle (flashx_ir.export_bundle)
VERBATIM inside an <iframe srcdoc="...">, so the bundle's byte layout,
its <script>, and its canvas all stay untouched and isolated from the
surface chrome. The srcdoc attribute value is html.escape(bundle,
quote=True).

Byte-stability rules (mirroring the exporters): fixed statement order,
fixed header/footer byte layout, no timestamps, no whitespace variation,
trailing newline.
"""

from __future__ import annotations

import html
import json
from typing import Optional

from flashx_ir import Document
from flashx_ir.export_bundle import export_bundle
from flashx_ir.persistence import canonical_text
from flashx_shell.panels import (
    MIXER_MODES,
    SWATCH_COLS,
    SWATCH_ROWS,
    commit_payload,
    hex_of,
    mixer_state,
    swatch_at,
)
from flashx_shell.properties import fields_for
from flashx_shell.selection import selection_payload
from flashx_shell.timeline import FRAME_WINDOW
from flashx_shell.tools import TOOLS, options_for

__all__ = ["surface_html", "BRIDGE_CLIENT_JS", "STAGE_WIRING_JS", "PANEL_WIRING_JS", "TIMELINE_WIRING_JS", "RTS_PANEL_WIRING_JS"]


def _fmt(v: float) -> str:
    """Fixed 2-decimal formatting, trailing zeros stripped, locale-free
    (same convention as flashx_ir.export_svg._fmt)."""
    s = f"{float(v):.2f}".rstrip("0").rstrip(".")
    if s in ("", "-", "-0"):
        return "0"
    return s


def _field_value(value: object) -> str:
    """Deterministic read-only field text: shared float formatting for
    floats, empty string for None (absent IR value), str otherwise."""
    if value is None:
        return ""
    if isinstance(value, float):
        return _fmt(value)
    return str(value)


def _option_value(kind: str, default: object) -> str:
    """Deterministic read-only option text: toggle -> on/off, number ->
    shared float formatting, str otherwise."""
    if kind == "toggle":
        return "on" if default else "off"
    if kind == "number":
        return _fmt(default)
    return str(default)


# rung010: document save/load entrypoints for the emitted page (mirrors
# flashx_ir.persistence exactly): fxSerialize() returns the canonical
# format string (the same bytes persistence.save writes, embedded as
# document-data JSON); fxLoad(text) validates the envelope header —
# unknown format or a version this build does not read (forward versions
# included) throws, never silently misparses.
_DOC_IO_JS = (
    "\n"
    "function fxSerialize() {\n"
    "  return document.getElementById(\"document-data\").textContent;\n"
    "}\n"
    "function fxLoad(text) {\n"
    "  var obj = JSON.parse(text);\n"
    "  if (obj.format !== \"flashx-json\") {\n"
    "    throw new Error(\"unknown format: \" + String(obj.format));\n"
    "  }\n"
    "  if (obj.version !== 1) {\n"
    "    throw new Error(\"unsupported version: \" + String(obj.version));\n"
    "  }\n"
    "  return obj.document;\n"
    "}\n"
)


# ----------------------------------------------------------------------
# rung008: tween span data + page script
# ----------------------------------------------------------------------
def _tween_payload(doc: Document) -> str:
    """Per-frame-derivable tween data as deterministic JSON (sorted keys,
    compact, ASCII-safe via json.dumps): per layer the keyframes
    (placements as matrix components + alpha, shapes as outline point
    quadruples) and the tween spans (kind, easing, endpoints). Everything
    fxSnapshot/fxRenderFrame need to redraw any frame without the Python
    model."""
    layers = []
    for layer in doc.scene.layers:
        tl = layer.timeline
        kfs = []
        for k in sorted(tl.keyframes, key=lambda k: k.index):
            placements = [
                {
                    "symbol_name": p.symbol_name,
                    "depth": p.depth,
                    "alpha": p.alpha,
                    "ma": p.transform.a,
                    "mb": p.transform.b,
                    "mc": p.transform.c,
                    "md": p.transform.d,
                    "mtx": p.transform.tx,
                    "mty": p.transform.ty,
                }
                for p in sorted(k.placements, key=lambda p: p.depth)
            ]
            shapes = [
                {
                    "fill": [s.fill.r, s.fill.g, s.fill.b, s.fill.a],
                    "outline": [
                        [e.control[0], e.control[1], e.end[0], e.end[1]]
                        for e in s.outline
                    ],
                }
                for s in k.shapes
            ]
            kfs.append(
                {
                    "index": k.index,
                    "blank": k.blank,
                    "placements": placements,
                    "shapes": shapes,
                }
            )
        spans = [
            {
                "kind": s.kind,
                "easing": s.easing,
                "start_index": s.start_index,
                "end_index": s.end_index,
            }
            for s in tl.spans
        ]
        layers.append(
            {
                "name": layer.name,
                "visible": layer.visible,
                "keyframes": kfs,
                "spans": spans,
            }
        )
    return json.dumps(
        {"layers": layers}, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


# The emitted page script (plain JS, no frameworks): fxSnapshot mirrors
# flashx_shell.tween semantics exactly — fxEase (linear t; ease_in t*t;
# ease_out t*(2-t)), fxLerp (a + (b - a) * t), fxSnapshot (span frames
# interpolate, other frames hold the nearest earlier keyframe; shape
# spans pair outline points pairwise and refuse on edge-count mismatch),
# fxRenderFrame(n) redraws #tween-canvas for frame n. Both sides are
# deterministic; the golden equivalence test runs the same midpoint
# through node and through tween.py.
# rung012 — the bridge client: defines window.sendCommand (seq counter +
# webkit messageHandlers.flashx postMessage) with a guard so a
# non-WebKit context degrades to a no-op logger. Emitted inside the
# surface under <script id="bridge-client">; pure emission, no gi.
BRIDGE_CLIENT_JS = (
    "\n"
    "(function () {\n"
    "  var fxSendSeq = 0;\n"
    "  function sendCommand(cmd, args) {\n"
    "    fxSendSeq = fxSendSeq + 1;\n"
    "    var payload = JSON.stringify({cmd: cmd, args: args || {}, seq: fxSendSeq});\n"
    "    if (window.webkit && window.webkit.messageHandlers\n"
    "        && window.webkit.messageHandlers.flashx) {\n"
    "      window.webkit.messageHandlers.flashx.postMessage(payload);\n"
    "      return null;\n"
    "    }\n"
    "    console.log(\"no bridge handler: \" + payload);\n"
    "    return null;\n"
    "  }\n"
    "  window.sendCommand = sendCommand;\n"
    "})();\n"
)

_TWEEN_RUNNER_JS = (
    "\n"
    "function fxEase(t, kind) {\n"
    "  if (t < 0) { t = 0; }\n"
    "  if (t > 1) { t = 1; }\n"
    "  if (kind === \"ease_in\") { return t * t; }\n"
    "  if (kind === \"ease_out\") { return t * (2 - t); }\n"
    "  return t;\n"
    "}\n"
    "function fxLerp(a, b, t) {\n"
    "  return a + (b - a) * t;\n"
    "}\n"
    "function fxFmt(v) {\n"
    "  var s = v.toFixed(2);\n"
    "  while (s.length > 0 && s.charAt(s.length - 1) === \"0\") { s = s.slice(0, -1); }\n"
    "  if (s.charAt(s.length - 1) === \".\") { s = s.slice(0, -1); }\n"
    "  if (s === \"\" || s === \"-\" || s === \"-0\") { s = \"0\"; }\n"
    "  return s;\n"
    "}\n"
    "function fxPt(p) {\n"
    "  return [fxFmt(p[0]), fxFmt(p[1]), fxFmt(p[2]), fxFmt(p[3])];\n"
    "}\n"
    "function fxInstance(layerName, p) {\n"
    "  return { layer: layerName, type: \"instance\", depth: p.depth, symbol: p.symbol_name,\n"
    "    ma: fxFmt(p.ma), mb: fxFmt(p.mb), mc: fxFmt(p.mc), md: fxFmt(p.md),\n"
    "    mtx: fxFmt(p.mtx), mty: fxFmt(p.mty), alpha: fxFmt(p.alpha) };\n"
    "}\n"
    "function fxShape(layerName, pts) {\n"
    "  return { layer: layerName, type: \"shape\", outline: pts.map(fxPt) };\n"
    "}\n"
    "function fxSnapshot(data, n) {\n"
    "  var idx0 = n - 1;\n"
    "  var out = [];\n"
    "  for (var li = 0; li < data.layers.length; li++) {\n"
    "    var layer = data.layers[li];\n"
    "    if (!layer.visible) { continue; }\n"
    "    var span = null;\n"
    "    for (var si = 0; si < layer.spans.length; si++) {\n"
    "      var s = layer.spans[si];\n"
    "      if (s.start_index <= idx0 && idx0 < s.end_index) { span = s; }\n"
    "    }\n"
    "    if (span !== null) {\n"
    "      var skf = null;\n"
    "      var ekf = null;\n"
    "      for (var ki = 0; ki < layer.keyframes.length; ki++) {\n"
    "        var k = layer.keyframes[ki];\n"
    "        if (k.index === span.start_index) { skf = k; }\n"
    "        if (k.index === span.end_index) { ekf = k; }\n"
    "      }\n"
    "      var t = fxEase((idx0 - span.start_index) / (span.end_index - span.start_index), span.easing);\n"
    "      if (span.kind === \"motion\") {\n"
    "        for (var pi = 0; pi < skf.placements.length; pi++) {\n"
    "          var p0 = skf.placements[pi];\n"
    "          for (var qi = 0; qi < ekf.placements.length; qi++) {\n"
    "            var p1 = ekf.placements[qi];\n"
    "            if (p1.depth === p0.depth) {\n"
    "              out.push({ layer: layer.name, type: \"instance\", depth: p0.depth,\n"
    "                symbol: p0.symbol_name, ma: fxFmt(fxLerp(p0.ma, p1.ma, t)),\n"
    "                mb: fxFmt(fxLerp(p0.mb, p1.mb, t)), mc: fxFmt(fxLerp(p0.mc, p1.mc, t)),\n"
    "                md: fxFmt(fxLerp(p0.md, p1.md, t)), mtx: fxFmt(fxLerp(p0.mtx, p1.mtx, t)),\n"
    "                mty: fxFmt(fxLerp(p0.mty, p1.mty, t)), alpha: fxFmt(fxLerp(p0.alpha, p1.alpha, t)) });\n"
    "            }\n"
    "          }\n"
    "        }\n"
    "      } else {\n"
    "        var count = Math.min(skf.shapes.length, ekf.shapes.length);\n"
    "        for (var si2 = 0; si2 < count; si2++) {\n"
    "          var s0 = skf.shapes[si2];\n"
    "          var s1 = ekf.shapes[si2];\n"
    "          if (s0.outline.length === s1.outline.length) {\n"
    "            var pts = [];\n"
    "            for (var ei = 0; ei < s0.outline.length; ei++) {\n"
    "              var e0 = s0.outline[ei];\n"
    "              var e1 = s1.outline[ei];\n"
    "              pts.push([fxFmt(fxLerp(e0[0], e1[0], t)), fxFmt(fxLerp(e0[1], e1[1], t)),\n"
    "                fxFmt(fxLerp(e0[2], e1[2], t)), fxFmt(fxLerp(e0[3], e1[3], t))]);\n"
    "            }\n"
    "            out.push({ layer: layer.name, type: \"shape\", outline: pts });\n"
    "          } else {\n"
    "            out.push(fxShape(layer.name, s0.outline));\n"
    "          }\n"
    "        }\n"
    "      }\n"
    "      continue;\n"
    "    }\n"
    "    var held = null;\n"
    "    for (var ki2 = 0; ki2 < layer.keyframes.length; ki2++) {\n"
    "      if (layer.keyframes[ki2].index <= idx0) { held = layer.keyframes[ki2]; }\n"
    "    }\n"
    "    if (held !== null) {\n"
    "      for (var pi2 = 0; pi2 < held.placements.length; pi2++) {\n"
    "        out.push(fxInstance(layer.name, held.placements[pi2]));\n"
    "      }\n"
    "      for (var shi = 0; shi < held.shapes.length; shi++) {\n"
    "        out.push(fxShape(layer.name, held.shapes[shi].outline));\n"
    "      }\n"
    "    }\n"
    "  }\n"
    "  return out;\n"
    "}\n"
    "function fxRenderFrame(n) {\n"
    "  var data = JSON.parse(document.getElementById(\"tween-data\").textContent);\n"
    "  var items = fxSnapshot(data, n);\n"
    "  var canvas = document.getElementById(\"tween-canvas\");\n"
    "  var ctx = canvas.getContext(\"2d\");\n"
    "  ctx.setTransform(1, 0, 0, 1, 0, 0);\n"
    "  ctx.clearRect(0, 0, canvas.width, canvas.height);\n"
    "  for (var i = 0; i < items.length; i++) {\n"
    "    var it = items[i];\n"
    "    if (it.type === \"instance\") {\n"
    "      ctx.setTransform(parseFloat(it.ma), parseFloat(it.mb), parseFloat(it.mc),\n"
    "        parseFloat(it.md), parseFloat(it.mtx), parseFloat(it.mty));\n"
    "      ctx.fillStyle = \"rgba(0, 0, 0, \" + fxFmt(parseFloat(it.alpha) / 255) + \")\";\n"
    "      ctx.fillRect(0, 0, 20, 20);\n"
    "    } else if (it.outline.length > 0) {\n"
    "      ctx.setTransform(1, 0, 0, 1, 0, 0);\n"
    "      ctx.beginPath();\n"
    "      ctx.moveTo(parseFloat(it.outline[0][0]), parseFloat(it.outline[0][1]));\n"
    "      for (var j = 0; j < it.outline.length; j++) {\n"
    "        ctx.quadraticCurveTo(parseFloat(it.outline[j][0]), parseFloat(it.outline[j][1]),\n"
    "          parseFloat(it.outline[j][2]), parseFloat(it.outline[j][3]));\n"
    "      }\n"
    "      ctx.closePath();\n"
    "      ctx.fill();\n"
    "    }\n"
    "  }\n"
    "  ctx.setTransform(1, 0, 0, 1, 0, 0);\n"
    "}\n"
    "function renderFrame(n) {\n"
    "  fxRenderFrame(n);\n"
    "}\n"
)


# rung009: the Properties commit-rule page script (plain JS, self-
# contained) — mirrors flashx_shell.panels.commit/revert semantics
# exactly: fxCanonical normalizes an edit to the canonical committed text
# (number -> fixed 2-decimal format with trailing zeros stripped, matching
# panels._fmt; color -> lowercase #rrggbb, unparseable -> null), fxCommit
# applies the enter/focus-out rules (Enter commits immediately; focus-out
# no-ops when the text equals the last committed value, otherwise commits
# only if it parses; unparseable edits no-op), fxRevert is the Esc path
# and NEVER commits — it only carries the committed text back. Both sides
# are deterministic over the commit-data JSON payload.
_COMMIT_RULES_JS = (
    "\n"
    "function fxNumFmt(v) {\n"
    "  var s = v.toFixed(2);\n"
    "  while (s.length > 0 && s.charAt(s.length - 1) === \"0\") { s = s.slice(0, -1); }\n"
    "  if (s.charAt(s.length - 1) === \".\") { s = s.slice(0, -1); }\n"
    "  if (s === \"\" || s === \"-\" || s === \"-0\") { s = \"0\"; }\n"
    "  return s;\n"
    "}\n"
    "function fxCanonical(kind, text) {\n"
    "  text = String(text);\n"
    "  if (kind === \"number\") {\n"
    "    var v = parseFloat(text);\n"
    "    if (isNaN(v) || v === Infinity || v === -Infinity) { return null; }\n"
    "    return fxNumFmt(v);\n"
    "  }\n"
    "  if (kind === \"color\") {\n"
    "    if (!/^#[0-9a-fA-F]{6}$/.test(text)) { return null; }\n"
    "    return text.toLowerCase();\n"
    "  }\n"
    "  return null;\n"
    "}\n"
    "function fxCommit(data, field, value, key) {\n"
    "  for (var i = 0; i < data.fields.length; i++) {\n"
    "    var f = data.fields[i];\n"
    "    if (f.field !== field) { continue; }\n"
    "    if (key === \"focus-out\" && String(value) === f.committed) {\n"
    "      return [\"noop\", field, String(value)];\n"
    "    }\n"
    "    var c = fxCanonical(f.kind, value);\n"
    "    if (c === null) { return [\"noop\", field, String(value)]; }\n"
    "    f.committed = c;\n"
    "    return [\"commit\", field, c];\n"
    "  }\n"
    "  return [\"noop\", field, String(value)];\n"
    "}\n"
    "function fxRevert(data, field) {\n"
    "  for (var i = 0; i < data.fields.length; i++) {\n"
    "    var f = data.fields[i];\n"
    "    if (f.field === field) { return [\"revert\", field, f.committed]; }\n"
    "  }\n"
    "  return [\"revert\", field, \"\"];\n"
    "}\n"
)

# rung014: the stage wiring page script — pointer events on #stage
# mapped to stage coordinates and sent as bridge commands, plus the
# Delete/Escape keyboard mapping. The active tool comes from the
# emitted #tools region (the .tool.active button's data-tool): drawing
# tools (rectangle/oval/line/pencil/brush) emit tool_drag_begin /
# tool_drag_update / tool_drag_end [rung006 begin_drag/update_drag/
# end_drag]; the selection tool emits select_click(x, y, shift) /
# select_marquee(x0, y0, x1, y1) [rung005] — a selection pointer
# gesture that never moves CLICK_SLOP (2.0 px, mirroring tools'
# MIN_SEGMENT_LEN determinism) from its pointerdown is a click,
# anything longer is a marquee.
#
# Guards: outside a WebKit context window.sendCommand is the rung012
# no-op logger (send() also tolerates it being absent entirely), and a
# page without #stage installs nothing. The script is BOTH embedded in
# the surface and injected as a UserScript by app.py (rung012 pattern),
# so the fxStageWired flag makes a double install a no-op instead of
# doubled listeners.
#
# Proof limit: stage coords are clientX/clientY minus the #stage rect —
# no scroll or devicePixelRatio compensation in v1.
STAGE_WIRING_JS = (
    "(function () {"
    "  if (window.fxStageWired) { return; }"
    "  window.fxStageWired = true;"
    "  var DRAW_TOOLS = { rectangle: true, oval: true, line: true, pencil: true, brush: true };"
    "  var CLICK_SLOP = 2.0;"
    "  var dragTool = null;"
    "  var marquee = null;"
    "  function send(cmd, args) {"
    "    if (window.sendCommand) { window.sendCommand(cmd, args); }"
    "  }"
    "  function activeTool() {"
    "    var el = document.querySelector(\"#tools .tool.active\");"
    "    return el ? el.getAttribute(\"data-tool\") : \"selection\";"
    "  }"
    "  function stagePoint(evt) {"
    "    var rect = document.getElementById(\"stage\").getBoundingClientRect();"
    "    return { x: evt.clientX - rect.left, y: evt.clientY - rect.top };"
    "  }"
    "  function finishGesture(evt) {"
    "    if (dragTool !== null) {"
    "      var p = stagePoint(evt);"
    "      send(\"tool_drag_end\", { x: p.x, y: p.y });"
    "      dragTool = null;"
    "      return;"
    "    }"
    "    if (marquee !== null) {"
    "      var q = stagePoint(evt);"
    "      if (Math.abs(q.x - marquee.x) < CLICK_SLOP"
    "          && Math.abs(q.y - marquee.y) < CLICK_SLOP) {"
    "        send(\"select_click\", { x: marquee.x, y: marquee.y, shift: !!(marquee.shift) });"
    "      } else {"
    "        send(\"select_marquee\", { x0: marquee.x, y0: marquee.y, x1: q.x, y1: q.y });"
    "      }"
    "      marquee = null;"
    "    }"
    "  }"
    "  function wire() {"
    "    var stage = document.getElementById(\"stage\");"
    "    if (!stage) { return; }"
    "    stage.addEventListener(\"pointerdown\", function (evt) {"
    "      var p = stagePoint(evt);"
    "      if (DRAW_TOOLS[activeTool()]) {"
    "        dragTool = activeTool();"
    "        send(\"tool_drag_begin\", { x: p.x, y: p.y });"
    "      } else {"
    "        marquee = { x: p.x, y: p.y, shift: !!(evt.shiftKey) };"
    "      }"
    "    });"
    "    stage.addEventListener(\"pointermove\", function (evt) {"
    "      if (dragTool === null) { return; }"
    "      var p = stagePoint(evt);"
    "      send(\"tool_drag_update\", { x: p.x, y: p.y });"
    "    });"
    "    stage.addEventListener(\"pointerup\", finishGesture);"
    "    stage.addEventListener(\"pointerleave\", finishGesture);"
    # rung016 amendment: the tool buttons carry click listeners emitting
    # tool_select — switching off selection is possible from the live UI.
    "    var toolBtns = document.querySelectorAll(\"#tools button.tool\");"
    "    for (var ti = 0; ti < toolBtns.length; ti++) {"
    "      (function (btn) {"
    "        btn.addEventListener(\"click\", function () {"
    "          send(\"tool_select\", { name: btn.getAttribute(\"data-tool\") });"
    "        });"
    "      })(toolBtns[ti]);"
    "    }"
    "    document.addEventListener(\"keydown\", function (evt) {"
    "      var tgt = evt.target;"
    "      var tag = tgt && tgt.tagName ? tgt.tagName.toUpperCase() : \"\";"
    "      if (tag === \"INPUT\" || tag === \"SELECT\" || tag === \"TEXTAREA\""
    "          || (tgt && tgt.isContentEditable)) { return; }"
    "      if (evt.key === \"Delete\") {"
    "        send(\"key_delete\", {});"
    "      } else if (evt.key === \"Escape\") {"
    "        send(\"key_escape\", {});"
    "      }"
    "    });"
    "  }"
    "  if (document.readyState === \"loading\") {"
    "    document.addEventListener(\"DOMContentLoaded\", wire);"
    "  } else {"
    "    wire();"
    "  }"
    "})();"
)

# rung016: the panel wiring page script — the Properties inputs, Color
# Mixer wells/inputs, Color Swatches cells and the Save/Open/Export-SVG
# file actions are wired to the rung012 bridge commands:
#   - Properties input  -> prop_commit {field, value, key} with the
#     rung009 commit rules mirrored from the commit-rules script data:
#     Enter commits immediately, focus-out commits ONLY when the text
#     differs from the last committed text, Esc reverts and never commits.
#   - mixer channel inputs -> mixer_set_rgb {r, g, b}; alpha input ->
#     mixer_set_alpha {alpha} (rung009 panels model via the bridge).
#   - well click  -> well_select {well} (sets EditState.active_well).
#   - swatch click -> swatch_pick {row, col, well: <active well>}.
#   - save/open/export buttons -> doc_save / doc_load / export_svg with
#     the FIXED default document path (proof limit: no native file
#     dialogs in v1).
# Guards: the send() gate requires the rung012 bridge client, and the
# fxPanelWired flag makes a double install (the script is BOTH embedded
# in the surface and injected as a UserScript by app.py, rung014
# pattern) a no-op instead of doubled listeners.
PANEL_WIRING_JS = (
    "(function () {"
    "  if (window.fxPanelWired) { return; }"
    "  window.fxPanelWired = true;"
    "  var activeWell = \"fill\";"
    "  var DOC_PATH = \"flashx_document.json\";"
    "  function send(cmd, args) {"
    "    if (window.sendCommand) { window.sendCommand(cmd, args); }"
    "  }"
    "  function num(el) {"
    "    var v = parseFloat(el.value);"
    "    return isNaN(v) ? null : v;"
    "  }"
    "  function committedText(field) {"
    "    var dataEl = document.getElementById(\"commit-data\");"
    "    if (!dataEl) { return \"\"; }"
    "    try {"
    "      var data = JSON.parse(dataEl.textContent);"
    "      for (var i = 0; i < data.fields.length; i++) {"
    "        if (data.fields[i].field === field) { return data.fields[i].committed; }"
    "      }"
    "    } catch (e) {}"
    "    return \"\";"
    "  }"
    "  function wireProps() {"
    "    var inputs = document.querySelectorAll('#props input[data-field]');"
    "    for (var i = 0; i < inputs.length; i++) {"
    "      (function (input) {"
    "        var field = input.getAttribute(\"data-field\");"
    "        input.addEventListener(\"keydown\", function (evt) {"
    "          if (evt.key === \"Enter\") {"
    "            send(\"prop_commit\", { field: field, value: input.value, key: \"enter\" });"
    "          } else if (evt.key === \"Escape\") {"
    "            input.value = committedText(field);"
    "          }"
    "        });"
    "        input.addEventListener(\"focusout\", function () {"
    "          if (String(input.value) !== committedText(field)) {"
    "            send(\"prop_commit\", { field: field, value: input.value, key: \"focus-out\" });"
    "          }"
    "        });"
    "      })(inputs[i]);"
    "    }"
    "  }"
    "  function sendMixerRgb() {"
    "    var r = document.querySelector('.mixer-channel-input[data-channel=\"r\"]');"
    "    var g = document.querySelector('.mixer-channel-input[data-channel=\"g\"]');"
    "    var b = document.querySelector('.mixer-channel-input[data-channel=\"b\"]');"
    "    if (!r || !g || !b) { return; }"
    "    send(\"mixer_set_rgb\", { r: num(r), g: num(g), b: num(b) });"
    "  }"
    "  function wireMixer() {"
    "    var channels = document.querySelectorAll(\".mixer-channel-input\");"
    "    for (var i = 0; i < channels.length; i++) {"
    "      channels[i].addEventListener(\"change\", sendMixerRgb);"
    "    }"
    "    var alpha = document.querySelector(\".mixer-alpha-input\");"
    "    if (alpha) {"
    "      alpha.addEventListener(\"change\", function () {"
    "        send(\"mixer_set_alpha\", { alpha: num(alpha) });"
    "      });"
    "    }"
    "    var wells = document.querySelectorAll(\".well\");"
    "    for (var w = 0; w < wells.length; w++) {"
    "      (function (well) {"
    "        well.addEventListener(\"click\", function () {"
    "          activeWell = well.getAttribute(\"data-well\") || \"fill\";"
    "          send(\"well_select\", { well: activeWell });"
    "        });"
    "      })(wells[w]);"
    "    }"
    "    var swatches = document.querySelectorAll(\".swatch\");"
    "    for (var s = 0; s < swatches.length; s++) {"
    "      (function (sw) {"
    "        sw.addEventListener(\"click\", function () {"
    "          send(\"swatch_pick\", {"
    "            row: parseInt(sw.getAttribute(\"data-row\"), 10),"
    "            col: parseInt(sw.getAttribute(\"data-col\"), 10),"
    "            well: activeWell"
    "          });"
    "        });"
    "      })(swatches[s]);"
    "    }"
    "  }"
    "  function wireFileActions() {"
    "    var save = document.getElementById(\"doc-save\");"
    "    if (save) {"
    "      save.addEventListener(\"click\", function () {"
    "        send(\"doc_save\", { path: DOC_PATH });"
    "      });"
    "    }"
    "    var load = document.getElementById(\"doc-load\");"
    "    if (load) {"
    "      load.addEventListener(\"click\", function () {"
    "        send(\"doc_load\", { path: DOC_PATH });"
    "      });"
    "    }"
    "    var svg = document.getElementById(\"svg-export\");"
    "    if (svg) {"
    "      svg.addEventListener(\"click\", function () {"
    "        send(\"export_svg\", { path: DOC_PATH.replace(/\\.json$/, \".svg\") });"
    "      });"
    "    }"
    "  }"
    "  function wire() {"
    "    wireProps();"
    "    wireMixer();"
    "    wireFileActions();"
    "  }"
    "  if (document.readyState === \"loading\") {"
    "    document.addEventListener(\"DOMContentLoaded\", wire);"
    "  } else {"
    "    wire();"
    "  }"
    "})();"
)

# rung039: the .rts.png export + ASCII-preview wiring page script.
# DELIBERATELY NOT EMBEDDED in surface_html (the golden surface bytes are
# FROZEN byte-stable — MUST-NOT-TOUCH): app.py injects it as an
# additional UserScript (rung014 pattern). The script builds its own
# chrome at runtime — the "export .rts.png" button appended to the
# existing .file-actions row (sends the rung039 "export_rts" bridge
# command) and the <pre id="ascii-preview"> pane refreshed through
# window.fxApplyAscii, which app.py's reply hook invokes with every
# "ascii" payload (preview_ascii reply -> pane text, no reload). The
# preview request rides the re-render loop: the v1 shell reloads the
# full surface on every change, so the freshly injected script re-asks
# preview_ascii on every page (re)install. The fxRtsWired guard makes a
# double install (UserScript + any future embedding) a no-op.
RTS_PANEL_WIRING_JS = (
    "(function () {"
    "  if (window.fxRtsWired) { return; }"
    "  window.fxRtsWired = true;"
    "  var DOC_PATH = \"flashx_document.json\";"
    "  function send(cmd, args) {"
    "    if (window.sendCommand) { window.sendCommand(cmd, args); }"
    "  }"
    "  window.fxApplyAscii = function (text) {"
    "    var pane = document.getElementById(\"ascii-preview\");"
    "    if (pane) { pane.textContent = text; }"
    "  };"
    "  function install() {"
    "    var props = document.getElementById(\"props\");"
    "    if (!props) { return; }"
    "    var pane = document.getElementById(\"ascii-preview\");"
    "    if (!pane) {"
    "      pane = document.createElement(\"pre\");"
    "      pane.id = \"ascii-preview\";"
    "      pane.className = \"ascii-preview\";"
    "      props.appendChild(pane);"
    "    }"
    "    var actions = props.querySelector(\".file-actions\");"
    "    if (actions && !document.getElementById(\"rts-export\")) {"
    "      var btn = document.createElement(\"button\");"
    "      btn.id = \"rts-export\";"
    "      btn.textContent = \"export .rts.png\";"
    "      btn.addEventListener(\"click\", function () {"
    "        send(\"export_rts\", { path: DOC_PATH.replace(/\\.json$/, \".rts.png\") });"
    "      });"
    "      actions.appendChild(btn);"
    "    }"
    "    send(\"preview_ascii\", {});"
    "  }"
    "  if (document.readyState === \"loading\") {"
    "    document.addEventListener(\"DOMContentLoaded\", install);"
    "  } else {"
    "    install();"
    "  }"
    "})();"
)

# rung015: the timeline wiring page script — click handlers on the
# timeline region mapped to the rung012 tl_* bridge commands, and the
# JS-side playback loop. Mapping (no new bridge commands, no EditState
# fields — the rung012 handlers are used verbatim):
#   - eye cell click      -> tl_set_visible {layer, visible}   (toggle)
#   - lock cell click     -> tl_set_locked {layer, locked}     (toggle)
#   - del cell click      -> tl_delete_layer {layer}
#   - add-layer button    -> tl_add_layer {} (the server default-names)
#   - layer-name dblclick -> inline <input>; Enter/focus-out commits
#     tl_rename_layer {layer, name}, Escape cancels (rung009 commit
#     semantics: an unchanged/empty text never commits)
#   - frame-cell pointerdown (or playhead pointerdown) -> the playhead
#     click: tl_scrub {frame} at the cell's 1-based frame and the row
#     becomes the CURRENT layer; pointermove over cells while held is
#     the drag: tl_scrub for every hovered frame (the frame cells of
#     the layer rows ARE the playhead track — Flash MX timeline click/
#     drag semantics). The last clicked row's layer is the playhead
#     layer the F5/F6/F7 keyboard ops target (timeline.py defers the
#     key wiring to "a later rung" — this one).
#   - F5 / F6 / F7 -> tl_insert_frame / tl_insert_keyframe /
#     tl_insert_blank_keyframe {layer, frame} at the playhead layer
#     and playhead frame (keydown preventDefault: F5 is browser reload).
#   - play button starts the JS-SIDE playback loop; the SERVER STAYS
#     LOOP-FREE: a setInterval timer sends tl_scrub {frame} for frame =
#     1..data-duration (the max layer frame_count, emitted on
#     #timeline-bar), looping back to 1; the stop button (and any
#     re-Play) clears the timer.
#
# Guards: the send() gate requires the rung012 webkit bridge to be
# present (window.webkit.messageHandlers.flashx plus sendCommand), the
# wiring installs only when #timeline exists, and the fxTimelineWired
# flag makes a double install (the script is BOTH embedded in the
# surface and injected as a UserScript by app.py, rung014 pattern) a
# no-op instead of doubled listeners.
#
# Proof limit: the playback cadence is a fixed wall-clock setInterval
# (250 ms), NOT the document frame rate — deterministic cadence is not
# a goal of this rung (a JS timer cannot be deterministic). The loop
# only ever sends tl_scrub, which is a rung012 QUERY: it validates the
# frame through the rung007 public API and mutates nothing, so a full
# playback sweep leaves the Document bytes unchanged.
TIMELINE_WIRING_JS = (
    "(function () {"
    "  if (window.fxTimelineWired) { return; }"
    "  window.fxTimelineWired = true;"
    "  var playTimer = null;"
    "  var playFrame = 0;"
    "  var scrubbing = false;"
    "  var playheadLayer = 0;"
    "  function send(cmd, args) {"
    "    if (window.webkit && window.webkit.messageHandlers"
    "        && window.webkit.messageHandlers.flashx && window.sendCommand) {"
    "      window.sendCommand(cmd, args);"
    "    }"
    "  }"
    "  function layerIndexOf(row) {"
    "    var idx = row.getAttribute(\"data-layer-index\");"
    "    return idx === null ? null : parseInt(idx, 10);"
    "  }"
    "  function docDuration() {"
    "    var bar = document.getElementById(\"timeline-bar\");"
    "    var n = bar ? parseInt(bar.getAttribute(\"data-duration\"), 10) : 0;"
    "    return isNaN(n) ? 0 : n;"
    "  }"
    "  function playheadFrame() {"
    "    var ph = document.getElementById(\"playhead\");"
    "    var n = ph ? parseInt(ph.getAttribute(\"data-frame\"), 10) : 1;"
    "    return isNaN(n) || n < 1 ? 1 : n;"
    "  }"
    "  function setPlayhead(frame) {"
    "    var ph = document.getElementById(\"playhead\");"
    "    if (ph) { ph.setAttribute(\"data-frame\", String(frame)); }"
    "  }"
    "  function scrub(frame) {"
    "    setPlayhead(frame);"
    "    send(\"tl_scrub\", { frame: frame });"
    "  }"
    "  function stopPlayback() {"
    "    if (playTimer !== null) { clearInterval(playTimer); playTimer = null; }"
    "    playFrame = 0;"
    "  }"
    "  function startPlayback() {"
    "    stopPlayback();"
    "    var n = docDuration();"
    "    if (n < 1) { return; }"
    "    playFrame = 0;"
    "    playTimer = setInterval(function () {"
    "      playFrame = playFrame + 1;"
    "      if (playFrame > n) { playFrame = 1; }"
    "      scrub(playFrame);"
    "    }, 250);"
    "  }"
    "  function frameCell(target) {"
    "    var cell = target && target.closest ? target.closest(\".cell\") : null;"
    "    if (!cell || !cell.hasAttribute(\"data-frame\")) { return null; }"
    "    var tl = document.getElementById(\"timeline\");"
    "    if (!tl || !tl.contains(cell)) { return null; }"
    "    return cell;"
    "  }"
    "  function beginRename(nameEl) {"
    "    if (nameEl.querySelector(\"input\")) { return; }"
    "    var row = nameEl.closest(\".layer-row\");"
    "    if (!row) { return; }"
    "    var idx = layerIndexOf(row);"
    "    if (idx === null) { return; }"
    "    var current = nameEl.textContent;"
    "    var input = document.createElement(\"input\");"
    "    input.setAttribute(\"value\", current);"
    "    var done = false;"
    "    function finish(value) {"
    "      if (done) { return; }"
    "      done = true;"
    "      nameEl.textContent = value !== null ? value : current;"
    "      if (value !== null) { send(\"tl_rename_layer\", { layer: idx, name: value }); }"
    "    }"
    "    input.addEventListener(\"keydown\", function (evt) {"
    "      if (evt.key === \"Enter\") { evt.preventDefault(); finish(input.value !== \"\" ? input.value : null); }"
    "      else if (evt.key === \"Escape\") { evt.preventDefault(); finish(null); }"
    "    });"
    "    input.addEventListener(\"blur\", function () {"
    "      finish(input.value !== \"\" && input.value !== current ? input.value : null);"
    "    });"
    "    nameEl.textContent = \"\";"
    "    nameEl.appendChild(input);"
    "    input.focus();"
    "  }"
    "  function wire() {"
    "    var tl = document.getElementById(\"timeline\");"
    "    if (!tl) { return; }"
    "    tl.addEventListener(\"click\", function (evt) {"
    "      var t = evt.target;"
    "      var eye = t.closest ? t.closest(\".layer-eye\") : null;"
    "      if (eye) {"
    "        var row = eye.closest(\".layer-row\");"
    "        var idx = row ? layerIndexOf(row) : null;"
    "        if (idx !== null) {"
    "          send(\"tl_set_visible\", { layer: idx, visible: eye.getAttribute(\"data-visible\") === \"off\" });"
    "        }"
    "        return;"
    "      }"
    "      var lock = t.closest ? t.closest(\".layer-lock\") : null;"
    "      if (lock) {"
    "        var row2 = lock.closest(\".layer-row\");"
    "        var idx2 = row2 ? layerIndexOf(row2) : null;"
    "        if (idx2 !== null) {"
    "          send(\"tl_set_locked\", { layer: idx2, locked: lock.getAttribute(\"data-locked\") === \"off\" });"
    "        }"
    "        return;"
    "      }"
    "      var del = t.closest ? t.closest(\".layer-del\") : null;"
    "      if (del) {"
    "        var row3 = del.closest(\".layer-row\");"
    "        var idx3 = row3 ? layerIndexOf(row3) : null;"
    "        if (idx3 !== null) { send(\"tl_delete_layer\", { layer: idx3 }); }"
    "        return;"
    "      }"
    "    });"
    "    tl.addEventListener(\"dblclick\", function (evt) {"
    "      var nameEl = evt.target.closest ? evt.target.closest(\".layer-name\") : null;"
    "      if (nameEl) { beginRename(nameEl); }"
    "    });"
    "    tl.addEventListener(\"pointerdown\", function (evt) {"
    "      var cell = frameCell(evt.target);"
    "      if (cell) {"
    "        var row4 = cell.closest(\".layer-row\");"
    "        var idx4 = row4 ? layerIndexOf(row4) : null;"
    "        if (idx4 !== null) {"
    "          scrubbing = true;"
    "          playheadLayer = idx4;"
    "          scrub(parseInt(cell.getAttribute(\"data-frame\"), 10));"
    "        }"
    "        return;"
    "      }"
    "      if (evt.target && evt.target.id === \"playhead\") {"
    "        scrubbing = true;"
    "        scrub(playheadFrame());"
    "      }"
    "    });"
    "    tl.addEventListener(\"pointermove\", function (evt) {"
    "      if (!scrubbing) { return; }"
    "      var cell2 = frameCell(evt.target);"
    "      if (cell2) { scrub(parseInt(cell2.getAttribute(\"data-frame\"), 10)); }"
    "    });"
    "    tl.addEventListener(\"pointerup\", function () { scrubbing = false; });"
    "    tl.addEventListener(\"pointerleave\", function () { scrubbing = false; });"
    "    document.addEventListener(\"keydown\", function (evt) {"
    "      var tgt = evt.target;"
    "      var tag = tgt && tgt.tagName ? tgt.tagName.toUpperCase() : \"\";"
    "      if (tag === \"INPUT\" || tag === \"SELECT\" || tag === \"TEXTAREA\""
    "          || (tgt && tgt.isContentEditable)) { return; }"
    "      if (evt.key === \"F5\") {"
    "        evt.preventDefault();"
    "        send(\"tl_insert_frame\", { layer: playheadLayer, frame: playheadFrame() });"
    "      } else if (evt.key === \"F6\") {"
    "        evt.preventDefault();"
    "        send(\"tl_insert_keyframe\", { layer: playheadLayer, frame: playheadFrame() });"
    "      } else if (evt.key === \"F7\") {"
    "        evt.preventDefault();"
    "        send(\"tl_insert_blank_keyframe\", { layer: playheadLayer, frame: playheadFrame() });"
    "      }"
    "    });"
    "    var play = document.getElementById(\"play-doc\");"
    "    if (play) { play.addEventListener(\"click\", startPlayback); }"
    "    var stop = document.getElementById(\"stop-doc\");"
    "    if (stop) { stop.addEventListener(\"click\", stopPlayback); }"
    "    var add = document.getElementById(\"tl-add-layer\");"
    "    if (add) { add.addEventListener(\"click\", function () { send(\"tl_add_layer\", {}); }); }"
    "  }"
    "  if (document.readyState === \"loading\") {"
    "    document.addEventListener(\"DOMContentLoaded\", wire);"
    "  } else {"
    "    wire();"
    "  }"
    "})();"
)


def _timeline_html(doc: Document) -> str:
    """Emit the timeline region: the rung015 timeline bar (play/stop
    playback controls, the add-layer button, and the document duration
    the client playback loop scrubs 1..N), then one row per layer (top
    of the stack first) with name, eye and lock gate cells and a per-row
    delete gate, each row carrying data-layer-index (the bottom-to-top
    scene index the client sends in the tl_* layer args) and the first
    FRAME_WINDOW frame cells (keyframes marked, blank keyframes marked,
    frames beyond the layer duration marked out), plus the playhead at
    frame 1. Byte-deterministic."""
    lines: list = []
    lines.append('<div id="timeline">')
    duration = max(
        (layer.timeline.frame_count for layer in doc.scene.layers), default=0
    )
    lines.append('<div id="timeline-bar" data-duration="' + str(duration) + '">')
    lines.append('<button id="play-doc">play</button>')
    lines.append('<button id="stop-doc">stop</button>')
    lines.append('<button id="tl-add-layer">add layer</button>')
    lines.append("</div>")
    for idx in reversed(range(len(doc.scene.layers))):
        layer = doc.scene.layers[idx]
        lines.append(
            '<div class="layer-row" data-layer="' + layer.name
            + '" data-layer-index="' + str(idx) + '">'
        )
        lines.append('<span class="layer-name">' + layer.name + "</span>")
        lines.append(
            '<span class="layer-eye" data-visible="'
            + ("on" if layer.visible else "off")
            + '">eye</span>'
        )
        lines.append(
            '<span class="layer-lock" data-locked="'
            + ("on" if layer.locked else "off")
            + '">lock</span>'
        )
        lines.append('<span class="layer-del">del</span>')
        tl = layer.timeline
        kf_by_index = {k.index: k for k in tl.keyframes}
        # rung008: tween span cells — the arrowed band between keyframes.
        # Keyframe cells keep precedence at the span endpoints.
        span_by_index = {}
        for span in tl.spans:
            for i in range(span.start_index, span.end_index):
                span_by_index[i] = span
        for n in range(1, FRAME_WINDOW + 1):
            if n > tl.frame_count:
                cls = "cell out"
            elif (n - 1) in kf_by_index:
                cls = "cell kf blank" if kf_by_index[n - 1].blank else "cell kf"
            elif (n - 1) in span_by_index:
                cls = "cell span " + span_by_index[n - 1].kind
            else:
                cls = "cell"
            if cls.startswith("cell span"):
                lines.append(
                    '<span class="' + cls + '" data-frame="' + str(n) + '">→</span>'
                )
            else:
                lines.append('<span class="' + cls + '" data-frame="' + str(n) + '"></span>')
        lines.append("</div>")
    lines.append('<div id="playhead" data-frame="1"></div>')
    lines.append("</div>")
    return "\n".join(lines)


def _props_target(doc: Document, selection) -> Optional[object]:
    """rung016: resolve the Properties inspector target for the current
    selection — the first-selected placed instance, or None (the
    document-level field set). A stale/invalid id degrades to the
    document-level set instead of raising (deterministic re-render)."""
    if selection is None:
        return None
    try:
        ids = selection.selected_ids
    except AttributeError:
        return None
    if not ids:
        return None
    try:
        layer_index, depth = ids[0]
        return doc.scene.layers[layer_index].slots[depth]
    except (IndexError, KeyError, TypeError):
        return None


def surface_html(doc: Document, selection=None, active_tool: str = "selection") -> str:
    """Emit the editor surface HTML embedding the document's scene bundle.

    rung005: an optional Selection (flashx_shell.selection.Selection)
    adds the handle positions and selected ids to the selection-data
    JSON layer; without one the layer still carries every instance bbox
    so the page script (rung006 wiring) can hit-test and draw.

    rung006: the tools region lists the TOOLS roster in panel order with
    the active tool marked, and the panels region leads with the
    Options section rendering options_for(active_tool).
    """
    bundle = export_bundle(doc)
    payload = selection_payload(doc, selection)
    lines: list = []
    lines.append("<!DOCTYPE html>")
    lines.append("<html>")
    lines.append("<head>")
    lines.append('<meta charset="utf-8">')
    lines.append("<title>flashx editor surface</title>")
    lines.append("<style>")
    lines.append(
        "body { margin: 0; display: grid; "
        "grid-template-columns: 64px 1fr 220px; "
        "grid-template-rows: 140px 1fr 64px; height: 100vh; "
        "background: #c8c8c8; font: 11px sans-serif; }"
    )
    # rung011: corrected docked grid (probe + docs/UI_SPEC.md) — #tools
    # and #panels span the full height; #timeline and #props live in
    # column 2 only, so nothing overlaps the right panel column.
    lines.append("#tools { grid-column: 1; grid-row: 1 / 4; background: #d9d9d9; }")
    lines.append("#timeline { grid-column: 2; grid-row: 1; background: #e3e3e3; }")
    lines.append(
        "#stage { grid-column: 2; grid-row: 2; background: #ffffff; "
        "position: relative; }"
    )
    lines.append("#panels { grid-column: 3; grid-row: 1 / 4; background: #d9d9d9; }")
    lines.append("#props { grid-column: 2; grid-row: 3; background: #e3e3e3; }")
    # rung017 (item 5): #stage-frame is a full-stage iframe that SWALLOWS
    # stage gestures — pointer events inside an iframe never reach the
    # parent #stage listener, and outside #tween-canvas's pixel rect
    # nothing else covered it. The overlay canvases keep their events
    # (they bubble to #stage); the iframe itself must release them.
    lines.append(
        "#stage-frame { width: 100%; height: 100%; border: 0; "
        "pointer-events: none; }"
    )
    lines.append(
        "#selection-overlay { position: absolute; top: 0; left: 0; "
        "pointer-events: none; }"
    )
    # rung011: the tween canvas sits after #stage-frame in the DOM but
    # must overlay the stage — same absolute positioning as
    # #selection-overlay. Positioned elements stack above the in-flow
    # iframe, so no explicit z-index is needed (bundle iframe below,
    # overlay canvases above).
    lines.append("#tween-canvas { position: absolute; top: 0; left: 0; }")
    # rung007: timeline region grammar styles (layer rows, frame cells,
    # keyframe/blank/out marking, playhead marker).
    lines.append(".layer-row { white-space: nowrap; }")
    lines.append(".layer-name { display: inline-block; width: 80px; }")
    lines.append(".layer-eye, .layer-lock { display: inline-block; width: 24px; }")
    lines.append(
        ".cell { display: inline-block; width: 12px; height: 12px; "
        "margin: 0 1px; background: #ffffff; }"
    )
    lines.append(".cell.kf { background: #333333; }")
    lines.append(
        ".cell.blank { background: #ffffff; border: 1px solid #333333; }"
    )
    lines.append(".cell.out { background: #c8c8c8; }")
    # rung008: tween span cells — the arrowed band between keyframes.
    lines.append(".cell.span.motion { background: #99ccff; }")
    lines.append(".cell.span.shape { background: #ccffcc; }")
    lines.append("#playhead { color: #cc0000; font-weight: bold; }")
    # rung009: right-column panel grammar (mixer + swatch grid cells).
    lines.append(".mixer-title, .swatches-title { font-weight: bold; }")
    lines.append(
        ".swatch { display: inline-block; width: 12px; height: 12px; "
        "margin: 0 1px; }"
    )
    lines.append("</style>")
    lines.append("</head>")
    lines.append("<body>")
    # rung006: tools region lists the TOOLS roster in panel order,
    # active tool marked; unknown tool names are rejected up front so
    # the emitted bytes stay valid for every active_tool.
    if active_tool not in TOOLS:
        raise ValueError(f"unknown active tool: {active_tool!r}")
    lines.append('<div id="tools">')
    for tool in TOOLS:
        cls = "tool active" if tool == active_tool else "tool"
        lines.append(
            '<button class="' + cls + '" data-tool="' + tool + '">' + tool + "</button>"
        )
    lines.append("</div>")
    # rung007: timeline region renders the layer stack (top layer first,
    # matching the Flash MX panel) with per-row eye/lock gates and the
    # first FRAME_WINDOW frame cells, keyframe cells marked; the
    # playhead sits at frame 1.
    lines.append(_timeline_html(doc))
    lines.append('<div id="stage">')
    lines.append(
        '<iframe id="stage-frame" title="stage" srcdoc="'
        + html.escape(bundle, quote=True)
        + '"></iframe>'
    )
    # rung005: selection overlay layer + JSON data the page script reads.
    lines.append(
        '<canvas id="selection-overlay" width="'
        + str(doc.stage_width)
        + '" height="'
        + str(doc.stage_height)
        + '"></canvas>'
    )
    lines.append(
        '<script id="selection-data" type="application/json">'
        + payload
        + "</script>"
    )
    # rung008: tween UI — a dedicated canvas the emitted page script
    # redraws per frame (renderFrame entrypoint), the span endpoint data
    # as embedded JSON, and the runner script mirroring tween.py.
    lines.append(
        '<canvas id="tween-canvas" width="'
        + str(doc.stage_width)
        + '" height="'
        + str(doc.stage_height)
        + '"></canvas>'
    )
    lines.append(
        '<script id="tween-data" type="application/json">' + _tween_payload(doc) + "</script>"
    )
    lines.append('<script id="tween-runner">' + _TWEEN_RUNNER_JS + "</script>")
    lines.append("</div>")
    # rung006: panels region leads with the Options section, which swaps
    # content per tool (UI_SPEC tool-selection grammar, item 2).
    lines.append('<div id="panels">')
    lines.append('<div class="options">')
    for name, kind, default in options_for(active_tool):
        lines.append(
            '<label class="opt" data-kind="'
            + kind
            + '"><span>'
            + name
            + '</span><input readonly value="'
            + html.escape(_option_value(kind, default), quote=True)
            + '"></label>'
        )
    lines.append("</div>")
    # rung009: Color Mixer (UI_SPEC §1) — mode dropdown, fill/stroke
    # wells, R/G/B triplet inputs, Alpha %, hex readout. All values come
    # from the panels.py model (mixer_state/hex_of) — no invented state.
    mixer = mixer_state()
    lines.append('<div class="mixer">')
    lines.append('<span class="mixer-title">Color Mixer</span>')
    lines.append('<select class="mixer-mode">')
    for mode in MIXER_MODES:
        sel = ' selected="selected"' if mode == mixer["mode"] else ""
        lines.append("<option" + sel + ">" + mode + "</option>")
    lines.append("</select>")
    lines.append('<span class="well" data-well="fill"></span>')
    lines.append('<span class="well" data-well="stroke"></span>')
    for label, channel in (("R", "r"), ("G", "g"), ("B", "b")):
        lines.append(
            '<label class="mixer-channel"><span>'
            + label
            + '</span><input class="mixer-channel-input" data-channel="'
            + channel
            + '" value="'
            + str(mixer[channel])
            + '"></label>'
        )
    lines.append(
        '<label class="mixer-alpha"><span>Alpha %</span>'
        '<input class="mixer-alpha-input" value="' + str(mixer["alpha"]) + '"></label>'
    )
    mixer_hex = hex_of(mixer)
    lines.append(
        '<span class="mixer-hex" data-hex="' + mixer_hex + '">' + mixer_hex + "</span>"
    )
    lines.append("</div>")
    # rung009: Color Swatches (UI_SPEC §1) — the fixed 8x6 documented grid
    # from panels.py, one cell per swatch with its computed color.
    lines.append('<div class="swatches">')
    lines.append('<span class="swatches-title">Color Swatches</span>')
    for row in range(SWATCH_ROWS):
        for col in range(SWATCH_COLS):
            lines.append(
                '<span class="swatch" data-row="' + str(row)
                + '" data-col="' + str(col)
                + '" style="background: ' + swatch_at(row, col) + ';"></span>'
            )
    lines.append("</div>")
    lines.append("</div>")
    # rung009: props region fields are EDITABLE and wired to the commit
    # rules (UI_SPEC §3 item 5): each input carries data-field/data-kind,
    # the last-committed values ride as page-script data (commit-data
    # JSON, canonical text forms from panels.commit_payload), and the
    # page script mirrors the Python commit semantics exactly — Enter
    # commits immediately, focus-out commits only when the text differs
    # from the canonical committed text, Esc reverts and never commits.
    # rung016: Properties is selection-dependent (UI_SPEC layer-1 grammar,
    # ticket amendment): with a non-empty selection the region renders the
    # selected instance's field set (fields_for(PlacedInstance, doc) —
    # including the rung013 name carrier); without one it stays the
    # document-level set. The commit-data payload follows the same target.
    lines.append('<div id="props">')
    lines.append(
        '<div class="file-actions">'
        '<button id="doc-save">save</button>'
        '<button id="doc-load">open</button>'
        '<button id="svg-export">export svg</button>'
        "</div>"
    )
    target = _props_target(doc, selection)
    for name, kind, value in fields_for(target, doc):
        lines.append(
            '<label class="prop" data-kind="'
            + kind
            + '"><span>'
            + name
            + '</span><input data-field="'
            + name
            + '" data-kind="'
            + kind
            + '" value="'
            + html.escape(_field_value(value), quote=True)
            + '"></label>'
        )
    lines.append(
        '<script id="commit-data" type="application/json">'
        + commit_payload(target, doc)
        + "</script>"
    )
    lines.append('<script id="commit-rules">' + _COMMIT_RULES_JS + "</script>")
    # rung016: the panel wiring (props commits, mixer/swatches, well
    # toggle, save/open/export actions) — emitted after the commit rules
    # it reads, through the same guarded bridge client.
    lines.append('<script id="panel-wiring">' + PANEL_WIRING_JS + "</script>")
    # rung010: document save/load entrypoints. The canonical format text
    # (exactly what flashx_ir.persistence.save writes) rides as
    # document-data page-script JSON; the serialize button and the
    # document-io script (fxSerialize/fxLoad) expose it — save/load
    # entrypoints are callable functions, no UI file dialogs.
    lines.append('<button id="serialize-doc">serialize</button>')
    lines.append(
        '<script id="document-data" type="application/json">'
        + canonical_text(doc)
        + "</script>"
    )
    lines.append('<script id="document-io">' + _DOC_IO_JS + "</script>")
    # rung012 — the guarded bridge client (sendCommand -> messageHandlers.flashx)
    lines.append('<script id="bridge-client">' + BRIDGE_CLIENT_JS + "</script>")
    # rung014: the stage wiring (pointer/keyboard -> bridge commands) —
    # emitted after the bridge client it sends through.
    lines.append('<script id="stage-wiring">' + STAGE_WIRING_JS + "</script>")
    # rung015: the timeline wiring (layer/frame ops, playhead scrub, the
    # JS-side playback loop) — emitted after the stage wiring it sits
    # beside, through the same guarded bridge client.
    lines.append('<script id="timeline-wiring">' + TIMELINE_WIRING_JS + "</script>")
    lines.append("</div>")
    lines.append("</body>")
    lines.append("</html>")
    return "\n".join(lines) + "\n"
