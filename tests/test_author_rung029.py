"""rung029 — deterministic ASCII visual layout previewer (flashx_author_preview).

Read-only visualizer laws: the previewer must render BOTH a gated
Author (examples/zone_manager.py) and an already-emitted pixel_page
spec dict (tests/_fixtures/rung019_zone_manager_golden.json) as pure,
deterministic ASCII; moving a widget must move the drawing (>=3
distinct renderings for distinct inputs); invalid dimensions must
raise ValueError; the CLI must gate .py inputs through flashx_author
(rc=0 green, rc=1 with a FAIL line on a gate-failing script).

RED-LEG IDIOM (lane rule [10]): every test branches on
importlib.util.find_spec("flashx_author_preview") — on the UNPATCHED
tree each test fails with an explicit RED-leg assertion (pytest rc=1,
never a collection error rc=2).
"""

import importlib.util
import json
import os
import subprocess
import sys

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO_ROOT, "src")

_HAS_PREV = importlib.util.find_spec("flashx_author_preview") is not None

if _HAS_PREV:
    if _SRC not in sys.path:
        sys.path.insert(0, _SRC)
    import flashx_author  # noqa: F401  (gated .py leg routes through it)

    import flashx_author_preview as fp

RED = "RED leg: flashx_author_preview absent on unpatched tree (rung029)"

EXAMPLE = os.path.join(_REPO_ROOT, "examples", "zone_manager.py")
BLUEPRINT = os.path.join(_REPO_ROOT, "examples", "zone_manager_blueprint.json")
GOLDEN = os.path.join(
    _REPO_ROOT, "tests", "_fixtures", "rung019_zone_manager_golden.json"
)

PAGE_HEADERS = [
    "=== page: status (",
    "=== page: zones (",
    "=== page: log (",
]
KEY_LABELS = ["STATUS", "ZONES", "LOG", "PANEL A", "PANEL B"]


def _load_example_author():
    spec_ = importlib.util.spec_from_file_location("_rung029_example", EXAMPLE)
    module = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(module)
    return module.build()


def _golden_spec():
    with open(GOLDEN, "r", encoding="utf-8") as fh:
        return json.load(fh)


def test_render_author_and_golden_spec_headers_and_labels():
    if not _HAS_PREV:
        assert False, RED
    out_author = fp.render_spec_ascii(_load_example_author())
    out_spec = fp.render_spec_ascii(_golden_spec())
    for out in (out_author, out_spec):
        # pure ASCII, zero ANSI escapes, trailing newline
        assert all(ord(ch) < 128 for ch in out)
        assert "\x1b" not in out
        assert out.endswith("\n")
        for header in PAGE_HEADERS:
            assert header in out
        for label in KEY_LABELS:
            assert label in out
    # canvas is wrapped in an outer border exactly cols + 2 wide
    lines = out_spec.splitlines()
    assert lines[1].startswith("+") and lines[1].endswith("+")
    assert len(lines[1]) == 64 + 2


def test_deterministic_across_calls():
    if not _HAS_PREV:
        assert False, RED
    spec = _golden_spec()
    assert fp.render_spec_ascii(spec) == fp.render_spec_ascii(spec)
    author = _load_example_author()
    assert fp.render_spec_ascii(author) == fp.render_spec_ascii(author)


def test_distinct_widget_positions_change_grid():
    if not _HAS_PREV:
        assert False, RED
    base = {
        "name": "probe",
        "skipped": 0,
        "widgets": [
            {
                "type": "header",
                "text": "MARKER",
                "x": 8,
                "y": 8,
                "w": 120,
                "h": 12,
                "action": None,
                "color": [25, 42, 86],
            }
        ],
    }
    moved_x = json.loads(json.dumps(base))
    moved_x["widgets"][0]["x"] += 64
    moved_y = json.loads(json.dumps(base))
    moved_y["widgets"][0]["y"] += 100
    outs = {
        fp.render_page_ascii(p)
        for p in (base, moved_x, moved_y)
    }
    # DISTINCT-INPUT GATE: >=3 distinct renderings for distinct inputs
    assert len(outs) == 3


def test_invalid_dimensions_raise_valueerror():
    if not _HAS_PREV:
        assert False, RED
    page = {"name": "p", "widgets": []}
    with pytest.raises(ValueError):
        fp.render_page_ascii(page, cols=15)
    with pytest.raises(ValueError):
        fp.render_page_ascii(page, rows=7)
    with pytest.raises(ValueError):
        fp.render_page_ascii(page, win_w=0)
    with pytest.raises(ValueError):
        fp.render_page_ascii(page, win_h=0)
    with pytest.raises(ValueError):
        fp.render_page_ascii(page, win_w=-256)


def _run_cli(path):
    env = dict(os.environ)
    env["PYTHONPATH"] = _SRC + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-m", "flashx_author_preview", str(path)],
        cwd=_REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_cli_exits_zero_on_examples_and_golden():
    if not _HAS_PREV:
        assert False, RED
    for target in (EXAMPLE, BLUEPRINT, GOLDEN):
        proc = _run_cli(target)
        assert proc.returncode == 0, (
            f"CLI rc={proc.returncode} for {target}: {proc.stderr}"
        )
        assert "=== page: status (" in proc.stdout


def test_cli_exits_one_on_gate_failing_script(tmp_path):
    if not _HAS_PREV:
        assert False, RED
    bad = tmp_path / "bad_app.py"
    bad.write_text(
        "from flashx_author import Author\n"
        "def build():\n"
        "    a = Author(255, 200)\n"
        "    p = a.page('p')\n"
        "    p.widget('button', 'A', action='api:p.a', rect=(8, 8, 40, 14))\n"
        "    p.widget('button', 'B', action='api:p.b', rect=(20, 8, 40, 14))\n"
        "    return a\n",
        encoding="utf-8",
    )
    proc = _run_cli(bad)
    assert proc.returncode == 1
    assert proc.stdout == ""
    assert "FAIL" in proc.stderr
