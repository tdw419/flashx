"""rung030 — Hypothesis differential compiler fuzzer tests (RED-first).

Gates exercised:
  A. RED-leg idiom (lane rule [10]): every test branches on
     importlib.util.find_spec("flashx_diff_fuzz"); on the UNPATCHED tree
     each test fails with an explicit RED-leg assertion (pytest rc=1,
     NEVER a collection error rc=2). Zero pytest.skip calls.
  B. GREEN gates: >= 50 differential-parity examples (Hypothesis when
     available, deterministic stdlib sampler otherwise — real
     assertions either way, no reward hacking), invalid-mutation
     negative legs, spy-runner separate --verify/--census legs (with a
     non-zero-census negative leg), CLI rc=0 with zero temp leaks.
  C. Hermeticity: database=None everywhere; no .hypothesis/ dir and no
     flashx_fuzz_* leftovers in the system temp dir.

Clean-room law: pure Python + stdlib (+ hypothesis, lazily guarded) only.
"""

import glob
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_HAS_MOD = importlib.util.find_spec("flashx_diff_fuzz") is not None
_HAS_HYP = importlib.util.find_spec("hypothesis") is not None

if _HAS_MOD:
    import flashx_author  # noqa: F401  (AuthorError family for negative legs)
    import flashx_diff_fuzz as fdf

RED = "RED leg: flashx_diff_fuzz absent on unpatched tree (rung030)"


@pytest.fixture(autouse=True)
def _hypothesis_storage_outside_repo(tmp_path_factory, monkeypatch):
    """Hermeticity: hypothesis (including its constants store, which is
    written even with database=None) must never create .hypothesis/ in
    the repository tree."""
    storage = tmp_path_factory.mktemp("hyp_storage")
    monkeypatch.setenv("HYPOTHESIS_STORAGE_DIRECTORY", str(storage))


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------

class _SpyRunner:
    """Records every subprocess argv; replays scripted return codes."""

    def __init__(self, returncodes):
        self.calls = []
        self._rcs = list(returncodes)

    def __call__(self, argv, **kwargs):
        self.calls.append(list(argv))
        rc = self._rcs.pop(0) if self._rcs else 0
        return subprocess.CompletedProcess(
            argv, rc, stdout="", stderr="simulated compiler failure" if rc else ""
        )


def _base_blueprint():
    """Hand-built MINIMAL valid blueprint (deterministic mutation base)."""
    return {
        "width": 255,
        "height": 200,
        "nav_tabs": ["A"],
        "pages": [
            {
                "name": "alpha",
                "active_tab": "A",
                "widgets": [
                    {
                        "type": "header",
                        "text": "BASE",
                        "rect": [2, 26, 60, 12],
                        "color": [1, 2, 3],
                    }
                ],
            }
        ],
    }


# ----------------------------------------------------------------------
# Gate B1: differential parity over 50 generated valid blueprints
# ----------------------------------------------------------------------

def test_differential_parity_fifty_examples_distinct():
    if not _HAS_MOD:
        assert False, RED
    shas = set()
    if _HAS_HYP:
        from hypothesis import HealthCheck, given, settings

        @settings(
            max_examples=50,
            database=None,
            derandomize=True,
            deadline=None,
            suppress_health_check=list(HealthCheck),
        )
        @given(fdf.valid_blueprint_strategy())
        def _case(bp):
            summary = fdf.check_differential_parity(bp)
            assert isinstance(summary, dict)
            assert summary["spec_sha256"]
            shas.add(summary["spec_sha256"])

        _case()
    else:
        for bp in fdf.iter_valid_blueprints(50, seed=0):
            summary = fdf.check_differential_parity(bp)
            shas.add(summary["spec_sha256"])
    assert len(shas) >= 50, (
        "distinct-input gate broken: expected >= 50 distinct spec hashes "
        f"for 50 distinct blueprints, got {len(shas)}"
    )


