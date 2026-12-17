# SHELL_PROBE — flashx editor shell decision (rung R004 prerequisite)

1-hour stack probe per methodology §5 (probe before feature code). Run by
the implementation context from spec-only sources (clean-room: no
reference access; probe harness in tools/shell-probe/ is throwaway).

## What was probed (tools/shell-probe/probe_gtk4.py, system python3 3.12 + gi)

Two one-window spikes on DISPLAY :1 (X11), each printing a JSON result
block; full results also at /tmp/flashx_shell_probe.json (ephemeral):

- MODE webkit: WebKit 6.0 WebView (GTK4 embedding) loading an inline
  editor-layout page (CSS grid: tools column / timeline / stage canvas /
  panel column / properties bar) with an in-page self-report script.
- MODE native: GTK4 ApplicationWindow + Grid + DrawingArea (cairo-drawn
  curve + selection handle) + EventControllerKey + Gtk.Entry focus pair.

## Measured results

WEBKIT (all core mechanics PASS):
- load_finished: true (local HTML, no network)
- canvas_pixels: "drawn" — canvas 2D quadraticCurveTo fill rendered;
  getImageData sampled nonzero alpha inside the filled quad curve
- key_events: 2; last_key "V" — window-level keydown listener captured
  F6 and V (synthesized in-page)
- field_focus_ok: true; stage_keys_after_blur: true — keyboard events
  still captured after input focus/blur cycles (focus retention between
  "stage" and "panel" input works)
- CSS grid docking layout rendered (custom-drawn + standard widgets in
  one document)

NATIVE (partially proven):
- draw_callbacks fired (cairo draw func renders curve + handle)
- EventControllerKey attaches to DrawingArea; set_focus(area) moves
  internal focus (area_focus_ok: true)
- entry_focus_ok: false — DIAGNOSED ENVIRONMENT ARTIFACT: window_active:
  false; entry_mapped: true. The probe window never receives WM
  activation on this X session, and grab_focus() does not stick without
  an active toplevel. Native keyboard/focus behavior is NOT PROVEN here
  (would need a WM-activated window or GTK's test framework with
  synthesized events).

## What this does NOT prove

- No 60fps stress test (both renderers ran trivial scenes).
- No Synaptics/AT-SPI accessibility check, no i18n input-method (IME)
  behavior, no file-dialog behavior.
- Native focus/keyboard left unproven (see above) — moot given the
  decision below.

## Decision

ADOPT: GTK4 shell with an embedded WebKit 6.0 view hosting the ENTIRE
editor surface (stage canvas, timeline, panels) as one web document;
native GTK widgets only for the window frame and (later) native file
dialogs if needed.

Reasons:
1. Every risky mechanic measured PASS on the WebKit side; the native
   side leaves focus/keyboard unproven and would force hand-rolled
   canvas + text-layout + panel chrome (high cost, unproven benefits).
2. Matches the xdreamweaver precedent (WebKitGTK probe swapped the shell
   before Phase 3) — same era-ergonomics-over-modern-engine posture.
3. IR->SVG exporter rungs produce exactly what the WebView consumes, so
   golden-master byte diffs and live rendering share one artifact chain.

## Environment receipts (PROJECT-SPECIFIC, 2026-12-17)

- gi + Gtk 4.0 + WebKit 6.0 importable ONLY from /usr/bin/python3
  (3.12); the venv/Hermes pythons lack the gir bindings. Lane scripts
  using GTK must pin /usr/bin/python3.
- WebKit's bubblewrap sandbox fails here: "bwrap: setting up uid map:
  Permission denied" -> dbus-proxy core dump. Fix: run WebView processes
  with WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1 (acceptable: probe
  and editor load local/trusted content only). Revisit if the sandbox
  works after a system update.
- MESA-INTEL anv_formats FINISHME warnings are benign noise.
