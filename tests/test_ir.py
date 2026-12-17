"""rung001 — internal IR document model: construction + JSON round-trip.

RED-LEG IDIOM: on the unpatched tree the package is absent; this file must
then fail with an assertion (pytest rc=1), never a collection error (rc=2).
"""

import importlib.util
import json

import pytest

HAS_PKG = importlib.util.find_spec("flashx_ir") is not None

if not HAS_PKG:

    def test_flashx_ir_red_leg():
        assert False, "flashx_ir not implemented yet (RED leg)"

else:
    from flashx_ir.model import (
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

    def roundtrip(obj, cls):
        """serialize -> deserialize -> serialize must be byte-equal."""
        s1 = obj.to_json()
        restored = cls.from_json(s1)
        s2 = restored.to_json()
        assert s1 == s2, "round-trip not byte-equal"
        return restored

    # ------------------------------------------------------------------
    # Color
    # ------------------------------------------------------------------
    def test_color_roundtrip_and_distinct_inputs():
        red = Color(r=255, g=0, b=0, a=255)
        translucent = Color(r=255, g=0, b=0, a=128)
        # distinct-input gate: distinct colors must serialize differently
        assert red.to_json() != translucent.to_json()
        assert red.a == 255
        restored = roundtrip(translucent, Color)
        assert restored == translucent
        # deterministic key order
        data = json.loads(red.to_json())
        assert data == {"a": 255, "b": 0, "g": 0, "r": 255}
        assert list(json.loads(red.to_json()).keys()) == sorted(
            ["a", "b", "g", "r"]
        )

    def test_color_json_has_no_nan_or_timestamps():
        s = Color(r=1, g=2, b=3, a=4).to_json()
        assert "NaN" not in s
        assert "timestamp" not in s.lower()

    # ------------------------------------------------------------------
    # TransformMatrix
    # ------------------------------------------------------------------
    def test_transform_matrix_roundtrip():
        m = TransformMatrix(a=1.0, b=0.0, c=0.0, d=1.0, tx=10.5, ty=-3.25)
        restored = roundtrip(m, TransformMatrix)
        assert restored == m
        scaled = TransformMatrix(a=2.0, b=0.0, c=0.0, d=3.0, tx=0.0, ty=0.0)
        assert m.to_json() != scaled.to_json()

    # ------------------------------------------------------------------
    # QuadraticEdge
    # ------------------------------------------------------------------
    def test_quadratic_edge_roundtrip_and_composition():
        e1 = QuadraticEdge(control=(10.0, 20.0), end=(30.0, 40.0))
        e2 = QuadraticEdge(control=(30.0, 40.0), end=(50.0, 10.0))
        # distinct-input gate: distinct edges serialize differently
        assert e1.to_json() != e2.to_json()
        restored = roundtrip(e1, QuadraticEdge)
        assert restored == e1
        # composable: e2 continues where e1 ends (a two-edge outline)
        outline = [e1, e2]
        assert outline[1].control == outline[0].end
        rt = [QuadraticEdge.from_json(e.to_json()) for e in outline]
        assert [(x.control, x.end) for x in rt] == [
            (x.control, x.end) for x in outline
        ]

    # ------------------------------------------------------------------
    # Shape
    # ------------------------------------------------------------------
    def test_shape_roundtrip_with_fill_stroke_outline():
        edge = QuadraticEdge(control=(0.0, 0.0), end=(10.0, 0.0))
        shape = Shape(
            fill=Color(r=255, g=128, b=0, a=255),
            stroke_width=2.5,
            stroke_color=Color(r=0, g=0, b=0, a=255),
            outline=[edge, QuadraticEdge(control=(10.0, 0.0), end=(0.0, 0.0))],
        )
        restored = roundtrip(shape, Shape)
        assert restored == shape
        assert restored.fill.r == 255
        assert restored.stroke_width == 2.5
        assert len(restored.outline) == 2

    def test_shape_defaults_stroke_optional():
        shape = Shape(fill=Color(r=1, g=2, b=3, a=255), outline=[])
        s = shape.to_json()
        # omitted stroke stays omitted across the round trip
        restored = Shape.from_json(s)
        assert restored.stroke_width is None
        assert restored.stroke_color is None
        assert restored.outline == []

    # ------------------------------------------------------------------
    # PlacedInstance
    # ------------------------------------------------------------------
    def test_placed_instance_roundtrip():
        inst = PlacedInstance(
            symbol_name="gear",
            transform=TransformMatrix(a=1.0, b=0.0, c=0.0, d=1.0, tx=5.0, ty=5.0),
            depth=3,
        )
        restored = roundtrip(inst, PlacedInstance)
        assert restored == inst
        assert restored.symbol_name == "gear"
        assert restored.depth == 3
        deeper = PlacedInstance(
            symbol_name="gear",
            transform=TransformMatrix(
                a=1.0, b=0.0, c=0.0, d=1.0, tx=5.0, ty=5.0
            ),
            depth=4,
        )
        assert inst.to_json() != deeper.to_json()

    # ------------------------------------------------------------------
    # Layer: ordered display-list depth slots
    # ------------------------------------------------------------------
    def _instance(depth):
        return PlacedInstance(
            symbol_name="sym",
            transform=TransformMatrix.identity(),
            depth=depth,
        )

    def test_layer_depth_slots_roundtrip_preserves_order():
        layer = Layer(name="bg")
        layer.place(_instance(1))
        layer.place(_instance(5))
        layer.place(_instance(3))
        # slots keyed by int depth
        assert set(layer.slots.keys()) == {1, 3, 5}
        restored = roundtrip(layer, Layer)
        assert restored.slots == layer.slots
        # ordering by depth is preserved across the round trip
        assert sorted(restored.slots.keys()) == [1, 3, 5]
        assert restored.slots[3].depth == 3

    def test_layer_place_rejects_duplicate_depth():
        layer = Layer(name="fg")
        layer.place(_instance(2))
        with pytest.raises(ValueError):
            layer.place(_instance(2))

    # ------------------------------------------------------------------
    # Keyframe / TweenSpan / Timeline
    # ------------------------------------------------------------------
    def test_keyframe_and_tween_span_roundtrip():
        kf = Keyframe(index=0, placements=[_instance(1)])
        tween = TweenSpan(kind="motion", start_index=0, end_index=12)
        kf_rt = roundtrip(kf, Keyframe)
        assert kf_rt == kf
        assert kf_rt.placements[0].depth == 1
        tween_rt = roundtrip(tween, TweenSpan)
        assert tween_rt == tween
        assert tween_rt.kind == "motion"
        shape_tween = TweenSpan(kind="shape", start_index=0, end_index=12)
        assert shape_tween.to_json() != tween.to_json()

    def test_tween_span_rejects_unknown_kind():
        with pytest.raises(ValueError):
            TweenSpan(kind="skew", start_index=0, end_index=5)

    def test_timeline_roundtrip_keyframes_and_spans():
        tl = Timeline(frame_count=24)
        tl.keyframes.append(Keyframe(index=0, placements=[_instance(1)]))
        tl.keyframes.append(Keyframe(index=12, placements=[_instance(1)]))
        tl.spans.append(TweenSpan(kind="motion", start_index=0, end_index=12))
        restored = roundtrip(tl, Timeline)
        assert restored == tl
        assert restored.frame_count == 24
        assert [kf.index for kf in restored.keyframes] == [0, 12]
        assert restored.spans[0].start_index == 0
        assert restored.spans[0].end_index == 12

    def test_timeline_rejects_span_without_matching_keyframes():
        tl = Timeline(frame_count=24)
        tl.keyframes.append(Keyframe(index=0))
        # end_index 12 has no keyframe
        with pytest.raises(ValueError):
            tl.add_span(TweenSpan(kind="shape", start_index=0, end_index=12))

    # ------------------------------------------------------------------
    # LibrarySymbol: nested timeline, symbol-in-symbol >= 2 levels
    # ------------------------------------------------------------------
    def test_library_symbol_roundtrip_with_nested_timeline():
        inner_tl = Timeline(frame_count=6)
        inner_tl.keyframes.append(Keyframe(index=0, placements=[_instance(1)]))
        inner = LibrarySymbol(name="cog", timeline=inner_tl)
        inner_rt = roundtrip(inner, LibrarySymbol)
        assert inner_rt == inner
        assert inner_rt.timeline.keyframes[0].index == 0

    def test_symbol_in_symbol_nesting_two_levels():
        # level 1: outer symbol's timeline places the inner symbol
        inner_tl = Timeline(frame_count=6)
        inner_tl.keyframes.append(
            Keyframe(index=0, placements=[_instance(1)])
        )
        outer_tl = Timeline(frame_count=12)
        outer_tl.keyframes.append(
            Keyframe(
                index=0,
                placements=[
                    PlacedInstance(
                        symbol_name="cog",
                        transform=TransformMatrix.identity(),
                        depth=1,
                    )
                ],
            )
        )
        outer = LibrarySymbol(name="gearbox", timeline=outer_tl)
        outer_rt = roundtrip(outer, LibrarySymbol)
        assert outer_rt.timeline.keyframes[0].placements[0].symbol_name == "cog"

        # level 2 proven at document scope: library holds both symbols and
        # the outer one references the inner by name through its timeline
        lib = {"cog": LibrarySymbol(name="cog", timeline=inner_tl),
               "gearbox": outer}
        scene = Scene(layers=[Layer(name="main")], library=lib)
        doc = Document(scene=scene)
        doc_rt = roundtrip(doc, Document)
        assert "cog" in doc_rt.scene.library
        placed = doc_rt.scene.library["gearbox"].timeline.keyframes[0]
        assert placed.placements[0].symbol_name == "cog"
        assert (
            doc_rt.scene.library["cog"].timeline.keyframes[0].placements[0].depth
            == 1
        )

    # ------------------------------------------------------------------
    # Document: defaults 550x400 @ 12fps, scene with layers + library
    # ------------------------------------------------------------------
    def test_document_defaults():
        doc = Document()
        assert doc.stage_width == 550
        assert doc.stage_height == 400
        assert doc.frame_rate == 12
        assert doc.background_color == Color(r=255, g=255, b=255, a=255)
        assert doc.scene.layers == []
        assert doc.scene.library == {}

    def test_document_roundtrip_full_population():
        doc = Document(
            stage_width=800,
            stage_height=600,
            frame_rate=24,
            background_color=Color(r=16, g=32, b=64, a=255),
        )
        doc.scene.layers.append(Layer(name="bg"))
        doc.scene.layers[0].place(_instance(1))
        doc.scene.library["sym"] = LibrarySymbol(
            name="sym", timeline=Timeline(frame_count=1)
        )
        restored = roundtrip(doc, Document)
        assert restored == doc
        assert restored.stage_width == 800
        assert restored.frame_rate == 24
        assert restored.scene.layers[0].slots[1].symbol_name == "sym"

    # ------------------------------------------------------------------
    # Determinism: repeated serialization is byte-identical
    # ------------------------------------------------------------------
    def test_deterministic_json_repeated_serialization():
        doc = Document()
        doc.scene.layers.append(Layer(name="l"))
        doc.scene.layers[0].place(_instance(2))
        doc.scene.library["s"] = LibrarySymbol(
            name="s",
            timeline=Timeline(frame_count=1),
        )
        s1 = doc.to_json()
        s2 = Document.from_json(s1).to_json()
        s3 = Document.from_json(s2).to_json()
        assert s1 == s2 == s3
        parsed = json.loads(s1)
        # stable key order: top-level keys sorted
        assert list(parsed.keys()) == sorted(parsed.keys())

    def test_json_output_no_nan_no_timestamps():
        doc = Document()
        s = doc.to_json()
        assert "NaN" not in s
        assert "Infinity" not in s
        assert "timestamp" not in s.lower()
        assert "created" not in s.lower()

    # ------------------------------------------------------------------
    # rung008 — IR extensions round-trip: PlacedInstance.alpha,
    # TweenSpan.easing (extended in place from the rung001 round-trips)
    # ------------------------------------------------------------------
    def test_placed_instance_alpha_round_trip():
        p = PlacedInstance(
            "sym", TransformMatrix.identity(), depth=3, alpha=128.5
        )
        s1 = p.to_json()
        restored = PlacedInstance.from_json(s1)
        s2 = restored.to_json()
        assert s1 == s2, "round-trip not byte-equal"
        assert restored.alpha == 128.5

    def test_placed_instance_alpha_legacy_default():
        # pre-rung008 JSON bytes carry no alpha key: default 255 (opaque)
        legacy = (
            '{"depth":1,"symbol_name":"s",'
            '"transform":{"a":1.0,"b":0.0,"c":0.0,"d":1.0,"tx":0.0,"ty":0.0}}'
        )
        assert PlacedInstance.from_json(legacy).alpha == 255.0

    def test_placed_instance_alpha_bounds():
        with pytest.raises(ValueError):
            PlacedInstance("s", TransformMatrix.identity(), depth=1, alpha=300.0)
        with pytest.raises(ValueError):
            PlacedInstance("s", TransformMatrix.identity(), depth=1, alpha=-1.0)
        with pytest.raises(TypeError):
            PlacedInstance("s", TransformMatrix.identity(), depth=1, alpha="50")

    def test_tween_span_easing_round_trip():
        span = TweenSpan("motion", 0, 5, easing="ease_in")
        s1 = span.to_json()
        restored = TweenSpan.from_json(s1)
        s2 = restored.to_json()
        assert s1 == s2, "round-trip not byte-equal"
        assert restored.easing == "ease_in"

    def test_tween_span_easing_legacy_default():
        # pre-rung008 span JSON bytes carry no easing key: default linear
        legacy = '{"end_index":5,"kind":"shape","start_index":0}'
        assert TweenSpan.from_json(legacy).easing == "linear"
        with pytest.raises(ValueError):
            TweenSpan("motion", 0, 5, easing="bounce")
