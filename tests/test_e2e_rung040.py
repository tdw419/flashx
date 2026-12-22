"""rung040 — end-to-end GUI <-> AI round-trip integration tests.

Arc 3 / R040 (docs/CHARTER.md): the two LANDED authoring surfaces must
converge on the SAME .rts.png pipeline, with --verify and --census as
SEPARATE pixel_page_compile.py invocations (lane law) on both legs:

  shell leg: scripted headless dispatch edits (draw shapes, add a tab
  with a page: action, add a button with an api: action, edit labels)
  -> flashx_shell bridge "export_rts" (rung039 locked contract:
  export_pixel_page_spec -> staged spec -> --verify gate -> --census
  gate as a SEPARATE invocation -> compile_rts -> artifact placed ONLY
  on success) -> non-empty deterministic .rts.png.

  AI leg: the SAME visual layout expressed as blueprint JSON ->
  flashx_author_blueprint.from_blueprint (rung027 gates) ->
  Author.write_spec -> the SAME separate --verify/--census passes ->
  non-empty .rts.png.

  cross-leg invariant: budget_from_spec (rung038) on BOTH legs' specs
  agrees on widgets.used / actions.used / api_endpoints.used — the two
  authoring surfaces describe the same capacity.

  negative: a poisoned AI-leg blueprint exceeding POOL_CAP fails closed
  at the pool gate with rc=1 evidence (module CLI) and NO .rts.png.

Adaptation note (queue_state.json is authoritative): NO Document ->
blueprint decompiler exists — the charter's R036 number was consumed by
rts-harness Stage 1 — so the two landed entry points above replace the
"Document -> blueprint" leg verbatim ("blueprint -> Author ->
pixel_page_spec" is honored exactly on the AI leg).

RED-LEG IDIOM (lane rule [10], test-only-rung form): rung040 adds NO
product module — the deliverable IS this test module at its canonical
path. The verifier's RED gate stages this source at a DIFFERENT path
(e.g. tests/test_ai_repro.py) on the UNPATCHED HEAD, where
tests/test_e2e_rung040.py does not exist yet: every leg then hits the
explicit assert-False RED leg (pytest rc=1 — never a collection error,
rc=2 REFUSED). Once the patch lands the canonical module, the same
staged copy runs the real e2e suite below against the landed tree and
must pass. Every gate is a real assertion over real dispatched/compiled
artifacts; nothing keys on a stub constant except the toolchain env
overrides (rung039's FLASHX_GLYPH_REPO/FLASHX_GLYPH_ASSEMBLER contract,
the lane's established hermetic pattern for subprocess compilers).
"""

import importlib.util
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

_TESTS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _TESTS_DIR.parent
_SRC = _REPO_ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

# The rung's deliverable: this module at its canonical committed path.
_CANONICAL = _TESTS_DIR / "test_e2e_rung040.py"

_RED_MSG = (
    "rung040 RED leg: tests/test_e2e_rung040.py absent on unpatched HEAD "
    "(test-only rung — the deliverable IS the canonical test module); "
    "expected RED rc=1, rc=2 refused"
)


def _require_rung040() -> None:
    if not _CANONICAL.is_file():
        pytest.fail(_RED_MSG)


if not _CANONICAL.is_file():

    def test_rung040_red_leg_canonical_module_absent():
        assert False, _RED_MSG

