"""rung042 -- examples/process_monitor: tabbed CPU/TILE/BOX monitor tile.

Arc 4 / R042 charter gates (ticket contract, all measured on the LIVE
artifact, never a stub of the app):

1. Gate stack: `python3 -m flashx_author check examples/process_monitor.py
   --json` exits 0; the built Author's budget() shows doc-total widgets
   <= 60, per-page widgets <= 32, pool_bytes <= 1024 (POOL_CAP), and
   every clear_rects_per_page <= MAX_CLR (shared dock/strip geometry
   keeps them exactly [0, 0, 0]); each tab page is reachable via its
   `page:` action and the tab-target set is exactly {cpu, tile, box}.
2. Separate compile passes: `pixel_page_compile.py --verify` rc=0 AND a
   SEPARATE `--census` run rc=0 on the emitted spec (scratch
   flashx_fuzz_ tempdir only); two compile_rts runs reproduce a
   byte-identical .rts.png (determinism). When the real glyph toolchain
   is absent from the machine, the rung023/039/041 STUB toolchain proves
   the same separate-invocation + determinism contract (never a skip).
3. Deterministic ASCII: render_spec_ascii output is byte-stable across
   two invocations and contains EACH tab page's title row.
4. JSON parity twin: from_blueprint(process_monitor_blueprint.json)
   yields a budget dict EQUAL to the Python-authored app's budget, and
   the blueprint's emitted spec bytes are byte-identical to the Python
   app's.

RED-LEG IDIOM (lane rule [10]): the rung branches on
importlib.util.find_spec("examples.process_monitor") -- on unpatched
HEAD the module is absent and the RED-leg test asserts False, so pytest
exits rc=1 (assertion failure), never rc=2 (collection error).

The tile ships DETERMINISTIC SAMPLE METRICS by charter: the suite
enforces that NO live process/system sampling surface (psutil,
subprocess, /proc, filesystem reads) exists in the app source.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_HERE)
_SRC = os.path.join(_REPO_ROOT, "src")
for _p in (_SRC, _REPO_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from flashx_author import Author, check as author_check  # noqa: E402
from flashx_author import MAX_CLR, POOL_CAP  # noqa: E402
from flashx_author_blueprint import check_blueprint, from_blueprint  # noqa: E402

EXAMPLE = os.path.join(_REPO_ROOT, "examples", "process_monitor.py")
BLUEPRINT = os.path.join(
    _REPO_ROOT, "examples", "process_monitor_blueprint.json"
)
TAB_TARGETS = {"cpu", "tile", "box"}
TITLES = {
    "cpu": "CPU MONITOR",
    "tile": "TILE MONITOR",
    "box": "BOX MONITOR",
}

# Caps (rung023/024/034 parity envelope; compared against the SDK's own
# constants where they exist, never loosened literals).
MAX_WIDGETS_DOC_TOTAL = 60
MAX_WIDGETS_PER_PAGE = 32
MAX_API_ENDPOINTS = 8

# RED-LEG branch point (rule [10]): find_spec, never a bare import.
_HAS_APP = importlib.util.find_spec("examples.process_monitor") is not None


def _require_rung042():
    if not _HAS_APP:
        assert False, (
            "RED leg (rung042): examples.process_monitor absent on this "
            "tree (unpatched HEAD) -- expected RED (pytest rc=1), rc=2 "
            "refused"
        )
    for path in (EXAMPLE, BLUEPRINT):
        assert os.path.exists(path), (
            f"RED leg (rung042): required artifact missing: {path}"
        )


def _load_build(script_path):
    """Load an example's module-level build() without importing 'examples'."""
    spec = importlib.util.spec_from_file_location(
        "_rung042_process_monitor", script_path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build


def _build():
    _require_rung042()
    author = _load_build(EXAMPLE)()
    assert isinstance(author, Author)
    return author


def _require_tempdir():
    """Charter scope: compile artifacts ONLY inside a flashx_fuzz_ tmpdir."""
    return tempfile.TemporaryDirectory(prefix="flashx_fuzz_")


def _real_toolchain_paths():
    from flashx_ir.export_pixel_page import _DEFAULT_GLYPH_REPO

    repo = os.environ.get("FLASHX_GLYPH_REPO", str(_DEFAULT_GLYPH_REPO))
    required = [
        os.path.join(repo, "programs", "pixel_page_compile.py"),
        os.path.join(repo, "programs", "pixel_page.glyph"),
        os.path.join(
            repo, "systems", "infinite_map_rs", "target", "release",
            "glyph_assemble_words",
        ),
    ]
    return repo, required


_STUB_ASSEMBLER = (
    "#!/bin/sh\n"
    "# argv: <page_glyph> <words_out> -- constant marker so two exports\n"
    "# of the identical spec are byte-identical.\n"
    "printf 'BASE_WORDS' > \"$2\"\n"
)

_STUB_COMPILER = (
    "import argparse, os, sys\n"
    "from pathlib import Path\n"
    "p = argparse.ArgumentParser()\n"
    "p.add_argument('--spec')\n"
    "p.add_argument('--program')\n"
    "p.add_argument('--base-words')\n"
    "p.add_argument('--out')\n"
    "p.add_argument('--manifest')\n"
    "p.add_argument('--verify', action='store_true')\n"
    "p.add_argument('--census', action='store_true')\n"
    "a = p.parse_args()\n"
    "mode = 'verify' if a.verify else 'census' if a.census else 'compile'\n"
    "log = os.environ.get('FLASHX042_GATE_LOG')\n"
    "if log:\n"
    "    with open(log, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(mode + '\\n')\n"
    "if a.out:\n"
    "    Path(a.out).write_bytes(b'RTS_STUB_BYTES\\x89PNG\\r\\n\\x1a\\n')\n"
    "    Path(a.manifest).write_text('{}\\n')\n"
    "sys.exit(0)\n"
)


def _make_stub_toolchain(tmp_path, monkeypatch):
    """rung023/039/041 stub-toolchain pattern (no skip): FLASHX_GLYPH_REPO
    points at tmp stubs so the compiler gate + compile_rts both run."""
    repo = tmp_path / "glyph_repo"
    (repo / "programs").mkdir(parents=True)
    (repo / "programs" / "pixel_page_compile.py").write_text(_STUB_COMPILER)
    (repo / "programs" / "pixel_page.glyph").write_text("")
    assembler = tmp_path / "stub_assembler.sh"
    assembler.write_text(_STUB_ASSEMBLER)
    assembler.chmod(0o755)
    monkeypatch.setenv("FLASHX_GLYPH_REPO", str(repo))
    monkeypatch.setenv("FLASHX_GLYPH_ASSEMBLER", str(assembler))
    return repo / "programs" / "pixel_page_compile.py"


def _compiler_argv(compiler, spec_path, mode):
    """The canonical separate-pass invocation (flashx_shell.bridge
    _compiler_pass form): --verify and --census are ALWAYS distinct
    subprocesses on the SAME staged spec."""
    return [sys.executable, str(compiler), "--spec", str(spec_path),
            f"--{mode}"]


# ----------------------------------------------------------------------
# RED leg
# ----------------------------------------------------------------------
def test_red_leg_process_monitor_artifacts_present():
    _require_rung042()


# ----------------------------------------------------------------------
# Gate 1: CLI gate stack + live budget envelope
# ----------------------------------------------------------------------
def test_gate_stack_check_cli_exits_zero(tmp_path):
    _require_rung042()
    env = dict(os.environ, PYTHONPATH=_SRC)
    proc = subprocess.run(
        [sys.executable, "-m", "flashx_author", "check", EXAMPLE, "--json"],
        capture_output=True, text=True, env=env, cwd=_REPO_ROOT, timeout=120,
    )
    assert proc.returncode == 0, (
        f"check rc={proc.returncode} stdout={proc.stdout!r} "
        f"stderr={proc.stderr!r}"
    )
    assert proc.stdout.strip(), "check --json printed no verdict"


def test_budget_envelope_doc_total_per_page_pool_and_max_clr():
    author = _build()
    budget = author.budget()
    # two-state gate: the tile actually placed content
    assert budget["pages"] == 3
    assert budget["widgets"]["used"] > 0
    assert budget["pool_bytes"]["used"] > 0
    # doc-total cap (rung034 envelope) vs the SDK's own constant
    assert budget["widgets"]["used"] <= budget["widgets"]["max"]
    assert budget["widgets"]["used"] <= MAX_WIDGETS_DOC_TOTAL
    # PER-PAGE cap: 32 is the per-page envelope (charter Brake #3 note)
    per_page = [len(page.widgets) for page in author.pages]
    assert max(per_page) <= MAX_WIDGETS_PER_PAGE, per_page
    # pool cap vs the SDK's own POOL_CAP constant
    assert budget["pool_bytes"]["used"] <= budget["pool_bytes"]["max"]
    assert budget["pool_bytes"]["used"] <= POOL_CAP
    # clear-rect law vs the SDK's own MAX_CLR constant, then the shared
    # dock/strip claim: identical layout on every page -> exactly zero
    assert max(budget["clear_rects_per_page"]) <= MAX_CLR, budget
    assert budget["clear_rects_per_page"] == [0] * budget["pages"], budget
    assert author.clear_rect_counts() == [0, 0, 0]
    # api endpoint cap
    assert budget["api_endpoints"]["used"] <= budget["api_endpoints"]["max"]
    assert budget["api_endpoints"]["used"] <= MAX_API_ENDPOINTS
    assert budget["api_endpoints"]["used"] > 0


def test_tab_targets_exactly_cpu_tile_box_and_reachable():
    author = _build()
    assert {p.name for p in author.pages} == TAB_TARGETS, (
        "tab page names must be exactly {cpu, tile, box}"
    )
    # distinct first-tab targets per page (Author page() gate)
    targets = [p.first_tab_target for p in author.pages]
    assert None not in targets, targets
    assert set(targets) == TAB_TARGETS, targets
    assert len(set(targets)) == len(targets)
    # every tab page reachable via its page: action; the doc's page:
    # action set is EXACTLY the tab target set (tab actions name each
    # tab page deterministically, nothing dangles)
    page_actions = {
        wd.action for p in author.pages for wd in p.widgets
        if wd.action and wd.action.startswith("page:")
    }
    assert page_actions == {f"page:{t}" for t in TAB_TARGETS}, page_actions
    for page in author.pages:
        on_page = {wd.action for wd in page.widgets
                   if wd.action and wd.action.startswith("page:")}
        assert on_page == page_actions, (page.name, on_page)


def test_shared_dock_strip_geometry_nav_slots_never_jump():
    author = _build()
    per_label = {}
    for page in author.pages:
        for wd in page.widgets:
            if wd.type == "tab":
                per_label.setdefault(wd.text, []).append(wd.rect[0])
    assert set(per_label) == {"CPU", "TILE", "BOX"}, per_label
    for label in ("CPU", "TILE", "BOX"):
        xs = per_label[label]
        assert len(xs) == 3, f"{label}: seen on {len(xs)} pages"
        assert len(set(xs)) == 1, f"{label}: slot jumps across pages: {xs}"
    assert per_label["CPU"] == [8, 8, 8]
    assert per_label["TILE"] == [34, 34, 34]
    assert per_label["BOX"] == [60, 60, 60]
    # shared dock strip: metric rows share IDENTICAL rects on every page
    # (this is what holds clear_rects at exactly 0)
    def row_rects(page):
        return sorted(
            (wd.rect for wd in page.widgets if wd.type == "card"),
        )
    ref = row_rects(author.pages[0])
    assert len(ref) >= 4, "each tab page needs >= 4 metric rows"
    for page in author.pages[1:]:
        assert row_rects(page) == ref, (
            f"page {page.name!r} breaks the shared dock strip geometry"
        )


def test_deterministic_sample_metrics_distinct_per_tab():
    author = _build()
    # DISTINCT-INPUT gate (anti-tautology): the three tab pages carry
    # >= 3 DISTINCT metric texts each and pairwise-different sets --
    # identical metrics everywhere would be a broken monitor
    per_page_texts = []
    for page in author.pages:
        texts = {wd.text for wd in page.widgets if wd.type == "card"}
        assert len(texts) >= 3, f"page {page.name!r}: too few metrics"
        per_page_texts.append(texts)
    assert per_page_texts[0] != per_page_texts[1]
    assert per_page_texts[1] != per_page_texts[2]
    assert per_page_texts[0] != per_page_texts[2]
    # footer visible on every page (shared footer band)
    for page in author.pages:
        band = page.footer_band(16)
        assert band == (0, 184, 255, 16)
        footer_texts = [
            wd for wd in page.widgets
            if wd.rect[1] >= 184 and wd.type == "text"
        ]
        assert footer_texts, f"page {page.name!r}: footer band not visible"


# ----------------------------------------------------------------------
# Deterministic-fixture charter enforcement (no live sampling surface)
# ----------------------------------------------------------------------
FORBIDDEN_LIVE_TOKENS = (
    r"\bpsutil\b",
    r"\bsubprocess\b",
    r"\bos\.system\b",
    r"\bos\.popen\b",
    r"\b/proc\b",
    r"\bopen\(",
    r"\bos\.listdir\b",
    r"\bos\.scandir\b",
    r"\bos\.stat\b",
    r"\bpathlib\b",
    r"\bglob\.",
    r"\bsocket\b",
    r"\btime\.time\b",
    r"\bdatetime\b",
    r"\brandom\b",
)


def test_tile_ships_static_fixtures_with_no_live_sampling_surface():
    _require_rung042()
    with open(EXAMPLE, "r", encoding="utf-8") as handle:
        source = handle.read()
    for pattern in FORBIDDEN_LIVE_TOKENS:
        assert re.search(pattern, source) is None, (
            "process_monitor.py must ship deterministic sample metrics "
            "(no live process/system sampling at compile time or runtime);"
            f" forbidden token {pattern!r}"
        )
    # twice-built app is byte-identical in its emitted spec (the fixture
    # is static, not sampled at build time)
    author_a = _build()
    author_b = _build()
    assert author_a.budget() == author_b.budget()
    with _require_tempdir() as td:
        out_a = os.path.join(td, "a.spec.json")
        out_b = os.path.join(td, "b.spec.json")
        author_a.write_spec(out_a)
        author_b.write_spec(out_b)
        with open(out_a, "rb") as fa, open(out_b, "rb") as fb:
            assert fa.read() == fb.read(), (
                "two builds of the static fixture diverged (non-determinism)"
            )


# ----------------------------------------------------------------------
# Gate 2: separate --verify / --census compile passes + determinism
# ----------------------------------------------------------------------
def test_separate_verify_and_census_passes_and_deterministic_rts(
        tmp_path, monkeypatch):
    _require_rung042()
    repo, required = _real_toolchain_paths()
    real_toolchain = all(os.path.exists(p) for p in required)
    if real_toolchain:
        compiler = os.path.join(repo, "programs", "pixel_page_compile.py")
    else:
        # no skips: the stub toolchain (rung023/039/041 pattern) proves
        # the SAME separate-invocation + determinism contract
        compiler = str(_make_stub_toolchain(tmp_path, monkeypatch))

    author = _build()
    with _require_tempdir() as td:
        spec_path = os.path.join(td, "process_monitor.spec.json")
        author.write_spec(spec_path)
        assert os.path.exists(spec_path)

        argv_verify = _compiler_argv(compiler, spec_path, "verify")
        argv_census = _compiler_argv(compiler, spec_path, "census")
        # distinct invocations, same staged spec (lane law)
        assert argv_verify != argv_census
        assert argv_verify[:4] == argv_census[:4]

        log = os.path.join(td, "gate.log")
        env = dict(os.environ, FLASHX042_GATE_LOG=log)

        run_verify = subprocess.run(
            argv_verify, capture_output=True, text=True, env=env, timeout=120
        )
        assert run_verify.returncode == 0, (
            f"--verify rc={run_verify.returncode} "
            f"stderr={run_verify.stderr!r}"
        )
        run_census = subprocess.run(
            argv_census, capture_output=True, text=True, env=env, timeout=120
        )
        assert run_census.returncode == 0, (
            f"--census rc={run_census.returncode} "
            f"stderr={run_census.stderr!r}"
        )
        # the two passes really ran as TWO separate invocations, verify
        # first (recorder log)
        assert log and open(log, encoding="utf-8").read().splitlines() == [
            "verify", "census"
        ]

        # determinism: two compile_rts runs -> byte-identical .rts.png
        from flashx_ir.export_pixel_page import compile_rts

        out1 = os.path.join(td, "process_monitor.rts.png")
        out2 = os.path.join(td, "process_monitor_again.rts.png")
        assert compile_rts(spec_path, out1) == out1
        assert compile_rts(spec_path, out2) == out2
        with open(out1, "rb") as handle:
            bytes1 = handle.read()
        with open(out2, "rb") as handle:
            bytes2 = handle.read()
        assert len(bytes1) > 0, "empty .rts.png"
        assert bytes1 == bytes2, ".rts.png is not byte-identical across runs"
        if real_toolchain:
            assert bytes1[:8] == b"\x89PNG\r\n\x1a\n"


# ----------------------------------------------------------------------
# Gate 3: deterministic ASCII preview with EVERY tab page's title row
# ----------------------------------------------------------------------
def test_ascii_preview_byte_stable_and_contains_every_tab_title():
    _require_rung042()
    from flashx_author_preview import render_spec_ascii
    from flashx_ir.export_pixel_page import export_pixel_page_spec

    author = _build()
    spec = export_pixel_page_spec(author._doc)
    ascii_a = render_spec_ascii(spec)
    ascii_b = render_spec_ascii(spec)
    assert ascii_a, "empty ASCII preview"
    assert ascii_a == ascii_b, "render_spec_ascii is not byte-stable"
    for target, title in TITLES.items():
        assert title in ascii_a, (
            f"tab page {target!r} title row {title!r} missing from the "
            f"ASCII preview"
        )


# ----------------------------------------------------------------------
# Gate 4: JSON parity twin
# ----------------------------------------------------------------------
def test_blueprint_budget_parity_with_python_app():
    _require_rung042()
    with open(BLUEPRINT, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    author_bp = from_blueprint(data)
    author_py = _build()
    assert author_bp.budget() == author_py.budget(), (
        "from_blueprint budget != Python-authored budget (parity gate)"
    )


def test_blueprint_spec_emission_byte_identical_to_python(tmp_path):
    _require_rung042()
    py_out = str(tmp_path / "py.spec.json")
    bp_out = str(tmp_path / "bp.spec.json")
    ok_py, msg_py = author_check(EXAMPLE, out=py_out)
    assert ok_py, f"process_monitor.py check refused: {msg_py}"
    ok_bp, msg_bp = check_blueprint(BLUEPRINT, out=bp_out)
    assert ok_bp, f"process_monitor_blueprint.json check refused: {msg_bp}"
    with open(py_out, "rb") as handle:
        py_bytes = handle.read()
    with open(bp_out, "rb") as handle:
        bp_bytes = handle.read()
    assert len(py_bytes) > 0 and len(bp_bytes) > 0
    assert py_bytes == bp_bytes, (
        "blueprint emission is not byte-identical to the Python app "
        "(JSON parity twin gate)"
    )
