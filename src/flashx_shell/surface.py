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

__all__ = ["surface_html"]


def surface_html(doc: Document) -> str:
    """Emit the editor surface HTML embedding the document's scene bundle."""
    bundle = export_bundle(doc)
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
    lines.append("</style>")
    lines.append("</head>")
    lines.append("<body>")
    lines.append('<div id="tools">TOOLS</div>')
    lines.append('<div id="timeline">TIMELINE</div>')
    lines.append('<div id="stage">')
    lines.append(
        '<iframe id="stage-frame" title="stage" srcdoc="'
        + html.escape(bundle, quote=True)
        + '"></iframe>'
    )
    lines.append("</div>")
    lines.append('<div id="panels">PANELS</div>')
    lines.append('<div id="props">PROPERTIES</div>')
    lines.append("</body>")
    lines.append("</html>")
    return "\n".join(lines) + "\n"