else:  # ---------------------------------------------------------------
    # canonical module present (patched tree): the real e2e suite.

    HAS_FLASHX_SHELL = importlib.util.find_spec("flashx_shell") is not None

    def _import(name):
        if importlib.util.find_spec(name) is None:
            pytest.fail(
                f"rung040 RED leg: {name} absent (unpatched HEAD) — "
                "expected rc=1, rc=2 refused"
            )
        return importlib.import_module(name)

    # ------------------------------------------------------------------
    # stub toolchain (rung023/rung039 hermetic pattern): FLASHX_GLYPH_REPO
    # + FLASHX_GLYPH_ASSEMBLER point at tmp stubs. The compiler stub logs
    # every invocation's mode so the REAL subprocess call pattern is
    # measured, and the assembler stub emits a constant word marker so
    # two compiles of the identical spec are byte-identical.
    # ------------------------------------------------------------------
    _ASSEMBLER_STUB = textwrap.dedent(
        """\
        #!/bin/sh
        # argv: <page_glyph> <words_out> — constant marker words.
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
        log = os.environ.get("FLASHX040_GATE_LOG")
        if log:
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(mode + "\\n")
        if a.out:
            Path(a.out).write_bytes(Path(a.base_words).read_bytes())
            Path(a.manifest).write_text("{}\\n")
        sys.exit(0)
        """
    )

    def _make_toolchain(tmp_path, monkeypatch):
        repo = tmp_path / "glyph_repo"
        (repo / "programs").mkdir(parents=True)
        (repo / "programs" / "pixel_page_compile.py").write_text(
            _COMPILER_STUB, encoding="utf-8"
        )
        (repo / "programs" / "pixel_page.glyph").write_text("", encoding="utf-8")
        assembler = tmp_path / "stub_assembler.sh"
        assembler.write_text(_ASSEMBLER_STUB, encoding="utf-8")
        assembler.chmod(0o755)
        monkeypatch.setenv("FLASHX_GLYPH_REPO", str(repo))
        monkeypatch.setenv("FLASHX_GLYPH_ASSEMBLER", str(assembler))
        return repo

    # ------------------------------------------------------------------
    # shell leg fixture: the scripted GUI edit sequence, ALL through
    # headless bridge dispatch (decode_and_dispatch — no WebKit).
    # ------------------------------------------------------------------
    def _dispatch(doc, raw, state=None):
        from flashx_ir.persistence import canonical_text

        bridge = _import("flashx_shell.bridge")
        st = bridge.EditState() if state is None else state
        before = canonical_text(doc)
        doc2, state2, changed, reply = bridge.decode_and_dispatch(
            doc, json.dumps(raw), st
        )
        return json.loads(reply), changed

    def _run(doc, name, args, seq, state=None):
        reply, changed = _dispatch(
            doc, {"cmd": name, "args": args, "seq": seq}, state=state
        )
        return reply, changed

    def _shell_doc():
        """Scripted edit sequence on a fresh Document: draw a tab shape
        and a button shape, name them into the rung013 widget contract
        (tab -> page: action, btn -> api: action), then EDIT the button
        label (GO -> OK). Returns the edited Document."""
        from flashx_ir.model import Document

        doc = Document(stage_width=255, stage_height=200)
        bridge = _import("flashx_shell.bridge")
        state = bridge.EditState()

        def step(name, args, seq):
            reply, changed = _run(doc, name, args, seq, state=state)
            return reply, changed

        _reply, changed = step("tl_add_layer", {}, 1)
        assert changed is True
        _reply, changed = step("tool_select", {"name": "rectangle"}, 2)
        assert changed is True
        # draw the tab shape (20,40)-(80,52)
        step("tool_drag_begin", {"x": 20, "y": 40}, 3)
        step("tool_drag_update", {"x": 80, "y": 52}, 4)
        _reply, changed = step("tool_drag_end", {}, 5)
        assert changed is True
        # select it and name it: tab__STATUS__page_status
        _reply, changed = step("select_click", {"x": 50, "y": 46}, 6)
        assert changed is True
        _reply, changed = step(
            "prop_commit",
            {"field": "name", "key": "focus-out",
             "value": "tab__STATUS__page_status"}, 7,
        )
        assert changed is True
        # draw the button shape (20,70)-(80,82)
        step("tool_drag_begin", {"x": 20, "y": 70}, 8)
        step("tool_drag_update", {"x": 80, "y": 82}, 9)
        _reply, changed = step("tool_drag_end", {}, 10)
        assert changed is True
        _reply, changed = step("select_click", {"x": 50, "y": 76}, 11)
        assert changed is True
        _reply, changed = step(
            "prop_commit",
            {"field": "name", "key": "focus-out",
             "value": "btn__GO__api_ep.one"}, 12,
        )
        assert changed is True
        # edit the label: the button reads GO -> OK. The edit is real:
        # the committed text and the exported spec text must carry OK.
        _reply, changed = step("select_click", {"x": 50, "y": 76}, 13)
        assert changed is False  # already selected (idempotent hit)
        _reply, changed = step(
            "prop_commit",
            {"field": "name", "key": "focus-out",
             "value": "btn__OK__api_ep.one"}, 14,
        )
        assert changed is True
        return doc

    def _ai_blueprint():
        """The SAME visual layout as the shell doc, expressed as a
        blueprint: one page, a STATUS tab (page:status) and an OK button
        (api:ep.one) at the same rect."""
        return {
            "width": 255,
            "height": 200,
            "nav_tabs": ["STATUS"],
            "pages": [
                {
                    "name": "status",
                    "active_tab": "STATUS",
                    "widgets": [
                        {
                            "type": "button",
                            "text": "OK",
                            "action": "api:ep.one",
                            "rect": [20, 70, 60, 12],
                        }
                    ],
                }
            ],
        }

    def _ai_spec_bytes(tmp_path):
        """AI leg: blueprint -> from_blueprint -> write_spec (locked
        route, verbatim). Returns (author, spec_bytes)."""
        from flashx_author_blueprint import from_blueprint

        author = from_blueprint(_ai_blueprint())
        spec_path = tmp_path / "ai_spec.json"
        author.write_spec(spec_path)
        return author, spec_path.read_bytes()

    # ------------------------------------------------------------------
    # Gate 1 — shell leg: scripted dispatch edits -> bridge "export_rts"
    # -> ok:true, non-empty DETERMINISTIC .rts.png, verify+census as
    # separate real subprocess invocations (verify FIRST), fail-closed
    # staging hygiene (no spec left at the user path).
    # ------------------------------------------------------------------
    class TestShellLegExportRts:
        def test_scripted_edits_export_rts_happy_path(
                self, tmp_path, monkeypatch):
            _require_rung040()
            assert HAS_FLASHX_SHELL
            _make_toolchain(tmp_path, monkeypatch)
            gate_log = tmp_path / "gate.log"
            monkeypatch.setenv("FLASHX040_GATE_LOG", str(gate_log))
            doc = _shell_doc()
            user_dir = tmp_path / "user"
            user_dir.mkdir()
            out1 = user_dir / "one.rts.png"
            out2 = user_dir / "two.rts.png"
            reply1, changed1 = _run(
                doc, "export_rts", {"path": str(out1)}, 15
            )
            reply2, changed2 = _run(
                doc, "export_rts", {"path": str(out2)}, 16
            )
            # locked rung039 success envelope
            assert reply1["ok"] is True
            assert reply1["out"] == str(out1)
            assert reply1["verify"] == "pass"
            assert reply1["census"] == "pass"
            assert reply2["ok"] is True
            assert changed1 is False and changed2 is False  # read-only cmd
            # the artifact REALLY exists, non-empty, deterministic
            assert out1.is_file() and out1.stat().st_size > 0
            assert out2.is_file() and out2.stat().st_size > 0
            assert out1.read_bytes() == out2.read_bytes()
            # the canonical pipeline ran per export: --verify FIRST, then
            # --census as a SEPARATE invocation, then compile — never one
            # chained invocation (lane law), measured on the REAL
            # subprocess path.
            assert gate_log.is_file()
            assert gate_log.read_text().splitlines() == [
                "verify", "census", "compile",
                "verify", "census", "compile",
            ]
            # fail-closed staging: only the .rts.png lands at the user
            # path, never a spec or compiler side-file
            assert sorted(p.name for p in user_dir.iterdir()) == [
                "one.rts.png", "two.rts.png"
            ]

        def test_scripted_edits_reach_the_spec_with_expected_widgets(self):
            _require_rung040()
            export = _import("flashx_ir.export_pixel_page")
            doc = _shell_doc()
            spec = export.export_pixel_page_spec(doc)
            assert spec["pages"] and len(spec["pages"]) == 1
            widgets = spec["pages"][0]["widgets"]
            # TWO-STATE: the scripted edits really landed widgets
            assert len(widgets) == 2
            by_type = {w["type"]: w for w in widgets}
            assert set(by_type) == {"tab", "button"}
            assert by_type["tab"]["text"] == "STATUS"
            assert by_type["tab"]["action"] == "page:status"
            # the label EDIT is carried: the button reads OK, not GO
            assert by_type["button"]["text"] == "OK"
            assert by_type["button"]["action"] == "api:ep.one"
            assert sorted(spec["actions"]) == ["api:ep.one", "page:status"]

    # ------------------------------------------------------------------
    # Gate 2 — AI leg: blueprint JSON -> from_blueprint -> write_spec ->
    # the SAME separate --verify/--census passes -> non-empty .rts.png.
    # ------------------------------------------------------------------
    class TestAiLegBlueprintToRts:
        def test_blueprint_write_spec_separate_passes_compile(
                self, tmp_path, monkeypatch):
            _require_rung040()
            _make_toolchain(tmp_path, monkeypatch)
            gate_log = tmp_path / "gate.log"
            monkeypatch.setenv("FLASHX040_GATE_LOG", str(gate_log))
            bridge = _import("flashx_shell.bridge")
            export = _import("flashx_ir.export_pixel_page")
            _author, spec_bytes = _ai_spec_bytes(tmp_path)
            assert spec_bytes.strip()  # non-empty spec bytes
            spec_path = tmp_path / "ai_spec.json"
            compiler = (
                Path(os.environ["FLASHX_GLYPH_REPO"])
                / "programs" / "pixel_page_compile.py"
            )
            out1 = tmp_path / "ai_one.rts.png"
            out2 = tmp_path / "ai_two.rts.png"
            for out in (out1, out2):
                # the SAME separate-pass idiom as the shell leg: --verify
                # and --census are TWO distinct compiler invocations
                for mode in ("verify", "census"):
                    run = bridge._compiler_pass(compiler, spec_path, mode)
                    assert run.returncode == 0, (
                        f"{mode} gate failed: {run.stderr[-400:]}"
                    )
                produced = export.compile_rts(spec_path, out)
                assert Path(produced) == out
            # non-empty + deterministic across two compiles
            assert out1.is_file() and out1.stat().st_size > 0
            assert out2.is_file() and out2.stat().st_size > 0
            assert out1.read_bytes() == out2.read_bytes()
            # separate-pass evidence on the REAL subprocess path
            assert gate_log.is_file()
            assert gate_log.read_text().splitlines() == [
                "verify", "census", "compile",
                "verify", "census", "compile",
            ]
            # AI-leg spec parity with the shell leg at the widget level
            ai_spec = json.loads(spec_bytes)
            assert len(ai_spec["pages"]) == 1
            types = sorted(w["type"] for w in ai_spec["pages"][0]["widgets"])
            assert types == ["button", "tab"]

        def test_preview_ascii_matches_render_spec_ascii(self):
            _require_rung040()
            preview = _import("flashx_author_preview")
            export = _import("flashx_ir.export_pixel_page")
            bridge = _import("flashx_shell.bridge")
            doc = _shell_doc()
            spec = export.export_pixel_page_spec(doc)
            reply, changed = _dispatch(doc, {"cmd": "preview_ascii",
                                             "args": {}, "seq": 17})
            assert changed is False
            assert reply["ascii"] == preview.render_spec_ascii(spec)
            assert reply["ascii"].strip()  # a real preview, not a stub

    # ------------------------------------------------------------------
    # Gate 3 — cross-leg invariant: BOTH legs' budget_from_spec dicts
    # agree on widgets.used / actions.used / api_endpoints.used, with
    # NON-ZERO activity asserted first (two-state guard).
    # ------------------------------------------------------------------
    class TestCrossLegBudgetParity:
        def _budgets(self, tmp_path):
            export = _import("flashx_ir.export_pixel_page")
            author_mod = _import("flashx_author")
            doc = _shell_doc()
            shell_spec = export.export_pixel_page_spec(doc)
            _author, ai_bytes = _ai_spec_bytes(tmp_path)
            ai_spec = json.loads(ai_bytes)
            return (
                author_mod.budget_from_spec(shell_spec),
                author_mod.budget_from_spec(ai_spec),
                shell_spec,
                ai_spec,
            )

        def test_budget_from_spec_agrees_across_legs(self, tmp_path):
            _require_rung040()
            shell_budget, ai_budget, shell_spec, ai_spec = self._budgets(
                tmp_path
            )
            # NON-ZERO activity first: the parity must not be 0 == 0
            for key in ("widgets", "actions", "api_endpoints"):
                assert shell_budget[key]["used"] > 0, (
                    f"shell leg produced zero {key} — broken fixture"
                )
            assert shell_budget["widgets"]["used"] == 2
            assert shell_budget["actions"]["used"] == 2
            assert shell_budget["api_endpoints"]["used"] == 1
            # the locked cross-leg invariant (ticket gate 3)
            for key in ("widgets", "actions", "api_endpoints"):
                assert shell_budget[key] == ai_budget[key], (
                    f"{key} diverges across legs: "
                    f"shell={shell_budget[key]} ai={ai_budget[key]}"
                )
            assert ai_budget["widgets"]["used"] == 2
            assert ai_budget["actions"]["used"] == 2
            assert ai_budget["api_endpoints"]["used"] == 1
            # and the two legs describe the SAME action surface
            assert sorted(shell_spec["actions"]) == sorted(
                ai_spec.get("actions", [])
            )

        def test_budget_matches_bridge_budget_read(self, tmp_path):
            _require_rung040()
            export = _import("flashx_ir.export_pixel_page")
            author_mod = _import("flashx_author")
            doc = _shell_doc()
            reply, changed = _run(doc, "budget", {}, 18)
            assert changed is False
            live = reply["budget"]
            spec_budget = author_mod.budget_from_spec(
                export.export_pixel_page_spec(doc)
            )
            for key in ("widgets", "actions", "api_endpoints"):
                assert live[key]["used"] == spec_budget[key]["used"] > 0

    # ------------------------------------------------------------------
    # Gate 4 — negative: a poisoned AI-leg blueprint exceeding POOL_CAP
    # fails closed at the POOL gate (rc=1 CLI evidence), NO .rts.png.
    # ------------------------------------------------------------------
    class TestPoisonedBlueprintFailsClosed:
        def _poisoned(self, tmp_path):
            bp = _ai_blueprint()
            bp["pages"][0]["widgets"][0]["text"] = "A" * 1100
            bp_path = tmp_path / "poisoned.json"
            bp_path.write_text(json.dumps(bp), encoding="utf-8")
            return bp_path

        def test_pool_gate_refuses_and_no_rts_png(self, tmp_path):
            _require_rung040()
            author_mod = _import("flashx_author")
            bp_path = self._poisoned(tmp_path)
            out_dir = tmp_path / "out"
            out_dir.mkdir()
            from flashx_author_blueprint import load_blueprint

            with pytest.raises(author_mod.AuthorError) as excinfo:
                author = load_blueprint(bp_path)
                author.write_spec(out_dir / "poisoned.rts.png")
            assert excinfo.value.gate == "pool"
            assert str(author_mod.POOL_CAP) in str(excinfo.value)
            # fail closed: nothing was written
            assert list(out_dir.iterdir()) == []

        def test_module_cli_reports_rc1_pool_evidence(self, tmp_path):
            _require_rung040()
            bp_path = self._poisoned(tmp_path)
            env = dict(os.environ)
            env["PYTHONPATH"] = str(_SRC)
            run = subprocess.run(
                [sys.executable, "-m", "flashx_author_blueprint",
                 "check", str(bp_path)],
                capture_output=True, text=True, timeout=60, env=env,
            )
            assert run.returncode == 1, (
                f"poisoned blueprint must exit 1, got {run.returncode}: "
                f"{run.stdout[-400:]}{run.stderr[-400:]}"
            )
            assert "pool" in (run.stdout + run.stderr).lower()
            # and the --out variant writes NOTHING on failure
            out = tmp_path / "never.rts.png"
            run2 = subprocess.run(
                [sys.executable, "-m", "flashx_author_blueprint",
                 "check", str(bp_path), "--out", str(out)],
                capture_output=True, text=True, timeout=60, env=env,
            )
            assert run2.returncode == 1
            assert not out.exists()
