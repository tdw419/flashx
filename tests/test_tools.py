"""rung006 — core drawing tools: construction geometry + options model.

RED-LEG IDIOM: the whole module branches on the existence of
flashx_shell.tools. On the unpatched tree the module is absent and the
single RED-leg test asserts False (pytest rc=1 — an assertion failure,
NOT a collection error rc=2). Once the module exists the real geometry
and options tests run.
"""

import importlib.util
import math
import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

HAS_TOOLS = importlib.util.find_spec("flashx_shell.tools") is not None

if not HAS_TOOLS:

    def test_tools_red_leg():
        assert False, "flashx_shell.tools not implemented yet (RED leg)"

else:

    import pytest

    from flashx_ir import (
        Color,
        Document,
        PlacedInstance,
        QuadraticEdge,
        Shape,
        TransformMatrix,
    )
    from flashx_shell.surface import surface_html
    from flashx_shell.tools import (
        BRUSH_WIDTHS,
        DEFAULT_STROKE_COLOR,
        DEFAULT_STROKE_WIDTH,
        MIN_SEGMENT_LEN,
        TOOLS,
        DragState,
        begin_drag,
        end_drag,
        options_for,
        update_drag,
    )

    # ------------------------------------------------------------------
    # (a) Tools panel roster + order (UI_SPEC Tools panel section order)
    # ------------------------------------------------------------------
    def test_tools_panel_order():
        assert TOOLS == ("selection", "rectangle", "oval", "line", "pencil", "brush")

    # ------------------------------------------------------------------
    # (b) options_for: per-tool option rows (name, kind, default)
    # ------------------------------------------------------------------
    def test_options_for_every_tool():
        assert options_for("selection") == ()
        assert options_for("rectangle") == (
            ("fill", "toggle", True),
            ("stroke", "toggle", True),
        )
        assert options_for("oval") == (
            ("fill", "toggle", True),
            ("stroke", "toggle", True),
        )
        assert options_for("line") == (
            ("stroke", "toggle", True),
            ("width", "number", 1.0),
        )
        assert options_for("pencil") == (("width", "number", 2.0),)
        assert options_for("brush") == (("width", "number", 4.0),)

    def test_options_for_distinct_across_tools():
        # DISTINCT-INPUT GATE: 6 distinct tools must yield >=3 DISTINCT
        # option rows; identical-output-for-all-inputs is a broken reader.
        variants = {repr(options_for(t)) for t in TOOLS}
        assert len(variants) >= 3

    def test_options_for_unknown_tool_raises():
        with pytest.raises(ValueError):
            options_for("eraser")

    # ------------------------------------------------------------------
    # (c) rectangle: 4 straight edges of the normalized rect, closed
    # ------------------------------------------------------------------
    def test_rectangle_edges():
        st = begin_drag("rectangle", 10.0, 20.0)
        update_drag(st, 90.0, 80.0)
        inst = end_drag(st)
        shape = st.shape
        assert isinstance(shape, Shape)
        corners = [(10.0, 20.0), (90.0, 20.0), (90.0, 80.0), (10.0, 80.0), (10.0, 20.0)]
        assert len(shape.outline) == 4
        for i in range(4):
            assert shape.outline[i].control == corners[i]
            assert shape.outline[i].end == corners[i + 1]
        # closed loop: last edge ends where the first begins
        assert shape.outline[-1].end == shape.outline[0].control
        # current fill/stroke defaults are attached
        assert shape.fill == Color(0, 0, 0, 255)
        assert shape.stroke_color == DEFAULT_STROKE_COLOR
        assert shape.stroke_width == DEFAULT_STROKE_WIDTH
        assert isinstance(inst, PlacedInstance)

    def test_rectangle_last_update_wins():
        st = begin_drag("rectangle", 10.0, 20.0)
        update_drag(st, 30.0, 30.0)
        update_drag(st, 90.0, 80.0)
        end_drag(st)
        shape = st.shape
        xs = [shape.outline[0].control[0], shape.outline[1].end[0]]
        ys = [shape.outline[0].control[1], shape.outline[1].end[1]]
        assert min(xs) == 10.0 and max(xs) == 90.0
        assert min(ys) == 20.0 and max(ys) == 80.0

    # ------------------------------------------------------------------
    # (d) oval: 4 quadratic arcs, corner (tangent-intersection) controls,
    #     within measured tolerance of the true ellipse
    # ------------------------------------------------------------------
    def _quadratic_point(start, edge, t):
        ux, uy = start
        cx, cy = edge.control
        vx, vy = edge.end
        return (
            (1 - t) ** 2 * ux + 2 * (1 - t) * t * cx + t**2 * vx,
            (1 - t) ** 2 * uy + 2 * (1 - t) * t * cy + t**2 * vy,
        )

    def test_oval_four_arcs_corner_controls_closed():
        st = begin_drag("oval", 10.0, 20.0)
        update_drag(st, 90.0, 80.0)
        end_drag(st)
        shape = st.shape
        cx, cy = 50.0, 50.0
        rx, ry = 40.0, 30.0
        assert len(shape.outline) == 4
        # each arc ends on an axis point; the loop closes on the start
        axis_points = {
            (cx + rx, cy),
            (cx, cy + ry),
            (cx - rx, cy),
            (cx, cy - ry),
        }
        assert {e.end for e in shape.outline} == axis_points
        # controls sit at the 4 rect corners (tangent intersections)
        corners = {
            (cx + rx, cy + ry),
            (cx - rx, cy + ry),
            (cx - rx, cy - ry),
            (cx + rx, cy - ry),
        }
        assert {e.control for e in shape.outline} == corners
        # chained arcs: end of arc i is the implicit start of arc i+1
        assert shape.outline[-1].end == (cx + rx, cy)

    def test_oval_stays_within_tolerance_of_true_ellipse():
        st = begin_drag("oval", 10.0, 20.0)
        update_drag(st, 90.0, 80.0)
        end_drag(st)
        shape = st.shape
        cx, cy = 50.0, 50.0
        rx, ry = 40.0, 30.0
        starts = [(cx + rx, cy)] + [e.end for e in shape.outline[:-1]]
        max_err = 0.0
        for start, edge in zip(starts, shape.outline):
            for i in range(1, 33):
                qx, qy = _quadratic_point(start, edge, i / 32.0)
                dx, dy = qx - cx, qy - cy
                radial = math.hypot(dx / rx, dy / ry)
                err = abs(radial - 1.0) * math.hypot(dx, dy)
                max_err = max(max_err, err)
        # approximation, not exact: the deviation must be NON-ZERO
        assert max_err > 0.5
        # ...but inside the documented 6.07%-of-radius bound (0.07 slack)
        assert max_err <= 0.07 * max(rx, ry)
        # the 4 arc END points lie exactly on the ellipse
        for e in shape.outline:
            dx, dy = e.end[0] - cx, e.end[1] - cy
            assert abs(math.hypot(dx / rx, dy / ry) - 1.0) < 1e-9

    # ------------------------------------------------------------------
    # (e) line: one edge, exact endpoints
    # ------------------------------------------------------------------
    def test_line_endpoints():
        st = begin_drag("line", 5.0, 6.0)
        update_drag(st, 77.5, 88.25)
        end_drag(st)
        shape = st.shape
        assert len(shape.outline) == 1
        assert shape.outline[0].control == (5.0, 6.0)
        assert shape.outline[0].end == (77.5, 88.25)
        # stroke-only tool: transparent fill, stroked
        assert isinstance(shape.fill, Color) and shape.fill.a == 0
        assert shape.stroke_color == DEFAULT_STROKE_COLOR

    # ------------------------------------------------------------------
    # (f) pencil: min-segment threshold keeps the polyline deterministic
    # ------------------------------------------------------------------
    def test_pencil_min_segment_threshold():
        st = begin_drag("pencil", 0.0, 0.0)
        update_drag(st, 1.0, 0.0)  # < MIN_SEGMENT_LEN: rejected
        update_drag(st, 3.0, 0.0)  # accepted (anchor 0,0 -> 3,0)
        update_drag(st, 3.5, 0.0)  # rejected
        update_drag(st, 10.0, 0.0)  # accepted (3,0 -> 10,0)
        end_drag(st)
        shape = st.shape
        assert len(shape.outline) == 2  # NOT the 4 raw samples
        assert shape.outline[0].control == (0.0, 0.0)
        assert shape.outline[0].end == (3.0, 0.0)
        assert shape.outline[1].control == (3.0, 0.0)
        assert shape.outline[1].end == (10.0, 0.0)
        # pencil width comes from its width option default
        assert shape.stroke_width == options_for("pencil")[0][2]

    def test_pencil_threshold_is_the_documented_constant():
        st = begin_drag("pencil", 0.0, 0.0)
        update_drag(st, MIN_SEGMENT_LEN / 2.0, 0.0)
        end_drag(st)
        assert len(st.shape.outline) == 0  # sub-threshold wiggle dropped

    # ------------------------------------------------------------------
    # (g) brush: width from GEOMETRIC drag speed, 3 deterministic buckets
    # ------------------------------------------------------------------
    def _freehand_drag(tool, steps):
        st = begin_drag(tool, 0.0, 0.0)
        x = 0.0
        for step in steps:
            x += step
            update_drag(st, x, 0.0)
        end_drag(st)
        return st.shape

    def test_brush_three_width_buckets():
        slow = _freehand_drag("brush", [2.5, 2.5, 2.5])   # mean 2.5 -> bucket 0
        med = _freehand_drag("brush", [6.0, 6.0, 6.0])    # mean 6.0 -> bucket 1
        fast = _freehand_drag("brush", [20.0, 20.0])      # mean 20 -> bucket 2
        widths = {
            slow.stroke_width,
            med.stroke_width,
            fast.stroke_width,
        }
        assert widths == set(BRUSH_WIDTHS)
        assert len(widths) == 3  # DISTINCT-INPUT GATE: 3 distinct widths

    def test_brush_geometry_determinism():
        a = _freehand_drag("brush", [2.5, 2.5, 2.5])
        b = _freehand_drag("brush", [2.5, 2.5, 2.5])
        assert a.to_json() == b.to_json()

    # ------------------------------------------------------------------
    # (h) end_drag contract: PlacedInstance placement + state-carried shape
    # ------------------------------------------------------------------
    def test_end_drag_returns_placed_instance():
        for tool in ("rectangle", "oval", "line", "pencil", "brush"):
            st = begin_drag(tool, 1.0, 2.0)
            update_drag(st, 30.0, 40.0)
            inst = end_drag(st)
            assert isinstance(inst, PlacedInstance)
            assert inst.symbol_name == tool
            assert inst.transform == TransformMatrix.identity()
            assert inst.depth == 0
            assert isinstance(st.shape, Shape)

    def test_selection_tool_does_not_draw():
        st = begin_drag("selection", 1.0, 2.0)
        with pytest.raises(ValueError):
            end_drag(st)

    def test_begin_drag_unknown_tool_raises():
        with pytest.raises(ValueError):
            begin_drag("eraser", 0.0, 0.0)

    def test_update_drag_rejects_foreign_state():
        with pytest.raises(TypeError):
            update_drag("not-a-dragstate", 1.0, 1.0)

    def test_shape_bytes_deterministic():
        def one():
            st = begin_drag("rectangle", 10.0, 20.0)
            update_drag(st, 90.0, 80.0)
            end_drag(st)
            return st.shape.to_json()

        assert one() == one()

    # ------------------------------------------------------------------
    # (i) surface wiring: tools region + options region, byte-determinism
    # ------------------------------------------------------------------
    def test_surface_lists_tools_in_order_with_active_marked():
        out = surface_html(Document())
        positions = [out.index('data-tool="%s"' % t) for t in TOOLS]
        assert positions == sorted(positions)
        assert len(set(positions)) == len(TOOLS)
        assert 'class="tool active" data-tool="selection"' in out
        assert 'class="tool active" data-tool="oval"' not in out

    def test_surface_renders_options_for_active_tool():
        rect = surface_html(Document(), active_tool="rectangle")
        assert (
            '<label class="opt" data-kind="toggle"><span>fill</span>'
            '<input readonly value="on"></label>' in rect
        )
        assert (
            '<label class="opt" data-kind="toggle"><span>stroke</span>'
            '<input readonly value="on"></label>' in rect
        )
        pencil = surface_html(Document(), active_tool="pencil")
        assert (
            '<label class="opt" data-kind="number"><span>width</span>'
            '<input readonly value="2"></label>' in pencil
        )
        # selection has no options: the (empty) options row still renders
        sel = surface_html(Document())
        assert '<div class="options">' in sel

    def test_surface_bytes_deterministic_and_distinct_per_tool():
        oval = surface_html(Document(), active_tool="oval")
        assert surface_html(Document(), active_tool="oval") == oval
        variants = {
            surface_html(Document(), active_tool=t)
            for t in ("rectangle", "oval", "pencil")
        }
        assert len(variants) == 3  # distinct active tools -> distinct bytes

    def test_surface_unknown_active_tool_raises():
        with pytest.raises(ValueError):
            surface_html(Document(), active_tool="eraser")
