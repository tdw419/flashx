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
import sys

from flashx_ir import Document
from flashx_ir.persistence import FormatError, load as _load_document
from flashx_shell.surface import surface_html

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

__all__ = ["HAS_GTK_WEBKIT", "build_window", "main"]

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
        window.present()
        holder["window"] = window

    application.connect("activate", on_activate)
    return application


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
