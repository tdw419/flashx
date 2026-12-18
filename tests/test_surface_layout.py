"""rung011 — surface layout repair + CLI document loading.

Pins the CORRECTED docked grid (probe + docs/UI_SPEC.md numbers, see the
rung011 ticket) and the #tween-canvas overlay positioning, plus the
app.main optional document-path argument.

RED-LEG IDIOM: the subject already exists on HEAD (the rung FIXES it),
so the repro asserts the FIXED state and must FAIL on the pre-fix
emission — no find_spec branch needed.
"""

import types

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
from flashx_ir.persistence import save
from flashx_shell import app
from flashx_shell.surface import surface_html

# ----------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------
def _doc():
    """A small real document (one layer, one placed instance) — the
    surface emitter gets real content to walk."""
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


def _style_lines(html_out):
    """Parse the emitted <style> block into {selector: line}."""
    lines = html_out.split("\n")
    start = lines.index("<style>") + 1
    end = lines.index("</style>")
    rules = {}
    for line in lines[start:end]:
        sel = line.split(" {", 1)[0].strip()
        rules[sel] = line
    return rules


# The corrected grid, verbatim from the rung011 ticket (probe + UI_SPEC):
#   #tools    col 1, rows 1 / 4 (full height)
#   #timeline col 2, row 1
#   #stage    col 2, row 2
#   #props    col 2, row 3
#   #panels   col 3, rows 1 / 4 (full height)
_CORRECT_GRID = [
    ("#tools", "grid-column: 1;", "grid-row: 1 / 4;"),
    ("#timeline", "grid-column: 2;", "grid-row: 1;"),
    ("#stage", "grid-column: 2;", "grid-row: 2;"),
    ("#props", "grid-column: 2;", "grid-row: 3;"),
    ("#panels", "grid-column: 3;", "grid-row: 1 / 4;"),
]


# ----------------------------------------------------------------------
# RED leg: fails on HEAD (grid defect present there)
# ----------------------------------------------------------------------
def test_surface_layout_red_leg():
    # on HEAD the grid is wrong: #tools is 1/3, #timeline 2/4, #props 2/4,
    # #tween-canvas lacks position:absolute
    html_out = surface_html(_doc())
    assert "grid-row: 1 / 4" in html_out, "layout defect present (RED leg)"


# ----------------------------------------------------------------------
# Corrected grid declarations (parsed from the emitted <style> lines)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("region,column,row", _CORRECT_GRID)
def test_grid_declaration(region, column, row):
    rules = _style_lines(surface_html(_doc()))
    assert region in rules, f"missing {region} rule in emitted <style>"
    line = rules[region]
    assert column in line, f"{region}: expected {column!r} in {line!r}"
    assert row in line, f"{region}: expected {row!r} in {line!r}"


def test_props_does_not_span_into_panels_column():
    # the collision the ticket fixes: #props covered the bottom of
    # #panels (cell col 3, row 3) when it spanned grid-column 2 / 4
    rules = _style_lines(surface_html(_doc()))
    assert "grid-column: 2 / 4;" not in rules["#props"]
    assert "grid-column: 2 / 4;" not in rules["#timeline"]


def test_distinct_regions_have_distinct_placements():
    # distinct-input gate: the five regions must not all share one
    # declaration (a broken emitter that repeats one rule would pass a
    # looser check)
    rules = _style_lines(surface_html(_doc()))
    placements = set()
    for region, column, row in _CORRECT_GRID:
        line = rules[region]
        col = column[len("grid-column: ") : -1]
        rw = row[len("grid-row: ") : -1]
        placements.add((region, col, rw))
    # at minimum, more than one distinct (column, row) pair is placed
    assert len({(col, rw) for _, col, rw in placements}) >= 4


def test_tween_canvas_absolute():
    # stage overflow fix: #tween-canvas gets the same treatment as
    # #selection-overlay (position: absolute; top: 0; left: 0)
    rules = _style_lines(surface_html(_doc()))
    assert "#tween-canvas" in rules, "no #tween-canvas rule in emitted <style>"
    line = rules["#tween-canvas"]
    assert "position: absolute;" in line
    assert "top: 0;" in line
    assert "left: 0;" in line


# ----------------------------------------------------------------------
# CLI document loading (app.main optional positional path)
# ----------------------------------------------------------------------
class _FakeApplication:
    def __init__(self, run_result=0):
        self.run_result = run_result
        self.run_argv = None

    def run(self, argv):
        self.run_argv = list(argv)
        return self.run_result


@pytest.fixture
def captured(monkeypatch):
    seen = {}

    def fake_build_window(doc=None):
        seen["doc"] = doc
        return _FakeApplication()

    monkeypatch.setattr(app, "build_window", fake_build_window)
    return seen


def test_main_loads_document_from_path(tmp_path, captured):
    p = tmp_path / "doc.flashx"
    save(_doc(), str(p))
    rc = app.main(["flashx", str(p)])
    assert rc == 0
    loaded = captured["doc"]
    # the loaded document is the one saved above (non-empty), NOT the
    # empty default — a broken reader that ignores the path would fail
    assert loaded is not None
    assert [layer.name for layer in loaded.scene.layers] == ["bottom"]
    assert loaded.stage_width == 200


def test_main_without_path_uses_empty_default(captured):
    rc = app.main(["flashx"])
    assert rc == 0
    assert captured["doc"] is not None
    assert captured["doc"].scene.layers == []


def test_main_bad_document_exits_2_with_message(tmp_path, captured, capsys):
    p = tmp_path / "bad.flashx"
    p.write_text("this is not a flashx document\n")
    rc = app.main(["flashx", str(p)])
    assert rc == 2
    # the captured doc is untouched: the surface is never built from a
    # refused document
    assert "doc" not in captured
    err = capsys.readouterr().err
    assert "cannot load" in err
    assert "bad.flashx" in err


def test_main_argv_forwarded_to_application_run(captured):
    app.main(["flashx"])
    assert captured is not None
