"""rung021 — flashx_author check CLI + docs/AUTHOR_SDK_EXAMPLES.md lint.

RED-leg idiom (lane rule [10]): flashx_author itself exists on the
unpatched tree, but the rung021 check CLI does not, so the presence
branch below (importlib.util.find_spec) falls through to the explicit
assert-False RED legs (pytest rc=1) instead of a collection error
(rc=2). Real tests run only when check()/main() exist.

Examples-doc law: every ```python fence in docs/AUTHOR_SDK_EXAMPLES.md
is executed through the check CLI in a subprocess-quiet harness
(stdout/stderr captured, nothing leaks into the pytest log; there is
NO pytest.skip anywhere in this file). Fences marked
`python expect-error=<GateClass>` must exit 1 with that gate class
named on stdout — the documented caps/dedup failure leg.
"""

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC = _REPO_ROOT / "src"
_DOC = _REPO_ROOT / "docs" / "AUTHOR_SDK_EXAMPLES.md"

HAS_CHECK = False
if importlib.util.find_spec("flashx_author") is not None:
    import flashx_author as fx
    HAS_CHECK = hasattr(fx, "check") and hasattr(fx, "main")

if not HAS_CHECK:

    @pytest.mark.parametrize("leg", ["check_cli", "examples_doc"])
    def test_rung021_red_leg(leg):
        assert False, (
            "flashx_author check CLI / examples doc not implemented yet "
            "(RED leg: rung021)"
        )

else:
    # ------------------------------------------------------------------
    # authoring scripts under test
    # ------------------------------------------------------------------
    SCRIPT_OK = '''\
from flashx_author import Author


def build():
    a = Author(240, 240)
    page = a.page("status")
    page.nav_bar(tabs=["status"], active="status")
    page.widget("text", "hello", rect=(8, 40, 224, 14))
    return a
'''

    SCRIPT_GEOMETRY_FAIL = '''\
from flashx_author import Author


def build():
    a = Author(240, 240)
    page = a.page("dup")
    page.widget("text", "one", rect=(8, 8, 40, 10))
    page.widget("text", "two", rect=(8, 8, 40, 10))
    return a
'''

    SCRIPT_NO_BUILD = '''\
from flashx_author import Author

a = Author(240, 240)
'''

    def _write(tmp_path, text, name="script.py"):
        path = tmp_path / name
        path.write_text(text)
        return path

    def _run_cli(args, cwd):
        """Subprocess-quiet harness: python3 -m flashx_author, output captured."""
        env = dict(os.environ)
        env["PYTHONPATH"] = str(_SRC) + os.pathsep + env.get("PYTHONPATH", "")
        return subprocess.run(
            [sys.executable, "-m", "flashx_author"] + list(args),
            capture_output=True, text=True, timeout=60,
            cwd=str(cwd), env=env,
        )

    # ------------------------------------------------------------------
    # check() API
    # ------------------------------------------------------------------
    def test_check_ok_verdict(tmp_path):
        ok, msg = fx.check(_write(tmp_path, SCRIPT_OK))
        assert ok is True
        assert msg == "OK 1/2"  # 1 page; nav tab + label = 2 widgets

    def test_check_gate_failure_names_gate(tmp_path):
        ok, msg = fx.check(_write(tmp_path, SCRIPT_GEOMETRY_FAIL))
        assert ok is False
        assert "AuthorGeometryError" in msg
        assert "overlap" in msg

    def test_check_missing_build_refused(tmp_path):
        ok, msg = fx.check(_write(tmp_path, SCRIPT_NO_BUILD))
        assert ok is False
        assert "build()" in msg

    def test_check_out_writes_spec_bytes(tmp_path):
        script = _write(tmp_path, SCRIPT_OK)
        out_path = tmp_path / "spec.json"
        ok, msg = fx.check(script, out=str(out_path))
        assert ok is True, msg
        namespace = {}
        exec(compile(SCRIPT_OK, "ref_script.py", "exec"), namespace)
        author = namespace["build"]()
        ref_path = tmp_path / "ref.json"
        author.write_spec(str(ref_path))
        assert out_path.exists()
        assert out_path.read_bytes() == ref_path.read_bytes()

    # ------------------------------------------------------------------
    # CLI exit codes (python3 -m flashx_author check <script>)
    # ------------------------------------------------------------------
    def test_cli_legal_script_exits_zero(tmp_path):
        proc = _run_cli(["check", str(_write(tmp_path, SCRIPT_OK))], cwd=tmp_path)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert proc.stdout.startswith("OK ")

    def test_cli_gate_failure_exits_one(tmp_path):
        proc = _run_cli(
            ["check", str(_write(tmp_path, SCRIPT_GEOMETRY_FAIL))], cwd=tmp_path
        )
        assert proc.returncode == 1, proc.stdout + proc.stderr
        assert "AuthorGeometryError" in proc.stdout

    def test_cli_out_flag_exits_zero_and_writes(tmp_path):
        script = _write(tmp_path, SCRIPT_OK)
        out_path = tmp_path / "cli_spec.json"
        proc = _run_cli(
            ["check", str(script), "--out", str(out_path)], cwd=tmp_path
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert out_path.exists() and out_path.stat().st_size > 0

    def test_cli_main_returns_one_on_gate_failure(tmp_path):
        script = _write(tmp_path, SCRIPT_GEOMETRY_FAIL)
        assert fx.main(["check", str(script)]) == 1

    # ------------------------------------------------------------------
    # docs/AUTHOR_SDK_EXAMPLES.md — every python fence is executable
    # ------------------------------------------------------------------
    _FENCE_RE = re.compile(r"```([^\n`]*)\n(.*?)```", re.S)

    def _doc_blocks():
        if not _DOC.exists():
            return []
        blocks = []
        for info, body in _FENCE_RE.findall(_DOC.read_text()):
            parts = info.strip().split()
            if not parts or parts[0] != "python":
                continue
            expect_error = None
            for attr in parts[1:]:
                if attr.startswith("expect-error="):
                    expect_error = attr.split("=", 1)[1]
            blocks.append((expect_error, body))
        return blocks

    _BLOCKS = _doc_blocks()

    def test_examples_doc_present_with_enough_examples():
        assert len(_BLOCKS) >= 3, (
            "docs/AUTHOR_SDK_EXAMPLES.md must carry >=3 executable python "
            f"fences, found {len(_BLOCKS)}"
        )
        # the caps/dedup leg: at least one documented failure example
        assert any(err is not None for err, _ in _BLOCKS)

    def test_examples_doc_calls_out_laws():
        text = _DOC.read_text()
        # depth-order rule called out explicitly (rung019 pattern)
        assert "depth" in text.lower()
        # pinned color wire contract called out explicitly
        assert '"color"' in text

    @pytest.mark.parametrize("index", range(len(_BLOCKS)))
    def test_example_block_runs_through_cli(tmp_path, index):
        expect_error, body = _BLOCKS[index]
        script = _write(tmp_path, body, name=f"example_{index}.py")
        proc = _run_cli(["check", str(script)], cwd=tmp_path)
        if expect_error is None:
            assert proc.returncode == 0, proc.stdout + proc.stderr
            assert proc.stdout.startswith("OK ")
        else:
            assert proc.returncode == 1, proc.stdout + proc.stderr
            assert expect_error in proc.stdout, proc.stdout + proc.stderr
