"""rung039 — flashx_shell bridge "export_rts" + "preview_ascii" commands.

Locked contract 2 (Arc 3 batch rung038/039/040):

- "export_rts" args {"path": str} -> pipeline: export_pixel_page_spec(doc)
  -> write spec to a tempfile -> `pixel_page_compile.py --verify` (rc
  gate) -> `--census` SEPARATE invocation (never chained in one run) ->
  compile_rts -> ONLY THEN place artifacts at the user-visible "path".
  Success reply {"ok": true, "out": <path>, "verify": "pass",
  "census": "pass"}; on ANY gate/compile failure reply
  {"ok": false, "error": <msg>} and NO .rts.png and NO spec left at the
  user path (fail closed).
- "preview_ascii" args {} -> reply
  {"ascii": render_spec_ascii(export_pixel_page_spec(doc))} — the
  EXISTING public flashx_author_preview entry point; no preview
  re-implementation in the shell.

RED-LEG (lane rule [10]): on unpatched HEAD the handlers do not exist —
every test hits its explicit RED-leg fail (pytest rc=1), never a
collection error (rc=2).

Falsifiable gates (ticket):
1. Happy path: ok:true, .rts.png exists non-empty, two exports of the
   identical doc are byte-identical (determinism).
2. Fail-closed: a gate trip -> ok:false, no file at "path", no leftover
   spec at the user path.
3. Separate passes: --verify and --census are TWO distinct compiler
   invocations, verify first (proven BOTH by a real-subprocess gate log
   and by a monkeypatched recorder).
4. preview_ascii reply equals render_spec_ascii(spec) byte-for-byte.
"""

import json
import os
import textwrap
from pathlib import Path

import pytest

bridge = pytest.importorskip("flashx_shell.bridge")
fx_preview = pytest.importorskip("flashx_author_preview")

HAS_EXPORT = (
    hasattr(bridge, "_h_export_rts")
    and hasattr(bridge, "_h_preview_ascii")
    and "export_rts" in bridge._HANDLERS
    and "preview_ascii" in bridge._HANDLERS
)


def _require_rung039():
    if not HAS_EXPORT:
        pytest.fail(
            "rung039 RED leg: bridge 'export_rts'/'preview_ascii' handlers "
            "absent on this tree (unpatched HEAD) — expected RED (rc=1), "
            "rc=2 refused"
        )


def _doc():
    """2 pages, 5 widgets, 3 actions, 2 api: endpoints (rung038 shape)."""
    from flashx_author import Author

    a = Author(255, 200)
    p1 = a.page("home")
    p1.widget("text", "alpha", rect=(8, 40, 60, 12), color=(10, 20, 30))
    p1.widget("text", "alpha", rect=(8, 60, 60, 12))
    p1.widget("text", "beta", action="api:ep.one", rect=(8, 80, 60, 12))
    p2 = a.page("settings")
    p2.widget("text", "beta", action="api:ep.two", rect=(8, 40, 60, 12))
    p2.widget("text", "alpha", action="api:ep.one",
              rect=(8, 60, 60, 12), color=(0, 255, 0))
    return a


def _dispatch(doc, raw):
    from flashx_ir.persistence import canonical_text

    before = canonical_text(doc)
    doc2, state2, changed, reply = bridge.decode_and_dispatch(
        doc, json.dumps(raw), bridge.EditState()
    )
    assert canonical_text(doc2) == before, "query command must not mutate the doc"
    return json.loads(reply), changed


# ----------------------------------------------------------------------
# stub toolchain (rung023 pattern): FLASHX_GLYPH_REPO + FLASHX_GLYPH_ASSEMBLER
# point at tmp stubs; the compiler stub logs every invocation's mode so
# the REAL subprocess call pattern is measured, and FLASHX039_FAIL can
# trip one specific gate (verify / census / compile) for the fail-closed
# legs.
# ----------------------------------------------------------------------
_ASSEMBLER_STUB = textwrap.dedent(
    """\
    #!/bin/sh
    # argv: <page_glyph> <words_out> — writes a constant marker so two
    # exports of the identical doc are byte-identical.
    printf 'BASE_WORDS' > "$2"
    """
)

