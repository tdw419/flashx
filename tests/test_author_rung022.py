"""rung022 — Author-bounds pre-check hygiene (nav_bar atomicity pre-check).

The nav_bar atomicity pre-check must validate slot rects against the
Author instance's real dimensions (w/h), not the abstract MAILBOX_MAX
cap: a rect that fits the mailbox cap but overflows the Author must be
rejected BEFORE any placement, leaving zero residue (no placed active
tab, no claimed first_tab_target) so a valid retry succeeds on the same
page. widget()'s own bounds check remains authoritative and untouched.
"""

import pytest

from flashx_author import (
    Author,
    AuthorMailboxError,
    NAV_BAR_H,
    NAV_BAR_Y,
    NAV_TAB_W,
)


def test_nav_bar_precheck_rejects_slot_overflowing_author_with_zero_residue():
    """Author(100,100) + sibling slot at x=90: slot rect (90, 8, 24, 14)
    fits MAILBOX_MAX (114 <= 255) but overflows the author width
    (114 > 100). The pre-check must raise BEFORE the active tab is
    placed — zero residue, first_tab_target unclaimed."""
    author = Author(100, 100)
    page = author.page("main")
    with pytest.raises(AuthorMailboxError) as exc:
        page.nav_bar(
            ["Alpha", "Beta"], "Alpha",
            x_slots={"Alpha": 0, "Beta": 90},
        )
    # the error is about the Author's real bounds, not the mailbox cap
    assert "Author(100, 100)" in str(exc.value)

    # zero residue: nothing placed, nothing claimed
    assert page.widgets == []
    assert page.first_tab_target is None

    # a valid retry works on the SAME page (proves no residue blocks it)
    placed = page.nav_bar(
        ["Alpha", "Beta"], "Alpha",
        x_slots={"Alpha": 0, "Beta": 40},
    )
    assert [w.text for w in placed] == ["Alpha", "Beta"]
    assert [w.rect for w in placed] == [
        (0, NAV_BAR_Y, NAV_TAB_W, NAV_BAR_H),
        (40, NAV_BAR_Y, NAV_TAB_W, NAV_BAR_H),
    ]
    assert page.first_tab_target == "alpha"


def test_nav_bar_precheck_active_tab_overflows_author_also_fails_clean():
    """The ACTIVE tab's own slot must pass the same author-bounds
    pre-check (it is emitted first; a late failure there would be the
    worst residue case)."""
    author = Author(100, 100)
    page = author.page("main")
    with pytest.raises(AuthorMailboxError):
        page.nav_bar(
            ["Alpha", "Beta"], "Alpha",
            x_slots={"Alpha": 90, "Beta": 0},
        )
    assert page.widgets == []
    assert page.first_tab_target is None


def test_nav_bar_author_255_behavior_unchanged():
    """Author(255, 255) behavior unchanged: a sibling slot at x=90 fits
    both the author and MAILBOX_MAX and still places normally."""
    author = Author(255, 255)
    page = author.page("main")
    placed = page.nav_bar(
        ["Alpha", "Beta"], "Alpha",
        x_slots={"Alpha": 0, "Beta": 90},
    )
    assert [w.rect for w in placed] == [
        (0, NAV_BAR_Y, NAV_TAB_W, NAV_BAR_H),
        (90, NAV_BAR_Y, NAV_TAB_W, NAV_BAR_H),
    ]
    assert page.first_tab_target == "alpha"
    # Author-bounds upper edge still legal at exactly the author width
    page2 = author.page("edge")
    placed2 = page2.nav_bar(
        ["A", "B"], "A", x_slots={"A": 231, "B": 0},
    )
    assert placed2[0].rect == (231, NAV_BAR_Y, NAV_TAB_W, NAV_BAR_H)
