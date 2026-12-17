"""flashx_shell.surface — editor surface HTML emitter (rung004, render-only).

PURE PYTHON: no gi import anywhere in this module. Emits the single HTML
document the GTK4 shell loads into a WebKit 6.0 WebView via load_html
(see app.py). Layout is the probe-measured docked grid from
docs/SHELL_PROBE.md, verbatim dimensions:

  columns: 64px tools | 1fr stage | 220px panels
  rows:    140px timeline | 1fr stage row | 64px properties

  #tools    grid-column: 1; grid-row: 1 / 3
  #timeline grid-column: 2 / 4; grid-row: 1
  #stage    grid-column: 2; grid-row: 2
  #panels   grid-column: 3; grid-row: 2 / 4
  #props    grid-column: 2 / 4; grid-row: 3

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

from flashx_ir import Document
from flashx_ir.export_bundle import export_bundle
from flashx_shell.properties import fields_for
from flashx_shell.selection import selection_payload
from flashx_shell.tools import TOOLS, options_for

__all__ = ["surface_html"]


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
    lines.append("#tools { grid-column: 1; grid-row: 1 / 3; background: #d9d9d9; }")
    lines.append("#timeline { grid-column: 2 / 4; grid-row: 1; background: #e3e3e3; }")
    lines.append(
        "#stage { grid-column: 2; grid-row: 2; background: #ffffff; "
        "position: relative; }"
    )
    lines.append("#panels { grid-column: 3; grid-row: 2 / 4; background: #d9d9d9; }")
    lines.append("#props { grid-column: 2 / 4; grid-row: 3; background: #e3e3e3; }")
    lines.append("#stage-frame { width: 100%; height: 100%; border: 0; }")
    lines.append(
        "#selection-overlay { position: absolute; top: 0; left: 0; "
        "pointer-events: none; }"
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
    lines.append('<div id="timeline">TIMELINE</div>')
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
    lines.append("</div>")
    # rung005: props region renders the current field set read-only.
    lines.append('<div id="props">')
    for name, kind, value in fields_for(None, doc):
        lines.append(
            '<label class="prop" data-kind="'
            + kind
            + '"><span>'
            + name
            + '</span><input readonly value="'
            + html.escape(_field_value(value), quote=True)
            + '"></label>'
        )
    lines.append("</div>")
    lines.append("</body>")
    lines.append("</html>")
    return "\n".join(lines) + "\n"