_COMPILER_STUB = textwrap.dedent(
    """\
    import argparse, os, sys
    from pathlib import Path
    p = argparse.ArgumentParser()
    p.add_argument("--spec")
    p.add_argument("--program")
    p.add_argument("--base-words")
    p.add_argument("--out")
    p.add_argument("--manifest")
    p.add_argument("--verify", action="store_true")
    p.add_argument("--census", action="store_true")
    a = p.parse_args()
    mode = "verify" if a.verify else "census" if a.census else "compile"
    log = os.environ.get("FLASHX039_GATE_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(mode + "\\n")
    trip = os.environ.get("FLASHX039_FAIL", "")
    if trip == mode:
        sys.stderr.write("gate trip: " + trip + "\\n")
        sys.exit(1)
    if a.out:
        Path(a.out).write_bytes(Path(a.base_words).read_bytes())
        Path(a.manifest).write_text("{}\\n")
    sys.exit(0)
    """
)


def _make_toolchain(tmp_path, monkeypatch):
    repo = tmp_path / "glyph_repo"
    (repo / "programs").mkdir(parents=True)
    (repo / "programs" / "pixel_page_compile.py").write_text(_COMPILER_STUB)
    (repo / "programs" / "pixel_page.glyph").write_text("")
    assembler = tmp_path / "stub_assembler.sh"
    assembler.write_text(_ASSEMBLER_STUB)
    assembler.chmod(0o755)
    monkeypatch.setenv("FLASHX_GLYPH_REPO", str(repo))
    monkeypatch.setenv("FLASHX_GLYPH_ASSEMBLER", str(assembler))
    return repo


class TestExportRtsHappyPath:
    """Gate 1 + gate 3 (real-subprocess leg): ok:true, non-empty
    .rts.png, byte-identical repeat exports, verify before census."""

    def test_export_rts_happy_path_deterministic_and_gated(
            self, tmp_path, monkeypatch):
        _require_rung039()
        _make_toolchain(tmp_path, monkeypatch)
        gate_log = tmp_path / "gate.log"
        monkeypatch.setenv("FLASHX039_GATE_LOG", str(gate_log))
        a = _doc()
        doc = a._doc
        out1 = tmp_path / "one.rts.png"
        out2 = tmp_path / "two.rts.png"
        reply1, changed1 = _dispatch(
            doc, {"cmd": "export_rts", "args": {"path": str(out1)}, "seq": 1}
        )
        reply2, changed2 = _dispatch(
            doc, {"cmd": "export_rts", "args": {"path": str(out2)}, "seq": 2}
        )
        # locked success reply shape
        assert reply1["ok"] is True
        assert reply1["out"] == str(out1)
        assert reply1["verify"] == "pass"
        assert reply1["census"] == "pass"
        assert reply2["ok"] is True
        assert changed1 is False and changed2 is False
        # the artifact really exists, non-empty, and is DETERMINISTIC
        assert out1.exists() and out1.stat().st_size > 0
        assert out1.read_bytes() == out2.read_bytes()
        # gate 3 (real subprocess leg): per export the compiler ran
        # --verify FIRST, then --census as a SEPARATE invocation, then
        # the compile run — never chained into one invocation.
        assert gate_log.read_text().splitlines() == [
            "verify", "census", "compile",
            "verify", "census", "compile",
        ]
        # fail-closed hygiene: no spec file was left next to the
        # user-visible artifacts (the spec lives only in a tmp dir)
        assert sorted(p.name for p in tmp_path.glob("one*")) == [
            "one.rts.png"
        ]

    def test_separate_passes_recorder_two_distinct_invocations(
            self, tmp_path, monkeypatch):
        """Gate 3 (recorder leg): the compiler runner is invoked exactly
        twice — --verify first, then --census — as distinct argv."""
        _require_rung039()
        # a dummy toolchain file: the handler checks the compiler exists
        # before gating, but the runner/compile steps are monkeypatched
        fake_repo = tmp_path / "glyph_repo"
        (fake_repo / "programs").mkdir(parents=True)
        (fake_repo / "programs" / "pixel_page_compile.py").write_text("")
        monkeypatch.setenv("FLASHX_GLYPH_REPO", str(fake_repo))
        calls = []

        from types import SimpleNamespace

        def _recorder(compiler, spec_path, mode):
            calls.append([str(compiler), str(spec_path), mode])
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        def _fake_compile(spec_path, out_path):
            Path(out_path).write_bytes(b"RTS_BYTES")
            return str(out_path)

        monkeypatch.setattr(bridge, "_compiler_pass", _recorder)
        monkeypatch.setattr(bridge, "_compile_rts", _fake_compile)
        a = _doc()
        out = tmp_path / "out.rts.png"
        reply, _changed = _dispatch(
            a._doc, {"cmd": "export_rts", "args": {"path": str(out)}, "seq": 7}
        )
        assert reply["ok"] is True and out.read_bytes() == b"RTS_BYTES"
        # two DISTINCT invocations, verify first, same staged spec
        assert len(calls) == 2
        assert calls[0][2] == "verify"
        assert calls[1][2] == "census"
        assert calls[0][2] != calls[1][2]
        assert calls[0][1] == calls[1][1]
        assert calls[0][0] == calls[1][0]