def test_parity_summary_fields_match_budget():
    if not _HAS_MOD:
        assert False, RED
    bp = next(iter(fdf.iter_valid_blueprints(1, seed=11)))
    summary = fdf.check_differential_parity(bp)
    author = fdf.build_author_direct(bp)
    budget = author.budget()
    assert summary["n_pages"] == budget["pages"]
    assert summary["n_widgets"] == budget["widgets"]["used"]
    assert summary["pool_bytes"] == budget["pool_bytes"]["used"]
    assert summary["clr_counts"] == budget["clear_rects_per_page"]
    assert len(summary["spec_sha256"]) == 64


# ----------------------------------------------------------------------
# Gate B2: invalid mutations are rejected fail-closed (non-vacuity)
# ----------------------------------------------------------------------

def test_valid_base_passes_before_mutation():
    if not _HAS_MOD:
        assert False, RED
    summary = fdf.check_differential_parity(_base_blueprint())
    assert summary["n_pages"] == 1 and summary["n_widgets"] == 2


def test_mutation_doc_total_over_32_rejected():
    if not _HAS_MOD:
        assert False, RED
    bp = _base_blueprint()
    for i in range(31):  # 1 page x 2 widgets + 31 x 2 = 64 > 32
        bp["pages"].append(
            {
                "name": f"p{i:02d}",
                "active_tab": "A",
                "widgets": [
                    {
                        "type": "header",
                        "text": f"FILL{i:02d}",
                        "rect": [2, 26, 60, 12],
                        "color": [9, 9, 9],
                    }
                ],
            }
        )
    with pytest.raises(flashx_author.AuthorError):
        fdf.check_differential_parity(bp)


def test_mutation_y_plus_h_over_200_rejected():
    if not _HAS_MOD:
        assert False, RED
    bp = _base_blueprint()
    bp["pages"][0]["widgets"][0]["rect"] = [2, 195, 60, 10]  # 205 > 200
    with pytest.raises(flashx_author.AuthorError):
        fdf.check_differential_parity(bp)


def test_mutation_disallowed_action_prefix_rejected():
    if not _HAS_MOD:
        assert False, RED
    bp = _base_blueprint()
    bp["pages"][0]["widgets"][0] = {
        "type": "button",
        "text": "BADBTN",
        "action": "http:foo",
        "rect": [2, 26, 60, 12],
        "color": [1, 2, 3],
    }
    with pytest.raises(flashx_author.AuthorError):
        fdf.check_differential_parity(bp)


def test_mutation_pool_over_1024_rejected():
    if not _HAS_MOD:
        assert False, RED
    bp = _base_blueprint()
    bp["pages"][0]["widgets"][0]["text"] = "A" * 1100
    with pytest.raises(flashx_author.AuthorError):
        fdf.check_differential_parity(bp)


def test_mutation_unknown_top_level_key_rejected():
    if not _HAS_MOD:
        assert False, RED
    bp = _base_blueprint()
    bp["wat"] = 1
    with pytest.raises(flashx_author.AuthorError):
        fdf.check_differential_parity(bp)


# ----------------------------------------------------------------------
# Gate B3: separate --verify / --census harness (spy runner, XOR law)
# ----------------------------------------------------------------------

def _spy_compile_case(monkeypatch, tmp_path):
    bp = next(iter(fdf.iter_valid_blueprints(1, seed=5)))
    bp_path, spec_path = fdf.materialize_case(tmp_path / "case", bp)
    captured = {}

    def fake_compile_rts(spec, out_path, *args, **kwargs):
        out_path = Path(out_path)
        out_path.write_bytes(b"FAKE-RTS-PNG")
        captured["out"] = str(out_path)
        return str(out_path)

    monkeypatch.setattr(fdf, "compile_rts", fake_compile_rts)
    return spec_path, captured


def test_verify_and_census_run_as_two_separate_invocations(monkeypatch, tmp_path):
    if not _HAS_MOD:
        assert False, RED
    spec_path, _cap = _spy_compile_case(monkeypatch, tmp_path)
    spy = _SpyRunner([])
    result = fdf.compile_and_verify_separate(
        spec_path,
        tmp_path / "out",
        glyph_repo=tmp_path / "glyph",
        runner=spy,
    )
    # TWO-STATE: both invocations actually happened
    assert len(spy.calls) == 2, (
        f"expected exactly 2 separate compiler-check invocations, "
        f"got {len(spy.calls)}"
    )
    verify_argv, census_argv = spy.calls
    assert "--verify" in verify_argv and "--census" not in verify_argv
    assert "--census" in census_argv and "--verify" not in census_argv
    assert verify_argv != census_argv
    assert result["verify_returncode"] == 0
    assert result["census_returncode"] == 0
    assert os.path.exists(result["out_png"])


