"""rung033 — generated agent contract + --preview on check AND build.

RED-leg idiom (lane rule [10]): flashx_author exists in this repo, so
the guard branches on the rung033 FEATURE (render_agent_contract plus
preview support on both subcommands) via hasattr — a missing feature
must fail as an ASSERTION (pytest rc=1), never a collection error
(rc=2).
"""

import importlib.util
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = str(_REPO_ROOT / "src")
_DOC_PATH = _REPO_ROOT / "docs" / "AGENT_CONTRACT.md"

if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

HAS_RUNG033 = False
fx = None
if importlib.util.find_spec("flashx_author") is not None:
    import flashx_author as fx
    import flashx_ir.export_pixel_page as _epp

    HAS_RUNG033 = (
        hasattr(fx, "render_agent_contract")
        and hasattr(fx, "_render_script_preview")
        and hasattr(_epp, "compile_rts")
    )

if not HAS_RUNG033:

    @pytest.mark.parametrize(
        "leg",
        ["doc_matches_render", "line_bound", "live_constants",
         "worked_example_passes", "check_preview_hermetic",
         "build_preview_after_ok", "build_failure_no_preview",
         "check_failure_no_preview", "no_flag_golden_stable"],
    )
    def test_rung033_red_leg(leg):
        assert False, (
            "flashx_author render_agent_contract/--preview not implemented "
            "yet (RED leg: rung033)"
        )

