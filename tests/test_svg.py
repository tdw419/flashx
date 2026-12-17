"""Golden-master tests for the deterministic SVG exporter (rung002).

The expected strings below are PINNED LITERALS — computed once by hand
against the IR model and the byte-stability rules in export_svg's
docstring, never generated at test time. Any byte change to the emitter
must be a deliberate, reviewed format change that updates these masters.
"""

import importlib.util

import pytest

HAS_EXP = importlib.util.find_spec("flashx_ir.export_svg") is not None

if not HAS_EXP:

    def test_export_svg_red_leg():
        assert False, "export_svg not implemented yet (RED leg)"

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
    from flashx_ir.export_svg import export_svg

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
        assert export_svg(_empty_doc()) == (
            '<svg xmlns="http://www.w3.org/2000/svg" width="550" height="400" '
            'viewBox="0 0 550 400">\n'
            '<rect x="0" y="0" width="550" height="400" fill="#ffffff"/>\n'
            "</svg>\n"
        )

    def test_golden_shape_with_transform():
        assert export_svg(_translated_tri_doc()) == (
            '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100" '
            'viewBox="0 0 200 100">\n'
            '<rect x="0" y="0" width="200" height="100" fill="#000000"/>\n'
            '<path d="M 110 30 Q 110 30 190 30 Q 190 30 150 100 Q 150 100 110 30 Z" '
            'fill="#ff0000"/>\n'
            "</svg>\n"
        )

    def test_golden_quadratic_edge_path_data():
        assert export_svg(_curve_doc()) == (
            '<svg xmlns="http://www.w3.org/2000/svg" width="150" height="150" '
            'viewBox="0 0 150 150">\n'
            '<rect x="0" y="0" width="150" height="150" fill="#ffffff"/>\n'
            '<path d="M 0 0 Q 0 0 50 0 Q 100 50 100 100 Z" fill="#0080ff"/>\n'
            "</svg>\n"
        )

    def test_golden_symbol_nesting():
        assert export_svg(_nested_doc()) == (
            '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="300" '
            'viewBox="0 0 300 300">\n'
            '<rect x="0" y="0" width="300" height="300" fill="#ffffff"/>\n'
            '<path d="M 10 10 Q 10 10 50 10 Z" fill="#008000"/>\n'
            '<path d="M 20 20 Q 20 20 40 20 Z" fill="#0000ff"/>\n'
            "</svg>\n"
        )

    def test_golden_fill_stroke_opacity_attrs():
        assert export_svg(_stroked_doc()) == (
            '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" '
            'viewBox="0 0 10 10">\n'
            '<rect x="0" y="0" width="10" height="10" fill="#ffffff"/>\n'
            '<path d="M 1 2 Q 1 2 3 4.5 Z" fill="#ffffff" fill-opacity="0.5" '
            'stroke="#ffff00" stroke-opacity="0.5" stroke-width="2.5"/>\n'
            "</svg>\n"
        )

    # ------------------------------------------------------------------
    # Behavior gates (anti-tautology: distinct documents -> distinct bytes)
    # ------------------------------------------------------------------
    def test_determinism_export_twice_byte_equal():
        doc = _nested_doc()
        first = export_svg(doc)
        second = export_svg(doc)
        assert first == second
        assert len(first) > 0

    def test_distinct_documents_emit_distinct_bytes():
        outs = {
            export_svg(_empty_doc()),
            export_svg(_translated_tri_doc()),
            export_svg(_curve_doc()),
            export_svg(_nested_doc()),
        }
        # >=3 DISTINCT outputs for distinct inputs: a broken reader that
        # emits the same bytes for everything must fail here first.
        assert len(outs) >= 3

    def test_alpha_255_omits_opacity_attribute():
        out = export_svg(_translated_tri_doc())
        assert "opacity" not in out  # all colors in that doc are a=255
        assert 'fill-opacity="0.5"' in export_svg(_stroked_doc())

    def test_unknown_symbol_raises():
        doc = Document(scene=Scene(layers=[Layer("l")]))
        doc.scene.layers[0].place(
            PlacedInstance("ghost", TransformMatrix.identity(), depth=1)
        )
        with pytest.raises(ValueError, match="unknown symbol"):
            export_svg(doc)

    def test_symbol_cycle_raises():
        sym = LibrarySymbol(
            "selfy",
            Timeline(
                frame_count=1,
                keyframes=[
                    Keyframe(
                        index=0,
                        placements=[
                            PlacedInstance("selfy", TransformMatrix.identity(), depth=1)
                        ],
                    )
                ],
            ),
        )
        doc = Document(scene=Scene(library={"selfy": sym}, layers=[Layer("l")]))
        doc.scene.layers[0].place(
            PlacedInstance("selfy", TransformMatrix.identity(), depth=1)
        )
        with pytest.raises(ValueError, match="symbol cycle"):
            export_svg(doc)
