"""Glyph Studio — the self-hosting IDE shell, Stage 1 of the glyph
self-hosting ladder (adjudicated 2026-12-21).

Boundary law: FlashX is the UI/dispatch substrate that authors tiles
running pixel_page.glyph; Glyph remains the compute language. This
shell nests three Glyph-native child VMs by reference (rung447
contract via rung035's app_slot):

  EDIT    — text_editor.rts.png  (live keyboard: geometry_os rung449)
  RUN     — user_prog.rts.png    (the freshly assembled program)
  INSPECT — ai_console.rts.png   (word/SHA readback console)

Stage 1 proof: typing in the nested editor, clicking ASSEMBLE
(api:glyph.assemble on the host pump, wired post-rung450) mounts the
new tile live in SLOT:user_prog. Stage 2 (glyph-in-glyph assembler)
and Stage 3 (fixed-point self-assembly) are geometry_os arcs.

Stage 1.5 (declared here, wired by a glyph-lane rung): SYNTHESIZE on
the EDIT page fires api:glyph.synthesize — the pump route that will
census the EDIT child text buffer (rung453/454 mount-census
mechanism), feed it to the rung451-462 synthesis chain
(prompt -> .glyph -> census-verify), then run the result through the
rung463 glyph.assemble host handler and mount it in SLOT:user_prog.
Declared UI-first per the ASSEMBLE precedent; no runtime changes.

Budget (flashx_author check --json, authoritative): 25/60 widgets
across 3 scaffold pages + 3 app_slots + 4 footer-strip widgets.
Endpoints: 6 (wm.open/close x3) + glyph.assemble + glyph.synthesize
= 8/8 (compile-time cap reached). All three pages share ONE dock
footprint + button-strip geometry (deterministic app_slot strip)
-> low cross-page clear rects.

Validate:  PYTHONPATH=src python3 -m flashx_author check examples/glyph_studio.py --json
Compile:   PYTHONPATH=src FLASHX_GLYPH_REPO=<geometry_os_glyph> \
           python3 -m flashx_author build examples/glyph_studio.py --out glyph_studio.rts.png
"""
from flashx_author import Author

# era-safe palette (rung009 law: ranges, never brand hex)
C_ACTIVE = (46, 139, 87)      # emerald — healthy / running
C_EDITOR = (30, 60, 90)       # editor dock blue
C_PROG = (40, 80, 50)         # program dock green
C_CONSOLE = (60, 40, 90)      # console dock violet
C_TEXT = (210, 210, 210)

DOCK_RECT = (8, 64, 239, 120)   # app_slot button strip lands above (y~48)
STRIP_Y = 185                    # one widget row inside footer_band(16)

SLOT_APPS = {"edit": "text_editor", "run": "user_prog",
             "inspect": "ai_console"}


def build() -> Author:
    a = Author.scaffold(pages=["edit", "run", "inspect"])
    a.plan(["edit", "run", "inspect"])
    pages = {p.name: p for p in a.pages}

    for name, app in SLOT_APPS.items():
        pages[name].app_slot(app, DOCK_RECT,
                             color={"edit": C_EDITOR, "run": C_PROG,
                                    "inspect": C_CONSOLE}[name])

    # EDIT: the two triggers that make Stage 1 + Stage 1.5 live. ASSEMBLE
    # is wired (host pump calls glyph_assemble_words, rung463 route).
    # SYNTHESIZE declares the prompt->glyph contract (api:glyph.synthesize,
    # pump route to be wired by a glyph-lane rung; see docstring Stage 1.5).
    pages["edit"].widget("btn", "ASSEMBLE", action="api:glyph.assemble",
                         rect=(8, STRIP_Y, 76, 14), color=C_ACTIVE)
    pages["edit"].widget("btn", "SYNTHESIZE", action="api:glyph.synthesize",
                         rect=(92, STRIP_Y, 88, 14), color=C_EDITOR)

    # RUN / INSPECT: captions share the same strip rect (clear-rect law)
    pages["run"].widget("txt", "live output tile - user_prog.rts.png",
                        rect=(8, STRIP_Y, 239, 10), color=C_TEXT)
    pages["inspect"].widget(
        "txt", "self-host fixed-point inspector - sha readback",
        rect=(8, STRIP_Y, 239, 10), color=C_TEXT)
    return a
