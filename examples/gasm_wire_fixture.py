"""GASM wire fixture — geometry_os_glyph rung463 (api:glyph.assemble pump
route gate world). ONE page carrying the THREE dispatch surfaces the
rung463 gate drives through the REAL production pump:

  ASSEMBLE   api:glyph.assemble   — the wire under test (accepted path)
  NOPE       api:glyph.nope       — unknown-name control (rung396 fallthrough)
  OPEN SELF  api:wm.open.gasm_fixture + SLOT:gasm_fixture — mounts THIS app
             as a child so the gate can prove the rung448 fence both ways
             (child glyph.assemble DELIVERED, child wm.* still FENCED).

The same artifact serves as parent page AND WM-registry child app
(pixel_page-class child, no registry .glyph).

Budget arithmetic: 1 scaffolded page = 5 widgets (4 tabs + header),
4 content widgets = 9/60 doc-total, 9/32 per-page. Endpoints: 3/8
(glyph.assemble, glyph.nope, wm.open.gasm_fixture — no app_slot, the
close sibling is deliberately absent: nothing in the rung463 gate
unmounts the child, and every endpoint is a pool byte).

Validate:  PYTHONPATH=src python3 -m flashx_author check examples/gasm_wire_fixture.py --json
Compile:   PYTHONPATH=src FLASHX_GLYPH_REPO=~/projects/zion/projects/geometry_os_glyph \\
           python3 -m flashx_author build examples/gasm_wire_fixture.py --out <run_dir>/gasm_fixture.rts.png
"""
from flashx_author import Author

C_ACTIVE = (46, 139, 87)      # emerald  — the accepted path
C_CONTROL = (205, 155, 29)    # amber    — refusal-path controls
C_SLOT = (20, 24, 32)         # dock slot (near-black)

ASSEMBLE_RECT = (8, 64, 116, 36)
NOPE_RECT = (132, 64, 116, 36)
OPEN_RECT = (8, 108, 116, 36)
SLOT_RECT = (132, 108, 116, 36)


def build() -> Author:
    a = Author.scaffold(pages=["gasm"])
    a.plan(["gasm"])
    page = a.pages[0]
    page.widget("btn", "ASSEMBLE", action="api:glyph.assemble",
                rect=ASSEMBLE_RECT, color=C_ACTIVE)
    page.widget("btn", "NOPE", action="api:glyph.nope",
                rect=NOPE_RECT, color=C_CONTROL)
    page.widget("btn", "OPEN SELF", action="api:wm.open.gasm_fixture",
                rect=OPEN_RECT, color=C_ACTIVE)
    page.widget("card", "SLOT:gasm_fixture", rect=SLOT_RECT, color=C_SLOT)
    return a


if __name__ == "__main__":
    build()
