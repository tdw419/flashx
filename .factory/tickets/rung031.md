# rung031 — Structured AuthorError + check --json (AI self-correction loop)

Every gate error should teach the fix. Governing law: "errors that
teach" beat "errors that refuse" for AI consumers.

## Deliverable

1. **AuthorError enriched, 100% backward-compatible**: keyword-only
   attrs gate=None, constant=None, actual=None, allowed=None,
   fix=None. Single-arg calls and str(exc) assertions across all
   existing tests MUST stay green (zero assertion churn). Subclasses
   (AuthorPageError, AuthorMailboxError, AuthorTargetError, etc.)
   inherit; str() keeps the current human phrasing, optionally
   appending "fix: ..." when fix is present.
2. **Populate the structured fields at every raise site** in the gate
   stack (naming, page, mailbox, geometry, caps, pool, clear-rects,
   visible-window, target): the constant involved (WIN_H=200,
   POOL_CAP=1024, MAX_WIDGETS=32, ...), actual vs allowed, and a
   minimal remedy string.
3. **check --json**: emits a JSON object on stdout in BOTH outcomes.
   Success: {"ok": true, "pages": N, "widgets": M, ...}. Failure:
   {"ok": false, "gate": ..., "constant": ..., "actual": ...,
   "allowed": ..., "fix": ..., "error": str}. Non-AuthorError
   failures (SyntaxError in the script, missing build(), wrong
   return type) emit {"ok": false, "gate": "script", ...} — an AI
   parser must NEVER fall back to prose on exit 1. Plain-text verdict
   stays the default without --json (backward compat).

## Laws (hard)

- No new gates, no relaxed gates; golden masters byte-stable.
- Skip-free hermetic tests; public model APIs only (rung007).

## Tests (RED first)

- str(exc) of every existing error message unchanged (snapshot the
  current messages in a test BEFORE changing anything — the RED leg
  pins compat).
- Every gate raise site carries non-empty gate/fix fields.
- check --json: success object parses; AuthorError failure parses
  with gate/fix; SyntaxError script parses with gate == "script";
  exit codes unchanged (0/1).
