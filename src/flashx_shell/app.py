"""flashx_shell.app — GTK4 bootstrap for the editor shell (rung004, render-only).

Creates a Gtk.Application hosting a WebKit 6.0 WebView that loads the
entire editor surface (surface.surface_html) via load_html. Render-only:
no interaction wiring, no signal handlers beyond activate.

ENVIRONMENT REQUIREMENTS (measured in docs/SHELL_PROBE.md, 2026-12-17):

- gi + Gtk 4.0 + WebKit 6.0 importable ONLY from /usr/bin/python3
  (3.12); the venv/Hermes pythons lack the gir bindings. GTK launcher
  scripts must pin /usr/bin/python3.
- WebKit's bubblewrap sandbox fails on this machine ("bwrap: setting up
  uid map: Permission denied" -> dbus-proxy core dump). Run any process
  that instantiates the WebView with:
      WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1
  (acceptable per the probe: the editor loads local/trusted content
  only). Tests never instantiate GTK, so they never need this env.

IMPORT SAFETY: the gi import is guarded — importing this module succeeds
without gi (HAS_GTK_WEBKIT is False); build_window() raises RuntimeError
with a clear message when GTK4/WebKit is unavailable. No main-loop call
happens at import time; main() is the entrypoint.
"""

from __future__ import annotations

import argparse
import json
import sys

from flashx_ir import Document
from flashx_ir.persistence import FormatError, load as _load_document
from flashx_shell.surface import (
    BRIDGE_CLIENT_JS,
    PANEL_WIRING_JS,
    RTS_PANEL_WIRING_JS,
    STAGE_WIRING_JS,
    TIMELINE_WIRING_JS,
    surface_html,
)

try:
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("WebKit", "6.0")
    from gi.repository import Gtk, WebKit

    _GI_ERROR = None
except (ImportError, ValueError) as exc:  # gi missing, or namespace absent
    Gtk = None
    WebKit = None
    _GI_ERROR = f"{type(exc).__name__}: {exc}"

__all__ = ["HAS_GTK_WEBKIT", "build_window", "wire_bridge", "main"]

HAS_GTK_WEBKIT = Gtk is not None and WebKit is not None


def build_window(doc: Document | None = None):
    """Create the shell Gtk.Application (without running the main loop).

    The activate handler builds the ApplicationWindow + WebKitWebView and
    loads the surface HTML for ``doc`` (default: a fresh empty document).
    Raises RuntimeError when the GTK4/WebKit bindings are unavailable.
    """
    if doc is None:
        doc = Document()
    if not HAS_GTK_WEBKIT:
        raise RuntimeError(
            "GTK4/WebKit unavailable: cannot build the flashx editor shell. "
            "Reason: " + (_GI_ERROR or "unknown import failure")
            + ". The gi bindings for Gtk 4.0 / WebKit 6.0 are only importable "
            "from /usr/bin/python3 (3.12) on this machine — see "
            "docs/SHELL_PROBE.md (run WebView processes with "
            "WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1)."
        )
    application = Gtk.Application(application_id="org.flashx.editor")
    holder = {"window": None}

    def on_activate(app):
        window = Gtk.ApplicationWindow(application=app, title="flashx")
        view = WebKit.WebView()
        view.load_html(surface_html(doc), None)
        window.set_child(view)
        # rung017 (item 1, CRITICAL): the shell must be INTERACTIVE —
        # build_window never called wire_bridge, so the launched shell
        # was render-only (no JS<->Python messages, no editing). The
        # bridge needs the live editor context {doc, EditState}.
        from flashx_shell import bridge as _bridge

        wire_bridge(view, {"doc": doc, "state": _bridge.EditState()})
        window.present()
        holder["window"] = window

    application.connect("activate", on_activate)
    return application


