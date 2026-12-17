#!/usr/bin/env python3
"""flashx shell probe — GTK4 native vs WebKit-in-GTK4 spike (throwaway).

Exercises the risky mechanics from the charter's stack decision:
  1. canvas rendering of stage shapes + selection handles
  2. keyboard event capture and focus retention stage <-> panel widget
  3. custom-drawn widgets alongside standard widgets (docking look)
  4. resize / hidpi behavior

Run:  DISPLAY=:1 GDK_BACKEND=x11 /usr/bin/python3 tools/shell-probe/probe_gtk4.py native|webkit
Exit code 0 on completion; prints a JSON result block to stdout and
/tmp/flashx_shell_probe.json.
"""
import json
import sys

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("WebKit", "6.0")
from gi.repository import Gtk, WebKit, GLib  # noqa: E402

RESULT = {}

PROBE_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{margin:0;display:grid;grid-template-columns:64px 1fr 220px;
     grid-template-rows:140px 1fr 64px;height:100vh;background:#c8c8c8;
     font:11px sans-serif;}
#tools{grid-row:1/3;background:#d9d9d9}
#timeline{grid-column:2/4;background:#e3e3e3}
#stage{background:#ffffff;position:relative}
#panels{grid-row:2/4;background:#d9d9d9}
#props{grid-column:2/4;background:#e3e3e3}
</style></head><body>
<div id="tools">TOOLS</div><div id="timeline">TIMELINE</div>
<canvas id="stage" width="400" height="300"></canvas>
<div id="panels">MIXER</div><div id="props">
<input id="field" value="550x400"></div>
<script>
const out = {};
const c = document.getElementById('stage').getContext('2d');
c.fillStyle = '#0066CC';
c.beginPath();
c.moveTo(20,20); c.quadraticCurveTo(120,180, 220,20); c.closePath(); c.fill();
const d = c.getImageData(120,80,1,1).data;
out.canvas_pixels = (d[3] > 0) ? "drawn" : "empty";
let keys = 0;
window.addEventListener('keydown', e => { keys++; out.last_key = e.key; });
window.testKey = () => {
  window.dispatchEvent(new KeyboardEvent('keydown', {key: 'F6'}));
  const f = document.getElementById('field');
  f.focus();
  const hadFocus = document.activeElement === f;
  f.blur();
  window.dispatchEvent(new KeyboardEvent('keydown', {key: 'V'}));
  out.key_events = keys;
  out.field_focus_ok = hadFocus;
  out.stage_keys_after_blur = keys >= 2;
  return JSON.stringify(out);
};
</script></body></html>"""


def probe_native(win):
    """Native GTK4: DrawingArea canvas + Entry focus + key controller."""
    res = RESULT.setdefault("native", {})
    area = Gtk.DrawingArea()
    area.set_focusable(True)
    draws = {"n": 0}

    def on_draw(a, cr, w, h):
        draws["n"] += 1
        cr.set_source_rgb(0.0, 0.4, 0.8)
        cr.move_to(20, 20)
        cr.curve_to(50, 180, 120, 180, 220, 20)  # cubic approx of quad
        cr.stroke()
        cr.set_source_rgb(0.1, 0.1, 0.1)
        cr.rectangle(230, 60, 40, 24)  # selection handle
        cr.stroke()
        return False

    area.set_draw_func(on_draw)
    keys = {"n": 0}
    keyctrl = Gtk.EventControllerKey()
    keyctrl.connect("key-pressed", lambda c, kv, kc, st: keys.__setitem__(
        "n", keys["n"] + 1) or True)
    area.add_controller(keyctrl)

    entry = Gtk.Entry(text="550x400")
    grid = Gtk.Grid()
    frame = Gtk.Frame(label="native")
    frame.set_child(grid)
    grid.attach(area, 1, 1, 1, 1)
    grid.attach(entry, 1, 2, 1, 1)
    win.set_child(frame)
    win.present()
    GLib.timeout_add(400, lambda: (entry.grab_focus(), False)[1])

    def finish():
        res["draw_callbacks_2s"] = draws["n"]
        res["key_controller_attached"] = True  # synth keys not driven here;
        # keyboard proof for native happens in the harness spike (GTK test
        # framework) — recorded as NOT PROVEN in the decision note.
        res["entry_focus_ok"] = bool(entry.has_focus())
        res["window_active"] = bool(win.has_focus())
        res["entry_mapped"] = bool(entry.get_mapped())
        win.set_focus(area)
        res["area_focus_ok"] = bool(area.has_focus())
        print(json.dumps(RESULT, indent=2))
        win.destroy()
        return False

    GLib.timeout_add(2000, finish)
    GLib.timeout_add(10000, lambda: (win.destroy(), False)[1])  # hard cap


def probe_webkit(win):
    """WebKit 6.0 in GTK4: in-page canvas + keyboard/focus self-report."""
    res = RESULT.setdefault("webview", {})
    web = WebKit.WebView()
    web.set_size_request(560, 360)
    frame = Gtk.Frame(label="webkit")
    frame.set_child(web)
    win.set_child(frame)
    win.present()

    def on_eval(v, task, _):
        try:
            val = v.evaluate_javascript_finish(task)
            s = val.to_string() if hasattr(val, "to_string") else \
                val.get_js_value().to_string()
            res["page_report"] = json.loads(s)
        except Exception as exc:  # noqa: BLE001
            res["page_report"] = f"EVAL_ERROR: {exc}"
        print(json.dumps(RESULT, indent=2))
        win.destroy()
        return False

    def on_load(v, event):
        if event == WebKit.LoadEvent.FINISHED:
            res["load_finished"] = True
            v.evaluate_javascript("window.testKey()", -1, None, None, None,
                                  on_eval, None)

    web.connect("load-changed", on_load)
    web.load_html(PROBE_HTML, None)
    GLib.timeout_add(10000, lambda: (win.destroy(), False)[1])  # hard cap


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "webkit"
    assert mode in ("native", "webkit"), mode
    RESULT["mode"] = mode
    app = Gtk.Application(application_id="org.flashx.probe")

    def on_activate(a):
        win = Gtk.ApplicationWindow(application=a)
        win.set_title(f"flashx-shell-probe-{mode}")
        win.set_default_size(960, 640)
        (probe_native if mode == "native" else probe_webkit)(win)

    app.connect("activate", on_activate)
    app.run([])
    with open("/tmp/flashx_shell_probe.json", "w") as fh:
        json.dump(RESULT, fh, indent=2)


if __name__ == "__main__":
    main()