else:
    SCRIPT_OK = '''\
from flashx_author import Author


def build():
    a = Author(240, 240)
    for name in ("alpha", "beta", "gamma"):
        page = a.page(name)
        page.nav_bar(tabs=[name], active=name)
        page.widget("text", "hello " + name, rect=(8, 40, 200, 14))
    return a
'''

    SCRIPT_FAIL = '''\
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

    def _refuse_compile_seams(monkeypatch):
        """Refuse BOTH compile seams (rung025 contract: either seam may
        be resolved at call time). Returns the call log; any call is a
        hermeticity violation on the rung033 paths."""
        calls = []

        def _forbidden(*args, **kwargs):
            calls.append(args)
            raise AssertionError(
                "compile_rts must never be called on this path (rung033)"
            )

        monkeypatch.setattr(fx, "_compile_rts", _forbidden)
        monkeypatch.setattr(_epp, "compile_rts", _forbidden)
        return calls

    # ------------------------------------------------------------------
    # render_agent_contract() — the drift pin
    # ------------------------------------------------------------------
    def test_doc_matches_render():
        rendered = fx.render_agent_contract()
        assert _DOC_PATH.exists(), (
            "docs/AGENT_CONTRACT.md missing — regenerate with "
            "`python3 -m flashx_author contract > docs/AGENT_CONTRACT.md` "
            "(drift pin: the doc is a build artifact, never hand-edited)"
        )
        on_disk = _DOC_PATH.read_text(encoding="utf-8")
        assert on_disk == rendered

    def test_contract_line_bound_and_shape():
        rendered = fx.render_agent_contract()
        lines = rendered.splitlines()
        # compact reference: ~60 lines, hard bound 40..80
        assert 40 <= len(lines) <= 80
        assert rendered.endswith("\n") and not rendered.endswith("\n\n")
        assert "DO NOT hand-edit" in rendered
        assert "python3 -m flashx_author contract" in rendered

    def test_contract_contains_live_constants():
        rendered = fx.render_agent_contract()
        contract = fx.describe_contract()
        for key, value in contract.items():
            if isinstance(value, dict):
                for name, item in value.items():
                    assert f"{name}={item}" in rendered, (
                        f"stale agent contract: missing {key} entry "
                        f"{name}={item}"
                    )
            else:
                assert f"{key}={value}" in rendered, (
                    f"stale agent contract: missing {key}={value}"
                )
        # hermetic determinism: pure function of live code
        assert rendered == fx.render_agent_contract()

    def test_worked_example_actually_passes(tmp_path):
        rendered = fx.render_agent_contract()
        assert "## Worked example (pinned)" in rendered
        block = rendered.split("## Worked example (pinned)\n", 1)[1]
        code_lines = []
        for line in block.splitlines():
            if line.startswith("# "):
                break
            code_lines.append(line)
        code = "\n".join(code_lines)
        assert "def build():" in code, "pinned example has no build()"
        path = tmp_path / "example.py"
        path.write_text(code)
        ok, message = fx.check(str(path))
        assert ok, f"pinned example fails the live gates: {message}"
        verdict = message.strip()
        assert verdict.startswith("OK ")
        assert verdict in rendered, (
            "doc claims a worked-example verdict the live gates don't give"
        )

    # ------------------------------------------------------------------
    # check --preview — hermetic, no toolchain
    # ------------------------------------------------------------------
    def test_check_preview_hermetic_no_toolchain(tmp_path, monkeypatch,
                                                 capsys):
        calls = _refuse_compile_seams(monkeypatch)
        path = _write(tmp_path, SCRIPT_OK)
        rc = fx.main(["check", str(path), "--preview"])
        out = capsys.readouterr().out
        assert rc == 0, out
        assert out.startswith("OK 3/6\n"), out
        # every page rendered, distinct page identities (not one block x3)
        assert out.count("=== page:") == 3, out
        for name in ("alpha", "beta", "gamma"):
            assert f"=== page: {name}" in out, out
        assert calls == [], (
            "check --preview touched the compile seam — not hermetic"
        )

    # ------------------------------------------------------------------
    # build --preview — preview AFTER the OK verdict
    # ------------------------------------------------------------------
    def test_build_preview_after_ok(tmp_path, monkeypatch, capsys):
        out_path = tmp_path / "out.rts.png"

        def _fake_compile(spec_path, target):
            assert str(target) == str(out_path)
            Path(target).write_bytes(b"FAKE")
            return str(target)

        monkeypatch.setattr(_epp, "compile_rts", _fake_compile)
        path = _write(tmp_path, SCRIPT_OK)
        rc = fx.main(
            ["build", str(path), "--out", str(out_path), "--preview"]
        )
        out = capsys.readouterr().out
        assert rc == 0, out
        first, _, rest = out.partition("\n")
        assert first == f"OK 3/6 -> {out_path}", out
        assert rest.count("=== page:") == 3, out
        assert rest.startswith("=== page: alpha"), out

    def test_build_failure_no_preview(tmp_path, capsys):
        path = _write(tmp_path, SCRIPT_FAIL)
        out_path = tmp_path / "bad.rts.png"
        rc = fx.main(
            ["build", str(path), "--out", str(out_path), "--preview"]
        )
        out = capsys.readouterr().out
        assert rc == 1, out
        assert out.startswith("FAIL"), out
        assert "=== page:" not in out, out
        assert not out_path.exists()

    def test_check_failure_no_preview(tmp_path, capsys):
        path = _write(tmp_path, SCRIPT_FAIL)
        rc = fx.main(["check", str(path), "--preview"])
        out = capsys.readouterr().out
        assert rc == 1, out
        assert out.startswith("FAIL"), out
        assert "=== page:" not in out, out

    # ------------------------------------------------------------------
    # --preview absent -> byte-identical to HEAD verdicts
    # ------------------------------------------------------------------
    def test_no_flag_golden_stable(tmp_path, monkeypatch, capsys):
        path = _write(tmp_path, SCRIPT_OK)
        rc = fx.main(["check", str(path)])
        out = capsys.readouterr().out
        assert rc == 0 and out == "OK 3/6\n", repr(out)
        out_path = tmp_path / "g.rts.png"

        def _fake_compile(spec_path, target):
            Path(target).write_bytes(b"FAKE")
            return str(target)

        monkeypatch.setattr(_epp, "compile_rts", _fake_compile)
        rc = fx.main(["build", str(path), "--out", str(out_path)])
        out = capsys.readouterr().out
        assert rc == 0 and out == f"OK 3/6 -> {out_path}\n", repr(out)
