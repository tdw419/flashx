"""rung038 — flashx_shell bridge "budget" command + chrome capacity indicator.

Locked contract 2 (Arc 3 batch): bridge command "budget" args {} ->
reply {"budget": <budget_from_spec dict>} computed as
budget_from_spec(export_pixel_page_spec(doc)) on the live edited
Document, headless-testable through decode_and_dispatch (no WebKit).

Locked contract 3 (chrome): the shell chrome renders the three live
ratios (widgets used/max, pool used/max, clr used/max).

RED-LEG (lane rule [10]): on unpatched HEAD the "budget" handler and
the properties capacity renderer do not exist — every test hits its
explicit RED-leg fail (pytest rc=1), never a collection error (rc=2).
"""

import json

import pytest

bridge = pytest.importorskip("flashx_shell.bridge")
fx = pytest.importorskip("flashx_author")

HAS_BUDGET_CMD = hasattr(bridge, "_h_budget") and "budget" in bridge._HANDLERS
HAS_BUDGET_FN = hasattr(fx, "budget_from_spec")


def _require_rung038():
    if not (HAS_BUDGET_CMD and HAS_BUDGET_FN):
        pytest.fail(
            "rung038 RED leg: bridge 'budget' handler / "
            "flashx_author.budget_from_spec absent on this tree "
            "(unpatched HEAD) — expected RED (rc=1), rc=2 refused"
        )


def _doc():
    """2 pages, 5 widgets, 3 actions, 2 api: endpoints, clr [0, 1].

    Returns the Author (parity needs a.budget()); pass ``_doc()._doc``
    (the IR Document) to bridge/properties calls.
    """
    from flashx_author import Author

    a = Author(255, 200)
    p1 = a.page("home")
    p1.widget("text", "alpha", rect=(8, 40, 60, 12), color=(10, 20, 30))
    p1.widget("text", "alpha", rect=(8, 60, 60, 12))
    p1.widget("text", "beta", action="api:ep.one", rect=(8, 80, 60, 12))
    p2 = a.page("settings")
    p2.widget("text", "beta", action="api:ep.two", rect=(8, 40, 60, 12))
    p2.widget("text", "alpha", action="api:ep.one",
              rect=(8, 60, 60, 12), color=(0, 255, 0))
    return a


def _dispatch(doc, raw):
    from flashx_ir.persistence import canonical_text

    before = canonical_text(doc)
    doc2, state2, changed, reply = bridge.decode_and_dispatch(
        doc, json.dumps(raw), bridge.EditState()
    )
    assert canonical_text(doc2) == before, "budget must not mutate the doc"
    assert changed is False, "budget is read-only: changed=False"
    return json.loads(reply)


class TestBridgeBudgetCommand:
    """Gate 3: dispatch(doc, "budget", state) == budget_from_spec(spec)."""

    def test_dispatch_budget_returns_locked_reply_shape(self):
        _require_rung038()
        from flashx_author import budget_from_spec
        from flashx_ir.export_pixel_page import export_pixel_page_spec

        a = _doc()
        doc = a._doc
        reply = _dispatch(doc, {"cmd": "budget", "args": {}, "seq": 3})
        # frozen envelope keys stay intact (additive "budget" key only)
        assert set(reply.keys()) >= {"seq", "changed", "state", "surface", "budget"}
        assert reply["seq"] == 3 and reply["changed"] is False
        assert reply["surface"] is None
        assert reply["budget"] == budget_from_spec(export_pixel_page_spec(doc))

    def test_dispatch_budget_matches_author_budget_parity(self):
        _require_rung038()
        a = _doc()
        reply = _dispatch(a._doc, {"cmd": "budget", "args": {}, "seq": 0})
        assert reply["budget"] == a.budget()

    def test_dispatch_budget_rejects_args_via_error_envelope(self):
        _require_rung038()
        a = _doc()
        doc2, _state2, changed, reply = bridge.decode_and_dispatch(
            a._doc, json.dumps({"cmd": "budget", "args": {"x": 1}, "seq": 9}),
            bridge.EditState(),
        )
        assert changed is False
        err = json.loads(reply)
        assert err["changed"] is False and err["surface"] is None
        assert err["error"]["cmd"] == "budget"
        assert "state" not in err

    def test_dispatch_budget_reflects_live_edits(self):
        """The indicator is LIVE: after a tl_add_layer/keyframe-less
        widget-free doc grows a widget through the bridge, budget.used
        advances (two-state gate: non-zero activity, then the value)."""
        _require_rung038()
        from flashx_author import Author

        a = Author(255, 200)
        a.page("solo").widget("text", "abc", rect=(8, 40, 40, 12))
        before = _dispatch(a._doc, {"cmd": "budget", "args": {}, "seq": 1})
        assert before["budget"]["widgets"]["used"] == 1
        a.pages[0].widget("text", "defg", rect=(8, 60, 40, 12))
        after = _dispatch(a._doc, {"cmd": "budget", "args": {}, "seq": 2})
        assert after["budget"]["widgets"]["used"] == 2
        assert after["budget"]["pool_bytes"]["used"] == 7


class TestChromeIndicator:
    """Gate 4: the chrome state renders the three live ratios."""

    def _props(self):
        import flashx_shell.properties as props

        if not (
            hasattr(props, "capacity_status")
            and hasattr(props, "capacity_status_html")
        ):
            pytest.fail(
                "rung038 RED leg: flashx_shell.properties capacity "
                "indicator absent on this tree — expected RED (rc=1)"
            )
        return props

    def test_capacity_status_renders_three_ratios(self):
        props = self._props()
        a = _doc()
        text = props.capacity_status(a._doc)
        # exact live ratios from the budget dict, charter format
        assert text == "widgets 5/60 · pool 35/1024 B · clr 1/8"
        assert "widgets 5/60" in text
        assert "pool 35/1024 B" in text
        assert "clr 1/8" in text

    def test_capacity_status_html_is_the_chrome_span(self):
        props = self._props()
        a = _doc()
        html = props.capacity_status_html(a._doc)
        assert 'id="budget-status"' in html
        assert 'class="capacity"' in html
        assert "widgets 5/60" in html and "pool 35/1024 B" in html
        assert "clr 1/8" in html

    def test_capacity_status_is_live_and_distinct_per_input(self):
        """DISTINCT-INPUT GATE: empty doc vs built doc vs grown doc give
        three distinct rendered chrome states (the indicator tracks the
        live document — a constant string is a broken reader)."""
        props = self._props()
        from flashx_author import Author

        empty = Author(255, 200)
        states = {props.capacity_status(empty._doc)}
        a = _doc()
        states.add(props.capacity_status(a._doc))
        a.pages[0].widget("text", "extra", rect=(8, 100, 60, 12))
        states.add(props.capacity_status(a._doc))
        assert len(states) == 3, states
        assert "widgets 0/60" in props.capacity_status(empty._doc)
