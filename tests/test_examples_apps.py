"""rung028 -- runnable examples/ showcase apps: verification suite.

Skip-free and hermetic: discovers every example under examples/ at run
time and gates it through the real SDK engines (flashx_author.check /
flashx_author_blueprint.check_blueprint). RED-LEG idiom (lane rule
[10]): presence of the required example files is checked with an
explicit assert-False RED leg so a missing rung yields pytest rc=1
(assertion failure), never a collection error (rc=2).
"""

import importlib.util
import os
import subprocess
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_HERE)
_SRC = os.path.join(_REPO_ROOT, "src")
for _p in (_SRC, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from flashx_author import Author, check as author_check  # noqa: E402
from flashx_author_blueprint import check_blueprint  # noqa: E402

EXAMPLES_DIR = os.path.join(_REPO_ROOT, "examples")
REQUIRED = (
    "zone_manager.py",
    "system_monitor.py",
    "zone_manager_blueprint.json",
)

# RED-LEG branch point (rule [10]): branch on the spec finder, never on
# a bare module import that would explode at collection time (rc=2).
_EXAMPLES_FOUND = importlib.util.find_spec("examples") is not None


def _missing_required():
    return [
        name for name in REQUIRED
        if not os.path.exists(os.path.join(EXAMPLES_DIR, name))
    ]


def _load_build(script_path):
    """Load an example's module-level build() without importing 'examples'."""
    spec = importlib.util.spec_from_file_location(
        "_rung028_example_"
        + os.path.basename(script_path)[: -len(".py")],
        script_path,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build


# ----------------------------------------------------------------------
# RED leg: explicit assert-False when the rung's artifacts are absent.
# ----------------------------------------------------------------------
def test_red_leg_required_examples_present():
    if not _EXAMPLES_FOUND:
        assert False, (
            "RED leg (rung028): examples/ package not found under "
            f"{_REPO_ROOT} -- the showcase apps have not landed yet"
        )
    missing = _missing_required()
    assert not missing, (
        "RED leg (rung028): missing required example files under "
        f"examples/: {missing}"
    )


# ----------------------------------------------------------------------
# Every .py example: SDK gates, byte-identical double emission, budget.
# ----------------------------------------------------------------------
def test_all_py_examples_pass_check_with_identical_double_emission(tmp_path):
    py_files = sorted(
        f for f in os.listdir(EXAMPLES_DIR) if f.endswith(".py")
    )
    assert py_files, "no .py examples found under examples/"
    for name in py_files:
        path = os.path.join(EXAMPLES_DIR, name)
        out_a = str(tmp_path / (name + ".a.json"))
        out_b = str(tmp_path / (name + ".b.json"))
        ok_a, msg_a = author_check(path, out=out_a)
        assert ok_a, f"{name}: check() refused: {msg_a}"
        assert msg_a.startswith("OK ") and "/" in msg_a, (
            f"{name}: unexpected verdict {msg_a!r}"
        )
        ok_b, msg_b = author_check(path, out=out_b)
        assert ok_b and msg_b == msg_a, f"{name}: rerun verdict {msg_b!r}"
        with open(out_a, "rb") as handle:
            bytes_a = handle.read()
        with open(out_b, "rb") as handle:
            bytes_b = handle.read()
        assert len(bytes_a) > 0, f"{name}: emitted empty spec"
        assert bytes_a == bytes_b, (
            f"{name}: emission is not byte-identical across two runs"
        )


def test_all_py_examples_stay_within_budget():
    py_files = sorted(
        f for f in os.listdir(EXAMPLES_DIR) if f.endswith(".py")
    )
    assert py_files, "no .py examples found under examples/"
    for name in py_files:
        build = _load_build(os.path.join(EXAMPLES_DIR, name))
        author = build()
        assert isinstance(author, Author)
        budget = author.budget()
        # two-state gate: the app actually placed content (an untouched
        # author would trivially satisfy every <= cap assertion).
        assert budget["pages"] >= 1
        assert budget["widgets"]["used"] > 0
        assert budget["pool_bytes"]["used"] > 0
        # live-cap law (rung034 follow-up): compare against the SDK's own
        # constants, never literals — cap bumps (32 -> 60) must not break CI.
        assert budget["widgets"]["used"] <= budget["widgets"]["max"]
        assert budget["pool_bytes"]["used"] <= budget["pool_bytes"]["max"]
        assert max(budget["clear_rects_per_page"]) <= budget["max_clear_rects"]
        for page in author.pages:
            for wd in page.widgets:
                assert wd.rect[1] + wd.rect[3] <= 200, (
                    f"{name}: widget {wd.text!r} on page {page.name!r} "
                    f"extends past the visible window "
                    f"(y={wd.rect[1]} + h={wd.rect[3]} > 200)"
                )


def test_zone_manager_clear_rect_counts_are_zero():
    author = _load_build(os.path.join(EXAMPLES_DIR, "zone_manager.py"))()
    assert len(author.pages) == 3
    assert [p.name for p in author.pages] == ["status", "zones", "log"]
    assert author.clear_rect_counts() == [0, 0, 0]


# ----------------------------------------------------------------------
# Fixed-slot proof: each tab label keeps one exact x on all 3 pages.
# ----------------------------------------------------------------------
def test_zone_manager_nav_slots_never_jump():
    author = _load_build(os.path.join(EXAMPLES_DIR, "zone_manager.py"))()
    per_label = {}
    for page in author.pages:
        for wd in page.widgets:
            if wd.type == "tab":
                per_label.setdefault(wd.text, []).append(wd.rect[0])
    assert set(per_label) == {"STATUS", "ZONES", "LOG"}, per_label
    for label in ("STATUS", "ZONES", "LOG"):
        xs = per_label[label]
        assert len(xs) == 3, f"{label}: seen on {len(xs)} pages"
        assert len(set(xs)) == 1, f"{label}: slot jumps across pages: {xs}"
    assert per_label["STATUS"] == [8, 8, 8]
    assert per_label["ZONES"] == [34, 34, 34]
    assert per_label["LOG"] == [60, 60, 60]


def test_system_monitor_uses_grid_footer_and_api_endpoints():
    author = _load_build(os.path.join(EXAMPLES_DIR, "system_monitor.py"))()
    assert [p.name for p in author.pages] == ["cpu", "mem"]
    cpu = author.pages[0]
    cards = [wd for wd in cpu.widgets if wd.type == "card"]
    assert len(cards) == 4, "2x2 grid must place 4 metric cards"
    rects = {(wd.rect[0], wd.rect[1]) for wd in cards}
    assert rects == {(8, 42), (52, 42), (8, 76), (52, 76)}, rects
    assert author._api_endpoints == {"api:cpu.sample", "api:mem.sample"}
    for page in author.pages:
        band = page.footer_band(16)
        assert band == (0, 184, 255, 16)
        footer_texts = [
            wd for wd in page.widgets
            if wd.rect[1] >= 184 and wd.type == "text"
        ]
        assert footer_texts, f"page {page.name!r}: footer band not visible"


# ----------------------------------------------------------------------
# Every .json example: blueprint gates.
# ----------------------------------------------------------------------
def test_all_json_examples_pass_blueprint_check(tmp_path):
    json_files = sorted(
        f for f in os.listdir(EXAMPLES_DIR) if f.endswith(".json")
    )
    assert json_files, "no .json examples found under examples/"
    for name in json_files:
        path = os.path.join(EXAMPLES_DIR, name)
        out = str(tmp_path / (name + ".spec.json"))
        ok, msg = check_blueprint(path, out=out)
        assert ok, f"{name}: check_blueprint() refused: {msg}"
        assert msg.startswith("OK "), f"{name}: unexpected verdict {msg!r}"
        with open(out, "rb") as handle:
            assert len(handle.read()) > 0


# ----------------------------------------------------------------------
# Parity proof: blueprint emission == python emission, byte for byte.
# ----------------------------------------------------------------------
def test_zone_manager_blueprint_parity_with_python_sdk(tmp_path):
    py_path = os.path.join(EXAMPLES_DIR, "zone_manager.py")
    bp_path = os.path.join(EXAMPLES_DIR, "zone_manager_blueprint.json")
    py_out = str(tmp_path / "py.spec.json")
    bp_out = str(tmp_path / "bp.spec.json")
    ok_py, msg_py = author_check(py_path, out=py_out)
    assert ok_py, f"zone_manager.py: {msg_py}"
    ok_bp, msg_bp = check_blueprint(bp_path, out=bp_out)
    assert ok_bp, f"zone_manager_blueprint.json: {msg_bp}"
    with open(py_out, "rb") as handle:
        py_bytes = handle.read()
    with open(bp_out, "rb") as handle:
        bp_bytes = handle.read()
    assert len(py_bytes) > 0 and len(bp_bytes) > 0
    assert py_bytes == bp_bytes, (
        "zone_manager_blueprint.json emission is not byte-identical to "
        "zone_manager.py emission (Python SDK / JSON blueprint parity)"
    )


# ----------------------------------------------------------------------
# CLI compatibility: the documented check commands exit 0.
# ----------------------------------------------------------------------
def test_documented_cli_check_commands_exit_0():
    env = dict(os.environ, PYTHONPATH=_SRC)
    cli_cases = [
        (["-m", "flashx_author", "check",
          os.path.join(EXAMPLES_DIR, "zone_manager.py")], "OK 3/"),
        (["-m", "flashx_author", "check",
          os.path.join(EXAMPLES_DIR, "system_monitor.py")], "OK 2/"),
        (["-m", "flashx_author_blueprint", "check",
          os.path.join(EXAMPLES_DIR, "zone_manager_blueprint.json")],
         "OK 3/"),
    ]
    for args, prefix in cli_cases:
        proc = subprocess.run(
            [sys.executable] + args,
            capture_output=True, text=True, env=env,
            cwd=_REPO_ROOT, timeout=60,
        )
        assert proc.returncode == 0, (
            f"cli {args}: rc={proc.returncode} "
            f"stdout={proc.stdout!r} stderr={proc.stderr!r}"
        )
        assert proc.stdout.startswith(prefix), proc.stdout
