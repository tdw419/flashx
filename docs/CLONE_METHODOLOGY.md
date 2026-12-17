# CLONE_METHODOLOGY — Re-creating Software Look & Behavior, Clean-Room

A reusable playbook for cloning an existing application's look and feel
WITHOUT copying its code or assets. Distilled from the xdreamweaver project
(Dreamweaver MX clone, Phase 1–3, 2026-12); generalize it to any future
clone target. This file is method, not project history — copy it into a new
project and fill in the bracketed slots. Hardened 2026-12 against the deep
research audit in zion/docs/research/Clean-Room Software Cloning Research.md
(multi-regime legal gate, AI-agent separation, capture reliability,
golden-master hygiene, trade-dress differentiation).

```
observe original  ->  distill into WRITTEN SPEC  ->  re-implement as
(scripted captures)   (measurements + rules,         original code
                       committed, provenance-        (probe-first, staged
                       clean, NO assets)             rungs)  ->  verify
                                                     (same fixture, both
                                                      apps, diffed)
```

## 0. THE CORE LAW — clone behavior, not bytes

Copyright covers expression (code, pixels, icons, sounds, config files),
not ideas, methods, or interaction grammar. So:

- NEVER copy binaries, assets, icons, themes, XML/JSON config, or code from
  the reference into your repository. Not "for reference", not commented
  out, not in scratch that gets committed.
- The reference is READ to extract BEHAVIOR: menu taxonomies, shortcut
  bindings, per-context field sets, output shapes, geometry, contrast/
  density hierarchy (palette hexes intentionally diverged, see §7),
  timing, response-to-input rules.
- Everything the implementer sees passes through the written spec. If a
  fact cannot be expressed as a measurement or a rule, it doesn't move
  forward.

The payoff is engineering quality AND a defensible provenance trail — but
copyright is only ONE legal regime (see 0a), and solo/AI-assisted workflows
need a separation protocol to keep the trail credible.

- AI-AGENT SEPARATION (critical for 2026 workflows): never let the same AI
  agent context observe the reference AND write implementation code — that
  collapses the dirty and clean teams into one entity, and the agent's own
  logs become discoverable evidence against you. Protocol: an OBSERVATION
  context produces the behavioral spec (captures, measurements, rules); a
  human scrubs naming/structure/expressive artifacts from the spec; an
  IMPLEMENTATION context operates strictly from the approved spec, with
  standing rules barring reference access. (xdreamweaver runs exactly this
  split: capture/distill happens in operator scratch; builder tickets state
  the reference tree is outside the repo and MUST NOT be sought; the lane's
  clean-room law makes the bar auditable.) Keep transcripts of observation
  and implementation in separate places; assume everything logged may
  someday be read by an adversary.

### 0a. Pre-flight legal gate (BEFORE touching the target)

Copyright (17 U.S.C. 102(b), Baker v. Selden) protects the clone on
expression grounds, but it is NOT the only regime. Run this gate first and
write the answers down in the spec's provenance section:

