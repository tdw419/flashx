"""Golden tests for the rung005 stage selection grammar.

Covers: hit testing (topmost = highest depth slot), shift-click toggle
(first-selected order preserved), marquee intersection, selection handles
for a known bbox, per-type Properties field sets (shape / symbol
instance / document-level), and determinism of the extended surface
bytes (selection overlay data + read-only props region).

RED-LEG IDIOM (binding): the negative leg branches on the new modules —
a bare import of a not-yet-existing module would be a collection error
(rc=2), which the verifier refuses. Real geometry tests run only when
BOTH new modules exist.
"""

import importlib.util
import json

_HAS_SEL = importlib.util.find_spec("flashx_shell.selection") is not None
_HAS_PROPS = importlib.util.find_spec("flashx_shell.properties") is not None

if not (_HAS_SEL and _HAS_PROPS):

    def test_selection_red_leg():
        assert False, (
            "flashx_shell.selection / flashx_shell.properties not "
            "implemented yet (RED leg)"
        )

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
    from flashx_shell.properties import fields_for
    from flashx_shell.selection import Selection, handles
    from flashx_shell.surface import surface_html

    # ------------------------------------------------------------------
    # Fixtures
    # ------------------------------------------------------------------
    def _sq_doc():
        sq = Shape(
            fill=Color(0, 128, 255),
            outline=[
                QuadraticEdge(control=(0.0, 0.0), end=(100.0, 0.0)),
                QuadraticEdge(control=(100.0, 0.0), end=(100.0, 100.0)),
                QuadraticEdge(control=(100.0, 100.0), end=(0.0, 100.0)),
                QuadraticEdge(control=(0.0, 100.0), end=(0.0, 0.0)),
            ],
        )
        sym = LibrarySymbol(
            "sq",
            Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[sq])]),
        )
        doc = Document(
            stage_width=200,
            stage_height=100,
            background_color=Color(0, 0, 0),
            scene=Scene(library={"sq": sym}, layers=[Layer("l0")]),
        )
        # Two overlapping 100x100 squares: depth 1 at x=0, depth 2 at x=50.
        # Overlap band: 50 <= x <= 100.
        doc.scene.layers[0].place(
            PlacedInstance("sq", TransformMatrix(1, 0, 0, 1, 0, 0), depth=1)
        )
        doc.scene.layers[0].place(
            PlacedInstance("sq", TransformMatrix(1, 0, 0, 1, 50, 0), depth=2)
        )
        return doc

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
    # Hit testing: topmost = highest depth slot wins
    # ------------------------------------------------------------------
    def test_hit_test_topmost_depth_wins_in_overlap():
        sel = Selection(_sq_doc())
        # (75, 50) is inside both bboxes; depth 2 (highest slot) must win.
        assert sel.click(75, 50) == (0, 2)
        assert sel.selected_ids == [(0, 2)]

    def test_hit_test_outside_overlap_picks_lower_instance():
        sel = Selection(_sq_doc())
        # (10, 10) is only inside the depth-1 bbox.
        assert sel.click(10, 10) == (0, 1)
        assert sel.selected_ids == [(0, 1)]

    def test_hit_test_distinct_inputs_distinct_results():
        sel = Selection(_sq_doc())
        a = sel.click(10, 10)  # only depth 1
        b = sel.click(75, 50)  # overlap -> depth 2
        c = sel.click(175, 50)  # inside neither -> None
        assert len({a, b, c}) == 3, (a, b, c)
        assert (a, b, c) == ((0, 1), (0, 2), None)

    def test_hit_test_empty_stage_returns_none():
        sel = Selection(Document())
        assert sel.click(100, 200) is None
        assert sel.selected_ids == []

    # ------------------------------------------------------------------
    # Instance bbox: axis-aligned bbox of transformed outline points
    # ------------------------------------------------------------------
    def test_instance_bbox_identity_and_translated():
        sel = Selection(_sq_doc())
        assert sel.instance_bbox((0, 1)) == (0.0, 0.0, 100.0, 100.0)
        assert sel.instance_bbox((0, 2)) == (50.0, 0.0, 150.0, 100.0)

    def test_instance_bbox_under_scaled_transform():
        doc = _sq_doc()
        doc.scene.layers[0].slots[2].transform = TransformMatrix(2, 0, 0, 3, 50, 0)
        sel = Selection(doc)
        assert sel.instance_bbox((0, 2)) == (50.0, 0.0, 250.0, 300.0)

    # ------------------------------------------------------------------
    # Shift-click: toggle membership, first-selected order preserved
    # ------------------------------------------------------------------
    def test_shift_click_toggles_membership_preserving_order():
        sel = Selection(_sq_doc())
        assert sel.click(10, 10) == (0, 1)
        assert sel.shift_click(75, 50) == [(0, 1), (0, 2)]
        assert sel.shift_click(75, 50) == [(0, 1)]

    def test_shift_click_preserves_first_selected_order_reversed():
        sel = Selection(_sq_doc())
        assert sel.click(75, 50) == (0, 2)
        assert sel.shift_click(10, 10) == [(0, 2), (0, 1)]

    def test_shift_click_no_hit_is_noop():
        sel = Selection(_sq_doc())
        assert sel.click(10, 10) == (0, 1)
        assert sel.shift_click(175, 50) == [(0, 1)]

    # ------------------------------------------------------------------
    # Marquee: every instance whose bbox intersects the rect
    # ------------------------------------------------------------------
    def test_marquee_selects_intersecting_in_stage_order():
        sel = Selection(_sq_doc())
        assert sel.marquee((40.0, -10.0, 160.0, 110.0)) == [(0, 1), (0, 2)]

    def test_marquee_empty_rect_selects_nothing():
        sel = Selection(_sq_doc())
        assert sel.marquee((180.0, 180.0, 300.0, 300.0)) == []
        assert sel.selected_ids == []

    def test_marquee_replaces_previous_selection():
        sel = Selection(_sq_doc())
        sel.click(10, 10)
        assert sel.marquee((180.0, 180.0, 300.0, 300.0)) == []
        assert sel.selected_ids == []

    def test_marquee_touching_edge_counts_as_intersection():
        sel = Selection(_sq_doc())
        # rect edge exactly on instance edge (x=100 for depth 1's right edge)
        assert sel.marquee((100.0, 0.0, 180.0, 50.0)) == [(0, 1), (0, 2)]

    # ------------------------------------------------------------------
    # Handles: 8 points of a bbox, roles nw/n/ne/e/se/s/sw/w
    # ------------------------------------------------------------------
    def test_handles_known_bbox_exact_positions():
        assert handles((10.0, 20.0, 50.0, 100.0)) == [
            (10.0, 20.0, "nw"),
            (30.0, 20.0, "n"),
            (50.0, 20.0, "ne"),
            (50.0, 60.0, "e"),
            (50.0, 100.0, "se"),
            (30.0, 100.0, "s"),
            (10.0, 100.0, "sw"),
            (10.0, 60.0, "w"),
        ]

    def test_handles_roles_complete_and_distinct():
        hs = handles((0.0, 0.0, 100.0, 100.0))
        assert [role for _, _, role in hs] == [
            "nw", "n", "ne", "e", "se", "s", "sw", "w",
        ]
        assert len({(x, y) for x, y, _ in hs}) == 8

    def test_combined_bbox_and_handles_of_selection():
        sel = Selection(_sq_doc())
        sel.click(75, 50)  # depth 2 only
        assert sel.combined_bbox() == (50.0, 0.0, 150.0, 100.0)
        assert [r for _, _, r in handles(sel.combined_bbox())] == [
            "nw", "n", "ne", "e", "se", "s", "sw", "w",
        ]

    def test_combined_bbox_union_of_two_members():
        sel = Selection(_sq_doc())
        sel.click(10, 10)
        sel.shift_click(75, 50)
        assert sel.combined_bbox() == (0.0, 0.0, 150.0, 100.0)

    def test_combined_bbox_empty_selection_is_none():
        assert Selection(_sq_doc()).combined_bbox() is None

    # ------------------------------------------------------------------
    # Properties field sets per type
    # ------------------------------------------------------------------
    def test_fields_for_shape_fill_stroke_stroke_width():
        shape = Shape(fill=Color(255, 0, 0), outline=[
            QuadraticEdge(control=(0.0, 0.0), end=(10.0, 0.0)),
        ])
        assert fields_for(shape) == [
            ("fill", "color", "#ff0000"),
            ("stroke", "color", None),
            ("stroke-width", "number", None),
        ]

    def test_fields_for_shape_with_stroke_values_from_ir():
        shape = Shape(
            fill=Color(255, 0, 0),
            outline=[QuadraticEdge(control=(0.0, 0.0), end=(10.0, 0.0))],
            stroke_width=2.5,
            stroke_color=Color(0, 0, 255),
        )
        assert fields_for(shape) == [
            ("fill", "color", "#ff0000"),
            ("stroke", "color", "#0000ff"),
            ("stroke-width", "number", 2.5),
        ]

    def test_fields_for_placed_instance_bbox_fields():
        # tri at translate(100, 20): outline bbox (10,10)-(90,80) shifted
        # -> stage bbox (110, 30)-(190, 100)
        # rung016: the field set now LEADS with the rung013 name carrier
        # (unnamed instance -> "").
        assert fields_for(_tri_doc().scene.layers[0].slots[1], _tri_doc()) == [
            ("name", "text", ""),
            ("x", "number", 110.0),
            ("y", "number", 30.0),
            ("width", "number", 80.0),
            ("height", "number", 70.0),
        ]

    def test_fields_for_document_level_stage_fps_background():
        doc = _tri_doc()
        assert fields_for(None, doc) == [
            ("stage-width", "number", 200),
            ("stage-height", "number", 100),
            ("frame-rate", "number", 12),
            ("background", "color", "#000000"),
        ]

    def test_fields_for_document_instance_dispatches_same_set():
        doc = _tri_doc()
        assert fields_for(doc) == fields_for(None, doc)

    def test_fields_for_distinct_types_produce_distinct_sets():
        doc = _sq_doc()
        shape = doc.scene.library["sq"].timeline.keyframes[0].shapes[0]
        sets = {
            tuple(n for n, _, _ in fields_for(shape)),
            tuple(n for n, _, _ in fields_for(doc.scene.layers[0].slots[1], doc)),
            tuple(n for n, _, _ in fields_for(None, doc)),
        }
        assert len(sets) == 3, sets

    # ------------------------------------------------------------------
    # Extended surface: selection overlay data + read-only props region
    # ------------------------------------------------------------------
    def _selection_payload(out: str) -> dict:
        marker = '<script id="selection-data" type="application/json">'
        start = out.index(marker) + len(marker)
        end = out.index("</script>", start)
        return json.loads(out[start:end])

    def test_surface_emits_selection_layer_instances_and_props():
        out = surface_html(_sq_doc())
        assert '<canvas id="selection-overlay" width="200" height="100">' in out
        payload = _selection_payload(out)
        assert payload["selection"] is None
        assert payload["handles"] == []
        assert payload["instances"] == [
            {"bbox": ["0", "0", "100", "100"], "depth": 1, "layer": 0},
            {"bbox": ["50", "0", "150", "100"], "depth": 2, "layer": 0},
        ]
        # document-level (no selection) props region is the stage field set
        # (rung009: fields are editable inputs carrying data-field/data-kind)
        props = out[out.index('<div id="props">') :]
        assert '<span>stage-width</span><input data-field="stage-width" data-kind="number" value="200">' in props
        assert '<span>stage-height</span><input data-field="stage-height" data-kind="number" value="100">' in props
        assert '<span>frame-rate</span><input data-field="frame-rate" data-kind="number" value="12">' in props
        assert '<span>background</span><input data-field="background" data-kind="color" value="#000000">' in props

    def test_surface_emits_handle_positions_for_active_selection():
        sel = Selection(_sq_doc())
        sel.click(75, 50)
        out = surface_html(_sq_doc(), selection=sel)
        payload = _selection_payload(out)
        assert payload["selection"] == [[0, 2]]
        assert payload["handles"] == [
            ["50", "0", "nw"],
            ["100", "0", "n"],
            ["150", "0", "ne"],
            ["150", "50", "e"],
            ["150", "100", "se"],
            ["100", "100", "s"],
            ["50", "100", "sw"],
            ["50", "50", "w"],
        ]

    def test_surface_extension_bytes_deterministic():
        doc = _sq_doc()
        sel = Selection(doc)
        sel.click(10, 10)
        assert surface_html(doc) == surface_html(doc)
        assert surface_html(doc, selection=sel) == surface_html(doc, selection=sel)
        # distinct selection states must produce distinct bytes (reader sanity)
        assert surface_html(doc) != surface_html(doc, selection=sel)

    def test_surface_bundle_still_embedded_verbatim():
        # rung005 must not disturb the rung003 bundle embedding contract
        out = surface_html(_tri_doc())
        assert 'ctx.setTransform(1, 0, 0, 1, 100, 20);\n' in out
        assert 'ctx.quadraticCurveTo(110, 30, 190, 30);\n' in out
