# rung010 — document save/load + end-to-end golden masters

## Goal

The clone's own document format: save/load through the IR JSON with
an end-to-end battery pinning whole-pipeline bytes. This closes the
charter ladder (docs/CHARTER.md R001-R010).

Deliverables:

- `src/flashx_ir/persistence.py` (PURE PYTHON):
  - `save(doc, path)` / `load(path) -> Document` — the canonical JSON
    format: the IR's to_dict/from_dict (rung001 round-trip) written
    with sorted keys, 2-space indent, trailing newline, UTF-8, no
    timestamps. Format version header field ("format": "flashx-json",
    "version": 1) validated on load — unknown version raises a
    named error class `FormatError`.
  - Atomic write discipline: write to `<path>.tmp` then os.replace —
    a failed save never truncates the existing document.
  - Integrity: sha256 of the canonical bytes in a sidecar
    `<path>.sha256`; `verify(path)` re-hashes and compares.
- `src/flashx_shell/surface.py`: the page gains save/load entrypoints
  in the emitted JS data (serialize button targets the same canonical
  format string; load accepts the canonical text) — same bytes as the
  Python side produces. Deterministic emission as prior rungs.
- `tests/test_persistence.py` + `tests/test_e2e_golden.py`:
  - save -> load -> save byte-equality on a rich fixture (multi-layer
    document with shapes, symbol nesting, tween spans, transforms).
  - atomicity: simulated interrupted write leaves the old document
    intact.
  - format-version refusal path.
  - E2E golden masters: for a FIXED rich fixture, pin EXACT bytes of
    (a) the saved document JSON, (b) the SVG export, (c) the canvas
    bundle, (d) the editor surface — the full pipeline's output bytes
    at this charter milestone.
- `docs/E2E_FIXTURE.md`: one page naming the fixture document, the
  four pinned artifacts, and how to regenerate them (script +
  command) — the milestone receipt's companion.

## Stages

1. RED: add tests/test_persistence.py + tests/test_e2e_golden.py
   (fail: module does not exist).
2. GREEN: implement persistence.py + surface entrypoints until the
   suite passes.
3. Receipt: what PASS proves / does not (the clone's own format only
   — NOT Flash .fla interop, which is gray-zone; no UI file dialogs —
   entrypoints are callable functions; sidecar sha is advisory
   integrity, not a security claim).

## Constraints

- Canonical format is versioned and load refuses forward versions
  (named FormatError) — extensibility without silent misparse.
- Atomic write + sidecar hash are part of the contract, tested.
- No assets, no reference access (clean-room law binding).
- Do not touch .factory/ queue state or config.
- RED-LEG IDIOM (mandatory): branch the repro on the new module —
      import importlib.util
      HAS_P = importlib.util.find_spec("flashx_ir.persistence") is not None
      if not HAS_P:
          def test_persistence_red_leg():
              assert False, "flashx_ir.persistence not implemented yet (RED leg)"
      else:
          ... save/load + golden tests ...
