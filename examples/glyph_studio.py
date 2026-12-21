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

Budget: 3 scaffold pages (15) + 3 app_slots (9) + 3 footer-strip
widgets = 27/60. Endpoints: 6 (wm.open/close x3) + 1 (glyph.assemble)
= 7/8. All three pages share ONE dock footprint + button-strip
geometry (deterministic app_slot strip) -> low cross-page clear rects.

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

    # EDIT: the one trigger that makes Stage 1 live (host pump calls
    # glyph_assemble_words after rung450; glyph_asm.rts.png after Stage 2)
    pages["edit"].widget("btn", "ASSEMBLE", action="api:glyph.assemble",
                         rect=(8, STRIP_Y, 76, 14), color=C_ACTIVE)

    # RUN / INSPECT: captions share the same strip rect (clear-rect law)
    pages["run"].widget("txt", "live output tile - user_prog.rts.png",
                        rect=(8, STRIP_Y, 239, 10), color=C_TEXT)
    pages["inspect"].widget(
        "txt", "self-host fixed-point inspector - sha readback",
        rect=(8, STRIP_Y, 239, 10), color=C_TEXT)
    return a