class TestExportRtsFailClosed:
    """Gate 2: ANY gate/compile failure -> ok:false, no artifact at the
    user path, no leftover spec at the user path."""

    def _run_failing(self, tmp_path, monkeypatch, trip):
        _require_rung039()
        _make_toolchain(tmp_path, monkeypatch)
        monkeypatch.setenv("FLASHX039_FAIL", trip)
        user_dir = tmp_path / "user"
        user_dir.mkdir()
        out = user_dir / "doc.rts.png"
        a = _doc()
        reply, changed = _dispatch(
            a._doc, {"cmd": "export_rts", "args": {"path": str(out)}, "seq": 4}
        )
        return reply, changed, user_dir, out

    def test_verify_gate_trip_fails_closed(self, tmp_path, monkeypatch):
        reply, changed, user_dir, out = self._run_failing(
            tmp_path, monkeypatch, "verify"
        )
        assert reply["ok"] is False
        assert "verify" in reply["error"]
        assert changed is False
        assert not out.exists()
        assert list(user_dir.iterdir()) == []

    def test_census_gate_trip_fails_closed(self, tmp_path, monkeypatch):
        reply, changed, user_dir, out = self._run_failing(
            tmp_path, monkeypatch, "census"
        )
        assert reply["ok"] is False
        assert "census" in reply["error"]
        assert not out.exists()
        assert list(user_dir.iterdir()) == []

    def test_compile_failure_fails_closed(self, tmp_path, monkeypatch):
        # gates pass but the compile step fails -> ok:false, no artifact
        reply, changed, user_dir, out = self._run_failing(
            tmp_path, monkeypatch, "compile"
        )
        assert reply["ok"] is False
        assert not out.exists()
        assert list(user_dir.iterdir()) == []

    def test_missing_toolchain_fails_closed(self, tmp_path, monkeypatch):
        _require_rung039()
        empty = tmp_path / "empty_repo"
        empty.mkdir()
        monkeypatch.setenv("FLASHX_GLYPH_REPO", str(empty))
        monkeypatch.delenv("FLASHX_GLYPH_ASSEMBLER", raising=False)
        out = tmp_path / "doc.rts.png"
        a = _doc()
        reply, _changed = _dispatch(
            a._doc, {"cmd": "export_rts", "args": {"path": str(out)}, "seq": 5}
        )
        assert reply["ok"] is False
        assert not out.exists()

    def test_bad_args_reach_the_frozen_error_envelope(self, tmp_path):
        _require_rung039()
        from flashx_ir.persistence import canonical_text

        a = _doc()
        doc = a._doc
        before = canonical_text(doc)
        doc2, _st, changed, raw = bridge.decode_and_dispatch(
            doc, json.dumps({"cmd": "export_rts", "args": {}, "seq": 6}),
            bridge.EditState(),
        )
        reply = json.loads(raw)
        assert canonical_text(doc2) == before and changed is False
        assert reply["error"]["cmd"] == "export_rts"
        assert "ok" not in reply


