"""Golden-master tests for the editor surface HTML emitter + GTK bootstrap (rung004).

The expected strings below are PINNED LITERALS — computed once by hand
against the byte-stability rules in surface.py's docstring and the
probe-measured docked grid in docs/SHELL_PROBE.md, never generated at
test time. Any byte change to the emitter must be a deliberate,
reviewed format change that updates these masters.

Surface contract (render-only):
- one HTML document for WebKit 6.0 load_html; CSS grid docking layout
  (columns 64px tools / 1fr stage / 220px panels; rows 140px timeline /
  1fr stage row / 64px properties);
- the stage cell embeds the rung003 canvas bundle verbatim (html-escaped)
  inside an <iframe srcdoc=...>;
- deterministic bytes; no timestamps; trailing newline.

app.py contract: gi import guarded — module imports without gi,
build_window raises RuntimeError with a clear message when GTK4/WebKit
is unavailable; no main loop at import time.
"""

import importlib.util
import os
import subprocess
import sys

HAS_SHELL = importlib.util.find_spec("flashx_shell") is not None

if not HAS_SHELL:

    def test_shell_red_leg():
        assert False, "flashx_shell not implemented yet (RED leg)"

else:

    import html

    import pytest

    from flashx_ir import (
        Color,
        Document,
        Keyframe,
        Layer,
        LibrarySymbol,
        PlacedInstance,
        QuadraticEdge,
        Scene,
        Shape,
        Timeline,
        TransformMatrix,
    )
    from flashx_ir.export_bundle import export_bundle
    from flashx_shell.surface import surface_html

    _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _SRC = os.path.join(_REPO_ROOT, "src")

    # ------------------------------------------------------------------
    # Fixtures: the exact documents the golden masters were pinned from.
    # ------------------------------------------------------------------
    def _empty_doc():
        return Document()

    def _tri_doc():
        tri = Shape(
            fill=Color(255, 0, 0),
            outline=[
                QuadraticEdge(control=(10.0, 10.0), end=(90.0, 10.0)),
                QuadraticEdge(control=(90.0, 10.0), end=(50.0, 80.0)),
                QuadraticEdge(control=(50.0, 80.0), end=(10.0, 10.0)),
            ],
        )
        sym = LibrarySymbol(
            "tri",
            Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[tri])]),
        )
        doc = Document(
            stage_width=200,
            stage_height=100,
            background_color=Color(0, 0, 0),
            scene=Scene(library={"tri": sym}, layers=[Layer("bottom")]),
        )
        doc.scene.layers[0].place(
            PlacedInstance("tri", TransformMatrix(1, 0, 0, 1, 100, 20), depth=1)
        )
        return doc

    # ------------------------------------------------------------------
    # Golden masters (pinned literal bytes)
    # ------------------------------------------------------------------
    _CHROME_HEAD = (
        "<!DOCTYPE html>\n"
        "<html>\n"
        "<head>\n"
        '<meta charset="utf-8">\n'
        "<title>flashx editor surface</title>\n"
        "<style>\n"
        "body { margin: 0; display: grid; "
        "grid-template-columns: 64px 1fr 220px; "
        "grid-template-rows: 140px 1fr 64px; height: 100vh; "
        "background: #c8c8c8; font: 11px sans-serif; }\n"
        "#tools { grid-column: 1; grid-row: 1 / 3; background: #d9d9d9; }\n"
        "#timeline { grid-column: 2 / 4; grid-row: 1; background: #e3e3e3; }\n"
        "#stage { grid-column: 2; grid-row: 2; background: #ffffff; "
        "position: relative; }\n"
        "#panels { grid-column: 3; grid-row: 2 / 4; background: #d9d9d9; }\n"
        "#props { grid-column: 2 / 4; grid-row: 3; background: #e3e3e3; }\n"
        "#stage-frame { width: 100%; height: 100%; border: 0; }\n"
        "#selection-overlay { position: absolute; top: 0; left: 0; "
        "pointer-events: none; }\n"
        # rung007: timeline grammar styles (layer rows, frame cells,
        # keyframe/blank/out marking, playhead marker).
        ".layer-row { white-space: nowrap; }\n"
        ".layer-name { display: inline-block; width: 80px; }\n"
        ".layer-eye, .layer-lock { display: inline-block; width: 24px; }\n"
        ".cell { display: inline-block; width: 12px; height: 12px; "
        "margin: 0 1px; background: #ffffff; }\n"
        ".cell.kf { background: #333333; }\n"
        ".cell.blank { background: #ffffff; border: 1px solid #333333; }\n"
        ".cell.out { background: #c8c8c8; }\n"
        "#playhead { color: #cc0000; font-weight: bold; }\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        '<div id="tools">\n'
        '<button class="tool active" data-tool="selection">selection</button>\n'
        '<button class="tool" data-tool="rectangle">rectangle</button>\n'
        '<button class="tool" data-tool="oval">oval</button>\n'
        '<button class="tool" data-tool="line">line</button>\n'
        '<button class="tool" data-tool="pencil">pencil</button>\n'
        '<button class="tool" data-tool="brush">brush</button>\n'
        "</div>\n"
    )

    # rung007 DELIBERATE MASTER UPDATE (one place, reviewed): the
    # timeline region now renders the layer stack (top layer first)
    # with per-row name/eye/lock cells, the first 20 frame cells
    # (keyframe, blank-keyframe and out-of-duration cells marked) and
    # the playhead at frame 1; the rung004 TIMELINE placeholder is
    # gone. _CHROME_HEAD keeps the shared chrome through the tools
    # region; _CHROME_MID opens the stage region; the per-doc
    # timeline markup sits between them because the layer stack
    # differs per document. Bundle bytes unchanged.
    _TIMELINE_EMPTY = (
        '<div id="timeline">\n'
        '<div id="playhead" data-frame="1"></div>\n'
        "</div>\n"
    )
    _TIMELINE_TRI = (
        '<div id="timeline">\n'
        '<div class="layer-row" data-layer="bottom">\n'
        '<span class="layer-name">bottom</span>\n'
        '<span class="layer-eye" data-visible="on">eye</span>\n'
        '<span class="layer-lock" data-locked="off">lock</span>\n'
        '<span class="cell" data-frame="1"></span>\n'
        '<span class="cell out" data-frame="2"></span>\n'
        '<span class="cell out" data-frame="3"></span>\n'
        '<span class="cell out" data-frame="4"></span>\n'
        '<span class="cell out" data-frame="5"></span>\n'
        '<span class="cell out" data-frame="6"></span>\n'
        '<span class="cell out" data-frame="7"></span>\n'
        '<span class="cell out" data-frame="8"></span>\n'
        '<span class="cell out" data-frame="9"></span>\n'
        '<span class="cell out" data-frame="10"></span>\n'
        '<span class="cell out" data-frame="11"></span>\n'
        '<span class="cell out" data-frame="12"></span>\n'
        '<span class="cell out" data-frame="13"></span>\n'
        '<span class="cell out" data-frame="14"></span>\n'
        '<span class="cell out" data-frame="15"></span>\n'
        '<span class="cell out" data-frame="16"></span>\n'
        '<span class="cell out" data-frame="17"></span>\n'
        '<span class="cell out" data-frame="18"></span>\n'
        '<span class="cell out" data-frame="19"></span>\n'
        '<span class="cell out" data-frame="20"></span>\n'
        "</div>\n"
        '<div id="playhead" data-frame="1"></div>\n'
        "</div>\n"
    )
    _CHROME_MID = (
        '<div id="stage">\n'
        '<iframe id="stage-frame" title="stage" srcdoc="'
    )
    # rung005 DELIBERATE MASTER UPDATE (one place, reviewed): the surface
    # grew (a) a selection overlay layer — overlay canvas + selection-data
    # JSON the page script reads — and (b) a props region rendering the
    # document-level field set as read-only fields. The rung003 bundle
    # bytes and the chrome head are unchanged; per-doc tails replace the
    # single rung004 tail because the JSON layer differs per document.
    #
    # rung006 DELIBERATE MASTER UPDATE (one place, reviewed): the tools
    # region now lists the TOOLS roster in panel order with the active
    # tool marked (default active_tool="selection"), and the panels
    # region leads with the Options section — empty for the default
    # selection tool, which has no options. The rung003 bundle bytes are
    # still unchanged.
    _TAIL_EMPTY = (
        '"></iframe>\n'
        '<canvas id="selection-overlay" width="550" height="400"></canvas>\n'
        '<script id="selection-data" type="application/json">'
        '{"handles":[],"instances":[],"selection":null}</script>\n'
        "</div>\n"
        '<div id="panels">\n'
        '<div class="options">\n'
        "</div>\n"
        "</div>\n"
        '<div id="props">\n'
        '<label class="prop" data-kind="number"><span>stage-width</span>'
        '<input readonly value="550"></label>\n'
        '<label class="prop" data-kind="number"><span>stage-height</span>'
        '<input readonly value="400"></label>\n'
        '<label class="prop" data-kind="number"><span>frame-rate</span>'
        '<input readonly value="12"></label>\n'
        '<label class="prop" data-kind="color"><span>background</span>'
        '<input readonly value="#ffffff"></label>\n'
        "</div>\n"
        "</body>\n"
        "</html>\n"
    )

    _TAIL_TRI = (
        '"></iframe>\n'
        '<canvas id="selection-overlay" width="200" height="100"></canvas>\n'
        '<script id="selection-data" type="application/json">'
        '{"handles":[],"instances":[{"bbox":["110","30","190","100"],'
        '"depth":1,"layer":0}],"selection":null}</script>\n'
        "</div>\n"
        '<div id="panels">\n'
        '<div class="options">\n'
        "</div>\n"
        "</div>\n"
        '<div id="props">\n'
        '<label class="prop" data-kind="number"><span>stage-width</span>'
        '<input readonly value="200"></label>\n'
        '<label class="prop" data-kind="number"><span>stage-height</span>'
        '<input readonly value="100"></label>\n'
        '<label class="prop" data-kind="number"><span>frame-rate</span>'
        '<input readonly value="12"></label>\n'
        '<label class="prop" data-kind="color"><span>background</span>'
        '<input readonly value="#000000"></label>\n'
        "</div>\n"
        "</body>\n"
        "</html>\n"
    )

    _EMPTY_BUNDLE_ESCAPED = (
        "&lt;!DOCTYPE html&gt;\n"
        "&lt;html&gt;\n"
        "&lt;head&gt;\n"
        '&lt;meta charset=&quot;utf-8&quot;&gt;\n'
        "&lt;title&gt;flashx scene bundle&lt;/title&gt;\n"
        "&lt;style&gt;body { margin: 0; }&lt;/style&gt;\n"
        "&lt;/head&gt;\n"
        "&lt;body&gt;\n"
        '&lt;canvas id=&quot;stage&quot; width=&quot;550&quot; '
        'height=&quot;400&quot;&gt;&lt;/canvas&gt;\n'
        "&lt;script&gt;\n"
        "(function() {\n"
        'var ctx = document.getElementById(&quot;stage&quot;).getContext(&quot;2d&quot;);\n'
        'ctx.fillStyle = &quot;rgb(255, 255, 255)&quot;;\n'
        "ctx.fillRect(0, 0, 550, 400);\n"
        "})();\n"
        "&lt;/script&gt;\n"
        "&lt;/body&gt;\n"
        "&lt;/html&gt;\n"
    )

    _TRI_BUNDLE_ESCAPED = (
        "&lt;!DOCTYPE html&gt;\n"
        "&lt;html&gt;\n"
        "&lt;head&gt;\n"
        '&lt;meta charset=&quot;utf-8&quot;&gt;\n'
        "&lt;title&gt;flashx scene bundle&lt;/title&gt;\n"
        "&lt;style&gt;body { margin: 0; }&lt;/style&gt;\n"
        "&lt;/head&gt;\n"
        "&lt;body&gt;\n"
        '&lt;canvas id=&quot;stage&quot; width=&quot;200&quot; '
        'height=&quot;100&quot;&gt;&lt;/canvas&gt;\n'
        "&lt;script&gt;\n"
        "(function() {\n"
        'var ctx = document.getElementById(&quot;stage&quot;).getContext(&quot;2d&quot;);\n'
        'ctx.fillStyle = &quot;rgb(0, 0, 0)&quot;;\n'
        "ctx.fillRect(0, 0, 200, 100);\n"
        "ctx.setTransform(1, 0, 0, 1, 100, 20);\n"
        'ctx.fillStyle = &quot;rgb(255, 0, 0)&quot;;\n'
        "ctx.beginPath();\n"
        "ctx.moveTo(110, 30);\n"
        "ctx.quadraticCurveTo(110, 30, 190, 30);\n"
        "ctx.quadraticCurveTo(190, 30, 150, 100);\n"
        "ctx.quadraticCurveTo(150, 100, 110, 30);\n"
        "ctx.closePath();\n"
        "ctx.fill();\n"
        "})();\n"
        "&lt;/script&gt;\n"
        "&lt;/body&gt;\n"
        "&lt;/html&gt;\n"
    )

    _GOLDEN_EMPTY_SURFACE = (
        _CHROME_HEAD + _TIMELINE_EMPTY + _CHROME_MID
        + _EMPTY_BUNDLE_ESCAPED + _TAIL_EMPTY
    )
    _GOLDEN_TRI_SURFACE = (
        _CHROME_HEAD + _TIMELINE_TRI + _CHROME_MID
        + _TRI_BUNDLE_ESCAPED + _TAIL_TRI
    )

    # ------------------------------------------------------------------
    # (a) exact bytes: empty document
    # ------------------------------------------------------------------
    def test_golden_empty_surface():
        assert surface_html(_empty_doc()) == _GOLDEN_EMPTY_SURFACE

    # ------------------------------------------------------------------
    # (b) exact bytes: one-shape document's bundle embedded
    # ------------------------------------------------------------------
    def test_golden_tri_surface_embeds_bundle():
        out = surface_html(_tri_doc())
        assert out == _GOLDEN_TRI_SURFACE
        # The unescaped-sensitive bundle statements must appear verbatim
        # (quotes are the only chars html.escape touches here besides <>),
        # proving the rung003 bundle is embedded, not re-rendered.
        assert "ctx.setTransform(1, 0, 0, 1, 100, 20);\n" in out
        assert "ctx.quadraticCurveTo(110, 30, 190, 30);\n" in out
        # and the embedded payload is exactly html.escape(bundle, quote=True)
        bundle = export_bundle(_tri_doc())
        assert html.escape(bundle, quote=True) in out

    # ------------------------------------------------------------------
    # (c) five docked regions present with probe-measured grid areas
    # ------------------------------------------------------------------
    def test_docked_regions_present():
        out = surface_html(_empty_doc())
        for region in ("tools", "timeline", "stage", "panels", "props"):
            assert f'id="{region}"' in out, f"missing region {region}"
        assert "grid-template-columns: 64px 1fr 220px" in out
        assert "grid-template-rows: 140px 1fr 64px" in out
        # each region is anchored to its probe-measured grid area
        assert "#tools { grid-column: 1; grid-row: 1 / 3;" in out
        assert "#timeline { grid-column: 2 / 4; grid-row: 1;" in out
        assert "#stage { grid-column: 2; grid-row: 2;" in out
        assert "#panels { grid-column: 3; grid-row: 2 / 4;" in out
        assert "#props { grid-column: 2 / 4; grid-row: 3;" in out

    # ------------------------------------------------------------------
    # (d) determinism: two emissions byte-equal; distinct docs differ
    # ------------------------------------------------------------------
    def test_deterministic_bytes():
        empty = surface_html(_empty_doc())
        tri = surface_html(_tri_doc())
        assert surface_html(_empty_doc()) == empty
        assert surface_html(_tri_doc()) == tri
        # distinct inputs must produce distinct outputs (reader sanity)
        assert empty != tri
        assert empty.endswith("\n") and tri.endswith("\n")

    # ------------------------------------------------------------------
    # (e) app.py imports without gi; guard raises RuntimeError clearly
    # ------------------------------------------------------------------
    def _run_py(code: str) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["PYTHONPATH"] = _SRC + os.pathsep + env.get("PYTHONPATH", "")
        return subprocess.run(
            [sys.executable, "-c", code],
            cwd=_REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def test_app_module_imports_on_any_python():
        # "import flashx_shell.app" must exit 0 regardless of gi presence
        proc = _run_py("import flashx_shell.app; print('OK')")
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.strip().endswith("OK")

    def test_app_guard_raises_runtimeerror_without_gi():
        # importlib probing: block 'gi' via sys.modules=None — works whether
        # or not the real bindings are installed, so the guard behavior is
        # tested without REQUIRING gi's absence.
        code = (
            "import sys\n"
            "sys.modules['gi'] = None\n"  # blocks: import gi -> ImportError
            "import flashx_shell.app as app\n"
            "assert app.HAS_GTK_WEBKIT is False, app.HAS_GTK_WEBKIT\n"
            "try:\n"
            "    app.build_window()\n"
            "except RuntimeError as exc:\n"
            "    msg = str(exc)\n"
            "    assert 'GTK4' in msg and 'WebKit' in msg, msg\n"
            "    print('GUARD_OK')\n"
            "else:\n"
            "    raise AssertionError('build_window did not raise RuntimeError')\n"
            "assert callable(app.main)  # entrypoint exposed, not run at import\n"
        )
        proc = _run_py(code)
        assert proc.returncode == 0, proc.stderr
        assert "GUARD_OK" in proc.stdout

    def test_build_window_wires_application_and_webview_when_gi_present():
        # With gi present (any python that has it — else we skip), build_window
        # must construct a Gtk.Application WITHOUT running the main loop.
        probe = _run_py(
            "import flashx_shell.app as app\n"
            "print('HAS', app.HAS_GTK_WEBKIT)\n"
        )
        if "HAS True" not in probe.stdout:
            pytest.skip("GTK4/WebKit bindings not importable on this python")
        code = (
            "import flashx_shell.app as app\n"
            "application = app.build_window()\n"
            "assert application.get_application_id() == 'org.flashx.editor'\n"
            "assert application.get_is_registered() is False  # main loop not run\n"
            "print('BUILD_OK')\n"
        )
        proc = _run_py(code)
        assert proc.returncode == 0, proc.stderr
        assert "BUILD_OK" in proc.stdout
