"""rung010 — end-to-end golden masters for the full pipeline.

For the FIXED rich fixture (docs/E2E_FIXTURE.md), the exact output bytes
of every pipeline stage are PINNED LITERALS — computed once against the
implemented emitters, never generated at test time:
  (a) the saved document JSON  (flashx_ir.persistence canonical bytes)
  (b) the SVG export           (flashx_ir.export_svg)
  (c) the canvas bundle        (flashx_ir.export_bundle)
  (d) the editor surface       (flashx_shell.surface; pinned by sha256
      of the exact bytes plus containment proofs — the surface embeds
      (a) and (c) verbatim, and those are pinned in full above).

RED-first: on the unpatched tree the RED leg fires (pytest rc=1).
"""

import hashlib
import importlib.util

import pytest

HAS_P = importlib.util.find_spec("flashx_ir.persistence") is not None

if not HAS_P:

    def test_e2e_red_leg():
        assert False, "flashx_ir.persistence not implemented yet (RED leg)"

else:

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
        TweenSpan,
    )
    from flashx_ir.export_bundle import export_bundle
    from flashx_ir.export_svg import export_svg
    from flashx_ir.persistence import canonical_text, load, save
    from flashx_shell.surface import surface_html

    def _rich_doc():
        """The fixed rich fixture: multi-layer, shapes, nested symbols, tweens.

        NAMED FIXTURE: this is the milestone document docs/E2E_FIXTURE.md
        pins -- every golden master below was computed from this exact
        document. Library "gem" places "dot" (symbol-in-symbol nesting); the
        root scene places "gem" and "spark"; layer bg carries a motion tween
        with ease_in, layer fx a shape span with ease_out ending on a blank
        keyframe.
        """
        spark = Shape(
            fill=Color(255, 224, 64),
            outline=[
                QuadraticEdge(control=(8.0, 0.0), end=(0.0, 8.0)),
                QuadraticEdge(control=(-8.0, 0.0), end=(-8.0, 0.0)),
                QuadraticEdge(control=(0.0, -8.0), end=(8.0, 0.0)),
            ],
            stroke_width=1.5,
            stroke_color=Color(64, 32, 0),
        )
        dot = Shape(
            fill=Color(255, 0, 0, 200),
            outline=[
                QuadraticEdge(control=(4.0, 0.0), end=(0.0, 4.0)),
                QuadraticEdge(control=(-4.0, 0.0), end=(-4.0, 0.0)),
                QuadraticEdge(control=(0.0, -4.0), end=(4.0, 0.0)),
            ],
        )
        gem = Shape(
            fill=Color(0, 128, 255, 180),
            outline=[
                QuadraticEdge(control=(30.0, 0.0), end=(0.0, 30.0)),
                QuadraticEdge(control=(-30.0, 0.0), end=(-30.0, 0.0)),
                QuadraticEdge(control=(0.0, -30.0), end=(30.0, 0.0)),
            ],
        )
        library = {
            "spark": LibrarySymbol(
                "spark", Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[spark])])
            ),
            "dot": LibrarySymbol(
                "dot", Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[dot])])
            ),
            "gem": LibrarySymbol(
                "gem",
                Timeline(
                    frame_count=1,
                    keyframes=[
                        Keyframe(
                            index=0,
                            shapes=[gem],
                            placements=[
                                PlacedInstance(
                                    "dot", TransformMatrix(0.5, 0, 0, 0.5, 12, -12),
                                    depth=1, alpha=220.0,
                                ),
                                PlacedInstance(
                                    "dot", TransformMatrix(0.5, 0, 0, 0.5, -12, 12),
                                    depth=2, alpha=160.0,
                                ),
                            ],
                        )
                    ],
                ),
            ),
        }
        bg = Layer(
            "bg",
            timeline=Timeline(
                frame_count=10,
                keyframes=[
                    Keyframe(index=0, placements=[PlacedInstance("gem", TransformMatrix(1, 0, 0, 1, 80, 60), depth=1)]),
                    Keyframe(index=5, placements=[PlacedInstance("gem", TransformMatrix(1.5, 0, 0, 1.5, 180, 100), depth=1, alpha=128.0)]),
                ],
                spans=[TweenSpan("motion", 0, 5, easing="ease_in")],
            ),
        )
        bg.place(PlacedInstance("gem", TransformMatrix(1, 0, 0, 1, 80, 60), depth=1))
        fx = Layer(
            "fx",
            timeline=Timeline(
                frame_count=10,
                keyframes=[
                    Keyframe(index=2, placements=[PlacedInstance("spark", TransformMatrix(2, 0, 0, 2, 240, 180), depth=1, alpha=200.0)]),
                    Keyframe(index=8, blank=True),
                ],
                spans=[TweenSpan("shape", 2, 8, easing="ease_out")],
            ),
        )
        fx.place(PlacedInstance("spark", TransformMatrix(2, 0, 0, 2, 240, 180), depth=1, alpha=200.0))
        return Document(
            stage_width=320,
            stage_height=240,
            frame_rate=24,
            background_color=Color(16, 32, 64),
            scene=Scene(library=library, layers=[bg, fx]),
        )
    _GOLDEN_JSON = (
    '{\n'
    '  "document": {\n'
    '    "background_color": {\n'
    '      "a": 255,\n'
    '      "b": 64,\n'
    '      "g": 32,\n'
    '      "r": 16\n'
    '    },\n'
    '    "frame_rate": 24,\n'
    '    "scene": {\n'
    '      "layers": [\n'
    '        {\n'
    '          "locked": false,\n'
    '          "name": "bg",\n'
    '          "slots": {\n'
    '            "1": {\n'
    '              "alpha": 255.0,\n'
    '              "depth": 1,\n'
    '              "symbol_name": "gem",\n'
    '              "transform": {\n'
    '                "a": 1.0,\n'
    '                "b": 0.0,\n'
    '                "c": 0.0,\n'
    '                "d": 1.0,\n'
    '                "tx": 80.0,\n'
    '                "ty": 60.0\n'
    '              }\n'
    '            }\n'
    '          },\n'
    '          "timeline": {\n'
    '            "frame_count": 10,\n'
    '            "keyframes": [\n'
    '              {\n'
    '                "blank": false,\n'
    '                "index": 0,\n'
    '                "placements": [\n'
    '                  {\n'
    '                    "alpha": 255.0,\n'
    '                    "depth": 1,\n'
    '                    "symbol_name": "gem",\n'
    '                    "transform": {\n'
    '                      "a": 1.0,\n'
    '                      "b": 0.0,\n'
    '                      "c": 0.0,\n'
    '                      "d": 1.0,\n'
    '                      "tx": 80.0,\n'
    '                      "ty": 60.0\n'
    '                    }\n'
    '                  }\n'
    '                ],\n'
    '                "shapes": []\n'
    '              },\n'
    '              {\n'
    '                "blank": false,\n'
    '                "index": 5,\n'
    '                "placements": [\n'
    '                  {\n'
    '                    "alpha": 128.0,\n'
    '                    "depth": 1,\n'
    '                    "symbol_name": "gem",\n'
    '                    "transform": {\n'
    '                      "a": 1.5,\n'
    '                      "b": 0.0,\n'
    '                      "c": 0.0,\n'
    '                      "d": 1.5,\n'
    '                      "tx": 180.0,\n'
    '                      "ty": 100.0\n'
    '                    }\n'
    '                  }\n'
    '                ],\n'
    '                "shapes": []\n'
    '              }\n'
    '            ],\n'
    '            "spans": [\n'
    '              {\n'
    '                "easing": "ease_in",\n'
    '                "end_index": 5,\n'
    '                "kind": "motion",\n'
    '                "start_index": 0\n'
    '              }\n'
    '            ]\n'
    '          },\n'
    '          "visible": true\n'
    '        },\n'
    '        {\n'
    '          "locked": false,\n'
    '          "name": "fx",\n'
    '          "slots": {\n'
    '            "1": {\n'
    '              "alpha": 200.0,\n'
    '              "depth": 1,\n'
    '              "symbol_name": "spark",\n'
    '              "transform": {\n'
    '                "a": 2.0,\n'
    '                "b": 0.0,\n'
    '                "c": 0.0,\n'
    '                "d": 2.0,\n'
    '                "tx": 240.0,\n'
    '                "ty": 180.0\n'
    '              }\n'
    '            }\n'
    '          },\n'
    '          "timeline": {\n'
    '            "frame_count": 10,\n'
    '            "keyframes": [\n'
    '              {\n'
    '                "blank": false,\n'
    '                "index": 2,\n'
    '                "placements": [\n'
    '                  {\n'
    '                    "alpha": 200.0,\n'
    '                    "depth": 1,\n'
    '                    "symbol_name": "spark",\n'
    '                    "transform": {\n'
    '                      "a": 2.0,\n'
    '                      "b": 0.0,\n'
    '                      "c": 0.0,\n'
    '                      "d": 2.0,\n'
    '                      "tx": 240.0,\n'
    '                      "ty": 180.0\n'
    '                    }\n'
    '                  }\n'
    '                ],\n'
    '                "shapes": []\n'
    '              },\n'
    '              {\n'
    '                "blank": true,\n'
    '                "index": 8,\n'
    '                "placements": [],\n'
    '                "shapes": []\n'
    '              }\n'
    '            ],\n'
    '            "spans": [\n'
    '              {\n'
    '                "easing": "ease_out",\n'
    '                "end_index": 8,\n'
    '                "kind": "shape",\n'
    '                "start_index": 2\n'
    '              }\n'
    '            ]\n'
    '          },\n'
    '          "visible": true\n'
    '        }\n'
    '      ],\n'
    '      "library": {\n'
    '        "dot": {\n'
    '          "name": "dot",\n'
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
    '                      "a": 200,\n'
    '                      "b": 0,\n'
    '                      "g": 0,\n'
    '                      "r": 255\n'
    '                    },\n'
    '                    "outline": [\n'
    '                      {\n'
    '                        "control": {\n'
    '                          "x": 4.0,\n'
    '                          "y": 0.0\n'
    '                        },\n'
    '                        "end": {\n'
    '                          "x": 0.0,\n'
    '                          "y": 4.0\n'
    '                        }\n'
    '                      },\n'
    '                      {\n'
    '                        "control": {\n'
    '                          "x": -4.0,\n'
    '                          "y": 0.0\n'
    '                        },\n'
    '                        "end": {\n'
    '                          "x": -4.0,\n'
    '                          "y": 0.0\n'
    '                        }\n'
    '                      },\n'
    '                      {\n'
    '                        "control": {\n'
    '                          "x": 0.0,\n'
    '                          "y": -4.0\n'
    '                        },\n'
    '                        "end": {\n'
    '                          "x": 4.0,\n'
    '                          "y": 0.0\n'
    '                        }\n'
    '                      }\n'
    '                    ]\n'
    '                  }\n'
    '                ]\n'
    '              }\n'
    '            ],\n'
    '            "spans": []\n'
    '          }\n'
    '        },\n'
    '        "gem": {\n'
    '          "name": "gem",\n'
    '          "timeline": {\n'
    '            "frame_count": 1,\n'
    '            "keyframes": [\n'
    '              {\n'
    '                "blank": false,\n'
    '                "index": 0,\n'
    '                "placements": [\n'
    '                  {\n'
    '                    "alpha": 220.0,\n'
    '                    "depth": 1,\n'
    '                    "symbol_name": "dot",\n'
    '                    "transform": {\n'
    '                      "a": 0.5,\n'
    '                      "b": 0.0,\n'
    '                      "c": 0.0,\n'
    '                      "d": 0.5,\n'
    '                      "tx": 12.0,\n'
    '                      "ty": -12.0\n'
    '                    }\n'
    '                  },\n'
    '                  {\n'
    '                    "alpha": 160.0,\n'
    '                    "depth": 2,\n'
    '                    "symbol_name": "dot",\n'
    '                    "transform": {\n'
    '                      "a": 0.5,\n'
    '                      "b": 0.0,\n'
    '                      "c": 0.0,\n'
    '                      "d": 0.5,\n'
    '                      "tx": -12.0,\n'
    '                      "ty": 12.0\n'
    '                    }\n'
    '                  }\n'
    '                ],\n'
    '                "shapes": [\n'
    '                  {\n'
    '                    "fill": {\n'
    '                      "a": 180,\n'
    '                      "b": 255,\n'
    '                      "g": 128,\n'
    '                      "r": 0\n'
    '                    },\n'
    '                    "outline": [\n'
    '                      {\n'
    '                        "control": {\n'
    '                          "x": 30.0,\n'
    '                          "y": 0.0\n'
    '                        },\n'
    '                        "end": {\n'
    '                          "x": 0.0,\n'
    '                          "y": 30.0\n'
    '                        }\n'
    '                      },\n'
    '                      {\n'
    '                        "control": {\n'
    '                          "x": -30.0,\n'
    '                          "y": 0.0\n'
    '                        },\n'
    '                        "end": {\n'
    '                          "x": -30.0,\n'
    '                          "y": 0.0\n'
    '                        }\n'
    '                      },\n'
    '                      {\n'
    '                        "control": {\n'
    '                          "x": 0.0,\n'
    '                          "y": -30.0\n'
    '                        },\n'
    '                        "end": {\n'
    '                          "x": 30.0,\n'
    '                          "y": 0.0\n'
    '                        }\n'
    '                      }\n'
    '                    ]\n'
    '                  }\n'
    '                ]\n'
    '              }\n'
    '            ],\n'
    '            "spans": []\n'
    '          }\n'
    '        },\n'
    '        "spark": {\n'
    '          "name": "spark",\n'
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
    '                      "b": 64,\n'
    '                      "g": 224,\n'
    '                      "r": 255\n'
    '                    },\n'
    '                    "outline": [\n'
    '                      {\n'
    '                        "control": {\n'
    '                          "x": 8.0,\n'
    '                          "y": 0.0\n'
    '                        },\n'
    '                        "end": {\n'
    '                          "x": 0.0,\n'
    '                          "y": 8.0\n'
    '                        }\n'
    '                      },\n'
    '                      {\n'
    '                        "control": {\n'
    '                          "x": -8.0,\n'
    '                          "y": 0.0\n'
    '                        },\n'
    '                        "end": {\n'
    '                          "x": -8.0,\n'
    '                          "y": 0.0\n'
    '                        }\n'
    '                      },\n'
    '                      {\n'
    '                        "control": {\n'
    '                          "x": 0.0,\n'
    '                          "y": -8.0\n'
    '                        },\n'
    '                        "end": {\n'
    '                          "x": 8.0,\n'
    '                          "y": 0.0\n'
    '                        }\n'
    '                      }\n'
    '                    ],\n'
    '                    "stroke_color": {\n'
    '                      "a": 255,\n'
    '                      "b": 0,\n'
    '                      "g": 32,\n'
    '                      "r": 64\n'
    '                    },\n'
    '                    "stroke_width": 1.5\n'
    '                  }\n'
    '                ]\n'
    '              }\n'
    '            ],\n'
    '            "spans": []\n'
    '          }\n'
    '        }\n'
    '      }\n'
    '    },\n'
    '    "stage_height": 240,\n'
    '    "stage_width": 320\n'
    '  },\n'
    '  "format": "flashx-json",\n'
    '  "version": 1\n'
    '}\n'
    )

    _GOLDEN_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="240" viewBox="0 0 320 240">\n'
    '<rect x="0" y="0" width="320" height="240" fill="#102040"/>\n'
    '<path d="M 110 60 Q 110 60 80 90 Q 50 60 50 60 Q 80 30 110 60 Z" fill="#0080ff" fill-opacity="0.71"/>\n'
    '<path d="M 94 48 Q 94 48 92 50 Q 90 48 90 48 Q 92 46 94 48 Z" fill="#ff0000" fill-opacity="0.78"/>\n'
    '<path d="M 70 72 Q 70 72 68 74 Q 66 72 66 72 Q 68 70 70 72 Z" fill="#ff0000" fill-opacity="0.78"/>\n'
    '<path d="M 256 180 Q 256 180 240 196 Q 224 180 224 180 Q 240 164 256 180 Z" fill="#ffe040" stroke="#402000" stroke-width="1.5"/>\n'
    '</svg>\n'
    )

    _GOLDEN_BUNDLE = (
    '<!DOCTYPE html>\n'
    '<html>\n'
    '<head>\n'
    '<meta charset="utf-8">\n'
    '<title>flashx scene bundle</title>\n'
    '<style>body { margin: 0; }</style>\n'
    '</head>\n'
    '<body>\n'
    '<canvas id="stage" width="320" height="240"></canvas>\n'
    '<script>\n'
    '(function() {\n'
    'var ctx = document.getElementById("stage").getContext("2d");\n'
    'ctx.fillStyle = "rgb(16, 32, 64)";\n'
    'ctx.fillRect(0, 0, 320, 240);\n'
    'ctx.setTransform(1, 0, 0, 1, 80, 60);\n'
    'ctx.fillStyle = "rgba(0, 128, 255, 0.71)";\n'
    'ctx.beginPath();\n'
    'ctx.moveTo(110, 60);\n'
    'ctx.quadraticCurveTo(110, 60, 80, 90);\n'
    'ctx.quadraticCurveTo(50, 60, 50, 60);\n'
    'ctx.quadraticCurveTo(80, 30, 110, 60);\n'
    'ctx.closePath();\n'
    'ctx.fill();\n'
    'ctx.setTransform(0.5, 0, 0, 0.5, 92, 48);\n'
    'ctx.fillStyle = "rgba(255, 0, 0, 0.78)";\n'
    'ctx.beginPath();\n'
    'ctx.moveTo(94, 48);\n'
    'ctx.quadraticCurveTo(94, 48, 92, 50);\n'
    'ctx.quadraticCurveTo(90, 48, 90, 48);\n'
    'ctx.quadraticCurveTo(92, 46, 94, 48);\n'
    'ctx.closePath();\n'
    'ctx.fill();\n'
    'ctx.setTransform(0.5, 0, 0, 0.5, 68, 72);\n'
    'ctx.fillStyle = "rgba(255, 0, 0, 0.78)";\n'
    'ctx.beginPath();\n'
    'ctx.moveTo(70, 72);\n'
    'ctx.quadraticCurveTo(70, 72, 68, 74);\n'
    'ctx.quadraticCurveTo(66, 72, 66, 72);\n'
    'ctx.quadraticCurveTo(68, 70, 70, 72);\n'
    'ctx.closePath();\n'
    'ctx.fill();\n'
    'ctx.setTransform(2, 0, 0, 2, 240, 180);\n'
    'ctx.fillStyle = "rgb(255, 224, 64)";\n'
    'ctx.strokeStyle = "rgb(64, 32, 0)";\n'
    'ctx.lineWidth = 1.5;\n'
    'ctx.beginPath();\n'
    'ctx.moveTo(256, 180);\n'
    'ctx.quadraticCurveTo(256, 180, 240, 196);\n'
    'ctx.quadraticCurveTo(224, 180, 224, 180);\n'
    'ctx.quadraticCurveTo(240, 164, 256, 180);\n'
    'ctx.closePath();\n'
    'ctx.fill();\n'
    'ctx.stroke();\n'
    '})();\n'
    '</script>\n'
    '</body>\n'
    '</html>\n'
    )

    # rung011: surface bytes changed (grid repair + #tween-canvas overlay
    # positioning) — recomputed via the docs/E2E_FIXTURE.md recipe.
    _GOLDEN_SURFACE_SHA = "a83c7c053c3003ff3fc8114580602db3b9a5faff16f4c8a0fe714dacc3512f65"  # rung017: stage-frame pointer-events release + editable-target keydown guards join the surface chrome (docs/E2E_FIXTURE.md recipe)

    # ------------------------------------------------------------------
    # (a) saved document JSON — exact bytes
    # ------------------------------------------------------------------
    def test_golden_saved_document_json(tmp_path):
        p = tmp_path / "rich.flashx"
        save(_rich_doc(), str(p))
        assert p.read_bytes() == _GOLDEN_JSON.encode("utf-8")
        assert canonical_text(_rich_doc()) == _GOLDEN_JSON

    # ------------------------------------------------------------------
    # (b) SVG export — exact bytes
    # ------------------------------------------------------------------
    def test_golden_svg_export():
        assert export_svg(_rich_doc()) == _GOLDEN_SVG
        # deterministic emission: two calls, same bytes
        assert export_svg(_rich_doc()) == export_svg(_rich_doc())

    # ------------------------------------------------------------------
    # (c) canvas bundle — exact bytes
    # ------------------------------------------------------------------
    def test_golden_canvas_bundle():
        assert export_bundle(_rich_doc()) == _GOLDEN_BUNDLE
        assert export_bundle(_rich_doc()) == export_bundle(_rich_doc())

    # ------------------------------------------------------------------
    # (d) editor surface — exact bytes (sha256 master + containment)
    # ------------------------------------------------------------------
    def test_golden_editor_surface_bytes():
        out = surface_html(_rich_doc())
        assert hashlib.sha256(out.encode("utf-8")).hexdigest() == _GOLDEN_SURFACE_SHA
        # the surface embeds the canonical JSON verbatim — the JS-side
        # serialize entrypoint hands out the SAME bytes save() writes
        marker = '<script id="document-data" type="application/json">'
        assert marker + _GOLDEN_JSON + "</script>" in out
        # ... and the rung003 bundle verbatim (html-escaped)
        import html

        assert html.escape(_GOLDEN_BUNDLE, quote=True) in out
        # the save/load entrypoints are emitted
        assert "function fxSerialize()" in out
        assert "function fxLoad(text)" in out
        assert '<button id="serialize-doc">serialize</button>' in out

    # ------------------------------------------------------------------
    # full pipeline: save -> load -> re-emit everything, all bytes equal
    # ------------------------------------------------------------------
    def test_full_pipeline_roundtrip_bytes(tmp_path):
        p1 = tmp_path / "a.flashx"
        p2 = tmp_path / "b.flashx"
        save(_rich_doc(), str(p1))
        doc2 = load(str(p1))
        save(doc2, str(p2))
        assert p1.read_bytes() == p2.read_bytes()
        assert export_svg(doc2) == _GOLDEN_SVG
        assert export_bundle(doc2) == _GOLDEN_BUNDLE
        assert hashlib.sha256(surface_html(doc2).encode("utf-8")).hexdigest() == _GOLDEN_SURFACE_SHA

    # ------------------------------------------------------------------
    # distinct-input gate: different docs must not share golden bytes
    # ------------------------------------------------------------------
    def test_distinct_inputs_produce_distinct_bytes(tmp_path):
        other = _rich_doc()
        other.stage_width = 321  # stage size feeds every exporter
        assert canonical_text(other) != _GOLDEN_JSON
        assert export_svg(other) != _GOLDEN_SVG
        assert export_bundle(other) != _GOLDEN_BUNDLE
        assert (
            hashlib.sha256(surface_html(other).encode("utf-8")).hexdigest()
            != _GOLDEN_SURFACE_SHA
        )