def wire_bridge(webview, ctx) -> None:
    """rung012 — wire the JS<->Python bridge onto a WebKitWebView.

    ctx is {"doc": Document, "state": bridge.EditState} — the live editor
    context the message handler mutates. Registers a UserContentManager
    script message handler named "flashx": the callback decodes the page
    message, dispatches it through flashx_shell.bridge.dispatch, and on a
    changed document re-emits the FULL surface via load_html (simplest
    correct re-render for v1: full-document reload, no incremental DOM).

    Raises RuntimeError when GTK4/WebKit is unavailable (the import
    without-gi law from rung004 holds — this module imports fine, only
    wiring needs the bindings).
    """
    if not HAS_GTK_WEBKIT:
        raise RuntimeError(
            "GTK4/WebKit unavailable: cannot wire the flashx bridge. "
            "Reason: " + (_GI_ERROR or "unknown import failure")
            + ". The gi bindings for Gtk 4.0 / WebKit 6.0 are only importable "
            "from /usr/bin/python3 (3.12) on this machine — see "
            "docs/SHELL_PROBE.md (run WebView processes with "
            "WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1)."
        )
    # local import keeps the module-level bridge import gi-free
    from flashx_shell import bridge as _bridge

    manager = webview.get_user_content_manager()
    settings = webview.get_settings()
    settings.set_javascript_can_access_clipboard(True)

    def _on_script_message(manager_, payload):
        # rung017 (item 2, CRITICAL): JSC Value stringifies via
        # .to_string() — .get_str() does not exist, so the old fallback
        # str()'d the Value OBJECT itself -> malformed JSON on every
        # message. Same runtime attribute probe as before (the bindings
        # are probe-safe), now with the CORRECT method first.
        raw = (
            payload.to_string()
            if hasattr(payload, "to_string")
            else str(payload)
        )
        doc, state = ctx["doc"], ctx["state"]
        doc2, state2, changed, reply = _bridge.decode_and_dispatch(doc, raw, state)
        ctx["doc"], ctx["state"] = doc2, state2
        if changed:
            # v1 re-render: full-document reload, no incremental DOM
            webview.load_html(
                surface_html(doc2, **_bridge.surface_args(doc2, state2)), None
            )
        else:
            # rung039: query replies carry the live ASCII preview hook —
            # when the reply has an "ascii" payload (preview_ascii), hand
            # it to the page's fxApplyAscii (rung039 PANEL_WIRING_JS) so
            # the pane updates WITHOUT a full-document reload.
            ascii_text = None
            try:
                ascii_text = json.loads(reply).get("ascii")
            except (ValueError, AttributeError):
                ascii_text = None
            if isinstance(ascii_text, str):
                webview.run_javascript(
                    "window.fxApplyAscii(" + json.dumps(ascii_text) + ");",
                    None, None,
                )
        return False

    # rung017 (item 2, CRITICAL): the WebKit6 API shapes are —
    # UserScript.new(source, injected_frames, injection_time,
    # allow_list, block_list) with WebKit.UserContentInjectedFrames.
    # TOP_FRAME / WebKit.UserScriptInjectionTime.START (the old
    # UserContentInjectTopFrame / UserScriptInjectDocumentStart
    # attributes DO NOT EXIST), and add_script(script) takes exactly
    # ONE argument. Helper keeps the four wiring scripts uniform.
    def _user_script(source):
        return WebKit.UserScript(
            source,
            WebKit.UserContentInjectedFrames.TOP_FRAME,
            WebKit.UserScriptInjectionTime.START,
            None,  # allow_list: every page
            None,  # block_list: none
        )

    manager.register_script_message_handler("flashx")
    manager.connect("script-message-received::flashx", _on_script_message)
    manager.add_script(_user_script(BRIDGE_CLIENT_JS))
    # rung039: the .rts.png export + ASCII-preview wiring is injected as
    # an additional UserScript — deliberately NOT embedded in the
    # (byte-frozen golden) surface HTML; it builds its own chrome at
    # runtime and its reply hook (fxApplyAscii) is fed by
    # _on_script_message's ascii relay above.
    manager.add_script(_user_script(RTS_PANEL_WIRING_JS))
    # rung014: the stage wiring (pointer/keyboard -> tool_drag_* /
    # select_click / select_marquee / key_delete / key_escape) is
    # injected alongside the bridge client — the same script is embedded
    # in the surface itself, and its fxStageWired flag keeps a double
    # install a no-op (no doubled listeners). No per-command wiring was
    # needed here: the rung012 handler is command-generic, dispatch
    # routes every new command by name through the bridge table.
    manager.add_script(_user_script(STAGE_WIRING_JS))
    # rung015: the timeline wiring (layer/frame ops, playhead scrub, the
    # JS-side playback loop) is injected alongside the stage wiring — the
    # same script is embedded in the surface itself, and its
    # fxTimelineWired flag keeps a double install a no-op.
    manager.add_script(_user_script(TIMELINE_WIRING_JS))
    # rung016: the panel wiring (props commits, mixer/swatches, well
    # toggle, save/open/export actions) is injected alongside the other
    # wiring — the same script is embedded in the surface itself, and its
    # fxPanelWired flag keeps a double install a no-op.
    manager.add_script(_user_script(PANEL_WIRING_JS))


def main(argv=None) -> int:
    """Entrypoint: build the shell application and run the GTK main loop.

    rung011: an optional positional path to a flashx-json document builds
    the surface from flashx_ir.persistence.load(path); without one the
    empty default document is used (previous behavior). A refused
    document (persistence.FormatError) prints a clear message to stderr
    and exits with code 2 — the shell never starts from a misparsed file.
    """
    raw = list(sys.argv if argv is None else argv)
    parser = argparse.ArgumentParser(
        prog="flashx", description="flashx editor shell"
    )
    parser.add_argument(
        "document",
        nargs="?",
        default=None,
        help="path to a flashx-json document (optional)",
    )
    path = parser.parse_args(raw[1:]).document
    doc = Document()
    if path is not None:
        try:
            doc = _load_document(path)
        except FormatError as exc:
            print(
                f"flashx: cannot load {path!r}: {exc}",
                file=sys.stderr,
            )
            return 2
    application = build_window(doc)
    return application.run(raw)
