"""rung036 — flashx_harness Stage 1: prompt -> model -> gate-loop ->
verified .rts.png.

RED-leg idiom (lane rule [10]): flashx_harness does not exist on the
unpatched tree, so the presence branch below falls through to explicit
assert-False RED legs (pytest rc=1, never a bare-import rc=2). Real
tests run only when the rung036 surface exists. NO pytest.skip anywhere.

Hermetic: ZERO network — the model adapter is a scripted FakeAdapter;
the compile seam is monkeypatched exactly like rung025's tests
(flashx_author._compile_rts), so no geometry_os toolchain is required.
"""

import hashlib
import importlib.util
import itertools
import json
import os
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

HAS_RUNG036 = importlib.util.find_spec("flashx_harness") is not None
harness = None
fx = None
if HAS_RUNG036:
    import flashx_author as fx
    import flashx_harness as harness

if not HAS_RUNG036:

    @pytest.mark.parametrize(
        "leg",
        ["retry_feedback", "exhaustion", "first_try_success",
         "contract_injection"],
    )
    def test_rung036_red_leg(leg):
        assert False, (
            "flashx_harness not implemented yet (RED leg: rung036)"
        )

else:
    # ------------------------------------------------------------------
    # authoring scripts (same shape as rung025's)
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

    # build() CONSTRUCTS an Author (>=1 page), but the write_spec leg
    # fails the dangling-target gate -> AuthorTargetError, gate="target".
    SCRIPT_DANGLING = '''\
from flashx_author import Author


def build():
    a = Author(240, 240)
    page = a.page("status")
    page.nav_bar(tabs=["status"], active="status")
    page.widget("btn", "go", rect=(8, 40, 60, 20), action="page:missing")
    return a
'''

    # build() itself raises (geometry collision at call time): a
    # pre-Author failure has NOTHING to preview.
    SCRIPT_GEOMETRY_FAIL = '''\
from flashx_author import Author


def build():
    a = Author(240, 240)
    page = a.page("dup")
    page.widget("text", "one", rect=(8, 8, 40, 10))
    page.widget("text", "two", rect=(8, 8, 40, 10))
    return a
'''

    def _fenced(src):
        return "```python\n" + src + "\n```"

    class FakeAdapter:
        """Scripted model adapter (ZERO network). Records every prompt."""

        model = "fake-model"

        def __init__(self, responses):
            self.responses = list(responses)
            self.calls = []

        def __call__(self, messages):
            self.calls.append([dict(m) for m in messages])
            if not self.responses:
                raise AssertionError("FakeAdapter ran dry")
            return self.responses.pop(0)

    # ------------------------------------------------------------------
    # RED-leg guards on real behavior (anti-tautology: distinct inputs
    # must produce distinct adapter outcomes before equality is asserted)
    # ------------------------------------------------------------------
    def test_fence_extractor_strips_markdown(tmp_path):
        # fence body: the code between the markers, trailing fence
        # newline stripped (script content itself unchanged)
        assert harness.extract_script(
            _fenced(SCRIPT_OK)
        ) == SCRIPT_OK.rstrip("\n")
        assert harness.extract_script("```py\nX\n```") == "X"
        # fallback: unfenced response passes through verbatim
        assert harness.extract_script("plain script") == "plain script"
        assert harness.extract_script(_fenced(SCRIPT_OK)) != _fenced(
            SCRIPT_OK
        )

    def test_contract_loader_fails_loudly_when_missing(tmp_path,
                                                       monkeypatch):
        missing = tmp_path / "AGENT_CONTRACT.md"
        monkeypatch.setattr(harness, "CONTRACT_PATH", missing)
        with pytest.raises(harness.HarnessError) as exc:
            harness.load_contract()
        assert "missing" in str(exc.value)

    def test_contract_loader_returns_live_render():
        contract = harness.load_contract()
        # the doc is drift-pinned to the live render (rung033)
        assert contract == fx.render_agent_contract()
        assert f"mailbox_max={fx.MAILBOX_MAX}" in contract

    def test_preview_renders_built_author(tmp_path):
        path = tmp_path / "ok.py"
        path.write_text(SCRIPT_OK)
        preview = harness.render_preview(str(path))
        assert isinstance(preview, str) and len(preview) > 40

    def test_preview_is_none_for_pre_author_failure(tmp_path):
        path = tmp_path / "geo.py"
        path.write_text(SCRIPT_GEOMETRY_FAIL)
        assert harness.render_preview(str(path)) is None

    def test_preview_survives_write_time_gate_failure(tmp_path):
        # rung036 review nit: a script that BUILDS pages but fails a
        # write-time gate (dangling target without plan()) must still
        # yield its partial ASCII layout — render_spec_ascii(
        # export_pixel_page_spec(author._doc)) skips the gate re-run,
        # so the AI sees what it drew so far. (Geometry failures fire
        # at widget placement, i.e. pre-Author, and stay None.)
        path = tmp_path / "wt.py"
        path.write_text(
            "from flashx_author import Author\n"
            "def build():\n"
            "    a = Author(255, 200)\n"
            "    p = a.page('status')\n"
            "    p.widget('card', 'drawn before the wall',\n"
            "             rect=(8, 54, 100, 20), color=(46, 139, 87))\n"
            "    # write-time gate failure: dangling page target, refused\n"
            "    # only at write_spec (needs the full page inventory)\n"
            "    p.widget('card', 'dangling', rect=(8, 80, 60, 20),\n"
            "             color=(46, 139, 87), action='page:nonexistent')\n"
            "    return a\n"
        )
        preview = harness.render_preview(str(path))
        assert isinstance(preview, str)
        # label text is width-clamped in preview; assert on the page
        # header + widget count instead of the full string
        assert "=== page:" in preview and "2 widgets" in preview

    # ------------------------------------------------------------------
    # generate(): retry loop, error feedback, receipt
    # ------------------------------------------------------------------
    def test_generate_retries_with_structured_feedback(tmp_path,
                                                       monkeypatch):
        out_path = tmp_path / "app.rts.png"
        calls = []

        def fake_compile(spec_path, out_path_arg):
            calls.append((str(spec_path), str(out_path_arg)))
            with open(str(out_path_arg), "wb") as handle:
                handle.write(b"PNG-DUMMY")
            return str(out_path_arg)

        monkeypatch.setattr(fx, "_compile_rts", fake_compile)
        adapter = FakeAdapter([
            _fenced(SCRIPT_DANGLING),   # attempt 1: dangling target
            _fenced(SCRIPT_OK),         # attempt 2: corrected
        ])
        receipt = harness.generate(
            "build a status tile", model_adapter=adapter,
            out_path=str(out_path),
        )
        assert receipt["ok"] is True
        assert receipt["retries_used"] == 1
        assert receipt["model"] == "fake-model"
        assert receipt["pages"] == 1
        assert receipt["widgets"] >= 2
        assert receipt["budget"] is not None  # budget() actually ran
        # second prompt carries the structured error JSON + fix hint
        assert len(adapter.calls) == 2
        feedback = adapter.calls[1][-1]["content"]
        assert '"gate": "target"' in feedback or '"gate":"target"' in \
            feedback
        assert "page:missing" in feedback
        assert "fix" in feedback
        assert "dangling" in feedback
        # receipt sha256 matches the written file bytes (distinct bytes)
        written = out_path.read_bytes()
        assert written == b"PNG-DUMMY"
        assert receipt["sha256_rts_png"] == hashlib.sha256(
            written
        ).hexdigest()
        assert len(set([receipt["sha256_rts_png"],
                        receipt["sha256_spec"]])) == 2
        assert len(calls) == 1  # exactly one compile through the seam

    def test_generate_first_try_success_single_call(tmp_path, monkeypatch):
        out_path = tmp_path / "app.rts.png"

        def fake_compile(spec_path, out_path_arg):
            with open(str(out_path_arg), "wb") as handle:
                handle.write(b"PNG-DUMMY-2")
            return str(out_path_arg)

        monkeypatch.setattr(fx, "_compile_rts", fake_compile)
        adapter = FakeAdapter([_fenced(SCRIPT_OK)])
        receipt = harness.generate(
            "build a tile", model_adapter=adapter, out_path=str(out_path)
        )
        assert receipt["ok"] is True
        assert receipt["retries_used"] == 0
        assert len(adapter.calls) == 1
        assert receipt["sha256_rts_png"] == hashlib.sha256(
            out_path.read_bytes()
        ).hexdigest()

    def test_generate_exhausts_retries_fail_closed(tmp_path):
        out_path = tmp_path / "never.rts.png"
        adapter = FakeAdapter([_fenced(SCRIPT_DANGLING)] * 4)
        result = harness.generate(
            "build a tile", model_adapter=adapter, max_retries=3,
            out_path=str(out_path),
        )
        assert result["ok"] is False
        assert result["retries_used"] == 3
        assert len(adapter.calls) == 4  # 1 initial + 3 retries
        error = result["error"]
        assert error["gate"] == "target"
        assert error["fix"]
        assert "page:missing" in error["error"]
        # fail-closed: no output file ever written
        assert not out_path.exists()

    def test_generate_failure_feedback_carries_preview_only_if_built(
            tmp_path):
        # dangling target: Author WAS built -> preview attached when it
        # renders; geometry collision: build() raised -> NO preview.
        adapter = FakeAdapter([_fenced(SCRIPT_DANGLING)] * 4)
        result = harness.generate(
            "build a tile", model_adapter=adapter, max_retries=1,
        )
        assert result["ok"] is False
        feedback = adapter.calls[1][-1]["content"]
        assert '"gate"' in feedback  # structured JSON attached ALWAYS

        adapter2 = FakeAdapter([_fenced(SCRIPT_GEOMETRY_FAIL)] * 3)
        result2 = harness.generate(
            "build a tile", model_adapter=adapter2, max_retries=1,
        )
        assert result2["ok"] is False
        feedback2 = adapter2.calls[1][-1]["content"]
        assert '"gate"' in feedback2

    def test_generate_contract_injected_in_first_prompt():
        adapter = FakeAdapter([_fenced(SCRIPT_OK)])
        harness.generate("build a tile", model_adapter=adapter)
        first = adapter.calls[0]
        assert first[0]["role"] == "system"
        assert first[0]["content"] == fx.render_agent_contract()
        assert first[1]["role"] == "user"
        assert first[1]["content"] == "build a tile"

    # ------------------------------------------------------------------
    # colorless build: ToolchainError (absent toolchain) still succeeds
    # ------------------------------------------------------------------
    def test_generate_toolchain_absent_colorless_success(tmp_path,
                                                         monkeypatch):
        from flashx_ir.export_pixel_page import ToolchainError

        def absent_compile(spec_path, out_path_arg):
            raise ToolchainError("geometry_os toolchain absent")

        monkeypatch.setattr(fx, "_compile_rts", absent_compile)
        adapter = FakeAdapter([_fenced(SCRIPT_OK)])
        receipt = harness.generate(
            "build a tile", model_adapter=adapter, out_path=None
        )
        assert receipt["ok"] is True
        assert receipt["compiled"] is False
        assert receipt["sha256_rts_png"] is None
        assert receipt["sha256_spec"]
        assert receipt["pages"] == 1

    # ------------------------------------------------------------------
    # CLI: exit 0 + receipt JSON / exit 1 + last structured error JSON
    # ------------------------------------------------------------------
    def _run_cli_main(monkeypatch, responses, argv):
        def factory(*args, **kwargs):
            it = itertools.cycle(responses)

            class _Adapter:
                model = "cli-fake"

                def __call__(self, messages):
                    return next(it)

            return _Adapter()

        monkeypatch.setattr(harness, "OpenAIChatAdapter", factory)
        monkeypatch.setattr(fx, "_compile_rts", _cli_fake_compile)
        return harness.main(argv)

    def _cli_fake_compile(spec_path, out_path_arg):
        with open(str(out_path_arg), "wb") as handle:
            handle.write(b"PNG-CLI")
        return str(out_path_arg)

    def test_cli_generate_success_exit_zero(tmp_path, monkeypatch, capsys):
        out_path = tmp_path / "app.rts.png"
        rc = _run_cli_main(
            monkeypatch, [_fenced(SCRIPT_OK)],
            ["generate", "build a status tile", "--out",
             str(out_path)],
        )
        assert rc == 0
        receipt = json.loads(capsys.readouterr().out)
        assert receipt["ok"] is True
        assert receipt["sha256_rts_png"] == hashlib.sha256(
            out_path.read_bytes()
        ).hexdigest()

    def test_cli_generate_exhaustion_exit_one_no_file(tmp_path,
                                                      monkeypatch, capsys):
        out_path = tmp_path / "never.rts.png"
        rc = _run_cli_main(
            monkeypatch, [_fenced(SCRIPT_DANGLING)],
            ["generate", "build a tile", "--out", str(out_path),
             "--retries", "2"],
        )
        assert rc == 1
        payload = json.loads(capsys.readouterr().out)
        assert payload["ok"] is False
        assert payload["error"]["gate"] == "target"
        assert payload["error"]["fix"]
        assert not out_path.exists()

    def test_cli_generate_without_credentials_exits_nonzero(
            tmp_path, monkeypatch, capsys):
        for var in ("HFS_LLM_URL", "HFS_LLM_KEY", "HFS_LLM_MODEL"):
            monkeypatch.delenv(var, raising=False)
        out_path = tmp_path / "never2.rts.png"
        rc = harness.main(
            ["generate", "build a tile", "--out", str(out_path)]
        )
        assert rc == 1
        payload = json.loads(capsys.readouterr().out)
        assert payload["ok"] is False
        assert not out_path.exists()