class TestPreviewAscii:
    """Gate 4: the reply's ascii equals the canonical renderer output
    byte-for-byte; no preview re-implementation in the shell."""

    def test_preview_ascii_matches_canonical_renderer(self):
        _require_rung039()
        from flashx_ir.export_pixel_page import export_pixel_page_spec

        a = _doc()
        doc = a._doc
        reply, changed = _dispatch(
            doc, {"cmd": "preview_ascii", "args": {}, "seq": 8}
        )
        assert changed is False
        expected = fx_preview.render_spec_ascii(export_pixel_page_spec(doc))
        assert reply["ascii"] == expected
        assert reply["ascii"]  # non-empty: a real preview, not a stub
        assert reply["ascii"].endswith("\n")

    def test_preview_ascii_distinct_docs_distinct_output(self):
        """DISTINCT-INPUT gate: two different docs must render
        differently (a constant ascii would be a broken reader)."""
        _require_rung039()
        a1 = _doc()
        a2 = _doc()
        a2.page("extra").widget("text", "gamma", rect=(100, 100, 40, 10))
        r1, _ = _dispatch(a1._doc, {"cmd": "preview_ascii", "args": {}, "seq": 9})
        r2, _ = _dispatch(a2._doc, {"cmd": "preview_ascii", "args": {}, "seq": 10})
        assert r1["ascii"] != r2["ascii"]

    def test_preview_ascii_rejects_args(self):
        _require_rung039()
        from flashx_ir.persistence import canonical_text

        a = _doc()
        doc = a._doc
        before = canonical_text(doc)
        doc2, _st, changed, raw = bridge.decode_and_dispatch(
            doc, json.dumps({"cmd": "preview_ascii", "args": {"x": 1}, "seq": 11}),
            bridge.EditState(),
        )
        reply = json.loads(raw)
        assert canonical_text(doc2) == before and changed is False
        assert reply["error"]["cmd"] == "preview_ascii"


class TestRtsChromeWiring:
    """Locked contract 3 (chrome): the Export button -> export_rts and
    the preview pane -> preview_ascii ride the UserScript injection —
    DELIBERATELY NOT EMBEDDED in surface_html (golden surface bytes are
    frozen byte-stable, MUST-NOT-TOUCH)."""

    def test_rts_wiring_exists_distinct_and_references_both_commands(self):
        _require_rung039()
        from flashx_shell import surface as fx_surface

        js = fx_surface.RTS_PANEL_WIRING_JS
        assert isinstance(js, str) and js.strip().startswith("(function () {")
        # a distinct client script, not a re-export of the earlier ones
        assert js != fx_surface.BRIDGE_CLIENT_JS
        assert js != fx_surface.PANEL_WIRING_JS
        assert js != fx_surface.TIMELINE_WIRING_JS
        # the button routes to export_rts, the pane hook to preview_ascii,
        # and the reply hook fxApplyAscii exists for app.py's relay
        assert 'send("export_rts"' in js
        assert 'send("preview_ascii"' in js
        assert "window.fxApplyAscii" in js
        # double-install guard (UserScript injection, rung014 pattern)
        assert "fxRtsWired" in js

    def test_surface_html_bytes_do_not_embed_rts_wiring(self):
        from flashx_ir import Document
        from flashx_shell import surface as fx_surface

        doc = Document(stage_width=240, stage_height=200)
        html = fx_surface.surface_html(doc)
        assert "rts-export" not in html
        assert "ascii-preview" not in html


class TestDispatchTable:
    """The two handlers are registered in the bridge dispatch table and
    reachable through decode_and_dispatch (headless, no WebKit)."""

    def test_dispatch_table_has_the_two_rung039_commands(self):
        _require_rung039()
        assert callable(bridge._HANDLERS["export_rts"])
        assert callable(bridge._HANDLERS["preview_ascii"])
        assert bridge._HANDLERS["export_rts"] is bridge._h_export_rts
        assert bridge._HANDLERS["preview_ascii"] is bridge._h_preview_ascii