def test_nonzero_census_raises_after_clean_verify(monkeypatch, tmp_path):
    if not _HAS_MOD:
        assert False, RED
    spec_path, _cap = _spy_compile_case(monkeypatch, tmp_path)
    spy = _SpyRunner([0, 1])  # --verify clean, --census FAILS
    with pytest.raises(fdf.CompileCheckError) as excinfo:
        fdf.compile_and_verify_separate(
            spec_path,
            tmp_path / "out",
            glyph_repo=tmp_path / "glyph",
            runner=spy,
        )
    assert len(spy.calls) == 2  # census WAS reached, not silently skipped
    assert "--census" in spy.calls[1]
    assert "census" in str(excinfo.value).lower()


def test_nonzero_verify_raises_before_census(monkeypatch, tmp_path):
    if not _HAS_MOD:
        assert False, RED
    spec_path, _cap = _spy_compile_case(monkeypatch, tmp_path)
    spy = _SpyRunner([3])  # --verify fails immediately
    with pytest.raises(fdf.CompileCheckError) as excinfo:
        fdf.compile_and_verify_separate(
            spec_path,
            tmp_path / "out",
            glyph_repo=tmp_path / "glyph",
            runner=spy,
        )
    assert len(spy.calls) == 1  # census never ran
    assert "--verify" in spy.calls[0]
    assert "verify" in str(excinfo.value).lower()


# ----------------------------------------------------------------------
# Gate B4: CLI rc=0, two-state temp cleanup, zero leaks
# ----------------------------------------------------------------------

def test_main_cli_rc0_and_two_state_temp_cleanup(monkeypatch, tmp_path):
    if not _HAS_MOD:
        assert False, RED
    tf = tempfile
    before = set(glob.glob(os.path.join(tf.gettempdir(), "flashx_fuzz_*")))
    created = []

    class _SpyTD(tf.TemporaryDirectory):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            created.append(self.name)

    monkeypatch.setattr(tf, "TemporaryDirectory", _SpyTD)
    rc = fdf.main(["--examples", "15", "--seed", "42"])
    assert rc == 0, "CLI fuzz run must exit 0 on a green tree"
    # TWO-STATE: the harness really created scratch dirs, then removed them
    assert created, "harness never created a scratch dir (tautology guard)"
    assert all(not os.path.exists(p) for p in created), (
        f"scratch dirs leaked: {created}"
    )
    after = set(glob.glob(os.path.join(tf.gettempdir(), "flashx_fuzz_*")))
    assert after == before, (
        f"flashx_fuzz_* leftovers changed by the run: {after - before}"
    )


def test_no_hypothesis_db_created_in_repo():
    if not _HAS_MOD:
        assert False, RED
    hydir = os.path.join(_REPO_ROOT, ".hypothesis")
    pre_existing = os.path.isdir(hydir)
    bp = next(iter(fdf.iter_valid_blueprints(1, seed=3)))
    fdf.check_differential_parity(bp)
    assert fdf.main(["--examples", "3", "--seed", "1"]) == 0
    if not pre_existing:
        assert not os.path.isdir(hydir), (
            ".hypothesis/ leaked into the repository tree"
        )


def test_temp_parity_legs_are_hermetic_for_fifty_examples():
    if not _HAS_MOD:
        assert False, RED
    before = set(glob.glob(os.path.join(tempfile.gettempdir(), "flashx_fuzz_*")))
    for bp in fdf.iter_valid_blueprints(50, seed=2):
        fdf.check_differential_parity(bp)
    after = set(glob.glob(os.path.join(tempfile.gettempdir(), "flashx_fuzz_*")))
    assert after == before
