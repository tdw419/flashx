"""Golden-master tests for the deterministic canvas bundle exporter (rung003).

The expected strings below are PINNED LITERALS — computed once by hand
against the IR model and the byte-stability rules in export_bundle's
docstring, never generated at test time. Any byte change to the emitter
must be a deliberate, reviewed format change that updates these masters.

Rendering contract (mirrors export_svg so both stay visually equivalent):
- layers in order, depth slots ascending within a layer,
- keyframe shapes in list order, then placements by depth,
- parent*child matrix composition, applied via ctx.setTransform,
- quadratic Bezier edges emit moveTo/quadraticCurveTo (no flattening),
- floats: 2 decimals, trailing zeros stripped (same _fmt as export_svg),
- alpha 255 renders as plain rgb(r, g, b); otherwise rgba(..., a) with
  a = alpha/255 formatted to 2 decimals.
"""

import importlib.util

import pytest

HAS_EXP = importlib.util.find_spec("flashx_ir.export_bundle") is not None

if not HAS_EXP:

    def test_export_bundle_red_leg():
        assert False, "export_bundle not implemented yet (RED leg)"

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
    )
    from flashx_ir.export_bundle import export_bundle

    # ------------------------------------------------------------------
    # Fixtures: the exact documents the golden masters were pinned from.
    # ------------------------------------------------------------------
    def _empty_doc():
        return Document()

    def _translated_tri_doc():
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

    def _curve_doc():
        curve = Shape(
            fill=Color(0, 128, 255),
            outline=[
                QuadraticEdge(control=(0.0, 0.0), end=(50.0, 0.0)),
                QuadraticEdge(control=(100.0, 50.0), end=(100.0, 100.0)),
            ],
        )
        sym = LibrarySymbol(
            "c",
            Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[curve])]),
        )
        doc = Document(
            stage_width=150,
            stage_height=150,
            scene=Scene(library={"c": sym}, layers=[Layer("l")]),
        )
        doc.scene.layers[0].place(
            PlacedInstance("c", TransformMatrix.identity(), depth=1)
        )
        return doc

    def _nested_doc():
        inner = Shape(
            fill=Color(0, 0, 255),
            outline=[QuadraticEdge(control=(0.0, 0.0), end=(10.0, 0.0))],
        )
        outer = Shape(
            fill=Color(0, 128, 0),
            outline=[QuadraticEdge(control=(0.0, 0.0), end=(20.0, 0.0))],
        )
        sym_inner = LibrarySymbol(
            "inner",
            Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[inner])]),
        )
        sym_outer = LibrarySymbol(
            "outer",
            Timeline(
                frame_count=1,
                keyframes=[
                    Keyframe(
                        index=0,
                        shapes=[outer],
                        placements=[
                            PlacedInstance(
                                "inner", TransformMatrix(1, 0, 0, 1, 5, 5), depth=1
                            )
                        ],
                    )
                ],
            ),
        )
        doc = Document(
            stage_width=300,
            stage_height=300,
            scene=Scene(
                library={"inner": sym_inner, "outer": sym_outer},
                layers=[Layer("main")],
            ),
        )
        doc.scene.layers[0].place(
            PlacedInstance("outer", TransformMatrix(2, 0, 0, 2, 10, 10), depth=1)
        )
        return doc

    def _stroked_doc():
        stroked = Shape(
            fill=Color(255, 255, 255, 128),
            outline=[QuadraticEdge(control=(1.0, 2.0), end=(3.0, 4.5))],
            stroke_width=2.5,
            stroke_color=Color(255, 255, 0, 128),
        )
        sym = LibrarySymbol(
            "s",
            Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[stroked])]),
        )
        doc = Document(
            stage_width=10,
            stage_height=10,
            scene=Scene(library={"s": sym}, layers=[Layer("l")]),
        )
        doc.scene.layers[0].place(
            PlacedInstance("s", TransformMatrix.identity(), depth=1)
        )
        return doc

    # ------------------------------------------------------------------
    # Golden masters (pinned literal bytes)
    # ------------------------------------------------------------------
    def test_golden_empty_document():
        assert export_bundle(_empty_doc()) == (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head>\n"
            '<meta charset="utf-8">\n'
            "<title>flashx scene bundle</title>\n"
            "<style>body { margin: 0; }</style>\n"
            "</head>\n"
            "<body>\n"
            '<canvas id="stage" width="550" height="400"></canvas>\n'
            "<script>\n"
            "(function() {\n"
            'var ctx = document.getElementById("stage").getContext("2d");\n'
            'ctx.fillStyle = "rgb(255, 255, 255)";\n'
            "ctx.fillRect(0, 0, 550, 400);\n"
            "})();\n"
            "</script>\n"
            "</body>\n"
            "</html>\n"
        )

    def test_golden_shape_with_transform():
        assert export_bundle(_translated_tri_doc()) == (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head>\n"
            '<meta charset="utf-8">\n'
            "<title>flashx scene bundle</title>\n"
            "<style>body { margin: 0; }</style>\n"
            "</head>\n"
            "<body>\n"
            '<canvas id="stage" width="200" height="100"></canvas>\n'
            "<script>\n"
            "(function() {\n"
            'var ctx = document.getElementById("stage").getContext("2d");\n'
            'ctx.fillStyle = "rgb(0, 0, 0)";\n'
            "ctx.fillRect(0, 0, 200, 100);\n"
            "ctx.setTransform(1, 0, 0, 1, 100, 20);\n"
            'ctx.fillStyle = "rgb(255, 0, 0)";\n'
            "ctx.beginPath();\n"
            "ctx.moveTo(110, 30);\n"
            "ctx.quadraticCurveTo(110, 30, 190, 30);\n"
            "ctx.quadraticCurveTo(190, 30, 150, 100);\n"
            "ctx.quadraticCurveTo(150, 100, 110, 30);\n"
            "ctx.closePath();\n"
            "ctx.fill();\n"
            "})();\n"
            "</script>\n"
            "</body>\n"
            "</html>\n"
        )

    def test_golden_quadratic_edge_statements():
        assert export_bundle(_curve_doc()) == (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head>\n"
            '<meta charset="utf-8">\n'
            "<title>flashx scene bundle</title>\n"
            "<style>body { margin: 0; }</style>\n"
            "</head>\n"
            "<body>\n"
            '<canvas id="stage" width="150" height="150"></canvas>\n'
            "<script>\n"
            "(function() {\n"
            'var ctx = document.getElementById("stage").getContext("2d");\n'
            'ctx.fillStyle = "rgb(255, 255, 255)";\n'
            "ctx.fillRect(0, 0, 150, 150);\n"
            "ctx.setTransform(1, 0, 0, 1, 0, 0);\n"
            'ctx.fillStyle = "rgb(0, 128, 255)";\n'
            "ctx.beginPath();\n"
            "ctx.moveTo(0, 0);\n"
            "ctx.quadraticCurveTo(0, 0, 50, 0);\n"
            "ctx.quadraticCurveTo(100, 50, 100, 100);\n"
            "ctx.closePath();\n"
            "ctx.fill();\n"
            "})();\n"
            "</script>\n"
            "</body>\n"
            "</html>\n"
        )

    def test_golden_symbol_nesting_composed_transform():
        # outer@ (2,0,0,2,10,10) drawn directly; inner composed to
        # parent*child = (2,0,0,2,20,20) — same composition as export_svg.
        assert export_bundle(_nested_doc()) == (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head>\n"
            '<meta charset="utf-8">\n'
            "<title>flashx scene bundle</title>\n"
            "<style>body { margin: 0; }</style>\n"
            "</head>\n"
            "<body>\n"
            '<canvas id="stage" width="300" height="300"></canvas>\n'
            "<script>\n"
            "(function() {\n"
            'var ctx = document.getElementById("stage").getContext("2d");\n'
            'ctx.fillStyle = "rgb(255, 255, 255)";\n'
            "ctx.fillRect(0, 0, 300, 300);\n"
            "ctx.setTransform(2, 0, 0, 2, 10, 10);\n"
            'ctx.fillStyle = "rgb(0, 128, 0)";\n'
            "ctx.beginPath();\n"
            "ctx.moveTo(10, 10);\n"
            "ctx.quadraticCurveTo(10, 10, 50, 10);\n"
            "ctx.closePath();\n"
            "ctx.fill();\n"
            "ctx.setTransform(2, 0, 0, 2, 20, 20);\n"
            'ctx.fillStyle = "rgb(0, 0, 255)";\n'
            "ctx.beginPath();\n"
            "ctx.moveTo(20, 20);\n"
            "ctx.quadraticCurveTo(20, 20, 40, 20);\n"
            "ctx.closePath();\n"
            "ctx.fill();\n"
            "})();\n"
            "</script>\n"
            "</body>\n"
            "</html>\n"
        )

    def test_golden_rgba_vs_rgb_color_forms():
        # alpha 128 -> rgba form with a=0.5; alpha 255 background -> rgb form.
        assert export_bundle(_stroked_doc()) == (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head>\n"
            '<meta charset="utf-8">\n'
            "<title>flashx scene bundle</title>\n"
            "<style>body { margin: 0; }</style>\n"
            "</head>\n"
            "<body>\n"
            '<canvas id="stage" width="10" height="10"></canvas>\n'
            "<script>\n"
            "(function() {\n"
            'var ctx = document.getElementById("stage").getContext("2d");\n'
            'ctx.fillStyle = "rgb(255, 255, 255)";\n'
            "ctx.fillRect(0, 0, 10, 10);\n"
            "ctx.setTransform(1, 0, 0, 1, 0, 0);\n"
            'ctx.fillStyle = "rgba(255, 255, 255, 0.5)";\n'
            'ctx.strokeStyle = "rgba(255, 255, 0, 0.5)";\n'
            "ctx.lineWidth = 2.5;\n"
            "ctx.beginPath();\n"
            "ctx.moveTo(1, 2);\n"
            "ctx.quadraticCurveTo(1, 2, 3, 4.5);\n"
            "ctx.closePath();\n"
            "ctx.fill();\n"
            "ctx.stroke();\n"
            "})();\n"
            "</script>\n"
            "</body>\n"
            "</html>\n"
        )

    # ------------------------------------------------------------------
    # Behavior gates (anti-tautology: distinct documents -> distinct bytes)
    # ------------------------------------------------------------------
    def test_determinism_export_twice_byte_equal():
        doc = _nested_doc()
        first = export_bundle(doc)
        second = export_bundle(doc)
        assert first == second
        assert len(first) > 0

    def test_distinct_documents_emit_distinct_bytes():
        outs = {
            export_bundle(_empty_doc()),
            export_bundle(_translated_tri_doc()),
            export_bundle(_curve_doc()),
            export_bundle(_nested_doc()),
        }
        # >=3 DISTINCT outputs for distinct inputs: a broken reader that
        # emits the same bytes for everything must fail here first.
        assert len(outs) >= 3

    def test_alpha_255_renders_rgb_form_only():
        # In _translated_tri_doc every color is a=255: no rgba() anywhere.
        out = export_bundle(_translated_tri_doc())
        assert "rgba(" not in out
        assert out.count('ctx.fillStyle = "rgb(') == 2
        # In _stroked_doc the translucent colors render the rgba form.
        assert export_bundle(_stroked_doc()).count("rgba(") == 2

    def test_no_flattening_no_line_segments():
        # Quadratic edges stay native: curveTo pairs, zero lineTo calls.
        out = export_bundle(_curve_doc())
        assert out.count("ctx.quadraticCurveTo(") == 2
        assert out.count("ctx.moveTo(") == 1
        assert "ctx.lineTo(" not in out

    def test_unknown_symbol_raises():
        doc = Document(scene=Scene(layers=[Layer("l")]))
        doc.scene.layers[0].place(
            PlacedInstance("ghost", TransformMatrix.identity(), depth=1)
        )
        with pytest.raises(ValueError, match="unknown symbol"):
            export_bundle(doc)
