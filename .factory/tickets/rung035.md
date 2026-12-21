# rung035 — nesting sugar + teach-the-remedy clear-rect error (measured friction)

## Measured friction (ground truth)

1. Authoring factory_dashboard (2026-12-20/21) hit the MAX_CLR gate on
   the first expansion: "page 3 ('apps'): 12 clear rects from other
   pages exceed MAX_CLR=8". The message is correct but names NOTHING —
   the author had to manually diff every page's rect sets to find the
   culprits (apps-page widgets at positions absent from the other 3
   pages). One retry would have sufficed if the error listed the exact
   uncovered rects.
2. rung447 landed nested apps in geometry_os (api_channel_pump.rs):
   every nested dashboard must now remember THREE exact strings —
   api:wm.open.<app>, api:wm.close.<app>, and a widget text
   SLOT:<app> at the dock rect. Nothing in the SDK enforces or
   suggests them; a typo (missing prefix, wrong app name casing)
   passes check and silently does nothing at runtime.

## Deliverable 1 — AuthorClearRectError names the uncovered rects

On MAX_CLR failure, include each uncovered rect grouped by source
page, e.g.:

  page 'apps': 12 clear rects from other pages exceed MAX_CLR=8
    from 'fleet': (76,54,172,120), (8,180,240,10), (8,190,240,10)
    from 'queue': ... (dedupe identical footprints, cite once per
    distinct rect with the pages that carry it)

Keep the existing str() prefix stable (tests assert on it) — this is
ADDITIONAL detail after the existing sentence, plus the existing fix
hint stays last.

## Deliverable 2 — page.app_slot(app, ...) sugar

page.app_slot("pixel_calc", rect) emits exactly the rung447 contract:

- btn OPEN <LABEL> with action api:wm.open.<app>
- btn CLOSE <LABEL> with action api:wm.close.<app>
- card SLOT:<app> at rect (the dock slot the disjointness gate
  already guards)

Default label = <app>. Refuse (AuthorError, gate "app_slot") when
<app> fails the action regex ^(page|api):[A-Za-z0-9_.-]+$ tail rules
(ascii alnum . _ -) — fail at call time, teach the rule. Both buttons
and slot must land disjoint; reuse the existing overlap validation
rather than inventing a new one.

## Deliverable 3 — contract lines

render_agent_contract() gains 2-3 lines documenting nesting
(app_slot, the api:wm.* actions, SLOT:<app> semantics, and that
child apps keep their own VM budget). Regenerate
docs/AGENT_CONTRACT.md in the same commit — the drift-pin test
enforces equality.

## Laws (hard)

- 100% backward compat: existing golden masters byte-stable; no
  changes to emitted specs for apps that don't call app_slot.
- Skip-free hermetic tests; public model APIs only.
- No new gates — this rung ADDS information and sugar only.

## Tests (RED first)

- RED: app_slot missing -> AuthorError; GREEN: emits 3 widgets with
  exact actions/text; overlap with an existing widget fails closed.
- RED: clear-rect failure message lacks rect detail; GREEN: names
  the exact uncovered rects + source pages (and the OLD prefix still
  matches, so existing assertions stay green).
- Contract regenerated matches render_agent_contract().