1. PURPOSE: document in writing whether this is interoperability/personal
   use vs. a direct commercial substitute. Fair use is weakest for 1:1
   market substitutes (Google v. Oracle turned on non-substitution; Lotus
   v. Borland's menu-hierarchy ruling was a 4-4 split, not national law).
2. EULA/CONTRACT: read the target's license for anti-reverse-engineering
   and AI-analysis clauses. U.S. courts enforce them as contract
   (Bowers v. Baystate; contrast Vault v. Quaid) even where copyright
   wouldn't bar the act. The EU Software Directive 2009/24/EC grants
   lawful users observe/study/test rights and voids override clauses
   (Art. 8) — jurisdiction flips the baseline.
3. ACCESS CONTROLS: never circumvent encryption, license checks, or
   DRM. DMCA 1201(f) covers interoperability narrowly, not feature
   cloning; probing vendor-hosted services raises CFAA questions.
4. PATENTS (utility + design): independent creation is NO defense to
   patent infringement. Any high-value or modern feature (e.g. AI tools)
   needs a freedom-to-operate screen before shipping; design patents can
   cover GUI/icon ornamental appearance.
5. TRADE DRESS: distinctive palettes, iconography, splash screens, and
   branding are protected when non-functional and confusion-likely —
   clean-room code does NOT immunize the look (see section 7).

2026 case contrast worth remembering: PhotoSuite got DMCA-taken-down for
alleged CODE copying (violating this section's byte rule), while PhotoCraft
— byte-clean but heavily AI-assisted — faced patent/trade-dress scrutiny
instead. Honoring the byte rule moves you out of the takedown lane, not out
of the courtroom.

## 1. Stand up a controllable reference environment FIRST

You cannot measure what you cannot drive. Before any spec work:

- Windows app: install under Wine (or a VM snapshot you can restore).
  Expect prerequisite failures — fix them with a symptom->fix receipt so
  the next machine setup skips the investigation. (xdreamweaver example:
  MFC42.DLL missing -> winetricks mfc42; splash hang -> known WineHQ drive-
  scan bug, removed over-broad dosdevices links. Receipt:
  DREAMWEAVER_WINE_SETUP.md.)
- Web app: headless browser + devtools protocol. Desktop app: OS-level
  accessibility tree or GUI scripting.
- Keep the reference OUTSIDE the repository and make it a NON-dependency:
  no runtime reads, no build-time reads, no paths in committed files.
- Script it: keyboard/mouse automation (xdotool for X11), window listing
  and geometry (wmctrl, xwininfo), screenshots (xwd/ImageMagick), OCR for
  text inside bitmaps (tesseract). Every interaction you plan to clone
  should be replayable by script against the original.
- CAPTURE RELIABILITY (audit addition): pin reference captures in an
  ISOLATED X11 session — Wayland automation/screenshot tooling (wlrctl,
  wtype, grim) is still breakage-prone on modern desktops. Prefer the
  AT-SPI accessibility tree over OCR for standard widgets (it reads real
  text, not pixels); when tesseract is needed for custom-drawn/bitmap UI,
  preprocess first (resize, sharpen, foreground/background separation).
- Receipts for environment fixes are PROJECT-SPECIFIC evidence: label them
  as local troubleshooting, not universal fixes, unless independently
  corroborated.

## 2. Capture: same fixture, both apps

- Build ONE fixture dataset (e.g. a small website, a spreadsheet, a
  document) and open the identical fixture in the original AND the clone.
  Comparisons are only meaningful on identical input.
- For each interaction you care about: script the input, capture the
  output — resulting files (bytes!), screenshots, window/panel geometry,
  visible text (OCR).
- Distill captures into the spec immediately; captures themselves stay in
  scratch (ephemeral). The spec is the durable artifact.
- GOLDEN-MASTER HYGIENE (audit addition — these are Characterization /
  Golden Master tests, per Feathers 2004):
  1. Mask or seed non-deterministic fields (timestamps, generated IDs, RNG
     seeds) before diffing, or the baseline churns for no reason.
  2. Consistency is NOT correctness: a passing golden master proves the
     clone didn't diverge from the reference, not that the reference was
     right. Intentional divergences (modern standards vs. era quirks) are
     logged as explicit baseline updates with a reason — never silent
     overwrites.
  3. Pair raw byte/pixel diffs with perceptual metrics (SSIM/DSSIM) for
     visual checks — raw pixel diffing false-positives on minor rendering
     variation and can miss contrast failures users actually see.

## 3. The spec is the product — what to distill

Write a behavioral spec (xdreamweaver: docs/UI_SPEC.md) with these layers,
in this order of importance:

1. INTERACTION GRAMMAR (the feel lives here): what each click, double-
   click, Tab, Enter, Esc does in each context; what happens to selection,
   focus, undo, and the panel set; keyboard shortcut map; menu taxonomy
   with access keys. This is 90% of "feels like the original".
2. PER-CONTEXT FIELD SETS: e.g. which properties the inspector shows for
   each selected element type; which columns each view lists.
3. OUTPUT SHAPES: the exact markup/format the original emits for each
   insert/edit action (this is where byte-exactness goals get pinned).
4. GEOMETRY + PALETTE MEASUREMENTS: panel heights/widths, font sizes,
   sampled color RANGES, border/bevel styles, handle sizes. Numbers, not
   images — hex values are recorded as a diverged family (see §7), never
   brand-identical.
5. RESPONSE RULES for edge behavior: what the original does on empty
   input, long names, invalid values — usually a refusal naming the rule.

Spec hygiene laws (xdreamweaver's, adopted verbatim in any clone):
- Behavioral distillation only — no copied text/graphics.
- No absolute paths; reference is not a build dependency.
- Schema/type source of truth is the MODERN standard, not the original's
  era (clone the ergonomics, not the deprecated tech), EXCEPT where era
  behavior is the point and still round-trips real documents.

## 4. Scope filter — decide what NOT to clone up front

List the original's feature surface and split it:

- IN: the timeless core loop users actually lived in (menus, editing,
  navigation, files, preview).
- OUT: era-specific dead weight, vendor lock-in features, abandoned
  formats. (xdreamweaver dropped: Layout View, Server Behaviors, Flash,
  Framesets, FTP sync.)
- Gray zone: features whose ENGINE you already have but whose UI is
  unwired (xdreamweaver: .dwt template chrome — engine shipped in an early
  rung, dialogs/highlighting deferred). Track these as explicit future
  rungs so they don't rot.

## 5. Map architecture: era ergonomics, modern correctness

Identify what made the original RIGHT (interaction grammar, byte-level
respect for user files, undo semantics) and re-implement it on a modern
engine. Do NOT emulate period bugs, crash-prone parsers, or rendering
quirks unless the quirk IS the feel (e.g. legacy attribute round-tripping
for real old documents). State the honest limits in the spec: what will be
MORE correct than the original (xdreamweaver's preview renders like a
modern browser, not like a 2002 engine) and what is deliberately absent.

Choose the implementation stack with a PROBE, not a hunch: before writing
feature code, run a cheap spike harness that exercises the risky mechanics
(embedding engine, event wiring across frames, custom protocols) and
measures what actually works on the target platform. One hour of probe can
save weeks of rework (xdreamweaver: 1-hour WebKitGTK probe swapped the
shell choice before a line of Phase 3 existed).

## 6. Build order: grammar first, chrome last

- Land the deep behavior first (data model, patch/undo machinery, context
  wiring) with tests pinning output bytes and interaction responses.
- Skin LAST. The look is a replaceable layer over stable behavior; and
  tests should pin structure (ids, states, geometry contracts) not
  cosmetics, so the skin can't silently break the grammar.
- Each increment: RED (prove the new test fails on the unfixed tree) ->
  GREEN -> receipt stating "what PASS proves / what this does NOT prove".
  Honest receipts are what make a clone trustworthy.

## 7. Verification loop

- Byte diffs of produced artifacts on the shared fixture (did the clone
  emit what the original emitted?).
- Automated e2e assertions for every interaction-grammar rule in the spec
  (F4 hides panels; Tab commits without losing selection; crumb click
  highlights canvas + code span simultaneously).
- Side-by-side screenshots for the eye, and a final pass of the four-or-so
  highest-authenticity micro-details (dense fixed-height inspector, bevels
  and disclosure triangles, handle geometry, focus-preserving split view).
  Authenticity lives in a few dense details, not in general "retro" styling.
- TRADE-DRESS DIFFERENTIATION (audit addition): clone the ERGONOMICS
  (layout grammar, panel density, disclosure affordances — functional
  elements are unprotectable), but deliberately DIVERGE on the arbitrary
  brand identity: exact palette values, icon artwork, splash screen, name,
  marketing copy. Write the divergence choices into the spec as rules
  ("era-gray family, sampled range X–Y, no brand-identical hex"), so the
  divergence is documented rather than accidental. Functional ergonomics
  cloned freely + brand identity deliberately different = strong position;
  both identical = confusion risk regardless of clean code.

## 8. Provenance and hygiene (audit trail)

- Every distillation names its capture source (which session, which
  interaction).
- Absolute paths never enter committed files.
- The reference environment's setup is documented as a receipt, not
  folklore.
- Package/dependency additions are additive-only with a measured reason.

## Worked example index (xdreamweaver, 2026-12)

- §0a #4 project-specific note: the MX target shipped 2002 — 20-year
  utility patents and 14-year design patents from that era have expired,
  leaving copyright expression + trademark/trade dress as the only active
  regimes (clean-room separation, original icons, diverged palette). Newer
  clone targets must NOT assume expiry; run the FTO screen.

- Reference env receipt: DREAMWEAVER_WINE_SETUP.md
- Behavioral spec (layers 1–5): docs/UI_SPEC.md
- Probe-first decision: tools/webkit-probe/ + docs/PHASE3_DESKTOP_SHELL.md
- Capture checklist timed to the skin rungs: docs/UI_SPEC.md section 8
- Build discipline (RED->GREEN->receipt, staged rungs): .factory/ lane
