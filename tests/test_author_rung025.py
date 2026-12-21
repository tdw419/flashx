"""rung025 — flashx_author CLI: `build` (.rts.png one-command wrapper) +
`describe` (--json live gate introspection).

RED-leg idiom (lane rule [10]): flashx_author exists on the unpatched
tree, but build_rts()/describe_contract() and the build/describe CLI
subcommands do not, so the presence branch below falls through to the
explicit assert-False RED legs (pytest rc=1, never rc=2). Real tests
run only when the rung025 surface exists. NO pytest.skip anywhere.

Hermetic: no external toolchain is invoked in-process; the toolchain
legs point FLASHX_GLYPH_REPO at an empty tmp_path (rung023 resolution)
and the success leg monkeypatches the compile seam.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC = _REPO_ROOT / "src"

HAS_RUNG025 = False
fx = None
if importlib.util.find_spec("flashx_author") is not None:
    import flashx_author as fx
    HAS_RUNG025 = (
        hasattr(fx, "build_rts")
        and hasattr(fx, "describe_contract")
        and hasattr(fx, "main")
    )

if not HAS_RUNG025:

    @pytest.mark.parametrize(
        "leg",
        ["describe_cli", "build_gate_fail", "build_no_toolchain",
         "build_success", "check_unchanged"],
    )
    def test_rung025_red_leg(leg):
        assert False, (
            "flashx_author build/describe CLI not implemented yet "
            "(RED leg: rung025)"
        )

else:
    # ------------------------------------------------------------------
    # authoring scripts under test (same shape as rung021's)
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

    def _write(tmp_path, text, name="script.py"):
        path = tmp_path / name
        path.write_text(text)
        return path

    def _run_cli(args, cwd, env_overrides=None):
        """Subprocess-quiet harness: python3 -m flashx_author."""
        env = dict(os.environ)
        env["PYTHONPATH"] = str(_SRC) + os.pathsep + env.get("PYTHONPATH", "")
        for key, value in (env_overrides or {}).items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        return subprocess.run(
            [sys.executable, "-m", "flashx_author"] + list(args),
            capture_output=True, text=True, timeout=60,
            cwd=str(cwd), env=env,
        )

    def _expected_contract():
        """Expected describe_contract() content from LIVE module constants."""
        import flashx_ir.export_pixel_page as epp
        return {
            "mailbox_max": fx.MAILBOX_MAX,
            "win_w": fx.WIN_W,
            "win_h": fx.WIN_H,
            "max_widgets": fx.MAX_WIDGETS_DOC_TOTAL,
            "max_widgets_per_page": fx.MAX_WIDGETS_PER_PAGE,
            "max_actions": fx.MAX_ACTIONS,
            "max_api_endpoints": fx.MAX_API_ENDPOINTS,
            "pool_cap": fx.POOL_CAP,
            "max_clr": fx.MAX_CLR,
            "type_by_prefix": dict(epp.TYPE_BY_PREFIX),
            "prefix_by_type": dict(fx.PREFIX_BY_TYPE),
            "color_format": "[r, g, b]",
        }

    def _leftover_temp_specs():
        """Temp spec files OUR OWN SDK leaked (flashx_build_/flashx_check_
        prefixes from build_rts()/check()). Scoping to those prefixes keeps
        the teardown assertions hermetic: an unrelated flashx_*.json in the
        host tempdir (e.g. flashx_shell_probe.json from the shell-probe
        suite) must not fail them."""
        tmpdir = tempfile.gettempdir()
        return [
            name for name in os.listdir(tmpdir)
            if name.startswith(("flashx_build_", "flashx_check_"))
            and name.endswith(".json")
        ]

    # ------------------------------------------------------------------
    # describe_contract() + describe CLI
    # ------------------------------------------------------------------
    def test_describe_contract_matches_live_constants():
        contract = fx.describe_contract()
        expected = _expected_contract()
        assert contract == expected
        # spot-check the pinned values the ticket names
        assert contract["win_h"] == 200
        assert contract["win_w"] == 256
        assert contract["max_widgets"] == 60
        assert contract["max_widgets_per_page"] == 32
        assert contract["pool_cap"] == 1024
        assert contract["max_clr"] == 8
        assert contract["mailbox_max"] == 255
        assert contract["max_actions"] == 16
        assert contract["max_api_endpoints"] == 8

    def test_describe_contract_deterministic():
        assert fx.describe_contract() == fx.describe_contract()

    def test_describe_cli_text_and_json(tmp_path):
        proc_text = _run_cli(["describe"], cwd=tmp_path)
        assert proc_text.returncode == 0, proc_text.stdout + proc_text.stderr
        # readable key=value lines; every key present
        pairs = {}
        for line in proc_text.stdout.strip().splitlines():
            key, _, value = line.partition("=")
            assert key, f"non key=value line: {line!r}"
            pairs[key] = value
        for key in _expected_contract():
            assert key in pairs, f"missing key in text output: {key}"
        # value lines are distinct per distinct input key (not one blob)
        assert len(set(pairs.values())) > 1

        proc_json = _run_cli(["describe", "--json"], cwd=tmp_path)
        assert proc_json.returncode == 0, (
            proc_json.stdout + proc_json.stderr
        )
        parsed = json.loads(proc_json.stdout)
        assert parsed == _expected_contract()
        # sorted deterministic JSON: TOP-LEVEL keys appear in sorted
        # order verbatim (nested dict keys are sorted by json.dumps)
        top_keys = []
        for line in proc_json.stdout.splitlines():
            m = re.match(r'^  "([^"]+)":', line)
            if m:
                top_keys.append(m.group(1))
        assert top_keys == sorted(top_keys), (
            "describe --json output is not sorted"
        )
        assert set(top_keys) == set(_expected_contract())
        # the two output modes are genuinely different surfaces
        assert proc_json.stdout != proc_text.stdout

    def test_describe_cli_json_matches_api(tmp_path):
        proc = _run_cli(["describe", "--json"], cwd=tmp_path)
        assert proc.returncode == 0
        assert json.loads(proc.stdout) == fx.describe_contract()

    # ------------------------------------------------------------------
    # build: gate-failure leg (fail-closed, --out untouched)
    # ------------------------------------------------------------------
    def test_build_gate_failure_exits_one_names_gate(tmp_path):
        out_path = tmp_path / "app.rts.png"
        proc = _run_cli(
            ["build", str(_write(tmp_path, SCRIPT_GEOMETRY_FAIL)),
             "--out", str(out_path)],
            cwd=tmp_path,
        )
        assert proc.returncode == 1, proc.stdout + proc.stderr
        assert "AuthorGeometryError" in proc.stdout
        assert proc.stdout.startswith("FAIL")
        assert not out_path.exists()

    def test_build_rts_api_gate_failure(tmp_path):
        ok, msg = fx.build_rts(
            _write(tmp_path, SCRIPT_GEOMETRY_FAIL, name="g.py"),
            tmp_path / "never.rts.png",
        )
        assert ok is False
        assert msg.startswith("FAIL")
        assert "AuthorGeometryError" in msg
        assert not (tmp_path / "never.rts.png").exists()

    # ------------------------------------------------------------------
    # build: missing-toolchain leg (rung023 resolution, fail-closed)
    # ------------------------------------------------------------------
    def test_build_missing_toolchain_exits_one_names_toolchainerror(
            tmp_path):
        empty_repo = tmp_path / "empty_glyph_repo"
        empty_repo.mkdir()
        out_path = tmp_path / "app.rts.png"
        proc = _run_cli(
            ["build", str(_write(tmp_path, SCRIPT_OK)),
             "--out", str(out_path)],
            cwd=tmp_path,
            env_overrides={
                "FLASHX_GLYPH_REPO": str(empty_repo),
                "FLASHX_GLYPH_ASSEMBLER": None,  # cleared, never inherited
            },
        )
        assert proc.returncode == 1, proc.stdout + proc.stderr
        assert "ToolchainError" in proc.stdout
        assert proc.stdout.startswith("FAIL")
        assert not out_path.exists()

    # ------------------------------------------------------------------
    # build: success leg (monkeypatched compile seam, no temp leak)
    # ------------------------------------------------------------------
    def _monkeypatch_compile(monkeypatch, target, tmp_path):
        """Patch the compile seam at `target` to write a dummy PNG."""
        calls = []

        def fake_compile(spec_path, out_path):
            calls.append((str(spec_path), str(out_path)))
            with open(str(out_path), "wb") as handle:
                handle.write(b"PNG-DUMMY")
            return str(out_path)

        if target == "author":
            monkeypatch.setattr(fx, "_compile_rts", fake_compile)
        else:
            import flashx_ir.export_pixel_page as epp
            monkeypatch.setattr(epp, "compile_rts", fake_compile)
        return calls

    def test_build_rts_success_via_author_seam(tmp_path, monkeypatch):
        calls = _monkeypatch_compile(monkeypatch, "author", tmp_path)
        # nonzero activity BEFORE teardown: no temp spec leak prior
        assert _leftover_temp_specs() == []
        out_path = tmp_path / "app.rts.png"
        ok, msg = fx.build_rts(_write(tmp_path, SCRIPT_OK), out_path)
        assert ok is True, msg
        assert msg.startswith("OK ")
        assert msg.endswith(f"-> {out_path}")
        assert "1/2" in msg  # pages/widgets from the live gate
        assert len(calls) == 1, "compile seam not called exactly once"
        # the patched seam really rendered to --out (mapped != claimed)
        assert out_path.exists()
        assert out_path.read_bytes() == b"PNG-DUMMY"
        # teardown: NO temp .json spec left behind
        assert _leftover_temp_specs() == []

    def test_build_rts_success_via_export_pixel_page_seam(
            tmp_path, monkeypatch):
        _monkeypatch_compile(
            monkeypatch, "export_pixel_page", tmp_path)
        out_path = tmp_path / "b.rts.png"
        ok, msg = fx.build_rts(_write(tmp_path, SCRIPT_OK, name="s.py"),
                               out_path)
        assert ok is True, msg
        assert msg == f"OK 1/2 -> {out_path}"
        assert out_path.read_bytes() == b"PNG-DUMMY"
        assert _leftover_temp_specs() == []

    def test_build_cli_success_exit_zero(tmp_path, monkeypatch):
        _monkeypatch_compile(
            monkeypatch, "export_pixel_page", tmp_path)
        out_path = tmp_path / "cli.rts.png"
        script = _write(tmp_path, SCRIPT_OK)
        import io
        from contextlib import redirect_stdout
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            rc = fx.main(["build", str(script), "--out", str(out_path)])
        assert rc == 0
        assert buffer.getvalue().strip() == f"OK 1/2 -> {out_path}"
        assert out_path.read_bytes() == b"PNG-DUMMY"
        assert _leftover_temp_specs() == []

    def test_build_cli_failure_exit_one(tmp_path, monkeypatch):
        # gate-failing script through main(): exit code 1, FAIL verdict
        out_path = tmp_path / "nope.rts.png"
        script = _write(tmp_path, SCRIPT_GEOMETRY_FAIL)
        import io
        from contextlib import redirect_stdout
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            rc = fx.main(["build", str(script), "--out", str(out_path)])
        assert rc == 1
        assert buffer.getvalue().strip().startswith("FAIL")
        assert "AuthorGeometryError" in buffer.getvalue()
        assert not out_path.exists()

    # ------------------------------------------------------------------
    # rung021 surface MUST stay 100% unchanged
    # ------------------------------------------------------------------
    def test_check_cli_unchanged(tmp_path):
        proc = _run_cli(
            ["check", str(_write(tmp_path, SCRIPT_OK))], cwd=tmp_path)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert proc.stdout.strip() == "OK 1/2"

    def test_check_api_unchanged(tmp_path):
        ok, msg = fx.check(_write(tmp_path, SCRIPT_OK))
        assert ok is True
        assert msg == "OK 1/2"
