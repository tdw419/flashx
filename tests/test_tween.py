"""rung008 — tween spans: interpolation + snapshots + timeline span UI.

RED-LEG IDIOM: branches on the existence of flashx_shell.tween. On the
unpatched tree the module is absent and the single RED-leg test fails
with an explicit assert (pytest rc=1, never a collection error rc=2);
after GREEN the real interpolation/UI tests run.
"""

from __future__ import annotations

import importlib.util

HAS_TW = importlib.util.find_spec("flashx_shell.tween") is not None

if not HAS_TW:

    def test_tween_red_leg():
        assert False, "flashx_shell.tween not implemented yet (RED leg)"

else:

    import json
    import shutil
    import subprocess

    import pytest

    from flashx_ir import (
        Color,
        Document,
        Keyframe,
        Layer,
        PlacedInstance,
        QuadraticEdge,
        Scene,
        Shape,
        Timeline,
        TransformMatrix,
        TweenSpan,
    )
    from flashx_shell.surface import _fmt, surface_html
    from flashx_shell.tween import ease, interpolate, snapshots_at

    # ------------------------------------------------------------------
    # Fixtures
    # ------------------------------------------------------------------
    def _motion_timeline(easing="linear"):
        """Span frames 1..11 (idx0 0..10): matrix (1,0,0,1,0,0)/a255 ->
        (3,0,0,3,100,50)/a51 over 10 frames; linear midpoint t=0.5."""
        kf0 = Keyframe(
            index=0,
            placements=[
                PlacedInstance(
                    "sym", TransformMatrix(1, 0, 0, 1, 0, 0), depth=1, alpha=255.0
                )
            ],
        )
        kf10 = Keyframe(
            index=10,
            placements=[
                PlacedInstance(
                    "sym", TransformMatrix(3, 0, 0, 3, 100, 50), depth=1, alpha=51.0
                )
            ],
        )
        return Timeline(
            frame_count=12,
            keyframes=[kf0, kf10],
            spans=[TweenSpan("motion", 0, 10, easing=easing)],
        )

    def _outline(*pts):
        """Chain 2D points into quadratic edges (control=pt[i], end=pt[i+1])."""
        return [
            QuadraticEdge(control=pts[i], end=pts[i + 1]) for i in range(len(pts) - 1)
        ]

    def _shape_doc(mismatch=False):
        """Shape-tween layer: 2-edge outline at kf0, 2-edge (or mismatched
        3-edge) outline at kf10, span idx0 0..10."""
        end_pts = (
            ((0, 100), (30, 110), (60, 100), (90, 110))
            if mismatch
            else ((0, 100), (30, 110), (60, 100))
        )
        kf0 = Keyframe(
            index=0,
            shapes=[Shape(fill=Color(255, 0, 0), outline=_outline((0, 0), (10, 10), (20, 0)))],
        )
        kf10 = Keyframe(
            index=10, shapes=[Shape(fill=Color(0, 0, 255), outline=_outline(*end_pts))]
        )
        tl = Timeline(
            frame_count=12, keyframes=[kf0, kf10], spans=[TweenSpan("shape", 0, 10)]
        )
        return Document(scene=Scene(layers=[Layer("shapes", timeline=tl)]))

    def _mixed_doc():
        """Four layers: motion tween, static keyframe, shape tween
        (matching edges), invisible ghost — for snapshots_at + the JS
        equivalence check."""
        layers = [
            Layer("motion", timeline=_motion_timeline()),
            Layer(
                "static",
                timeline=Timeline(
                    frame_count=12,
                    keyframes=[
                        Keyframe(
                            index=0,
                            placements=[
                                PlacedInstance(
                                    "sym",
                                    TransformMatrix(2, 0, 0, 2, 10, 10),
                                    depth=1,
                                )
                            ],
                        )
                    ],
                ),
            ),
            _shape_doc().scene.layers[0],
        ]
        ghost = Layer(
            "ghost",
            timeline=Timeline(
                frame_count=12,
                keyframes=[
                    Keyframe(
                        index=0,
                        placements=[
                            PlacedInstance("sym", TransformMatrix.identity(), depth=1)
                        ],
                    )
                ],
            ),
        )
        ghost.visible = False
        layers.append(ghost)
        return Document(scene=Scene(layers=layers))

    def _py_items(doc, frame):
        """Normalize a snapshots_at snapshot into the exact item shape the
        emitted JS fxSnapshot produces, with _fmt rounding on every float."""
        out = []
        for name, objs in snapshots_at(doc, frame).items():
            for o in objs:
                if isinstance(o, PlacedInstance):
                    out.append(
                        {
                            "layer": name,
                            "type": "instance",
                            "depth": o.depth,
                            "symbol": o.symbol_name,
                            "ma": _fmt(o.transform.a),
                            "mb": _fmt(o.transform.b),
                            "mc": _fmt(o.transform.c),
                            "md": _fmt(o.transform.d),
                            "mtx": _fmt(o.transform.tx),
                            "mty": _fmt(o.transform.ty),
                            "alpha": _fmt(o.alpha),
                        }
                    )
                else:
                    out.append(
                        {
                            "layer": name,
                            "type": "shape",
                            "outline": [
                                [
                                    _fmt(e.control[0]),
                                    _fmt(e.control[1]),
                                    _fmt(e.end[0]),
                                    _fmt(e.end[1]),
                                ]
                                for e in o.outline
                            ],
                        }
                    )
        return out

    def _surface_parts(html):
        """Extract the tween-data JSON payload and the tween-runner JS
        from an emitted surface."""
        payload = html.split('<script id="tween-data" type="application/json">', 1)[1]
        payload = payload.split("</script>", 1)[0]
        runner = html.split('<script id="tween-runner">', 1)[1]
        runner = runner.split("</script>", 1)[0]
        return payload, runner

    # ------------------------------------------------------------------
    # Easing hook
    # ------------------------------------------------------------------
    def test_ease_linear_is_identity():
        assert ease(0.0, "linear") == 0.0
        assert ease(0.5, "linear") == 0.5
        assert ease(1.0, "linear") == 1.0

    def test_ease_quadratic_pair_distinct_outputs():
        # DISTINCT-INPUT GATE: three easing kinds must give three DISTINCT
        # outputs at the same t (a broken ease returning t for all is a
        # classification failure, not a pass).
        vals = {ease(0.5, k) for k in ("linear", "ease_in", "ease_out")}
        assert len(vals) == 3
        assert ease(0.5, "ease_in") == pytest.approx(0.25)  # t * t
        assert ease(0.5, "ease_out") == pytest.approx(0.75)  # t * (2 - t)
        # clamped outside [0, 1]
        assert ease(-0.5, "ease_in") == 0.0
        assert ease(1.5, "ease_out") == 1.0

    def test_ease_unknown_kind_refused():
        with pytest.raises(ValueError):
            ease(0.5, "bounce")

    # ------------------------------------------------------------------
    # Motion interpolation: matrix lerp at t = 0, 0.5, 1, with easing
    # ------------------------------------------------------------------
    def test_motion_lerp_t0_t05_t1_linear():
        tl = _motion_timeline()
        span = tl.spans[0]
        r0 = interpolate(tl, span, 1)  # frame 1 = idx0 0 = span start: t=0
        assert r0[0].transform.a == 1.0 and r0[0].transform.tx == 0.0
        assert r0[0].alpha == 255.0
        r5 = interpolate(tl, span, 6)  # idx0 5: t=0.5 linear
        assert r5[0].transform.a == pytest.approx(2.0)
        assert r5[0].transform.tx == pytest.approx(50.0)
        assert r5[0].transform.ty == pytest.approx(25.0)
        assert r5[0].alpha == pytest.approx(153.0)
        # shared _fmt conventions on the emitted numbers
        assert _fmt(r5[0].transform.tx) == "50"
        assert _fmt(r5[0].transform.a) == "2"
        assert _fmt(r5[0].alpha) == "153"
        r1 = interpolate(tl, span, 11)  # frame 11 = end_index: t=1
        assert r1[0].transform.a == 3.0 and r1[0].transform.tx == 100.0
        assert r1[0].alpha == 51.0

    def test_motion_lerp_midpoint_with_easing():
        # ease_in at t=0.5: eased = 0.25 -> tx = 25, a = 1.5, alpha = 204
        tl = _motion_timeline(easing="ease_in")
        r = interpolate(tl, tl.spans[0], 6)
        assert r[0].transform.tx == pytest.approx(25.0)
        assert r[0].transform.a == pytest.approx(1.5)
        assert r[0].alpha == pytest.approx(204.0)
        # ease_out at t=0.5: eased = 0.75 -> tx = 75, a = 2.5, alpha = 102
        tl = _motion_timeline(easing="ease_out")
        r = interpolate(tl, tl.spans[0], 6)
        assert r[0].transform.tx == pytest.approx(75.0)
        assert r[0].transform.a == pytest.approx(2.5)
        assert r[0].alpha == pytest.approx(102.0)
        # depth + symbol carried from the start keyframe
        assert r[0].depth == 1 and r[0].symbol_name == "sym"

    def test_motion_interpolate_before_span_refused():
        tl = _motion_timeline()
        with pytest.raises(ValueError):
            interpolate(tl, tl.spans[0], 0)

    # ------------------------------------------------------------------
    # Shape interpolation: pairwise edge-point lerp + mismatch refusal
    # ------------------------------------------------------------------
    def test_shape_pairwise_lerp_midpoint():
        doc = _shape_doc()
        tl = doc.scene.layers[0].timeline
        span = tl.spans[0]
        out = interpolate(tl, span, 6)
        assert len(out) == 1 and isinstance(out[0], Shape)
        pts = [
            (_fmt(e.control[0]), _fmt(e.control[1]), _fmt(e.end[0]), _fmt(e.end[1]))
            for e in out[0].outline
        ]
        # pairwise midpoint per edge, as (cx, cy, ex, ey) quadruples:
        # edge0 (0,0)->(10,10) vs (0,100)->(30,110); edge1 (10,10)->(20,0)
        # vs (30,110)->(60,100)
        assert pts == [
            ("0", "50", "20", "60"),
            ("20", "60", "40", "50"),
        ]
        # fill comes from the START keyframe (no color tweening)
        assert out[0].fill == Color(255, 0, 0)

    def test_shape_mismatch_refuses_and_renders_start_shape():
        doc = _shape_doc(mismatch=True)
        tl = doc.scene.layers[0].timeline
        span = tl.spans[0]
        out = interpolate(tl, span, 6)
        # mismatched outlines refuse to interpolate: the START shape
        # geometry renders unchanged until the end keyframe
        start = tl.keyframes[0].shapes[0]
        assert [(e.control, e.end) for e in out[0].outline] == [
            (e.control, e.end) for e in start.outline
        ]

    # ------------------------------------------------------------------
    # snapshots_at: mixed span/static layers, rung007 scrub rules
    # ------------------------------------------------------------------
    def test_snapshots_at_mixed_layers():
        doc = _mixed_doc()
        snap = snapshots_at(doc, 6)
        assert set(snap.keys()) == {"motion", "static", "shapes", "ghost"}
        # tween layer renders through interpolate (midpoint matrix)
        assert snap["motion"][0].transform.tx == pytest.approx(50.0)
        # static layer: rung007 scrub rule (nearest keyframe at/before)
        assert snap["static"][0].transform.tx == pytest.approx(10.0)
        # shape tween layer renders the lerped shape
        assert isinstance(snap["shapes"][0], Shape)
        # invisible layer contributes nothing (render gate)
        assert snap["ghost"] == []

    def test_snapshots_at_span_end_and_static_tail():
        doc = _mixed_doc()
        # frame 11 (idx0 10) is the end keyframe: full end state, not a span frame
        snap = snapshots_at(doc, 11)
        assert snap["motion"][0].transform.tx == pytest.approx(100.0)
        assert snap["motion"][0].alpha == 51.0
        # past the span, the end keyframe holds (rung007 scrub rule)
        snap = snapshots_at(doc, 12)
        assert snap["motion"][0].transform.tx == pytest.approx(100.0)

    def test_snapshots_at_locked_layer_still_renders():
        doc = _mixed_doc()
        doc.scene.layers[1].locked = True
        snap = snapshots_at(doc, 6)
        assert len(snap["static"]) == 1  # lock is an edit gate, not render

    # ------------------------------------------------------------------
    # Surface: timeline span cells + tween data/script emission
    # ------------------------------------------------------------------
    def test_surface_span_cells_arrowed_band():
        doc = _mixed_doc()
        out = surface_html(doc)
        assert out == surface_html(doc)  # deterministic bytes
        # motion span idx0 0..10 covers frames 2..10 with arrowed cells:
        # the keyframe cells at frame 1 and frame 11 keep precedence
        assert out.count('class="cell span motion"') == 9
        assert out.count('class="cell span shape"') == 9
        assert "→" in out
        assert "function renderFrame" in out
        assert "function fxRenderFrame" in out
        assert '<canvas id="tween-canvas" width="550" height="400"></canvas>' in out
        # a doc without spans emits no span cells (golden bytes unchanged class)
        plain = surface_html(Document())
        assert 'class="cell span' not in plain

    def test_surface_tween_data_payload_structure():
        doc = _mixed_doc()
        out = surface_html(doc)
        payload, _runner = _surface_parts(out)
        data = json.loads(payload)
        assert set(data.keys()) == {"layers"}
        by_name = {l["name"]: l for l in data["layers"]}
        assert [l["name"] for l in data["layers"]] == ["motion", "static", "shapes", "ghost"]
        m = by_name["motion"]
        assert m["spans"] == [
            {"easing": "linear", "end_index": 10, "kind": "motion", "start_index": 0}
        ]
        assert m["keyframes"][0]["placements"][0]["mtx"] == 0.0
        assert m["keyframes"][1]["placements"][0]["alpha"] == 51.0
        assert by_name["shapes"]["keyframes"][0]["shapes"][0]["outline"] == [
            [0.0, 0.0, 10.0, 10.0],
            [10.0, 10.0, 20.0, 0.0],
        ]
        assert by_name["ghost"]["visible"] is False

    # ------------------------------------------------------------------
    # JS/Python semantic equivalence (one midpoint, computed both ways)
    # ------------------------------------------------------------------
    def test_surface_embeds_documented_formulas():
        _, runner = _surface_parts(surface_html(_mixed_doc()))
        assert "return a + (b - a) * t;" in runner
        assert "return t * t;" in runner
        assert "return t * (2 - t);" in runner

    def test_js_python_equivalence_midpoint():
        doc = _mixed_doc()
        out = surface_html(doc)
        payload, runner = _surface_parts(out)
        node = shutil.which("node")
        if node is None:
            pytest.skip("node unavailable: equivalence covered by formula tokens")
        frame = 6
        harness = (
            runner
            + "\nvar data = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
            + "console.log(JSON.stringify(fxSnapshot(data, %d)));\n" % frame
        )
        proc = subprocess.run(
            [node, "-e", harness],
            input=payload,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert proc.returncode == 0, proc.stderr
        js_items = json.loads(proc.stdout)
        # non-empty gate: 3 visible layers render items; the invisible
        # ghost layer contributes none (an empty array would be a broken
        # reader — this asserts the exact rendered item count)
        assert len(js_items) == 3
        assert js_items == _py_items(doc, frame)
