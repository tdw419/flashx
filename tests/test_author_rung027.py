"""rung027 — declarative JSON blueprint loader (flashx_author_blueprint).

Every gate claim in these tests routes through flashx_author: the
blueprint loader must raise the EXACT AuthorError subclasses the SDK
raises (zero gate bypass), and byte-parity against an equivalent
hand-written flashx_author build proves the loader is a pure
declarative surface over the ONE canonical gate stack.

RED-LEG IDIOM (lane rule [10]): every test branches on
importlib.util.find_spec("flashx_author_blueprint") — on the UNPATCHED
tree each test fails with an explicit RED-leg assertion (pytest rc=1,
never a collection error rc=2).
"""

import copy
import importlib.util
import json
import os
import subprocess
import sys

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO_ROOT, "src")

_HAS_BP = importlib.util.find_spec("flashx_author_blueprint") is not None

if _HAS_BP:
    if _SRC not in sys.path:
        sys.path.insert(0, _SRC)
    import flashx_author
    import flashx_author_blueprint as fb
    from flashx_author import (
        AuthorCapError,
        AuthorClearRectError,
        AuthorGeometryError,
        AuthorMailboxError,
        AuthorTargetError,
        POOL_CAP,
        WIN_H,
    )

RED = "RED leg: flashx_author_blueprint absent on unpatched tree (rung027)"

TABS = ["STATUS", "ZONES", "LOG"]
SLOTS = {"STATUS": 8, "ZONES": 34, "LOG": 60}
ACTIVE_C = [46, 139, 87]
SIB_C = [105, 105, 105]

PAGES = [
    {
        "name": "STATUS",
        "widgets": [
            {"type": "header", "text": "STATUS OVERVIEW",
             "rect": [8, 26, 110, 12], "color": [25, 42, 86]},
            {"type": "button", "text": "REFRESH", "action": "api:status.refresh",
             "rect": [8, 130, 50, 16], "color": [178, 34, 34]},
            {"type": "card", "text": "CPU 12%", "rect": [70, 60, 40, 20]},
        ],
    },
    {
        "name": "ZONES",
        "widgets": [
            {"type": "text", "text": "ZONE A OK", "rect": [8, 60, 50, 12]},
            {"type": "button", "text": "VALVE", "action": "page:zones",
             "rect": [8, 130, 50, 16]},
        ],
    },
    {
        "name": "LOG",
        "widgets": [
            {"type": "header", "text": "EVENT LOG", "rect": [8, 26, 80, 12]},
            {"type": "text", "text": "BOOT OK", "rect": [8, 60, 50, 12]},
        ],
    },
]

BLUEPRINT = {
    "width": 255,
    "height": 200,
    "nav_tabs": TABS,
    "nav_x_slots": SLOTS,
    "nav_colors": {"active": ACTIVE_C, "sibling": SIB_C},
    "pages": PAGES,
}

EXPECTED_WIDGETS = 3 * len(TABS) + sum(len(p["widgets"]) for p in PAGES)


def _write_bp(tmpdir, data, name="bp.json"):
    path = os.path.join(str(tmpdir), name)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    return path


def _hand_build():
    """Equivalent hand-written flashx_author build (golden reference)."""
    author = flashx_author.Author(255, 200)
    for page_data in PAGES:
        page = author.page(page_data["name"])
        page.nav_bar(
            TABS, active=page_data["name"], x_slots=dict(SLOTS),
            active_color=tuple(ACTIVE_C), sibling_color=tuple(SIB_C),
        )
        for wd in page_data["widgets"]:
            page.widget(
                wd["type"], wd["text"], action=wd.get("action"),
                rect=tuple(wd["rect"]),
                color=tuple(wd["color"]) if "color" in wd else None,
            )
    return author


def _run_cli(*args):
    env = dict(os.environ)
    env["PYTHONPATH"] = _SRC + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    return subprocess.run(
        [sys.executable, "-m", "flashx_author_blueprint", *args],
        capture_output=True, text=True, cwd=_REPO_ROOT, env=env, timeout=60,
    )


# ----------------------------------------------------------------------
def test_red_leg_module_present():
    if not _HAS_BP:
        assert False, RED


