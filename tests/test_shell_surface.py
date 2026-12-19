"""Golden-master tests for the editor surface HTML emitter + GTK bootstrap (rung004).

The expected strings below are PINNED LITERALS — computed once by hand
against the byte-stability rules in surface.py's docstring and the
probe-measured docked grid in docs/SHELL_PROBE.md, never generated at
test time. Any byte change to the emitter must be a deliberate,
reviewed format change that updates these masters.

Surface contract (render-only):
- one HTML document for WebKit 6.0 load_html; CSS grid docking layout
  (columns 64px tools / 1fr stage / 220px panels; rows 140px timeline /
  1fr stage row / 64px properties);
- the stage cell embeds the rung003 canvas bundle verbatim (html-escaped)
  inside an <iframe srcdoc=...>;
- deterministic bytes; no timestamps; trailing newline.

app.py contract: gi import guarded — module imports without gi,
build_window raises RuntimeError with a clear message when GTK4/WebKit
is unavailable; no main loop at import time.
"""

import importlib.util
import os
import subprocess
import sys

HAS_SHELL = importlib.util.find_spec("flashx_shell") is not None

if not HAS_SHELL:

    def test_shell_red_leg():
        assert False, "flashx_shell not implemented yet (RED leg)"

else:

    import html

    import pytest

    from flashx_ir import (
        Color,
        Document,
        Keyframe,
        Layer,
        LibrarySymbol,
        PlacedInstance,
        QuadraticEdge,
        Scene,
        Shape,
        Timeline,
        TransformMatrix,
    )
    from flashx_ir.export_bundle import export_bundle
    from flashx_shell.surface import surface_html

    _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _SRC = os.path.join(_REPO_ROOT, "src")

    # ------------------------------------------------------------------
    # Fixtures: the exact documents the golden masters were pinned from.
    # ------------------------------------------------------------------
    def _empty_doc():
        return Document()

    def _tri_doc():
        tri = Shape(
            fill=Color(255, 0, 0),
            outline=[
                QuadraticEdge(control=(10.0, 10.0), end=(90.0, 10.0)),
                QuadraticEdge(control=(90.0, 10.0), end=(50.0, 80.0)),
                QuadraticEdge(control=(50.0, 80.0), end=(10.0, 10.0)),
            ],
        )
        sym = LibrarySymbol(
            "tri",
            Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[tri])]),
        )
        doc = Document(
            stage_width=200,
            stage_height=100,
            background_color=Color(0, 0, 0),
            scene=Scene(library={"tri": sym}, layers=[Layer("bottom")]),
        )
        doc.scene.layers[0].place(
            PlacedInstance("tri", TransformMatrix(1, 0, 0, 1, 100, 20), depth=1)
        )
        return doc

    # ------------------------------------------------------------------
    # Golden masters (pinned literal bytes)
    # ------------------------------------------------------------------
    _CHROME_HEAD = (
        "<!DOCTYPE html>\n"
        "<html>\n"
        "<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<title>flashx editor surface</title>\n"
        "<style>\n"
        "body { margin: 0; display: grid; grid-template-columns: 64px 1fr 220px; grid-template-rows: 140px 1fr 64px; height: 100vh; background: #c8c8c8; font: 11px sans-serif; }\n"
        "#tools { grid-column: 1; grid-row: 1 / 4; background: #d9d9d9; }\n"
        "#timeline { grid-column: 2; grid-row: 1; background: #e3e3e3; }\n"
        "#stage { grid-column: 2; grid-row: 2; background: #ffffff; position: relative; }\n"
        "#panels { grid-column: 3; grid-row: 1 / 4; background: #d9d9d9; }\n"
        "#props { grid-column: 2; grid-row: 3; background: #e3e3e3; }\n"
        "#stage-frame { width: 100%; height: 100%; border: 0; pointer-events: none; }\n"
        "#selection-overlay { position: absolute; top: 0; left: 0; pointer-events: none; }\n"
        "#tween-canvas { position: absolute; top: 0; left: 0; }\n"
        ".layer-row { white-space: nowrap; }\n"
        ".layer-name { display: inline-block; width: 80px; }\n"
        ".layer-eye, .layer-lock { display: inline-block; width: 24px; }\n"
        ".cell { display: inline-block; width: 12px; height: 12px; margin: 0 1px; background: #ffffff; }\n"
        ".cell.kf { background: #333333; }\n"
        ".cell.blank { background: #ffffff; border: 1px solid #333333; }\n"
        ".cell.out { background: #c8c8c8; }\n"
        ".cell.span.motion { background: #99ccff; }\n"
        ".cell.span.shape { background: #ccffcc; }\n"
        "#playhead { color: #cc0000; font-weight: bold; }\n"
        ".mixer-title, .swatches-title { font-weight: bold; }\n"
        ".swatch { display: inline-block; width: 12px; height: 12px; margin: 0 1px; }\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        "<div id=\"tools\">\n"
        "<button class=\"tool active\" data-tool=\"selection\">selection</button>\n"
        "<button class=\"tool\" data-tool=\"rectangle\">rectangle</button>\n"
        "<button class=\"tool\" data-tool=\"oval\">oval</button>\n"
        "<button class=\"tool\" data-tool=\"line\">line</button>\n"
        "<button class=\"tool\" data-tool=\"pencil\">pencil</button>\n"
        "<button class=\"tool\" data-tool=\"brush\">brush</button>\n"
        "</div>\n"
    )

    # rung007 DELIBERATE MASTER UPDATE (one place, reviewed): the
    # timeline region now renders the layer stack (top layer first)
    # with per-row name/eye/lock cells, the first 20 frame cells
    # (keyframe, blank-keyframe and out-of-duration cells marked) and
    # the playhead at frame 1; the rung004 TIMELINE placeholder is
    # gone. _CHROME_HEAD keeps the shared chrome through the tools
    # region; _CHROME_MID opens the stage region; the per-doc
    # timeline markup sits between them because the layer stack
    # differs per document. Bundle bytes unchanged.
    _TIMELINE_EMPTY = (
        '<div id="timeline">\n'
        '<div id="timeline-bar" data-duration="0">\n'
        '<button id="play-doc">play</button>\n'
        '<button id="stop-doc">stop</button>\n'
        '<button id="tl-add-layer">add layer</button>\n'
        '</div>\n'
        '<div id="playhead" data-frame="1"></div>\n'
        '</div>\n'
    )
    _TIMELINE_TRI = (
        '<div id="timeline">\n'
        '<div id="timeline-bar" data-duration="1">\n'
        '<button id="play-doc">play</button>\n'
        '<button id="stop-doc">stop</button>\n'
        '<button id="tl-add-layer">add layer</button>\n'
        '</div>\n'
        '<div class="layer-row" data-layer="bottom" data-layer-index="0">\n'
        '<span class="layer-name">bottom</span>\n'
        '<span class="layer-eye" data-visible="on">eye</span>\n'
        '<span class="layer-lock" data-locked="off">lock</span>\n'
        '<span class="layer-del">del</span>\n'
        '<span class="cell" data-frame="1"></span>\n'
        '<span class="cell out" data-frame="2"></span>\n'
        '<span class="cell out" data-frame="3"></span>\n'
        '<span class="cell out" data-frame="4"></span>\n'
        '<span class="cell out" data-frame="5"></span>\n'
        '<span class="cell out" data-frame="6"></span>\n'
        '<span class="cell out" data-frame="7"></span>\n'
        '<span class="cell out" data-frame="8"></span>\n'
        '<span class="cell out" data-frame="9"></span>\n'
        '<span class="cell out" data-frame="10"></span>\n'
        '<span class="cell out" data-frame="11"></span>\n'
        '<span class="cell out" data-frame="12"></span>\n'
        '<span class="cell out" data-frame="13"></span>\n'
        '<span class="cell out" data-frame="14"></span>\n'
        '<span class="cell out" data-frame="15"></span>\n'
        '<span class="cell out" data-frame="16"></span>\n'
        '<span class="cell out" data-frame="17"></span>\n'
        '<span class="cell out" data-frame="18"></span>\n'
        '<span class="cell out" data-frame="19"></span>\n'
        '<span class="cell out" data-frame="20"></span>\n'
        '</div>\n'
        '<div id="playhead" data-frame="1"></div>\n'
        '</div>\n'
    )
    _CHROME_MID = (
        "<div id=\"stage\">\n"
        "<iframe id=\"stage-frame\" title=\"stage\" srcdoc=\""
    )
    # rung005 DELIBERATE MASTER UPDATE (one place, reviewed): the surface
    # grew (a) a selection overlay layer — overlay canvas + selection-data
    # JSON the page script reads — and (b) a props region rendering the
    # document-level field set as read-only fields. The rung003 bundle
    # bytes and the chrome head are unchanged; per-doc tails replace the
    # single rung004 tail because the JSON layer differs per document.
    #
    # rung006 DELIBERATE MASTER UPDATE (one place, reviewed): the tools
    # region now lists the TOOLS roster in panel order with the active
    # tool marked (default active_tool="selection"), and the panels
    # region leads with the Options section — empty for the default
    # selection tool, which has no options. The rung003 bundle bytes are
    # still unchanged.
    # rung008 DELIBERATE MASTER UPDATE (one place, reviewed): the stage
    # region grew the tween UI — a #tween-canvas the emitted page script
    # redraws per frame (fxRenderFrame(n) entrypoint), the per-frame-
    # derivable span data as embedded JSON (#tween-data), and the runner
    # script (#tween-runner) mirroring flashx_shell.tween semantics.
    # _TWEEN_RUNNER_JS is the pinned literal of that script; the JSON
    # payload differs per document, so it sits in the per-doc tails.
    # Bundle bytes unchanged.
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

    # rung010 DELIBERATE MASTER UPDATE (one place, reviewed): the props
    # region now carries the document save/load entrypoints — the
    # serialize button, the canonical format text as document-data JSON
    # (exactly the bytes flashx_ir.persistence.save writes), and the
    # document-io page script (fxSerialize/fxLoad) mirroring
    # persistence.load's header validation. Bundle bytes unchanged.
    _DOC_IO_GOLDEN = (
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
    _CANONICAL_EMPTY = (
        '{\n'
        '  "document": {\n'
        '    "background_color": {\n'
        '      "a": 255,\n'
        '      "b": 255,\n'
        '      "g": 255,\n'
        '      "r": 255\n'
        '    },\n'
        '    "frame_rate": 12,\n'
        '    "scene": {\n'
        '      "layers": [],\n'
        '      "library": {}\n'
        '    },\n'
        '    "stage_height": 400,\n'
        '    "stage_width": 550\n'
        '  },\n'
        '  "format": "flashx-json",\n'
        '  "version": 1\n'
        '}\n'
    )
    _CANONICAL_TRI = (
        '{\n'
        '  "document": {\n'
        '    "background_color": {\n'
        '      "a": 255,\n'
        '      "b": 0,\n'
        '      "g": 0,\n'
        '      "r": 0\n'
        '    },\n'
        '    "frame_rate": 12,\n'
        '    "scene": {\n'
        '      "layers": [\n'
        '        {\n'
        '          "locked": false,\n'
        '          "name": "bottom",\n'
        '          "slots": {\n'
        '            "1": {\n'
        '              "alpha": 255.0,\n'
        '              "depth": 1,\n'
        '              "symbol_name": "tri",\n'
        '              "transform": {\n'
        '                "a": 1.0,\n'
        '                "b": 0.0,\n'
        '                "c": 0.0,\n'
        '                "d": 1.0,\n'
        '                "tx": 100.0,\n'
        '                "ty": 20.0\n'
        '              }\n'
        '            }\n'
        '          },\n'
        '          "timeline": {\n'
        '            "frame_count": 1,\n'
        '            "keyframes": [],\n'
        '            "spans": []\n'
        '          },\n'
        '          "visible": true\n'
        '        }\n'
        '      ],\n'
        '      "library": {\n'
        '        "tri": {\n'
        '          "name": "tri",\n'
        '          "timeline": {\n'
        '            "frame_count": 1,\n'
        '            "keyframes": [\n'
        '              {\n'
        '                "blank": false,\n'
        '                "index": 0,\n'
        '                "placements": [],\n'
        '                "shapes": [\n'
        '                  {\n'
        '                    "fill": {\n'
        '                      "a": 255,\n'
        '                      "b": 0,\n'
        '                      "g": 0,\n'
        '                      "r": 255\n'
        '                    },\n'
        '                    "outline": [\n'
        '                      {\n'
        '                        "control": {\n'
        '                          "x": 10.0,\n'
        '                          "y": 10.0\n'
        '                        },\n'
        '                        "end": {\n'
        '                          "x": 90.0,\n'
        '                          "y": 10.0\n'
        '                        }\n'
        '                      },\n'
        '                      {\n'
        '                        "control": {\n'
        '                          "x": 90.0,\n'
        '                          "y": 10.0\n'
        '                        },\n'
        '                        "end": {\n'
        '                          "x": 50.0,\n'
        '                          "y": 80.0\n'
        '                        }\n'
        '                      },\n'
        '                      {\n'
        '                        "control": {\n'
        '                          "x": 50.0,\n'
        '                          "y": 80.0\n'
        '                        },\n'
        '                        "end": {\n'
        '                          "x": 10.0,\n'
        '                          "y": 10.0\n'
        '                        }\n'
        '                      }\n'
        '                    ]\n'
        '                  }\n'
        '                ]\n'
        '              }\n'
        '            ],\n'
        '            "spans": []\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '    },\n'
        '    "stage_height": 100,\n'
        '    "stage_width": 200\n'
        '  },\n'
        '  "format": "flashx-json",\n'
        '  "version": 1\n'
        '}\n'
    )

    # rung015 DELIBERATE MASTER UPDATE (one place, reviewed): the timeline
    # region grew the rung015 timeline bar (play/stop playback controls,
    # the add-layer button, the document duration the client loop
    # scrubs 1..N) and per-row data-layer-index + delete gates, and the
    # surface grew the #timeline-wiring client script (pinned literal
    # below, emitted after the stage wiring). Bundle bytes unchanged.
    _TIMELINE_WIRING_JS = (
        '(function () {  if (window.fxTimelineWired) { return; }  window.fxTimelineWired = true;  var playTimer = null;  var playFrame = 0;  var scrubbing = false;  var playheadLayer = 0;  function send(cmd, args) {    if (window.webkit && window.webkit.messageHandlers        && window.webkit.messageHandlers.flashx && window.sendCommand) {      window.sendCommand(cmd, args);    }  }  function layerIndexOf(row) {    var idx = row.getAttribute("data-layer-index");    return idx === null ? null : parseInt(idx, 10);  }  function docDuration() {    var bar = document.getElementById("timeline-bar");    var n = bar ? parseInt(bar.getAttribute("data-duration"), 10) : 0;    return isNaN(n) ? 0 : n;  }  function playheadFrame() {    var ph = document.getElementById("playhead");    var n = ph ? parseInt(ph.getAttribute("data-frame"), 10) : 1;    return isNaN(n) || n < 1 ? 1 : n;  }  function setPlayhead(frame) {    var ph = document.getElementById("playhead");    if (ph) { ph.setAttribute("data-frame", String(frame)); }  }  function scrub(frame) {    setPlayhead(frame);    send("tl_scrub", { frame: frame });  }  function stopPlayback() {    if (playTimer !== null) { clearInterval(playTimer); playTimer = null; }    playFrame = 0;  }  function startPlayback() {    stopPlayback();    var n = docDuration();    if (n < 1) { return; }    playFrame = 0;    playTimer = setInterval(function () {      playFrame = playFrame + 1;      if (playFrame > n) { playFrame = 1; }      scrub(playFrame);    }, 250);  }  function frameCell(target) {    var cell = target && target.closest ? target.closest(".cell") : null;    if (!cell || !cell.hasAttribute("data-frame")) { return null; }    var tl = document.getElementById("timeline");    if (!tl || !tl.contains(cell)) { return null; }    return cell;  }  function beginRename(nameEl) {    if (nameEl.querySelector("input")) { return; }    var row = nameEl.closest(".layer-row");    if (!row) { return; }    var idx = layerIndexOf(row);    if (idx === null) { return; }    var current = nameEl.textContent;    var input = document.createElement("input");    input.setAttribute("value", current);    var done = false;    function finish(value) {      if (done) { return; }      done = true;      nameEl.textContent = value !== null ? value : current;      if (value !== null) { send("tl_rename_layer", { layer: idx, name: value }); }    }    input.addEventListener("keydown", function (evt) {      if (evt.key === "Enter") { evt.preventDefault(); finish(input.value !== "" ? input.value : null); }      else if (evt.key === "Escape") { evt.preventDefault(); finish(null); }    });    input.addEventListener("blur", function () {      finish(input.value !== "" && input.value !== current ? input.value : null);    });    nameEl.textContent = "";    nameEl.appendChild(input);    input.focus();  }  function wire() {    var tl = document.getElementById("timeline");    if (!tl) { return; }    tl.addEventListener("click", function (evt) {      var t = evt.target;      var eye = t.closest ? t.closest(".layer-eye") : null;      if (eye) {        var row = eye.closest(".layer-row");        var idx = row ? layerIndexOf(row) : null;        if (idx !== null) {          send("tl_set_visible", { layer: idx, visible: eye.getAttribute("data-visible") === "off" });        }        return;      }      var lock = t.closest ? t.closest(".layer-lock") : null;      if (lock) {        var row2 = lock.closest(".layer-row");        var idx2 = row2 ? layerIndexOf(row2) : null;        if (idx2 !== null) {          send("tl_set_locked", { layer: idx2, locked: lock.getAttribute("data-locked") === "off" });        }        return;      }      var del = t.closest ? t.closest(".layer-del") : null;      if (del) {        var row3 = del.closest(".layer-row");        var idx3 = row3 ? layerIndexOf(row3) : null;        if (idx3 !== null) { send("tl_delete_layer", { layer: idx3 }); }        return;      }    });    tl.addEventListener("dblclick", function (evt) {      var nameEl = evt.target.closest ? evt.target.closest(".layer-name") : null;      if (nameEl) { beginRename(nameEl); }    });    tl.addEventListener("pointerdown", function (evt) {      var cell = frameCell(evt.target);      if (cell) {        var row4 = cell.closest(".layer-row");        var idx4 = row4 ? layerIndexOf(row4) : null;        if (idx4 !== null) {          scrubbing = true;          playheadLayer = idx4;          scrub(parseInt(cell.getAttribute("data-frame"), 10));        }        return;      }      if (evt.target && evt.target.id === "playhead") {        scrubbing = true;        scrub(playheadFrame());      }    });    tl.addEventListener("pointermove", function (evt) {      if (!scrubbing) { return; }      var cell2 = frameCell(evt.target);      if (cell2) { scrub(parseInt(cell2.getAttribute("data-frame"), 10)); }    });    tl.addEventListener("pointerup", function () { scrubbing = false; });    tl.addEventListener("pointerleave", function () { scrubbing = false; });    document.addEventListener("keydown", function (evt) {      var tgt = evt.target;      var tag = tgt && tgt.tagName ? tgt.tagName.toUpperCase() : "";      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA"          || (tgt && tgt.isContentEditable)) { return; }      if (evt.key === "F5") {        evt.preventDefault();        send("tl_insert_frame", { layer: playheadLayer, frame: playheadFrame() });      } else if (evt.key === "F6") {        evt.preventDefault();        send("tl_insert_keyframe", { layer: playheadLayer, frame: playheadFrame() });      } else if (evt.key === "F7") {        evt.preventDefault();        send("tl_insert_blank_keyframe", { layer: playheadLayer, frame: playheadFrame() });      }    });    var play = document.getElementById("play-doc");    if (play) { play.addEventListener("click", startPlayback); }    var stop = document.getElementById("stop-doc");    if (stop) { stop.addEventListener("click", stopPlayback); }    var add = document.getElementById("tl-add-layer");    if (add) { add.addEventListener("click", function () { send("tl_add_layer", {}); }); }  }  if (document.readyState === "loading") {    document.addEventListener("DOMContentLoaded", wire);  } else {    wire();  }})();'
    )

    _TAIL_EMPTY = (
        '"></iframe>\n'
        '<canvas id="selection-overlay" width="550" height="400"></canvas>\n'
        '<script id="selection-data" type="application/json">{"handles":[],"instances":[],"selection":null}</script>\n'
        '<canvas id="tween-canvas" width="550" height="400"></canvas>\n'
        '<script id="tween-data" type="application/json">{"layers":[]}</script>\n'
        '<script id="tween-runner">\n'
        'function fxEase(t, kind) {\n'
        '  if (t < 0) { t = 0; }\n'
        '  if (t > 1) { t = 1; }\n'
        '  if (kind === "ease_in") { return t * t; }\n'
        '  if (kind === "ease_out") { return t * (2 - t); }\n'
        '  return t;\n'
        '}\n'
        'function fxLerp(a, b, t) {\n'
        '  return a + (b - a) * t;\n'
        '}\n'
        'function fxFmt(v) {\n'
        '  var s = v.toFixed(2);\n'
        '  while (s.length > 0 && s.charAt(s.length - 1) === "0") { s = s.slice(0, -1); }\n'
        '  if (s.charAt(s.length - 1) === ".") { s = s.slice(0, -1); }\n'
        '  if (s === "" || s === "-" || s === "-0") { s = "0"; }\n'
        '  return s;\n'
        '}\n'
        'function fxPt(p) {\n'
        '  return [fxFmt(p[0]), fxFmt(p[1]), fxFmt(p[2]), fxFmt(p[3])];\n'
        '}\n'
        'function fxInstance(layerName, p) {\n'
        '  return { layer: layerName, type: "instance", depth: p.depth, symbol: p.symbol_name,\n'
        '    ma: fxFmt(p.ma), mb: fxFmt(p.mb), mc: fxFmt(p.mc), md: fxFmt(p.md),\n'
        '    mtx: fxFmt(p.mtx), mty: fxFmt(p.mty), alpha: fxFmt(p.alpha) };\n'
        '}\n'
        'function fxShape(layerName, pts) {\n'
        '  return { layer: layerName, type: "shape", outline: pts.map(fxPt) };\n'
        '}\n'
        'function fxSnapshot(data, n) {\n'
        '  var idx0 = n - 1;\n'
        '  var out = [];\n'
        '  for (var li = 0; li < data.layers.length; li++) {\n'
        '    var layer = data.layers[li];\n'
        '    if (!layer.visible) { continue; }\n'
        '    var span = null;\n'
        '    for (var si = 0; si < layer.spans.length; si++) {\n'
        '      var s = layer.spans[si];\n'
        '      if (s.start_index <= idx0 && idx0 < s.end_index) { span = s; }\n'
        '    }\n'
        '    if (span !== null) {\n'
        '      var skf = null;\n'
        '      var ekf = null;\n'
        '      for (var ki = 0; ki < layer.keyframes.length; ki++) {\n'
        '        var k = layer.keyframes[ki];\n'
        '        if (k.index === span.start_index) { skf = k; }\n'
        '        if (k.index === span.end_index) { ekf = k; }\n'
        '      }\n'
        '      var t = fxEase((idx0 - span.start_index) / (span.end_index - span.start_index), span.easing);\n'
        '      if (span.kind === "motion") {\n'
        '        for (var pi = 0; pi < skf.placements.length; pi++) {\n'
        '          var p0 = skf.placements[pi];\n'
        '          for (var qi = 0; qi < ekf.placements.length; qi++) {\n'
        '            var p1 = ekf.placements[qi];\n'
        '            if (p1.depth === p0.depth) {\n'
        '              out.push({ layer: layer.name, type: "instance", depth: p0.depth,\n'
        '                symbol: p0.symbol_name, ma: fxFmt(fxLerp(p0.ma, p1.ma, t)),\n'
        '                mb: fxFmt(fxLerp(p0.mb, p1.mb, t)), mc: fxFmt(fxLerp(p0.mc, p1.mc, t)),\n'
        '                md: fxFmt(fxLerp(p0.md, p1.md, t)), mtx: fxFmt(fxLerp(p0.mtx, p1.mtx, t)),\n'
        '                mty: fxFmt(fxLerp(p0.mty, p1.mty, t)), alpha: fxFmt(fxLerp(p0.alpha, p1.alpha, t)) });\n'
        '            }\n'
        '          }\n'
        '        }\n'
        '      } else {\n'
        '        var count = Math.min(skf.shapes.length, ekf.shapes.length);\n'
        '        for (var si2 = 0; si2 < count; si2++) {\n'
        '          var s0 = skf.shapes[si2];\n'
        '          var s1 = ekf.shapes[si2];\n'
        '          if (s0.outline.length === s1.outline.length) {\n'
        '            var pts = [];\n'
        '            for (var ei = 0; ei < s0.outline.length; ei++) {\n'
        '              var e0 = s0.outline[ei];\n'
        '              var e1 = s1.outline[ei];\n'
        '              pts.push([fxFmt(fxLerp(e0[0], e1[0], t)), fxFmt(fxLerp(e0[1], e1[1], t)),\n'
        '                fxFmt(fxLerp(e0[2], e1[2], t)), fxFmt(fxLerp(e0[3], e1[3], t))]);\n'
        '            }\n'
        '            out.push({ layer: layer.name, type: "shape", outline: pts });\n'
        '          } else {\n'
        '            out.push(fxShape(layer.name, s0.outline));\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '      continue;\n'
        '    }\n'
        '    var held = null;\n'
        '    for (var ki2 = 0; ki2 < layer.keyframes.length; ki2++) {\n'
        '      if (layer.keyframes[ki2].index <= idx0) { held = layer.keyframes[ki2]; }\n'
        '    }\n'
        '    if (held !== null) {\n'
        '      for (var pi2 = 0; pi2 < held.placements.length; pi2++) {\n'
        '        out.push(fxInstance(layer.name, held.placements[pi2]));\n'
        '      }\n'
        '      for (var shi = 0; shi < held.shapes.length; shi++) {\n'
        '        out.push(fxShape(layer.name, held.shapes[shi].outline));\n'
        '      }\n'
        '    }\n'
        '  }\n'
        '  return out;\n'
        '}\n'
        'function fxRenderFrame(n) {\n'
        '  var data = JSON.parse(document.getElementById("tween-data").textContent);\n'
        '  var items = fxSnapshot(data, n);\n'
        '  var canvas = document.getElementById("tween-canvas");\n'
        '  var ctx = canvas.getContext("2d");\n'
        '  ctx.setTransform(1, 0, 0, 1, 0, 0);\n'
        '  ctx.clearRect(0, 0, canvas.width, canvas.height);\n'
        '  for (var i = 0; i < items.length; i++) {\n'
        '    var it = items[i];\n'
        '    if (it.type === "instance") {\n'
        '      ctx.setTransform(parseFloat(it.ma), parseFloat(it.mb), parseFloat(it.mc),\n'
        '        parseFloat(it.md), parseFloat(it.mtx), parseFloat(it.mty));\n'
        '      ctx.fillStyle = "rgba(0, 0, 0, " + fxFmt(parseFloat(it.alpha) / 255) + ")";\n'
        '      ctx.fillRect(0, 0, 20, 20);\n'
        '    } else if (it.outline.length > 0) {\n'
        '      ctx.setTransform(1, 0, 0, 1, 0, 0);\n'
        '      ctx.beginPath();\n'
        '      ctx.moveTo(parseFloat(it.outline[0][0]), parseFloat(it.outline[0][1]));\n'
        '      for (var j = 0; j < it.outline.length; j++) {\n'
        '        ctx.quadraticCurveTo(parseFloat(it.outline[j][0]), parseFloat(it.outline[j][1]),\n'
        '          parseFloat(it.outline[j][2]), parseFloat(it.outline[j][3]));\n'
        '      }\n'
        '      ctx.closePath();\n'
        '      ctx.fill();\n'
        '    }\n'
        '  }\n'
        '  ctx.setTransform(1, 0, 0, 1, 0, 0);\n'
        '}\n'
        'function renderFrame(n) {\n'
        '  fxRenderFrame(n);\n'
        '}\n'
        '</script>\n'
        '</div>\n'
        '<div id="panels">\n'
        '<div class="options">\n'
        '</div>\n'
        '<div class="mixer">\n'
        '<span class="mixer-title">Color Mixer</span>\n'
        '<select class="mixer-mode">\n'
        '<option selected="selected">Solid</option>\n'
        '</select>\n'
        '<span class="well" data-well="fill"></span>\n'
        '<span class="well" data-well="stroke"></span>\n'
        '<label class="mixer-channel"><span>R</span><input class="mixer-channel-input" data-channel="r" value="120"></label>\n'
        '<label class="mixer-channel"><span>G</span><input class="mixer-channel-input" data-channel="g" value="136"></label>\n'
        '<label class="mixer-channel"><span>B</span><input class="mixer-channel-input" data-channel="b" value="168"></label>\n'
        '<label class="mixer-alpha"><span>Alpha %</span><input class="mixer-alpha-input" value="100"></label>\n'
        '<span class="mixer-hex" data-hex="#7888a8">#7888a8</span>\n'
        '</div>\n'
        '<div class="swatches">\n'
        '<span class="swatches-title">Color Swatches</span>\n'
        '<span class="swatch" data-row="0" data-col="0" style="background: #000000;"></span>\n'
        '<span class="swatch" data-row="0" data-col="1" style="background: #240099;"></span>\n'
        '<span class="swatch" data-row="0" data-col="2" style="background: #480000;"></span>\n'
        '<span class="swatch" data-row="0" data-col="3" style="background: #6c0099;"></span>\n'
        '<span class="swatch" data-row="0" data-col="4" style="background: #900000;"></span>\n'
        '<span class="swatch" data-row="0" data-col="5" style="background: #b40099;"></span>\n'
        '<span class="swatch" data-row="0" data-col="6" style="background: #d80000;"></span>\n'
        '<span class="swatch" data-row="0" data-col="7" style="background: #fc0099;"></span>\n'
        '<span class="swatch" data-row="1" data-col="0" style="background: #0033ff;"></span>\n'
        '<span class="swatch" data-row="1" data-col="1" style="background: #243366;"></span>\n'
        '<span class="swatch" data-row="1" data-col="2" style="background: #4833ff;"></span>\n'
        '<span class="swatch" data-row="1" data-col="3" style="background: #6c3366;"></span>\n'
        '<span class="swatch" data-row="1" data-col="4" style="background: #9033ff;"></span>\n'
        '<span class="swatch" data-row="1" data-col="5" style="background: #b43366;"></span>\n'
        '<span class="swatch" data-row="1" data-col="6" style="background: #d833ff;"></span>\n'
        '<span class="swatch" data-row="1" data-col="7" style="background: #fc3366;"></span>\n'
        '<span class="swatch" data-row="2" data-col="0" style="background: #0066cc;"></span>\n'
        '<span class="swatch" data-row="2" data-col="1" style="background: #246633;"></span>\n'
        '<span class="swatch" data-row="2" data-col="2" style="background: #4866cc;"></span>\n'
        '<span class="swatch" data-row="2" data-col="3" style="background: #6c6633;"></span>\n'
        '<span class="swatch" data-row="2" data-col="4" style="background: #9066cc;"></span>\n'
        '<span class="swatch" data-row="2" data-col="5" style="background: #b46633;"></span>\n'
        '<span class="swatch" data-row="2" data-col="6" style="background: #d866cc;"></span>\n'
        '<span class="swatch" data-row="2" data-col="7" style="background: #fc6633;"></span>\n'
        '<span class="swatch" data-row="3" data-col="0" style="background: #009999;"></span>\n'
        '<span class="swatch" data-row="3" data-col="1" style="background: #249900;"></span>\n'
        '<span class="swatch" data-row="3" data-col="2" style="background: #489999;"></span>\n'
        '<span class="swatch" data-row="3" data-col="3" style="background: #6c9900;"></span>\n'
        '<span class="swatch" data-row="3" data-col="4" style="background: #909999;"></span>\n'
        '<span class="swatch" data-row="3" data-col="5" style="background: #b49900;"></span>\n'
        '<span class="swatch" data-row="3" data-col="6" style="background: #d89999;"></span>\n'
        '<span class="swatch" data-row="3" data-col="7" style="background: #fc9900;"></span>\n'
        '<span class="swatch" data-row="4" data-col="0" style="background: #00cc66;"></span>\n'
        '<span class="swatch" data-row="4" data-col="1" style="background: #24ccff;"></span>\n'
        '<span class="swatch" data-row="4" data-col="2" style="background: #48cc66;"></span>\n'
        '<span class="swatch" data-row="4" data-col="3" style="background: #6cccff;"></span>\n'
        '<span class="swatch" data-row="4" data-col="4" style="background: #90cc66;"></span>\n'
        '<span class="swatch" data-row="4" data-col="5" style="background: #b4ccff;"></span>\n'
        '<span class="swatch" data-row="4" data-col="6" style="background: #d8cc66;"></span>\n'
        '<span class="swatch" data-row="4" data-col="7" style="background: #fcccff;"></span>\n'
        '<span class="swatch" data-row="5" data-col="0" style="background: #00ff33;"></span>\n'
        '<span class="swatch" data-row="5" data-col="1" style="background: #24ffcc;"></span>\n'
        '<span class="swatch" data-row="5" data-col="2" style="background: #48ff33;"></span>\n'
        '<span class="swatch" data-row="5" data-col="3" style="background: #6cffcc;"></span>\n'
        '<span class="swatch" data-row="5" data-col="4" style="background: #90ff33;"></span>\n'
        '<span class="swatch" data-row="5" data-col="5" style="background: #b4ffcc;"></span>\n'
        '<span class="swatch" data-row="5" data-col="6" style="background: #d8ff33;"></span>\n'
        '<span class="swatch" data-row="5" data-col="7" style="background: #fcffcc;"></span>\n'
        '</div>\n'
        '</div>\n'
        '<div id="props">\n'
        '<div class="file-actions"><button id="doc-save">save</button><button id="doc-load">open</button><button id="svg-export">export svg</button></div>\n'
        '<label class="prop" data-kind="number"><span>stage-width</span><input data-field="stage-width" data-kind="number" value="550"></label>\n'
        '<label class="prop" data-kind="number"><span>stage-height</span><input data-field="stage-height" data-kind="number" value="400"></label>\n'
        '<label class="prop" data-kind="number"><span>frame-rate</span><input data-field="frame-rate" data-kind="number" value="12"></label>\n'
        '<label class="prop" data-kind="color"><span>background</span><input data-field="background" data-kind="color" value="#ffffff"></label>\n'
        '<script id="commit-data" type="application/json">{"fields":[{"committed":"550","field":"stage-width","kind":"number"},{"committed":"400","field":"stage-height","kind":"number"},{"committed":"12","field":"frame-rate","kind":"number"},{"committed":"#ffffff","field":"background","kind":"color"}]}</script>\n'
        '<script id="commit-rules">\n'
        'function fxNumFmt(v) {\n'
        '  var s = v.toFixed(2);\n'
        '  while (s.length > 0 && s.charAt(s.length - 1) === "0") { s = s.slice(0, -1); }\n'
        '  if (s.charAt(s.length - 1) === ".") { s = s.slice(0, -1); }\n'
        '  if (s === "" || s === "-" || s === "-0") { s = "0"; }\n'
        '  return s;\n'
        '}\n'
        'function fxCanonical(kind, text) {\n'
        '  text = String(text);\n'
        '  if (kind === "number") {\n'
        '    var v = parseFloat(text);\n'
        '    if (isNaN(v) || v === Infinity || v === -Infinity) { return null; }\n'
        '    return fxNumFmt(v);\n'
        '  }\n'
        '  if (kind === "color") {\n'
        '    if (!/^#[0-9a-fA-F]{6}$/.test(text)) { return null; }\n'
        '    return text.toLowerCase();\n'
        '  }\n'
        '  return null;\n'
        '}\n'
        'function fxCommit(data, field, value, key) {\n'
        '  for (var i = 0; i < data.fields.length; i++) {\n'
        '    var f = data.fields[i];\n'
        '    if (f.field !== field) { continue; }\n'
        '    if (key === "focus-out" && String(value) === f.committed) {\n'
        '      return ["noop", field, String(value)];\n'
        '    }\n'
        '    var c = fxCanonical(f.kind, value);\n'
        '    if (c === null) { return ["noop", field, String(value)]; }\n'
        '    f.committed = c;\n'
        '    return ["commit", field, c];\n'
        '  }\n'
        '  return ["noop", field, String(value)];\n'
        '}\n'
        'function fxRevert(data, field) {\n'
        '  for (var i = 0; i < data.fields.length; i++) {\n'
        '    var f = data.fields[i];\n'
        '    if (f.field === field) { return ["revert", field, f.committed]; }\n'
        '  }\n'
        '  return ["revert", field, ""];\n'
        '}\n'
        '</script>\n'
        '<script id="panel-wiring">(function () {  if (window.fxPanelWired) { return; }  window.fxPanelWired = true;  var activeWell = "fill";  var DOC_PATH = "flashx_document.json";  function send(cmd, args) {    if (window.sendCommand) { window.sendCommand(cmd, args); }  }  function num(el) {    var v = parseFloat(el.value);    return isNaN(v) ? null : v;  }  function committedText(field) {    var dataEl = document.getElementById("commit-data");    if (!dataEl) { return ""; }    try {      var data = JSON.parse(dataEl.textContent);      for (var i = 0; i < data.fields.length; i++) {        if (data.fields[i].field === field) { return data.fields[i].committed; }      }    } catch (e) {}    return "";  }  function wireProps() {    var inputs = document.querySelectorAll(\'#props input[data-field]\');    for (var i = 0; i < inputs.length; i++) {      (function (input) {        var field = input.getAttribute("data-field");        input.addEventListener("keydown", function (evt) {          if (evt.key === "Enter") {            send("prop_commit", { field: field, value: input.value, key: "enter" });          } else if (evt.key === "Escape") {            input.value = committedText(field);          }        });        input.addEventListener("focusout", function () {          if (String(input.value) !== committedText(field)) {            send("prop_commit", { field: field, value: input.value, key: "focus-out" });          }        });      })(inputs[i]);    }  }  function sendMixerRgb() {    var r = document.querySelector(\'.mixer-channel-input[data-channel="r"]\');    var g = document.querySelector(\'.mixer-channel-input[data-channel="g"]\');    var b = document.querySelector(\'.mixer-channel-input[data-channel="b"]\');    if (!r || !g || !b) { return; }    send("mixer_set_rgb", { r: num(r), g: num(g), b: num(b) });  }  function wireMixer() {    var channels = document.querySelectorAll(".mixer-channel-input");    for (var i = 0; i < channels.length; i++) {      channels[i].addEventListener("change", sendMixerRgb);    }    var alpha = document.querySelector(".mixer-alpha-input");    if (alpha) {      alpha.addEventListener("change", function () {        send("mixer_set_alpha", { alpha: num(alpha) });      });    }    var wells = document.querySelectorAll(".well");    for (var w = 0; w < wells.length; w++) {      (function (well) {        well.addEventListener("click", function () {          activeWell = well.getAttribute("data-well") || "fill";          send("well_select", { well: activeWell });        });      })(wells[w]);    }    var swatches = document.querySelectorAll(".swatch");    for (var s = 0; s < swatches.length; s++) {      (function (sw) {        sw.addEventListener("click", function () {          send("swatch_pick", {            row: parseInt(sw.getAttribute("data-row"), 10),            col: parseInt(sw.getAttribute("data-col"), 10),            well: activeWell          });        });      })(swatches[s]);    }  }  function wireFileActions() {    var save = document.getElementById("doc-save");    if (save) {      save.addEventListener("click", function () {        send("doc_save", { path: DOC_PATH });      });    }    var load = document.getElementById("doc-load");    if (load) {      load.addEventListener("click", function () {        send("doc_load", { path: DOC_PATH });      });    }    var svg = document.getElementById("svg-export");    if (svg) {      svg.addEventListener("click", function () {        send("export_svg", { path: DOC_PATH.replace(/\\.json$/, ".svg") });      });    }  }  function wire() {    wireProps();    wireMixer();    wireFileActions();  }  if (document.readyState === "loading") {    document.addEventListener("DOMContentLoaded", wire);  } else {    wire();  }})();</script>\n'
        '<button id="serialize-doc">serialize</button>\n'
        '<script id="document-data" type="application/json">{\n'
        '  "document": {\n'
        '    "background_color": {\n'
        '      "a": 255,\n'
        '      "b": 255,\n'
        '      "g": 255,\n'
        '      "r": 255\n'
        '    },\n'
        '    "frame_rate": 12,\n'
        '    "scene": {\n'
        '      "layers": [],\n'
        '      "library": {}\n'
        '    },\n'
        '    "stage_height": 400,\n'
        '    "stage_width": 550\n'
        '  },\n'
        '  "format": "flashx-json",\n'
        '  "version": 1\n'
        '}\n'
        '</script>\n'
        '<script id="document-io">\n'
        'function fxSerialize() {\n'
        '  return document.getElementById("document-data").textContent;\n'
        '}\n'
        'function fxLoad(text) {\n'
        '  var obj = JSON.parse(text);\n'
        '  if (obj.format !== "flashx-json") {\n'
        '    throw new Error("unknown format: " + String(obj.format));\n'
        '  }\n'
        '  if (obj.version !== 1) {\n'
        '    throw new Error("unsupported version: " + String(obj.version));\n'
        '  }\n'
        '  return obj.document;\n'
        '}\n'
        '</script>\n'
        '<script id="bridge-client">\n'
        '(function () {\n'
        '  var fxSendSeq = 0;\n'
        '  function sendCommand(cmd, args) {\n'
        '    fxSendSeq = fxSendSeq + 1;\n'
        '    var payload = JSON.stringify({cmd: cmd, args: args || {}, seq: fxSendSeq});\n'
        '    if (window.webkit && window.webkit.messageHandlers\n'
        '        && window.webkit.messageHandlers.flashx) {\n'
        '      window.webkit.messageHandlers.flashx.postMessage(payload);\n'
        '      return null;\n'
        '    }\n'
        '    console.log("no bridge handler: " + payload);\n'
        '    return null;\n'
        '  }\n'
        '  window.sendCommand = sendCommand;\n'
        '})();\n'
        '</script>\n'
        '<script id="stage-wiring">(function () {  if (window.fxStageWired) { return; }  window.fxStageWired = true;  var DRAW_TOOLS = { rectangle: true, oval: true, line: true, pencil: true, brush: true };  var CLICK_SLOP = 2.0;  var dragTool = null;  var marquee = null;  function send(cmd, args) {    if (window.sendCommand) { window.sendCommand(cmd, args); }  }  function activeTool() {    var el = document.querySelector("#tools .tool.active");    return el ? el.getAttribute("data-tool") : "selection";  }  function stagePoint(evt) {    var rect = document.getElementById("stage").getBoundingClientRect();    return { x: evt.clientX - rect.left, y: evt.clientY - rect.top };  }  function finishGesture(evt) {    if (dragTool !== null) {      var p = stagePoint(evt);      send("tool_drag_end", { x: p.x, y: p.y });      dragTool = null;      return;    }    if (marquee !== null) {      var q = stagePoint(evt);      if (Math.abs(q.x - marquee.x) < CLICK_SLOP          && Math.abs(q.y - marquee.y) < CLICK_SLOP) {        send("select_click", { x: marquee.x, y: marquee.y, shift: !!(marquee.shift) });      } else {        send("select_marquee", { x0: marquee.x, y0: marquee.y, x1: q.x, y1: q.y });      }      marquee = null;    }  }  function wire() {    var stage = document.getElementById("stage");    if (!stage) { return; }    stage.addEventListener("pointerdown", function (evt) {      var p = stagePoint(evt);      if (DRAW_TOOLS[activeTool()]) {        dragTool = activeTool();        send("tool_drag_begin", { x: p.x, y: p.y });      } else {        marquee = { x: p.x, y: p.y, shift: !!(evt.shiftKey) };      }    });    stage.addEventListener("pointermove", function (evt) {      if (dragTool === null) { return; }      var p = stagePoint(evt);      send("tool_drag_update", { x: p.x, y: p.y });    });    stage.addEventListener("pointerup", finishGesture);    stage.addEventListener("pointerleave", finishGesture);    var toolBtns = document.querySelectorAll("#tools button.tool");    for (var ti = 0; ti < toolBtns.length; ti++) {      (function (btn) {        btn.addEventListener("click", function () {          send("tool_select", { name: btn.getAttribute("data-tool") });        });      })(toolBtns[ti]);    }    document.addEventListener("keydown", function (evt) {      var tgt = evt.target;      var tag = tgt && tgt.tagName ? tgt.tagName.toUpperCase() : "";      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA"          || (tgt && tgt.isContentEditable)) { return; }      if (evt.key === "Delete") {        send("key_delete", {});      } else if (evt.key === "Escape") {        send("key_escape", {});      }    });  }  if (document.readyState === "loading") {    document.addEventListener("DOMContentLoaded", wire);  } else {    wire();  }})();</script>\n'
        '<script id="timeline-wiring">(function () {  if (window.fxTimelineWired) { return; }  window.fxTimelineWired = true;  var playTimer = null;  var playFrame = 0;  var scrubbing = false;  var playheadLayer = 0;  function send(cmd, args) {    if (window.webkit && window.webkit.messageHandlers        && window.webkit.messageHandlers.flashx && window.sendCommand) {      window.sendCommand(cmd, args);    }  }  function layerIndexOf(row) {    var idx = row.getAttribute("data-layer-index");    return idx === null ? null : parseInt(idx, 10);  }  function docDuration() {    var bar = document.getElementById("timeline-bar");    var n = bar ? parseInt(bar.getAttribute("data-duration"), 10) : 0;    return isNaN(n) ? 0 : n;  }  function playheadFrame() {    var ph = document.getElementById("playhead");    var n = ph ? parseInt(ph.getAttribute("data-frame"), 10) : 1;    return isNaN(n) || n < 1 ? 1 : n;  }  function setPlayhead(frame) {    var ph = document.getElementById("playhead");    if (ph) { ph.setAttribute("data-frame", String(frame)); }  }  function scrub(frame) {    setPlayhead(frame);    send("tl_scrub", { frame: frame });  }  function stopPlayback() {    if (playTimer !== null) { clearInterval(playTimer); playTimer = null; }    playFrame = 0;  }  function startPlayback() {    stopPlayback();    var n = docDuration();    if (n < 1) { return; }    playFrame = 0;    playTimer = setInterval(function () {      playFrame = playFrame + 1;      if (playFrame > n) { playFrame = 1; }      scrub(playFrame);    }, 250);  }  function frameCell(target) {    var cell = target && target.closest ? target.closest(".cell") : null;    if (!cell || !cell.hasAttribute("data-frame")) { return null; }    var tl = document.getElementById("timeline");    if (!tl || !tl.contains(cell)) { return null; }    return cell;  }  function beginRename(nameEl) {    if (nameEl.querySelector("input")) { return; }    var row = nameEl.closest(".layer-row");    if (!row) { return; }    var idx = layerIndexOf(row);    if (idx === null) { return; }    var current = nameEl.textContent;    var input = document.createElement("input");    input.setAttribute("value", current);    var done = false;    function finish(value) {      if (done) { return; }      done = true;      nameEl.textContent = value !== null ? value : current;      if (value !== null) { send("tl_rename_layer", { layer: idx, name: value }); }    }    input.addEventListener("keydown", function (evt) {      if (evt.key === "Enter") { evt.preventDefault(); finish(input.value !== "" ? input.value : null); }      else if (evt.key === "Escape") { evt.preventDefault(); finish(null); }    });    input.addEventListener("blur", function () {      finish(input.value !== "" && input.value !== current ? input.value : null);    });    nameEl.textContent = "";    nameEl.appendChild(input);    input.focus();  }  function wire() {    var tl = document.getElementById("timeline");    if (!tl) { return; }    tl.addEventListener("click", function (evt) {      var t = evt.target;      var eye = t.closest ? t.closest(".layer-eye") : null;      if (eye) {        var row = eye.closest(".layer-row");        var idx = row ? layerIndexOf(row) : null;        if (idx !== null) {          send("tl_set_visible", { layer: idx, visible: eye.getAttribute("data-visible") === "off" });        }        return;      }      var lock = t.closest ? t.closest(".layer-lock") : null;      if (lock) {        var row2 = lock.closest(".layer-row");        var idx2 = row2 ? layerIndexOf(row2) : null;        if (idx2 !== null) {          send("tl_set_locked", { layer: idx2, locked: lock.getAttribute("data-locked") === "off" });        }        return;      }      var del = t.closest ? t.closest(".layer-del") : null;      if (del) {        var row3 = del.closest(".layer-row");        var idx3 = row3 ? layerIndexOf(row3) : null;        if (idx3 !== null) { send("tl_delete_layer", { layer: idx3 }); }        return;      }    });    tl.addEventListener("dblclick", function (evt) {      var nameEl = evt.target.closest ? evt.target.closest(".layer-name") : null;      if (nameEl) { beginRename(nameEl); }    });    tl.addEventListener("pointerdown", function (evt) {      var cell = frameCell(evt.target);      if (cell) {        var row4 = cell.closest(".layer-row");        var idx4 = row4 ? layerIndexOf(row4) : null;        if (idx4 !== null) {          scrubbing = true;          playheadLayer = idx4;          scrub(parseInt(cell.getAttribute("data-frame"), 10));        }        return;      }      if (evt.target && evt.target.id === "playhead") {        scrubbing = true;        scrub(playheadFrame());      }    });    tl.addEventListener("pointermove", function (evt) {      if (!scrubbing) { return; }      var cell2 = frameCell(evt.target);      if (cell2) { scrub(parseInt(cell2.getAttribute("data-frame"), 10)); }    });    tl.addEventListener("pointerup", function () { scrubbing = false; });    tl.addEventListener("pointerleave", function () { scrubbing = false; });    document.addEventListener("keydown", function (evt) {      var tgt = evt.target;      var tag = tgt && tgt.tagName ? tgt.tagName.toUpperCase() : "";      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA"          || (tgt && tgt.isContentEditable)) { return; }      if (evt.key === "F5") {        evt.preventDefault();        send("tl_insert_frame", { layer: playheadLayer, frame: playheadFrame() });      } else if (evt.key === "F6") {        evt.preventDefault();        send("tl_insert_keyframe", { layer: playheadLayer, frame: playheadFrame() });      } else if (evt.key === "F7") {        evt.preventDefault();        send("tl_insert_blank_keyframe", { layer: playheadLayer, frame: playheadFrame() });      }    });    var play = document.getElementById("play-doc");    if (play) { play.addEventListener("click", startPlayback); }    var stop = document.getElementById("stop-doc");    if (stop) { stop.addEventListener("click", stopPlayback); }    var add = document.getElementById("tl-add-layer");    if (add) { add.addEventListener("click", function () { send("tl_add_layer", {}); }); }  }  if (document.readyState === "loading") {    document.addEventListener("DOMContentLoaded", wire);  } else {    wire();  }})();</script>\n'
        '</div>\n'
        '</body>\n'
        '</html>\n'
    )

    _TAIL_TRI = (
        '"></iframe>\n'
        '<canvas id="selection-overlay" width="200" height="100"></canvas>\n'
        '<script id="selection-data" type="application/json">{"handles":[],"instances":[{"bbox":["110","30","190","100"],"depth":1,"layer":0}],"selection":null}</script>\n'
        '<canvas id="tween-canvas" width="200" height="100"></canvas>\n'
        '<script id="tween-data" type="application/json">{"layers":[{"keyframes":[],"name":"bottom","spans":[],"visible":true}]}</script>\n'
        '<script id="tween-runner">\n'
        'function fxEase(t, kind) {\n'
        '  if (t < 0) { t = 0; }\n'
        '  if (t > 1) { t = 1; }\n'
        '  if (kind === "ease_in") { return t * t; }\n'
        '  if (kind === "ease_out") { return t * (2 - t); }\n'
        '  return t;\n'
        '}\n'
        'function fxLerp(a, b, t) {\n'
        '  return a + (b - a) * t;\n'
        '}\n'
        'function fxFmt(v) {\n'
        '  var s = v.toFixed(2);\n'
        '  while (s.length > 0 && s.charAt(s.length - 1) === "0") { s = s.slice(0, -1); }\n'
        '  if (s.charAt(s.length - 1) === ".") { s = s.slice(0, -1); }\n'
        '  if (s === "" || s === "-" || s === "-0") { s = "0"; }\n'
        '  return s;\n'
        '}\n'
        'function fxPt(p) {\n'
        '  return [fxFmt(p[0]), fxFmt(p[1]), fxFmt(p[2]), fxFmt(p[3])];\n'
        '}\n'
        'function fxInstance(layerName, p) {\n'
        '  return { layer: layerName, type: "instance", depth: p.depth, symbol: p.symbol_name,\n'
        '    ma: fxFmt(p.ma), mb: fxFmt(p.mb), mc: fxFmt(p.mc), md: fxFmt(p.md),\n'
        '    mtx: fxFmt(p.mtx), mty: fxFmt(p.mty), alpha: fxFmt(p.alpha) };\n'
        '}\n'
        'function fxShape(layerName, pts) {\n'
        '  return { layer: layerName, type: "shape", outline: pts.map(fxPt) };\n'
        '}\n'
        'function fxSnapshot(data, n) {\n'
        '  var idx0 = n - 1;\n'
        '  var out = [];\n'
        '  for (var li = 0; li < data.layers.length; li++) {\n'
        '    var layer = data.layers[li];\n'
        '    if (!layer.visible) { continue; }\n'
        '    var span = null;\n'
        '    for (var si = 0; si < layer.spans.length; si++) {\n'
        '      var s = layer.spans[si];\n'
        '      if (s.start_index <= idx0 && idx0 < s.end_index) { span = s; }\n'
        '    }\n'
        '    if (span !== null) {\n'
        '      var skf = null;\n'
        '      var ekf = null;\n'
        '      for (var ki = 0; ki < layer.keyframes.length; ki++) {\n'
        '        var k = layer.keyframes[ki];\n'
        '        if (k.index === span.start_index) { skf = k; }\n'
        '        if (k.index === span.end_index) { ekf = k; }\n'
        '      }\n'
        '      var t = fxEase((idx0 - span.start_index) / (span.end_index - span.start_index), span.easing);\n'
        '      if (span.kind === "motion") {\n'
        '        for (var pi = 0; pi < skf.placements.length; pi++) {\n'
        '          var p0 = skf.placements[pi];\n'
        '          for (var qi = 0; qi < ekf.placements.length; qi++) {\n'
        '            var p1 = ekf.placements[qi];\n'
        '            if (p1.depth === p0.depth) {\n'
        '              out.push({ layer: layer.name, type: "instance", depth: p0.depth,\n'
        '                symbol: p0.symbol_name, ma: fxFmt(fxLerp(p0.ma, p1.ma, t)),\n'
        '                mb: fxFmt(fxLerp(p0.mb, p1.mb, t)), mc: fxFmt(fxLerp(p0.mc, p1.mc, t)),\n'
        '                md: fxFmt(fxLerp(p0.md, p1.md, t)), mtx: fxFmt(fxLerp(p0.mtx, p1.mtx, t)),\n'
        '                mty: fxFmt(fxLerp(p0.mty, p1.mty, t)), alpha: fxFmt(fxLerp(p0.alpha, p1.alpha, t)) });\n'
        '            }\n'
        '          }\n'
        '        }\n'
        '      } else {\n'
        '        var count = Math.min(skf.shapes.length, ekf.shapes.length);\n'
        '        for (var si2 = 0; si2 < count; si2++) {\n'
        '          var s0 = skf.shapes[si2];\n'
        '          var s1 = ekf.shapes[si2];\n'
        '          if (s0.outline.length === s1.outline.length) {\n'
        '            var pts = [];\n'
        '            for (var ei = 0; ei < s0.outline.length; ei++) {\n'
        '              var e0 = s0.outline[ei];\n'
        '              var e1 = s1.outline[ei];\n'
        '              pts.push([fxFmt(fxLerp(e0[0], e1[0], t)), fxFmt(fxLerp(e0[1], e1[1], t)),\n'
        '                fxFmt(fxLerp(e0[2], e1[2], t)), fxFmt(fxLerp(e0[3], e1[3], t))]);\n'
        '            }\n'
        '            out.push({ layer: layer.name, type: "shape", outline: pts });\n'
        '          } else {\n'
        '            out.push(fxShape(layer.name, s0.outline));\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '      continue;\n'
        '    }\n'
        '    var held = null;\n'
        '    for (var ki2 = 0; ki2 < layer.keyframes.length; ki2++) {\n'
        '      if (layer.keyframes[ki2].index <= idx0) { held = layer.keyframes[ki2]; }\n'
        '    }\n'
        '    if (held !== null) {\n'
        '      for (var pi2 = 0; pi2 < held.placements.length; pi2++) {\n'
        '        out.push(fxInstance(layer.name, held.placements[pi2]));\n'
        '      }\n'
        '      for (var shi = 0; shi < held.shapes.length; shi++) {\n'
        '        out.push(fxShape(layer.name, held.shapes[shi].outline));\n'
        '      }\n'
        '    }\n'
        '  }\n'
        '  return out;\n'
        '}\n'
        'function fxRenderFrame(n) {\n'
        '  var data = JSON.parse(document.getElementById("tween-data").textContent);\n'
        '  var items = fxSnapshot(data, n);\n'
        '  var canvas = document.getElementById("tween-canvas");\n'
        '  var ctx = canvas.getContext("2d");\n'
        '  ctx.setTransform(1, 0, 0, 1, 0, 0);\n'
        '  ctx.clearRect(0, 0, canvas.width, canvas.height);\n'
        '  for (var i = 0; i < items.length; i++) {\n'
        '    var it = items[i];\n'
        '    if (it.type === "instance") {\n'
        '      ctx.setTransform(parseFloat(it.ma), parseFloat(it.mb), parseFloat(it.mc),\n'
        '        parseFloat(it.md), parseFloat(it.mtx), parseFloat(it.mty));\n'
        '      ctx.fillStyle = "rgba(0, 0, 0, " + fxFmt(parseFloat(it.alpha) / 255) + ")";\n'
        '      ctx.fillRect(0, 0, 20, 20);\n'
        '    } else if (it.outline.length > 0) {\n'
        '      ctx.setTransform(1, 0, 0, 1, 0, 0);\n'
        '      ctx.beginPath();\n'
        '      ctx.moveTo(parseFloat(it.outline[0][0]), parseFloat(it.outline[0][1]));\n'
        '      for (var j = 0; j < it.outline.length; j++) {\n'
        '        ctx.quadraticCurveTo(parseFloat(it.outline[j][0]), parseFloat(it.outline[j][1]),\n'
        '          parseFloat(it.outline[j][2]), parseFloat(it.outline[j][3]));\n'
        '      }\n'
        '      ctx.closePath();\n'
        '      ctx.fill();\n'
        '    }\n'
        '  }\n'
        '  ctx.setTransform(1, 0, 0, 1, 0, 0);\n'
        '}\n'
        'function renderFrame(n) {\n'
        '  fxRenderFrame(n);\n'
        '}\n'
        '</script>\n'
        '</div>\n'
        '<div id="panels">\n'
        '<div class="options">\n'
        '</div>\n'
        '<div class="mixer">\n'
        '<span class="mixer-title">Color Mixer</span>\n'
        '<select class="mixer-mode">\n'
        '<option selected="selected">Solid</option>\n'
        '</select>\n'
        '<span class="well" data-well="fill"></span>\n'
        '<span class="well" data-well="stroke"></span>\n'
        '<label class="mixer-channel"><span>R</span><input class="mixer-channel-input" data-channel="r" value="120"></label>\n'
        '<label class="mixer-channel"><span>G</span><input class="mixer-channel-input" data-channel="g" value="136"></label>\n'
        '<label class="mixer-channel"><span>B</span><input class="mixer-channel-input" data-channel="b" value="168"></label>\n'
        '<label class="mixer-alpha"><span>Alpha %</span><input class="mixer-alpha-input" value="100"></label>\n'
        '<span class="mixer-hex" data-hex="#7888a8">#7888a8</span>\n'
        '</div>\n'
        '<div class="swatches">\n'
        '<span class="swatches-title">Color Swatches</span>\n'
        '<span class="swatch" data-row="0" data-col="0" style="background: #000000;"></span>\n'
        '<span class="swatch" data-row="0" data-col="1" style="background: #240099;"></span>\n'
        '<span class="swatch" data-row="0" data-col="2" style="background: #480000;"></span>\n'
        '<span class="swatch" data-row="0" data-col="3" style="background: #6c0099;"></span>\n'
        '<span class="swatch" data-row="0" data-col="4" style="background: #900000;"></span>\n'
        '<span class="swatch" data-row="0" data-col="5" style="background: #b40099;"></span>\n'
        '<span class="swatch" data-row="0" data-col="6" style="background: #d80000;"></span>\n'
        '<span class="swatch" data-row="0" data-col="7" style="background: #fc0099;"></span>\n'
        '<span class="swatch" data-row="1" data-col="0" style="background: #0033ff;"></span>\n'
        '<span class="swatch" data-row="1" data-col="1" style="background: #243366;"></span>\n'
        '<span class="swatch" data-row="1" data-col="2" style="background: #4833ff;"></span>\n'
        '<span class="swatch" data-row="1" data-col="3" style="background: #6c3366;"></span>\n'
        '<span class="swatch" data-row="1" data-col="4" style="background: #9033ff;"></span>\n'
        '<span class="swatch" data-row="1" data-col="5" style="background: #b43366;"></span>\n'
        '<span class="swatch" data-row="1" data-col="6" style="background: #d833ff;"></span>\n'
        '<span class="swatch" data-row="1" data-col="7" style="background: #fc3366;"></span>\n'
        '<span class="swatch" data-row="2" data-col="0" style="background: #0066cc;"></span>\n'
        '<span class="swatch" data-row="2" data-col="1" style="background: #246633;"></span>\n'
        '<span class="swatch" data-row="2" data-col="2" style="background: #4866cc;"></span>\n'
        '<span class="swatch" data-row="2" data-col="3" style="background: #6c6633;"></span>\n'
        '<span class="swatch" data-row="2" data-col="4" style="background: #9066cc;"></span>\n'
        '<span class="swatch" data-row="2" data-col="5" style="background: #b46633;"></span>\n'
        '<span class="swatch" data-row="2" data-col="6" style="background: #d866cc;"></span>\n'
        '<span class="swatch" data-row="2" data-col="7" style="background: #fc6633;"></span>\n'
        '<span class="swatch" data-row="3" data-col="0" style="background: #009999;"></span>\n'
        '<span class="swatch" data-row="3" data-col="1" style="background: #249900;"></span>\n'
        '<span class="swatch" data-row="3" data-col="2" style="background: #489999;"></span>\n'
        '<span class="swatch" data-row="3" data-col="3" style="background: #6c9900;"></span>\n'
        '<span class="swatch" data-row="3" data-col="4" style="background: #909999;"></span>\n'
        '<span class="swatch" data-row="3" data-col="5" style="background: #b49900;"></span>\n'
        '<span class="swatch" data-row="3" data-col="6" style="background: #d89999;"></span>\n'
        '<span class="swatch" data-row="3" data-col="7" style="background: #fc9900;"></span>\n'
        '<span class="swatch" data-row="4" data-col="0" style="background: #00cc66;"></span>\n'
        '<span class="swatch" data-row="4" data-col="1" style="background: #24ccff;"></span>\n'
        '<span class="swatch" data-row="4" data-col="2" style="background: #48cc66;"></span>\n'
        '<span class="swatch" data-row="4" data-col="3" style="background: #6cccff;"></span>\n'
        '<span class="swatch" data-row="4" data-col="4" style="background: #90cc66;"></span>\n'
        '<span class="swatch" data-row="4" data-col="5" style="background: #b4ccff;"></span>\n'
        '<span class="swatch" data-row="4" data-col="6" style="background: #d8cc66;"></span>\n'
        '<span class="swatch" data-row="4" data-col="7" style="background: #fcccff;"></span>\n'
        '<span class="swatch" data-row="5" data-col="0" style="background: #00ff33;"></span>\n'
        '<span class="swatch" data-row="5" data-col="1" style="background: #24ffcc;"></span>\n'
        '<span class="swatch" data-row="5" data-col="2" style="background: #48ff33;"></span>\n'
        '<span class="swatch" data-row="5" data-col="3" style="background: #6cffcc;"></span>\n'
        '<span class="swatch" data-row="5" data-col="4" style="background: #90ff33;"></span>\n'
        '<span class="swatch" data-row="5" data-col="5" style="background: #b4ffcc;"></span>\n'
        '<span class="swatch" data-row="5" data-col="6" style="background: #d8ff33;"></span>\n'
        '<span class="swatch" data-row="5" data-col="7" style="background: #fcffcc;"></span>\n'
        '</div>\n'
        '</div>\n'
        '<div id="props">\n'
        '<div class="file-actions"><button id="doc-save">save</button><button id="doc-load">open</button><button id="svg-export">export svg</button></div>\n'
        '<label class="prop" data-kind="number"><span>stage-width</span><input data-field="stage-width" data-kind="number" value="200"></label>\n'
        '<label class="prop" data-kind="number"><span>stage-height</span><input data-field="stage-height" data-kind="number" value="100"></label>\n'
        '<label class="prop" data-kind="number"><span>frame-rate</span><input data-field="frame-rate" data-kind="number" value="12"></label>\n'
        '<label class="prop" data-kind="color"><span>background</span><input data-field="background" data-kind="color" value="#000000"></label>\n'
        '<script id="commit-data" type="application/json">{"fields":[{"committed":"200","field":"stage-width","kind":"number"},{"committed":"100","field":"stage-height","kind":"number"},{"committed":"12","field":"frame-rate","kind":"number"},{"committed":"#000000","field":"background","kind":"color"}]}</script>\n'
        '<script id="commit-rules">\n'
        'function fxNumFmt(v) {\n'
        '  var s = v.toFixed(2);\n'
        '  while (s.length > 0 && s.charAt(s.length - 1) === "0") { s = s.slice(0, -1); }\n'
        '  if (s.charAt(s.length - 1) === ".") { s = s.slice(0, -1); }\n'
        '  if (s === "" || s === "-" || s === "-0") { s = "0"; }\n'
        '  return s;\n'
        '}\n'
        'function fxCanonical(kind, text) {\n'
        '  text = String(text);\n'
        '  if (kind === "number") {\n'
        '    var v = parseFloat(text);\n'
        '    if (isNaN(v) || v === Infinity || v === -Infinity) { return null; }\n'
        '    return fxNumFmt(v);\n'
        '  }\n'
        '  if (kind === "color") {\n'
        '    if (!/^#[0-9a-fA-F]{6}$/.test(text)) { return null; }\n'
        '    return text.toLowerCase();\n'
        '  }\n'
        '  return null;\n'
        '}\n'
        'function fxCommit(data, field, value, key) {\n'
        '  for (var i = 0; i < data.fields.length; i++) {\n'
        '    var f = data.fields[i];\n'
        '    if (f.field !== field) { continue; }\n'
        '    if (key === "focus-out" && String(value) === f.committed) {\n'
        '      return ["noop", field, String(value)];\n'
        '    }\n'
        '    var c = fxCanonical(f.kind, value);\n'
        '    if (c === null) { return ["noop", field, String(value)]; }\n'
        '    f.committed = c;\n'
        '    return ["commit", field, c];\n'
        '  }\n'
        '  return ["noop", field, String(value)];\n'
        '}\n'
        'function fxRevert(data, field) {\n'
        '  for (var i = 0; i < data.fields.length; i++) {\n'
        '    var f = data.fields[i];\n'
        '    if (f.field === field) { return ["revert", field, f.committed]; }\n'
        '  }\n'
        '  return ["revert", field, ""];\n'
        '}\n'
        '</script>\n'
        '<script id="panel-wiring">(function () {  if (window.fxPanelWired) { return; }  window.fxPanelWired = true;  var activeWell = "fill";  var DOC_PATH = "flashx_document.json";  function send(cmd, args) {    if (window.sendCommand) { window.sendCommand(cmd, args); }  }  function num(el) {    var v = parseFloat(el.value);    return isNaN(v) ? null : v;  }  function committedText(field) {    var dataEl = document.getElementById("commit-data");    if (!dataEl) { return ""; }    try {      var data = JSON.parse(dataEl.textContent);      for (var i = 0; i < data.fields.length; i++) {        if (data.fields[i].field === field) { return data.fields[i].committed; }      }    } catch (e) {}    return "";  }  function wireProps() {    var inputs = document.querySelectorAll(\'#props input[data-field]\');    for (var i = 0; i < inputs.length; i++) {      (function (input) {        var field = input.getAttribute("data-field");        input.addEventListener("keydown", function (evt) {          if (evt.key === "Enter") {            send("prop_commit", { field: field, value: input.value, key: "enter" });          } else if (evt.key === "Escape") {            input.value = committedText(field);          }        });        input.addEventListener("focusout", function () {          if (String(input.value) !== committedText(field)) {            send("prop_commit", { field: field, value: input.value, key: "focus-out" });          }        });      })(inputs[i]);    }  }  function sendMixerRgb() {    var r = document.querySelector(\'.mixer-channel-input[data-channel="r"]\');    var g = document.querySelector(\'.mixer-channel-input[data-channel="g"]\');    var b = document.querySelector(\'.mixer-channel-input[data-channel="b"]\');    if (!r || !g || !b) { return; }    send("mixer_set_rgb", { r: num(r), g: num(g), b: num(b) });  }  function wireMixer() {    var channels = document.querySelectorAll(".mixer-channel-input");    for (var i = 0; i < channels.length; i++) {      channels[i].addEventListener("change", sendMixerRgb);    }    var alpha = document.querySelector(".mixer-alpha-input");    if (alpha) {      alpha.addEventListener("change", function () {        send("mixer_set_alpha", { alpha: num(alpha) });      });    }    var wells = document.querySelectorAll(".well");    for (var w = 0; w < wells.length; w++) {      (function (well) {        well.addEventListener("click", function () {          activeWell = well.getAttribute("data-well") || "fill";          send("well_select", { well: activeWell });        });      })(wells[w]);    }    var swatches = document.querySelectorAll(".swatch");    for (var s = 0; s < swatches.length; s++) {      (function (sw) {        sw.addEventListener("click", function () {          send("swatch_pick", {            row: parseInt(sw.getAttribute("data-row"), 10),            col: parseInt(sw.getAttribute("data-col"), 10),            well: activeWell          });        });      })(swatches[s]);    }  }  function wireFileActions() {    var save = document.getElementById("doc-save");    if (save) {      save.addEventListener("click", function () {        send("doc_save", { path: DOC_PATH });      });    }    var load = document.getElementById("doc-load");    if (load) {      load.addEventListener("click", function () {        send("doc_load", { path: DOC_PATH });      });    }    var svg = document.getElementById("svg-export");    if (svg) {      svg.addEventListener("click", function () {        send("export_svg", { path: DOC_PATH.replace(/\\.json$/, ".svg") });      });    }  }  function wire() {    wireProps();    wireMixer();    wireFileActions();  }  if (document.readyState === "loading") {    document.addEventListener("DOMContentLoaded", wire);  } else {    wire();  }})();</script>\n'
        '<button id="serialize-doc">serialize</button>\n'
        '<script id="document-data" type="application/json">{\n'
        '  "document": {\n'
        '    "background_color": {\n'
        '      "a": 255,\n'
        '      "b": 0,\n'
        '      "g": 0,\n'
        '      "r": 0\n'
        '    },\n'
        '    "frame_rate": 12,\n'
        '    "scene": {\n'
        '      "layers": [\n'
        '        {\n'
        '          "locked": false,\n'
        '          "name": "bottom",\n'
        '          "slots": {\n'
        '            "1": {\n'
        '              "alpha": 255.0,\n'
        '              "depth": 1,\n'
        '              "symbol_name": "tri",\n'
        '              "transform": {\n'
        '                "a": 1.0,\n'
        '                "b": 0.0,\n'
        '                "c": 0.0,\n'
        '                "d": 1.0,\n'
        '                "tx": 100.0,\n'
        '                "ty": 20.0\n'
        '              }\n'
        '            }\n'
        '          },\n'
        '          "timeline": {\n'
        '            "frame_count": 1,\n'
        '            "keyframes": [],\n'
        '            "spans": []\n'
        '          },\n'
        '          "visible": true\n'
        '        }\n'
        '      ],\n'
        '      "library": {\n'
        '        "tri": {\n'
        '          "name": "tri",\n'
        '          "timeline": {\n'
        '            "frame_count": 1,\n'
        '            "keyframes": [\n'
        '              {\n'
        '                "blank": false,\n'
        '                "index": 0,\n'
        '                "placements": [],\n'
        '                "shapes": [\n'
        '                  {\n'
        '                    "fill": {\n'
        '                      "a": 255,\n'
        '                      "b": 0,\n'
        '                      "g": 0,\n'
        '                      "r": 255\n'
        '                    },\n'
        '                    "outline": [\n'
        '                      {\n'
        '                        "control": {\n'
        '                          "x": 10.0,\n'
        '                          "y": 10.0\n'
        '                        },\n'
        '                        "end": {\n'
        '                          "x": 90.0,\n'
        '                          "y": 10.0\n'
        '                        }\n'
        '                      },\n'
        '                      {\n'
        '                        "control": {\n'
        '                          "x": 90.0,\n'
        '                          "y": 10.0\n'
        '                        },\n'
        '                        "end": {\n'
        '                          "x": 50.0,\n'
        '                          "y": 80.0\n'
        '                        }\n'
        '                      },\n'
        '                      {\n'
        '                        "control": {\n'
        '                          "x": 50.0,\n'
        '                          "y": 80.0\n'
        '                        },\n'
        '                        "end": {\n'
        '                          "x": 10.0,\n'
        '                          "y": 10.0\n'
        '                        }\n'
        '                      }\n'
        '                    ]\n'
        '                  }\n'
        '                ]\n'
        '              }\n'
        '            ],\n'
        '            "spans": []\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '    },\n'
        '    "stage_height": 100,\n'
        '    "stage_width": 200\n'
        '  },\n'
        '  "format": "flashx-json",\n'
        '  "version": 1\n'
        '}\n'
        '</script>\n'
        '<script id="document-io">\n'
        'function fxSerialize() {\n'
        '  return document.getElementById("document-data").textContent;\n'
        '}\n'
        'function fxLoad(text) {\n'
        '  var obj = JSON.parse(text);\n'
        '  if (obj.format !== "flashx-json") {\n'
        '    throw new Error("unknown format: " + String(obj.format));\n'
        '  }\n'
        '  if (obj.version !== 1) {\n'
        '    throw new Error("unsupported version: " + String(obj.version));\n'
        '  }\n'
        '  return obj.document;\n'
        '}\n'
        '</script>\n'
        '<script id="bridge-client">\n'
        '(function () {\n'
        '  var fxSendSeq = 0;\n'
        '  function sendCommand(cmd, args) {\n'
        '    fxSendSeq = fxSendSeq + 1;\n'
        '    var payload = JSON.stringify({cmd: cmd, args: args || {}, seq: fxSendSeq});\n'
        '    if (window.webkit && window.webkit.messageHandlers\n'
        '        && window.webkit.messageHandlers.flashx) {\n'
        '      window.webkit.messageHandlers.flashx.postMessage(payload);\n'
        '      return null;\n'
        '    }\n'
        '    console.log("no bridge handler: " + payload);\n'
        '    return null;\n'
        '  }\n'
        '  window.sendCommand = sendCommand;\n'
        '})();\n'
        '</script>\n'
        '<script id="stage-wiring">(function () {  if (window.fxStageWired) { return; }  window.fxStageWired = true;  var DRAW_TOOLS = { rectangle: true, oval: true, line: true, pencil: true, brush: true };  var CLICK_SLOP = 2.0;  var dragTool = null;  var marquee = null;  function send(cmd, args) {    if (window.sendCommand) { window.sendCommand(cmd, args); }  }  function activeTool() {    var el = document.querySelector("#tools .tool.active");    return el ? el.getAttribute("data-tool") : "selection";  }  function stagePoint(evt) {    var rect = document.getElementById("stage").getBoundingClientRect();    return { x: evt.clientX - rect.left, y: evt.clientY - rect.top };  }  function finishGesture(evt) {    if (dragTool !== null) {      var p = stagePoint(evt);      send("tool_drag_end", { x: p.x, y: p.y });      dragTool = null;      return;    }    if (marquee !== null) {      var q = stagePoint(evt);      if (Math.abs(q.x - marquee.x) < CLICK_SLOP          && Math.abs(q.y - marquee.y) < CLICK_SLOP) {        send("select_click", { x: marquee.x, y: marquee.y, shift: !!(marquee.shift) });      } else {        send("select_marquee", { x0: marquee.x, y0: marquee.y, x1: q.x, y1: q.y });      }      marquee = null;    }  }  function wire() {    var stage = document.getElementById("stage");    if (!stage) { return; }    stage.addEventListener("pointerdown", function (evt) {      var p = stagePoint(evt);      if (DRAW_TOOLS[activeTool()]) {        dragTool = activeTool();        send("tool_drag_begin", { x: p.x, y: p.y });      } else {        marquee = { x: p.x, y: p.y, shift: !!(evt.shiftKey) };      }    });    stage.addEventListener("pointermove", function (evt) {      if (dragTool === null) { return; }      var p = stagePoint(evt);      send("tool_drag_update", { x: p.x, y: p.y });    });    stage.addEventListener("pointerup", finishGesture);    stage.addEventListener("pointerleave", finishGesture);    var toolBtns = document.querySelectorAll("#tools button.tool");    for (var ti = 0; ti < toolBtns.length; ti++) {      (function (btn) {        btn.addEventListener("click", function () {          send("tool_select", { name: btn.getAttribute("data-tool") });        });      })(toolBtns[ti]);    }    document.addEventListener("keydown", function (evt) {      var tgt = evt.target;      var tag = tgt && tgt.tagName ? tgt.tagName.toUpperCase() : "";      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA"          || (tgt && tgt.isContentEditable)) { return; }      if (evt.key === "Delete") {        send("key_delete", {});      } else if (evt.key === "Escape") {        send("key_escape", {});      }    });  }  if (document.readyState === "loading") {    document.addEventListener("DOMContentLoaded", wire);  } else {    wire();  }})();</script>\n'
        '<script id="timeline-wiring">(function () {  if (window.fxTimelineWired) { return; }  window.fxTimelineWired = true;  var playTimer = null;  var playFrame = 0;  var scrubbing = false;  var playheadLayer = 0;  function send(cmd, args) {    if (window.webkit && window.webkit.messageHandlers        && window.webkit.messageHandlers.flashx && window.sendCommand) {      window.sendCommand(cmd, args);    }  }  function layerIndexOf(row) {    var idx = row.getAttribute("data-layer-index");    return idx === null ? null : parseInt(idx, 10);  }  function docDuration() {    var bar = document.getElementById("timeline-bar");    var n = bar ? parseInt(bar.getAttribute("data-duration"), 10) : 0;    return isNaN(n) ? 0 : n;  }  function playheadFrame() {    var ph = document.getElementById("playhead");    var n = ph ? parseInt(ph.getAttribute("data-frame"), 10) : 1;    return isNaN(n) || n < 1 ? 1 : n;  }  function setPlayhead(frame) {    var ph = document.getElementById("playhead");    if (ph) { ph.setAttribute("data-frame", String(frame)); }  }  function scrub(frame) {    setPlayhead(frame);    send("tl_scrub", { frame: frame });  }  function stopPlayback() {    if (playTimer !== null) { clearInterval(playTimer); playTimer = null; }    playFrame = 0;  }  function startPlayback() {    stopPlayback();    var n = docDuration();    if (n < 1) { return; }    playFrame = 0;    playTimer = setInterval(function () {      playFrame = playFrame + 1;      if (playFrame > n) { playFrame = 1; }      scrub(playFrame);    }, 250);  }  function frameCell(target) {    var cell = target && target.closest ? target.closest(".cell") : null;    if (!cell || !cell.hasAttribute("data-frame")) { return null; }    var tl = document.getElementById("timeline");    if (!tl || !tl.contains(cell)) { return null; }    return cell;  }  function beginRename(nameEl) {    if (nameEl.querySelector("input")) { return; }    var row = nameEl.closest(".layer-row");    if (!row) { return; }    var idx = layerIndexOf(row);    if (idx === null) { return; }    var current = nameEl.textContent;    var input = document.createElement("input");    input.setAttribute("value", current);    var done = false;    function finish(value) {      if (done) { return; }      done = true;      nameEl.textContent = value !== null ? value : current;      if (value !== null) { send("tl_rename_layer", { layer: idx, name: value }); }    }    input.addEventListener("keydown", function (evt) {      if (evt.key === "Enter") { evt.preventDefault(); finish(input.value !== "" ? input.value : null); }      else if (evt.key === "Escape") { evt.preventDefault(); finish(null); }    });    input.addEventListener("blur", function () {      finish(input.value !== "" && input.value !== current ? input.value : null);    });    nameEl.textContent = "";    nameEl.appendChild(input);    input.focus();  }  function wire() {    var tl = document.getElementById("timeline");    if (!tl) { return; }    tl.addEventListener("click", function (evt) {      var t = evt.target;      var eye = t.closest ? t.closest(".layer-eye") : null;      if (eye) {        var row = eye.closest(".layer-row");        var idx = row ? layerIndexOf(row) : null;        if (idx !== null) {          send("tl_set_visible", { layer: idx, visible: eye.getAttribute("data-visible") === "off" });        }        return;      }      var lock = t.closest ? t.closest(".layer-lock") : null;      if (lock) {        var row2 = lock.closest(".layer-row");        var idx2 = row2 ? layerIndexOf(row2) : null;        if (idx2 !== null) {          send("tl_set_locked", { layer: idx2, locked: lock.getAttribute("data-locked") === "off" });        }        return;      }      var del = t.closest ? t.closest(".layer-del") : null;      if (del) {        var row3 = del.closest(".layer-row");        var idx3 = row3 ? layerIndexOf(row3) : null;        if (idx3 !== null) { send("tl_delete_layer", { layer: idx3 }); }        return;      }    });    tl.addEventListener("dblclick", function (evt) {      var nameEl = evt.target.closest ? evt.target.closest(".layer-name") : null;      if (nameEl) { beginRename(nameEl); }    });    tl.addEventListener("pointerdown", function (evt) {      var cell = frameCell(evt.target);      if (cell) {        var row4 = cell.closest(".layer-row");        var idx4 = row4 ? layerIndexOf(row4) : null;        if (idx4 !== null) {          scrubbing = true;          playheadLayer = idx4;          scrub(parseInt(cell.getAttribute("data-frame"), 10));        }        return;      }      if (evt.target && evt.target.id === "playhead") {        scrubbing = true;        scrub(playheadFrame());      }    });    tl.addEventListener("pointermove", function (evt) {      if (!scrubbing) { return; }      var cell2 = frameCell(evt.target);      if (cell2) { scrub(parseInt(cell2.getAttribute("data-frame"), 10)); }    });    tl.addEventListener("pointerup", function () { scrubbing = false; });    tl.addEventListener("pointerleave", function () { scrubbing = false; });    document.addEventListener("keydown", function (evt) {      var tgt = evt.target;      var tag = tgt && tgt.tagName ? tgt.tagName.toUpperCase() : "";      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA"          || (tgt && tgt.isContentEditable)) { return; }      if (evt.key === "F5") {        evt.preventDefault();        send("tl_insert_frame", { layer: playheadLayer, frame: playheadFrame() });      } else if (evt.key === "F6") {        evt.preventDefault();        send("tl_insert_keyframe", { layer: playheadLayer, frame: playheadFrame() });      } else if (evt.key === "F7") {        evt.preventDefault();        send("tl_insert_blank_keyframe", { layer: playheadLayer, frame: playheadFrame() });      }    });    var play = document.getElementById("play-doc");    if (play) { play.addEventListener("click", startPlayback); }    var stop = document.getElementById("stop-doc");    if (stop) { stop.addEventListener("click", stopPlayback); }    var add = document.getElementById("tl-add-layer");    if (add) { add.addEventListener("click", function () { send("tl_add_layer", {}); }); }  }  if (document.readyState === "loading") {    document.addEventListener("DOMContentLoaded", wire);  } else {    wire();  }})();</script>\n'
        '</div>\n'
        '</body>\n'
        '</html>\n'
    )

    _EMPTY_BUNDLE_ESCAPED = (
        "&lt;!DOCTYPE html&gt;\n"
        "&lt;html&gt;\n"
        "&lt;head&gt;\n"
        "&lt;meta charset=&quot;utf-8&quot;&gt;\n"
        "&lt;title&gt;flashx scene bundle&lt;/title&gt;\n"
        "&lt;style&gt;body { margin: 0; }&lt;/style&gt;\n"
        "&lt;/head&gt;\n"
        "&lt;body&gt;\n"
        "&lt;canvas id=&quot;stage&quot; width=&quot;550&quot; height=&quot;400&quot;&gt;&lt;/canvas&gt;\n"
        "&lt;script&gt;\n"
        "(function() {\n"
        "var ctx = document.getElementById(&quot;stage&quot;).getContext(&quot;2d&quot;);\n"
        "ctx.fillStyle = &quot;rgb(255, 255, 255)&quot;;\n"
        "ctx.fillRect(0, 0, 550, 400);\n"
        "})();\n"
        "&lt;/script&gt;\n"
        "&lt;/body&gt;\n"
        "&lt;/html&gt;\n"
    )

    _TRI_BUNDLE_ESCAPED = (
        "&lt;!DOCTYPE html&gt;\n"
        "&lt;html&gt;\n"
        "&lt;head&gt;\n"
        "&lt;meta charset=&quot;utf-8&quot;&gt;\n"
        "&lt;title&gt;flashx scene bundle&lt;/title&gt;\n"
        "&lt;style&gt;body { margin: 0; }&lt;/style&gt;\n"
        "&lt;/head&gt;\n"
        "&lt;body&gt;\n"
        "&lt;canvas id=&quot;stage&quot; width=&quot;200&quot; height=&quot;100&quot;&gt;&lt;/canvas&gt;\n"
        "&lt;script&gt;\n"
        "(function() {\n"
        "var ctx = document.getElementById(&quot;stage&quot;).getContext(&quot;2d&quot;);\n"
        "ctx.fillStyle = &quot;rgb(0, 0, 0)&quot;;\n"
        "ctx.fillRect(0, 0, 200, 100);\n"
        "ctx.setTransform(1, 0, 0, 1, 100, 20);\n"
        "ctx.fillStyle = &quot;rgb(255, 0, 0)&quot;;\n"
        "ctx.beginPath();\n"
        "ctx.moveTo(110, 30);\n"
        "ctx.quadraticCurveTo(110, 30, 190, 30);\n"
        "ctx.quadraticCurveTo(190, 30, 150, 100);\n"
        "ctx.quadraticCurveTo(150, 100, 110, 30);\n"
        "ctx.closePath();\n"
        "ctx.fill();\n"
        "})();\n"
        "&lt;/script&gt;\n"
        "&lt;/body&gt;\n"
        "&lt;/html&gt;\n"
    )

    _GOLDEN_EMPTY_SURFACE = (
        _CHROME_HEAD + _TIMELINE_EMPTY + _CHROME_MID
        + _EMPTY_BUNDLE_ESCAPED + _TAIL_EMPTY
    )
    _GOLDEN_TRI_SURFACE = (
        _CHROME_HEAD + _TIMELINE_TRI + _CHROME_MID
        + _TRI_BUNDLE_ESCAPED + _TAIL_TRI
    )

    # ------------------------------------------------------------------
    # (a) exact bytes: empty document
    # ------------------------------------------------------------------
    def test_golden_empty_surface():
        assert surface_html(_empty_doc()) == _GOLDEN_EMPTY_SURFACE

    # ------------------------------------------------------------------
    # (b) exact bytes: one-shape document's bundle embedded
    # ------------------------------------------------------------------
    def test_golden_tri_surface_embeds_bundle():
        out = surface_html(_tri_doc())
        assert out == _GOLDEN_TRI_SURFACE
        # The unescaped-sensitive bundle statements must appear verbatim
        # (quotes are the only chars html.escape touches here besides <>),
        # proving the rung003 bundle is embedded, not re-rendered.
        assert "ctx.setTransform(1, 0, 0, 1, 100, 20);\n" in out
        assert "ctx.quadraticCurveTo(110, 30, 190, 30);\n" in out
        # and the embedded payload is exactly html.escape(bundle, quote=True)
        bundle = export_bundle(_tri_doc())
        assert html.escape(bundle, quote=True) in out

    # ------------------------------------------------------------------
    # (c) five docked regions present with probe-measured grid areas
    # ------------------------------------------------------------------
    def test_docked_regions_present():
        out = surface_html(_empty_doc())
        for region in ("tools", "timeline", "stage", "panels", "props"):
            assert f'id="{region}"' in out, f"missing region {region}"
        assert "grid-template-columns: 64px 1fr 220px" in out
        assert "grid-template-rows: 140px 1fr 64px" in out
        # each region is anchored to its probe-measured grid area
        # rung011: corrected grid — #tools/#panels full height,
        # #timeline/#props column 2 only (no panel-column overlap)
        assert "#tools { grid-column: 1; grid-row: 1 / 4;" in out
        assert "#timeline { grid-column: 2; grid-row: 1;" in out
        assert "#stage { grid-column: 2; grid-row: 2;" in out
        assert "#panels { grid-column: 3; grid-row: 1 / 4;" in out
        assert "#props { grid-column: 2; grid-row: 3;" in out
        assert "#tween-canvas { position: absolute; top: 0; left: 0;" in out

    # ------------------------------------------------------------------
    # (d) determinism: two emissions byte-equal; distinct docs differ
    # ------------------------------------------------------------------
    def test_deterministic_bytes():
        empty = surface_html(_empty_doc())
        tri = surface_html(_tri_doc())
        assert surface_html(_empty_doc()) == empty
        assert surface_html(_tri_doc()) == tri
        # distinct inputs must produce distinct outputs (reader sanity)
        assert empty != tri
        assert empty.endswith("\n") and tri.endswith("\n")

    # ------------------------------------------------------------------
    # (e) app.py imports without gi; guard raises RuntimeError clearly
    # ------------------------------------------------------------------
    def _run_py(code: str) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["PYTHONPATH"] = _SRC + os.pathsep + env.get("PYTHONPATH", "")
        return subprocess.run(
            [sys.executable, "-c", code],
            cwd=_REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def test_app_module_imports_on_any_python():
        # "import flashx_shell.app" must exit 0 regardless of gi presence
        proc = _run_py("import flashx_shell.app; print('OK')")
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.strip().endswith("OK")

    def test_app_guard_raises_runtimeerror_without_gi():
        # importlib probing: block 'gi' via sys.modules=None — works whether
        # or not the real bindings are installed, so the guard behavior is
        # tested without REQUIRING gi's absence.
        code = (
            "import sys\n"
            "sys.modules['gi'] = None\n"  # blocks: import gi -> ImportError
            "import flashx_shell.app as app\n"
            "assert app.HAS_GTK_WEBKIT is False, app.HAS_GTK_WEBKIT\n"
            "try:\n"
            "    app.build_window()\n"
            "except RuntimeError as exc:\n"
            "    msg = str(exc)\n"
            "    assert 'GTK4' in msg and 'WebKit' in msg, msg\n"
            "    print('GUARD_OK')\n"
            "else:\n"
            "    raise AssertionError('build_window did not raise RuntimeError')\n"
            "assert callable(app.main)  # entrypoint exposed, not run at import\n"
        )
        proc = _run_py(code)
        assert proc.returncode == 0, proc.stderr
        assert "GUARD_OK" in proc.stdout

    def test_build_window_wires_application_and_webview_when_gi_present():
        # With gi present (any python that has it — else we skip), build_window
        # must construct a Gtk.Application WITHOUT running the main loop.
        probe = _run_py(
            "import flashx_shell.app as app\n"
            "print('HAS', app.HAS_GTK_WEBKIT)\n"
        )
        if "HAS True" not in probe.stdout:
            pytest.skip("GTK4/WebKit bindings not importable on this python")
        code = (
            "import flashx_shell.app as app\n"
            "application = app.build_window()\n"
            "assert application.get_application_id() == 'org.flashx.editor'\n"
            "assert application.get_is_registered() is False  # main loop not run\n"
            "print('BUILD_OK')\n"
        )
        proc = _run_py(code)
        assert proc.returncode == 0, proc.stderr
        assert "BUILD_OK" in proc.stdout
