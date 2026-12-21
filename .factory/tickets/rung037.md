# rung037 — flashx -> .glyph BTAB/UI-table exporter (measured friction)

NOTE ON NUMBERING: rung037 was informally reserved for harness
Stage 2, which is HELD on geometry_os rung450. This rung is
self-contained (pure flashx, zero cross-lane dependency) and takes
the number; Stage 2 becomes rung038 when rung450's contract freezes.

## Measured friction (ground truth)

Native .glyph apps hand-code UI hit-test tables in assembly.
Verified 2026-12-21: programs/pixel_calc.glyph defines
"button table BTAB 4656 (18 entries x 5 bytes: x, y, w, h, btn_id)"
plus FONT/SEM/POW table bases via raw .equ address arithmetic
(lines 57-74, 104-112, 257). Every rect is hand-placed with no
overlap check, no bounds preview, and byte-address math that "moves
WITH" table edits (the file says so itself in comments).

## Deliverable — flashx_to_glyph exporter module + CLI

src/flashx_glyph_export.py + `python3 -m flashx_glyph_export
<app.py> --out glyph_ui.inc`:

1. Input: a flashx_author script (the SAME gate stack: check --
   json must pass first; exporter never emits from a failing doc).
2. Output: a .glyph include fragment (.equ addresses + byte-PACKED
   BTAB data words, LE 4 bytes/word per the rung247-era packing law
   observed in pixel_calc.glyph) for ONE page's interactive widgets:
   x, y, w, h, btn_id; btn_id assigned in placement order.
3. Widget action mapping: each emitted entry carries its widget's
   generated contract name as a comment (prefix__TEXT__action) so
   the .glyph author wires actions without re-deriving names.
4. Multi-page: one --page flag or per-page sections; cross-page
   clear-rect constraints do NOT apply here (native .glyph apps
   own their pages) — emit per-page tables independently.
5. Constants header: emitted .equ block declares BTAB base and
   ENTRIES count; addresses derived from a --btab-base flag
   (default 4656 to match pixel_calc's existing layout) so the
   include drops into the existing address scheme.

## Laws (hard)

- Exporter is ADDITIVE: no changes to flashx_author emission; the
  .rts.png path untouched; existing goldens byte-stable.
- Packing law verified against pixel_calc.glyph's own comments
  (byte-PACKED, 4 bytes per data word, LE, contiguous byte math) —
  pin the exact byte layout in tests, never approximate it.
- Skip-free hermetic tests; public model APIs only.

## Tests (RED first)

- RED: module absent; GREEN: a 4-widget one-page app exports a
  byte-packed BTAB matching a hand-computed fixture (golden master,
  NOT hand-invented — derive expected bytes with the packing law).
- Failing check() input -> exporter refuses (exit 1, no output).
- btn_id assignment order + contract-name comments present.
- --btab-base changes addresses, not entry bytes.
