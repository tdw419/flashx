# rung045 — Arc 4 / R045: examples/audio_mixer (.rts.png 4-channel control surface within 256x200 click-coordinate envelope)

## Provenance (Brake #3)

- Charter: `docs/CHARTER.md` Arc 4 / Rung R045 ("examples/audio_mixer
  (.rts.png 4-channel control surface within 256x200 click-coordinate
  envelope)").
- Landed prior art: rung042 (tabbed monitor with `page:` actions and
  shared dock geometry, `.factory/receipts/rung042.md`), rung034
  (MAX_WIDGETS doc-total 60 measured dashboard friction,
  `.factory/receipts/rung034.md`), rung035 (app_slot nesting + clear-rect
  naming, `.factory/receipts/rung035.md`), rung028
  (`examples/system_monitor.py` conventions).

## Read first

- `docs/CHARTER.md` (Arc 4 section), `docs/AUTHOR_SDK_SPEC.md`
- `.factory/receipts/rung042.md` (shared dock geometry to hold MAX_CLR)
- `.factory/receipts/rung035.md` (clear-rect naming contract)
- `examples/process_monitor.py`, `examples/system_monitor.py`
- `src/flashx_author.py` (gates, budget(), action/click-coordinate laws),
  `src/flashx_author_preview.py`

## Existing Tech & Prior Art

`flashx_author` (Author, pages, actions, nav_bar/grid helpers, gates,
budget()), `flashx_author_preview` (render_spec_ascii),
`tests/test_examples_apps.py` suite pattern, rung041/042 test patterns.

## Scope

ALLOWED:
- `examples/audio_mixer.py` (4-channel control surface: one strip per
  channel — level bar(s), mute/solo-style action buttons bound to
  deterministic `api:`-free static actions or page: actions, all rects
  inside the 256x200 click-coordinate envelope; static deterministic
  sample levels in the fixture).
- `examples/audio_mixer_blueprint.json` (optional JSON parity twin).
- `tests/test_examples_rung045.py`.
- Compile/verify/census artifacts ONLY inside
  `tempfile.TemporaryDirectory(prefix="flashx_fuzz_")` at test time.

MUST-NOT-TOUCH (explicit exclusions): no audio output, DSP, sampling, or
device I/O at compile time or runtime (deterministic fixture values only);
changes to flashx_author / flashx_ir / flashx_shell; app_slot nesting;
golden fixtures; `.factory/` mutations by the builder; clean-room law
binding.

## Laws & Contracts (hard) — interfaces LOCKED (scope guards)

- Envelope (measured, rung023/024/034): per-page widgets <= 32, doc-total
  <= 60, pool bytes <= 1024, clear_rects_per_page <= 8 (MAX_CLR) — the
  four channel strips SHOULD share identical strip geometry (as
  process_monitor's shared dock footprint does) to keep clear rects at or
  near 0; any page > MAX_CLR is a gate failure.
- Click-coordinate law: every interactive rect fully inside the 256x200
  stage envelope (x >= 0, y >= 0, x + w <= 255, y + h <= 199); the gate
  asserts this per action.
- Separate `--verify` and `--census` compiler invocations, never chained.
- RED-LEG IDIOM (lane rule [10]): branch repro tests on
  `importlib.util.find_spec(...)` so unpatched HEAD exits pytest rc=1,
  never rc=2.
- Era-safe palette law (rung009): color ranges, never brand hex.
- Existing golden fixtures byte-stable; builder never mutates
  `.factory/`; never weaken a gate.

## Acceptance Gates (RED-first)

Gate command:
`cd /home/jericho/projects/zion/projects/flashx && PYTHONPATH=src /home/jericho/.local/bin/pytest -q tests/test_examples_rung045.py`

Falsifiable criteria:
1. Gate stack: `PYTHONPATH=src python3 -m flashx_author check
   examples/audio_mixer.py --json` exits 0; budget() shows doc-total
   widgets <= 60, pool_bytes <= 1024, every clear_rects_per_page <= 8;
   exactly 4 channel strips present (assert strip count == 4 from the
   fixture, each strip carrying its channel label).
2. Click envelope: every action/button rect in the compiled spec satisfies
   the 256x200 click-coordinate envelope (assert programmatically over
   all action rects; one out-of-envelope rect fails the gate).
3. Separate compile passes: `pixel_page_compile.py --verify` rc=0 AND a
   SEPARATE `--census` run rc=0 (scratch tempdir only); byte-identical
   .rts.png across two runs.
4. Deterministic ASCII: render_spec_ascii byte-stable across two runs and
   contains each channel's label row.
5. (If JSON twin shipped) from_blueprint(audio_mixer_blueprint.json)
   budget dict equals the Python-authored app's budget dict.

RED failure evidence: on unpatched HEAD the repro branches on
`importlib.util.find_spec("examples.audio_mixer")` (module absent)
and asserts False — pytest rc=1; rc=2 is REFUSED.

## Definition of done

- All gates GREEN; receipt at `.factory/receipts/rung045.md` including
  the separate --verify/--census compile proof (scratch paths).
- "What PASS does NOT prove" fence (e.g., PASS does not prove the mixer
  mounts inside Geometry OS, that clicks resolve at runtime, or that any
  audio is produced (compile-time gates + budget + preview only;
  deterministic fixtures by design)).
- Never-weaken-guard clause; existing suites still pass.
- Commit per sub-step; commit scope enumerates exact paths.
- Deliberately not added: audio playback/DSP, sliders-as-widgets beyond
  bar/button primitives, MIDI/device I/O, master-section EQ.
