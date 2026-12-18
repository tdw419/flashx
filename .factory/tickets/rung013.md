# rung013 — pixel_page spec emitter (.rts.png bridge)

## Goal

Export FlashX documents into the Geometry OS pixel_page pipeline:
`flashx_ir` -> `pixel_page_spec.json` -> existing
`pixel_page_compile.py` (+ `glyph_assemble_words --base-words`) ->
`.rts.png`. The spec compiler and glyph toolchain are OUR OWN code
(/home/jericho/projects/zion/projects/geometry_os_glyph) — clean-room
law untouched (no Macromedia bytes; FlashX stays authoring-only, the
booted page tenant stays the runtime).

Contract source: docs/CHARTER.md Arc 2 + the authoring-bridge laws
(instance naming, mailbox law, frame==page).

Deliverables:

- IR extension (tested, round-trips through existing JSON):
  `PlacedInstance.name: str | None = None` — the author->compiler
  naming contract carrier (`prefix__TEXT__action`, split on `__`,
  first `_` in segment 3 becomes `:`). GOLDEN-MASTER ZERO-CHURN RULE:
  omit "name" from to_dict() when None (matching the from_dict
  d.get(...) idiom already used for alpha), so every R001-R012 golden
  JSON and embedded document-data surface byte stays untouched —
  rung013 requires NO golden refresh. Update rung001 round-trip tests
  in place (named/unnamed both).
- `src/flashx_ir/export_pixel_page.py` (PURE PYTHON):
  - `export_pixel_page_spec(doc) -> dict` — frame N of the root
    timeline = page N of the spec (1-based); page placement snapshots
    are CUMULATIVE per depth (Move-merge semantics — rung007 scrub
    rules already implement this; reuse them).
  - Named instances (name != "") become spec widgets: type/text/
    action parsed from the naming contract (`tab__STATUS__page_status`
    -> type tab, text STATUS, action page:status). `txt__*` widgets
    take their text from the TEXT segment (IR has no text fields —
    document this deviation from the SWF route, where content comes
    from DefineEditText).
  - Widget geometry = transformed shape bbox; bbox definition pinned:
    axis-aligned hull of the TRANSFORMED edge endpoints AND quadratic
    control points (exact for axis-aligned rects/lines, conservative
    upper bound on curves — documented in the module docstring).
    Float->int rounding: round() on transformed min/max, then int().
    FAIL-CLOSED mailbox law — violations raise a named error listing
    the offending widget and value (no silent clipping):
      x < 0 or y < 0 (negative coords)
      w <= 0 or h <= 0 (degenerate dims)
      x + w > 255 or y + h > 255 (mailbox law)
  - Layer semantics: layers with visible == False are SKIPPED
    entirely (matching stage render semantics); widget emit order is
    DETERMINISTIC across layers — sort by (layer_index, depth), i.e.
    bottom-to-top layer order then depth, since two layers may both
    place depth 1.
  - Action whitelist: only `page:<x>` and `api:<endpoint>` classes —
    unknown classes fail the emit (the tenant refuses them silently,
    so the emitter must refuse loudly).
  - Unnamed shapes are skipped (recorded in the spec under a
    "skipped" count for honesty, not silently dropped).
  - `write_spec(doc, path)` — deterministic JSON bytes (sorted keys,
    2-space indent, trailing newline, no timestamps).
  - `compile_rts(spec_path, out_path) -> str` — shells out to the
    EXTERNAL toolchain (pixel_page_compile.py with --base-words from
    glyph_assemble_words, same three-step chain as swf_watch.py);
    raises a named ToolchainError when the binaries are absent. NOT
    exercised by the hermetic suite (skipif marker on tool presence).
- `tests/test_pixel_page.py`: golden tests — naming-contract parsing
  (tab/btn/txt/hdr/card), cumulative page snapshots from a 2-frame
  document, mailbox-law refusal (>255 widget), whitelist refusal,
  skipped-count honesty, spec byte-determinism, round-trip of the IR
  name field; compile_rts smoke test gated on toolchain presence.

## Stages

1. RED: add tests/test_pixel_page.py + the name-field round-trip
   assertions (fail: module + field do not exist).
2. GREEN: implement until the full suite passes.
3. Golden-master note: surface bytes do NOT change (no surface work
   this rung) — if any surface master fails, that is a bug in the
   rung, not a master to refresh.
4. Receipt: what PASS proves / does not (spec emission + laws; no
   .rts.png compiled in tests unless the toolchain is present; no
   visual verification of the compiled page — that is a dogfood pass
   against a booted tenant).

## Constraints

- Authoring-only law: FlashX NEVER embeds or drives a Flash runtime;
  the page tenant is the runtime (bridge skill law).
- Mailbox law (<=255), naming contract, action whitelist are
  fail-closed at EMIT time.
- Pure Python emitter; stdlib only; deterministic bytes.
- The external-toolchain call is subprocess + optional (skipif),
  never imported.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new module and
  the new field together —
      import importlib.util
      HAS_PP = importlib.util.find_spec("flashx_ir.export_pixel_page") is not None
      if not HAS_PP:
          def test_pixel_page_red_leg():
              assert False, "export_pixel_page not implemented yet (RED leg)"
      else:
          ... naming/laws/snapshot tests ...
