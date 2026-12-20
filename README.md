# flashx — clean-room clone of Macromedia Flash MX (2002)

Re-creating the Flash MX authoring environment's look and behavior as
original code, following the playbook in `docs/CLONE_METHODOLOGY.md`.

## The core law

Clone behavior, never bytes. No binaries, assets, icons, themes, config,
or code from the reference ever enter this repository. Everything the
implementer sees passes through the written behavioral spec in
`docs/UI_SPEC.md`. The reference lives outside this repo and is a
non-dependency.

## AI-agent separation (provenance law)

- OBSERVATION context (operator session): runs the reference under Wine,
  captures behavior, distills the spec. Captures stay in scratch, never
  committed.
- HUMAN scrub: naming/structure/expressive artifacts are filtered from the
  spec before implementation rungs.
- IMPLEMENTATION context: fresh agent sessions that operate strictly from
  `docs/UI_SPEC.md`, with standing rules barring any attempt to access the
  reference installation. Implementation rungs are dispatched as isolated
  subagent tasks; they never see this session's transcript.

A clean room you cannot prove is not a clean room.

## Legal posture

See `docs/LEGAL_GATE.md` (pre-flight gate, five regimes). Summary:
personal/educational purpose, observation-only method (no decompilation),
no access-control circumvention, era patent expiry screen for a 2002
target, deliberate trade-dress divergence (palette family, icons, splash,
name).

## Deliberate divergences (trade dress)

- Name: flashx, not Flash or Macromedia branding.
- Palette: era-gray family sampled as RANGES; no brand-identical hex.
- Icon artwork, splash screen: original designs, era aesthetic only.
- Rendering: modern vector renderer, not a 2002 engine emulation.

## Build order

Grammar first, chrome last. Rungs land RED->GREEN->receipt. See
`docs/UI_SPEC.md` section ordering — interaction grammar is 90% of the feel.

## Verification

Shared fixture documents opened in original and clone; byte diffs of
emitted artifacts; e2e assertions for every interaction-grammar rule;
SSIM paired with raw pixel diffs for visual checks.

## Status

29/29 rungs registered, LANDED, and SEMANTIC-REVIEWED through an
autonomous builder lane (see `.factory/` for the full provenance:
tickets, receipts, decision log) — 13 consecutive one-shot landings.
Editor shell + IR + deterministic SVG/HTML5 exporters landed; the
AI-friendly authoring stack is complete: Python SDK or JSON blueprint
→ 100% compiler-crash parity gates → ASCII preview → one-command
`.rts.png` build.

## flashx_author — the AI-friendly authoring SDK

Authoring a pixel-page UI is a few lines of Python with invalid
documents made unrepresentable (naming, page, mailbox, geometry, cap,
and color gates run at author time):

```python
from flashx_author import Author

def build():
    a = Author(255, 200)          # visible window is 256x200
    for name in ("status", "zones", "log"):
        p = a.page(name)
        p.nav_bar(tabs=["status", "zones", "log"], active=name)
        p.widget("hdr", name.upper() + " PANEL", rect=(8, 30, 240, 18),
                 color=(25, 42, 86))
    return a
```

Save as `my_app.py` and validate — every gate (naming, page law,
mailbox, geometry, caps, color) runs at author time, so an invalid
document cannot be written:

```
$ python3 -m flashx_author check my_app.py --out my_app.json
OK 3/12
```

The spec compiles to a self-contained `.rts.png` via the geometry_os
toolchain (`flashx_ir.export_pixel_page.compile_rts`) — a 4096x4096
RGBA image carrying the widget table, string pool, and glyph program.
See `docs/AUTHOR_SDK_SPEC.md`, `docs/AUTHOR_SDK_EXAMPLES.md`, and
`docs/TIER3_COMPILE_RECEIPT.md` for the compile chain and receipts.