def test_load_blueprint_builds_gated_author(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    path = _write_bp(tmp_path, BLUEPRINT)
    author = fb.load_blueprint(path)
    assert isinstance(author, flashx_author.Author)
    assert [p.name for p in author.pages] == TABS
    total = sum(len(p.widgets) for p in author.pages)
    assert total == EXPECTED_WIDGETS and total > 0
    # build_doc() ran inside from_blueprint: every write-time gate green.
    doc = author.build_doc()
    assert doc.stage_width == 255 and doc.stage_height == 200


def test_fixed_non_jumping_x_slots(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    path = _write_bp(tmp_path, BLUEPRINT)
    author = fb.load_blueprint(path)
    for label in TABS:
        xs = [wd.rect[0]
              for page in author.pages for wd in page.widgets
              if wd.name.startswith("tab__") and wd.action == "page:" + label.lower()]
        assert xs, f"no tab widget targets page:{label.lower()}"
        assert len(set(xs)) == 1, f"tab {label!r} jumps: {xs}"
        assert xs[0] == SLOTS[label]


def test_byte_parity_with_hand_written_build(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    path = _write_bp(tmp_path, BLUEPRINT)
    author = fb.load_blueprint(path)
    hand = _hand_build()
    assert sum(len(p.widgets) for p in hand.pages) == EXPECTED_WIDGETS
    bp_spec = tmp_path / "bp_spec.json"
    hand_spec = tmp_path / "hand_spec.json"
    author.write_spec(str(bp_spec))
    hand.write_spec(str(hand_spec))
    with open(str(bp_spec), "rb") as handle:
        bp_bytes = handle.read()
    with open(str(hand_spec), "rb") as handle:
        hand_bytes = handle.read()
    assert len(bp_bytes) > 0 and len(hand_bytes) > 0
    assert bp_bytes == hand_bytes


def test_blueprint_error_is_author_error():
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    assert issubclass(fb.BlueprintError, flashx_author.AuthorError)


def test_unknown_keys_and_malformed_schema_fail_closed(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    bad_page = dict(PAGES[0], label="X")
    bad_widget = dict(
        PAGES[0],
        widgets=[dict(PAGES[0]["widgets"][0], colr=[0, 0, 0])]
        + PAGES[0]["widgets"][1:],
    )
    variants = [
        ("top-level key", dict(BLUEPRINT, colour={"active": ACTIVE_C})),
        ("page key", dict(BLUEPRINT, pages=[bad_page] + PAGES[1:])),
        ("widget key", dict(BLUEPRINT, pages=[bad_widget] + PAGES[1:])),
        ("pages not a list", dict(BLUEPRINT, pages={"STATUS": PAGES[0]})),
        ("pages empty", dict(BLUEPRINT, pages=[])),
        ("widgets not a list", dict(BLUEPRINT, pages=[[dict(PAGES[0], widgets="nope")] + PAGES[1:]])),
        ("page missing widgets", dict(BLUEPRINT, pages=[{"name": "SOLO"}])),
        ("page missing name", dict(BLUEPRINT, pages=[{"widgets": []}])),
        ("missing pages key", {k: v for k, v in BLUEPRINT.items() if k != "pages"}),
        ("nav_tabs not a list", dict(BLUEPRINT, nav_tabs="STATUS")),
        ("nav_x_slots not a dict", dict(BLUEPRINT, nav_x_slots=[8, 34, 60])),
        ("widget rect 3-elem", dict(BLUEPRINT, pages=[dict(
            PAGES[0], widgets=[dict(PAGES[0]["widgets"][0], rect=[8, 26, 110])]
        )] + PAGES[1:])),
        ("widget rect non-int", dict(BLUEPRINT, pages=[dict(
            PAGES[0], widgets=[dict(PAGES[0]["widgets"][0], rect=[8.5, 26, 110, 12])]
        )] + PAGES[1:])),
        ("widget color 2-elem", dict(BLUEPRINT, pages=[dict(
            PAGES[0], widgets=[dict(PAGES[0]["widgets"][0], color=[1, 2])]
        )] + PAGES[1:])),
        ("widget missing text", dict(BLUEPRINT, pages=[dict(
            PAGES[0], widgets=[{"type": "header", "rect": [8, 26, 110, 12]}]
        )] + PAGES[1:])),
        ("widget missing rect", dict(BLUEPRINT, pages=[dict(
            PAGES[0], widgets=[{"type": "header", "text": "X"}]
        )] + PAGES[1:])),
    ]
    for i, (label, data) in enumerate(variants):
        path = _write_bp(tmp_path, data, name=f"bp_bad_{i}.json")
        with pytest.raises(fb.BlueprintError) as excinfo:
            fb.load_blueprint(path)
        assert str(excinfo.value)
        # the canonical check() route agrees (one gate stack, no second
        # validator disagreeing)
        assert fb.check_blueprint(path)[0] is False


# ----------------------------------------------------------------------
# Gate passthrough: blueprint documents hitting each flashx_author gate
# raise the EXACT AuthorError subclass — zero gate bypass.
# ----------------------------------------------------------------------
def _variant(mutate_page0):
    data = copy.deepcopy(BLUEPRINT)
    mutate_page0(data)
    return data


def test_gate_overlap(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)

    def mutate(data):
        data["pages"][0]["widgets"][2]["rect"] = [70, 30, 40, 20]  # hits header

    path = _write_bp(tmp_path, _variant(mutate))
    with pytest.raises(AuthorGeometryError):
        fb.load_blueprint(path)


def test_gate_below_visible_window(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)

    def mutate(data):
        data["pages"][0]["widgets"][1]["rect"] = [8, 190, 50, 16]  # y+h=206

    path = _write_bp(tmp_path, _variant(mutate))
    assert WIN_H == 200
    with pytest.raises(AuthorMailboxError):
        fb.load_blueprint(path)


def test_gate_doc_total_widget_cap(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    # 33 tiny widgets on one page (no nav): distinct rows, distinct text.
    widgets = [
        {"type": "text", "text": f"W{i:02d}", "rect": [8, i * 6, 10, 2]}
        for i in range(33)
    ]
    data = {"pages": [{"name": "SOLO", "widgets": widgets}]}
    assert len(widgets) == 33
    path = _write_bp(tmp_path, data)
    with pytest.raises(AuthorCapError):
        fb.load_blueprint(path)


def test_gate_pool_cap(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    big = "T" * 400
    widgets = [
        {"type": "text", "text": big, "rect": [8, 10 + i * 30, 200, 20]}
        for i in range(3)
    ]
    data = {"pages": [{"name": "SOLO", "widgets": widgets}]}
    assert 3 * 400 > POOL_CAP
    path = _write_bp(tmp_path, data)
    with pytest.raises(flashx_author.AuthorPoolError):
        fb.load_blueprint(path)


def test_gate_max_clr(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    # Page A holds one tiny rect; page B holds 10 rects none of which is
    # contained in A's rect -> page A needs 10 clear rects > MAX_CLR=8.
    page_a = {"name": "A", "widgets": [
        {"type": "text", "text": "A", "rect": [5, 5, 4, 4]},
    ]}
    page_b = {"name": "B", "widgets": [
        {"type": "text", "text": f"B{i}", "rect": [10 + i * 24, 40, 8, 8]}
        for i in range(10)
    ]}
    data = {"pages": [page_a, page_b]}
    path = _write_bp(tmp_path, data)
    with pytest.raises(AuthorClearRectError):
        fb.load_blueprint(path)


def test_gate_dangling_page_target(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)

    def mutate(data):
        data["pages"][0]["widgets"][1]["action"] = "page:GHOST"

    path = _write_bp(tmp_path, _variant(mutate))
    with pytest.raises(AuthorTargetError):
        fb.load_blueprint(path)


# ----------------------------------------------------------------------
# CLI: python3 -m flashx_author_blueprint check <bp.json> [--out spec]
# ----------------------------------------------------------------------
def test_cli_check_valid(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    path = _write_bp(tmp_path, BLUEPRINT)
    out = str(tmp_path / "spec.json")
    result = _run_cli("check", path, "--out", out)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith(f"OK 3/{EXPECTED_WIDGETS}")
    with open(out, "rb") as handle:
        spec_bytes = handle.read()
    assert len(spec_bytes) > 0
    # Deterministic: a second run emits identical bytes.
    out2 = str(tmp_path / "spec2.json")
    result2 = _run_cli("check", path, "--out", out2)
    assert result2.returncode == 0, result2.stdout + result2.stderr
    with open(out2, "rb") as handle:
        assert handle.read() == spec_bytes


def test_cli_check_gate_failure_writes_no_out(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)

    def mutate(data):
        data["pages"][0]["widgets"][2]["rect"] = [70, 30, 40, 20]

    path = _write_bp(tmp_path, _variant(mutate), name="bp_overlap.json")
    out = str(tmp_path / "never.json")
    result = _run_cli("check", path, "--out", out)
    assert result.returncode == 1
    assert result.stdout.startswith("FAIL")
    assert not os.path.exists(out)


def test_cli_check_invalid_json_writes_no_out(tmp_path):
    if not _HAS_BP:
        pytest.fail(RED, pytrace=False)
    path = tmp_path / "garbage.json"
    path.write_text("{not json", encoding="utf-8")
    out = str(tmp_path / "never.json")
    result = _run_cli("check", str(path), "--out", out)
    assert result.returncode == 1
    assert result.stdout.startswith("FAIL JSONDecodeError")
    assert not os.path.exists(out)
