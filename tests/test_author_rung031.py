"""rung031 — structured AuthorError fields + check --json.

Two laws, one deliverable (errors that teach beat errors that refuse):

  1. BACKWARD COMPAT: every existing human error message keeps its
     exact phrasing (pinned here with startswith on the verbatim
     pre-rung031 message — the only sanctioned change is the optional
     " (fix: ...)" suffix). Single-arg calls still work; str(exc) of
     an AuthorError raised with no structured fields is unchanged.
  2. STRUCTURED FIELDS: gate/constant/actual/allowed/fix are populated
     at every gate raise site, and `check --json` emits a JSON verdict
     object on stdout in BOTH outcomes (never prose on exit 1).

RED-first idiom (lane rule [10]): on the unpatched tree the keyword
fields do not exist (AttributeError -> failure, rc=1) and the check
subparser rejects --json (SystemExit -> failure, rc=1) — never a
collection error (rc=2): only existing public names are imported.
"""

import json
import textwrap

import pytest

import flashx_author as fx
from flashx_author import (
    Author,
    AuthorCapError,
    AuthorClearRectError,
    AuthorError,
    AuthorMailboxError,
    AuthorNamingError,
    AuthorPageError,
    AuthorPoolError,
    AuthorTargetError,
)


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _one_page(author):
    return author.page("main")


def _grid12(author, name):
    """A page with 12 disjoint 100x14 widgets (rung023 idiom)."""
    p = author.page(name)
    for j in range(12):
        p.widget(
            "text", "row",
            rect=(0 if j < 6 else 120, (j % 6) * 20, 100, 14),
        )
    return p


GOOD_SCRIPT = """\
    from flashx_author import Author

    def build():
        a = Author(255, 200)
        a.page("main").widget("text", "HI", rect=(0, 0, 40, 10))
        return a
"""

SYNTAX_ERROR_SCRIPT = """\
    def build(:  # deliberate SyntaxError
        pass
"""

NO_BUILD_SCRIPT = """\
    x = 1  # no build() defined
"""

WRONG_TYPE_SCRIPT = """\
    def build():
        return 42  # not an Author
"""


# ----------------------------------------------------------------------
# 1. compat snapshot: verbatim pre-rung031 human phrasing is preserved
#    (startswith — the sanctioned delta is only a " (fix: ...)" suffix)
# ----------------------------------------------------------------------
def test_single_arg_calls_and_str_are_unchanged():
    exc = AuthorError("plain refusal")
    assert str(exc) == "plain refusal"
    assert exc.gate is None
    assert exc.constant is None
    assert exc.actual is None
    assert exc.allowed is None
    assert exc.fix is None
    sub = AuthorPoolError("plain pool refusal")
    assert str(sub) == "plain pool refusal"
    assert isinstance(sub, AuthorMailboxError)


def test_fix_appends_only_when_present():
    assert str(AuthorError("boom")) == "boom"
    assert str(AuthorError("boom", fix="do X")) == "boom (fix: do X)"


def test_snapshot_naming_messages(tmp_path):
    a = Author(255, 200)
    p = _one_page(a)
    with pytest.raises(AuthorNamingError) as exc:
        p.widget("wibble", "T", rect=(0, 0, 4, 4))
    assert str(exc.value).startswith(
        "widget type 'wibble' unknown; accepted aliases: ["
    )
    with pytest.raises(AuthorNamingError) as exc:
        p.widget("text", "A__B", rect=(0, 0, 4, 4))
    assert str(exc.value).startswith(
        "widget text 'A__B' must not contain '__' (contract separator)"
    )
    with pytest.raises(AuthorNamingError) as exc:
        p.widget("btn", "OK", action="bogus", rect=(0, 0, 4, 4))
    assert str(exc.value).startswith(
        "widget action 'bogus' violates ^(page|api):[A-Za-z0-9_.-]+$"
    )


def test_snapshot_mailbox_messages(tmp_path):
    a = Author(100, 100)
    p = _one_page(a)
    with pytest.raises(AuthorMailboxError) as exc:
        p.widget("text", "N", rect=(-1, 0, 4, 4))
    assert str(exc.value).startswith(
        "rect (-1, 0, 4, 4): negative origin (mailbox law: x, y >= 0)"
    )
    with pytest.raises(AuthorMailboxError) as exc:
        p.widget("text", "B", rect=(0, 0, 101, 1))
    assert str(exc.value).startswith(
        "rect (0, 0, 101, 1) exceeds Author(100, 100) bounds"
    )


def test_snapshot_geometry_message():
    a = Author(255, 200)
    p = _one_page(a)
    p.widget("text", "A", rect=(0, 0, 4, 4))
    with pytest.raises(AuthorError) as exc:
        p.widget("text", "B", rect=(2, 0, 4, 4))
    assert str(exc.value).startswith(
        "widget 'B' rect (2, 0, 4, 4) overlaps "
        "'txt__A__page_page1' rect (0, 0, 4, 4) on page 'main' "
        "(per-page disjointness gate)"
    )


def test_snapshot_page_messages(tmp_path):
    a = Author(255, 200)
    with pytest.raises(AuthorPageError) as exc:
        a.write_spec(tmp_path / "doc.json")
    assert str(exc.value).startswith(
        "refusing to write a document with no pages"
    )
    a.page("x")
    with pytest.raises(AuthorPageError) as exc:
        a.page("x")
    assert str(exc.value).startswith("page label 'x' already exists")


def test_snapshot_first_tab_rule_message():
    a = Author(255, 200)
    a.page("a").widget("tab", "A", action="page:main", rect=(0, 0, 40, 10))
    with pytest.raises(AuthorPageError) as exc:
        a.page("b").widget("tab", "B", action="page:main", rect=(0, 0, 40, 10))
    assert str(exc.value).startswith(
        "page 'b': first-tab target page:main is already claimed by "
        "another page (k-th DISTINCT first-tab rule)"
    )


def test_snapshot_doc_total_cap_message(tmp_path):
    a = Author(255, 200)
    for _ in range(6):
        _grid12(a, f"p{len(a.pages) + 1}")
    with pytest.raises(AuthorCapError) as exc:
        a.write_spec(tmp_path / "doc.json")
    assert str(exc.value).startswith(
        "document holds 72 widgets across 6 pages (doc-total cap 60"
    )


def test_snapshot_pool_cap_message(tmp_path):
    a = Author(255, 200)
    p = a.page("p1")
    for x, y in ((0, 0), (120, 0), (0, 20), (120, 20)):
        p.widget("text", "T" * 300, rect=(x, y, 100, 14))
    with pytest.raises(AuthorPoolError) as exc:
        a.write_spec(tmp_path / "doc.json")
    assert str(exc.value).startswith(
        "document text pool is 1200 bytes, exceeding POOL_CAP=1024 "
        "by 176 bytes"
    )


def test_snapshot_visible_window_message(tmp_path):
    a = Author(255, 255)
    _one_page(a).widget("text", "FOOTER", rect=(8, 210, 10, 1))
    with pytest.raises(AuthorMailboxError) as exc:
        a.write_spec(tmp_path / "doc.json")
    assert str(exc.value).startswith(
        "widget 'txt__FOOTER__page_page1' rect (8, 210, 10, 1) "
        "extends past the visible window WIN_W=256 x WIN_H=200"
    )


def test_snapshot_clear_rect_message(tmp_path):
    a = Author(255, 200)
    a.page("a").widget("text", "r", rect=(0, 0, 10, 10))
    far = a.page("far")
    for j in range(9):
        far.widget(
            "text", "r", rect=((j % 3) * 30, (j // 3) * 10, 20, 6)
        )
    assert a.clear_rect_counts() == [9, 1]
    with pytest.raises(AuthorClearRectError) as exc:
        a.write_spec(tmp_path / "doc.json")
    assert str(exc.value).startswith(
        "page 0 ('a'): 9 clear rects from other pages exceed MAX_CLR=8"
    )


def test_snapshot_dangling_target_message(tmp_path):
    a = Author(255, 200)
    _one_page(a).widget("btn", "GO", action="page:nowhere",
                        rect=(0, 0, 40, 10))
    with pytest.raises(AuthorTargetError) as exc:
        a.write_spec(tmp_path / "doc.json")
    assert str(exc.value).startswith(
        "widget 'btn__GO__page_nowhere': dangling target "
        "page:nowhere (defined pages: ['page1'])"
    )


# ----------------------------------------------------------------------
# 2. structured fields at every gate family's raise site
# ----------------------------------------------------------------------
def _assert_teaches(exc, gate):
    assert isinstance(exc.gate, str) and exc.gate
    assert exc.gate == gate
    assert isinstance(exc.fix, str) and exc.fix


def test_fields_naming():
    a = Author(255, 200)
    with pytest.raises(AuthorNamingError) as exc:
        _one_page(a).widget("wibble", "T", rect=(0, 0, 4, 4))
    _assert_teaches(exc.value, "naming")


def test_fields_mailbox_bounds():
    a = Author(100, 100)
    with pytest.raises(AuthorMailboxError) as exc:
        _one_page(a).widget("text", "B", rect=(0, 0, 101, 1))
    _assert_teaches(exc.value, "mailbox")
    assert exc.value.actual == (101, 1)
    assert exc.value.allowed == (100, 100)


def test_fields_mailbox_ctor():
    with pytest.raises(AuthorMailboxError) as exc:
        Author(0, 100)
    _assert_teaches(exc.value, "mailbox")
    assert exc.value.constant == "MAILBOX_MAX"
    assert exc.value.actual == 0
    assert exc.value.allowed is not None


def test_fields_geometry():
    a = Author(255, 200)
    p = _one_page(a)
    p.widget("text", "A", rect=(0, 0, 4, 4))
    with pytest.raises(AuthorError) as exc:
        p.widget("text", "B", rect=(2, 0, 4, 4))
    _assert_teaches(exc.value, "geometry")


def test_fields_caps_doc_total(tmp_path):
    a = Author(255, 200)
    for _ in range(6):
        _grid12(a, f"p{len(a.pages) + 1}")
    with pytest.raises(AuthorCapError) as exc:
        a.write_spec(tmp_path / "doc.json")
    _assert_teaches(exc.value, "caps")
    assert exc.value.constant == "MAX_WIDGETS_DOC_TOTAL"
    assert exc.value.actual == 72
    assert exc.value.allowed == 60


def test_fields_caps_per_page():
    a = Author(255, 200)
    p = a.page("p1")
    for j in range(32):
        p.widget("text", "w", rect=((j % 8) * 20, (j // 8) * 10, 10, 5))
    with pytest.raises(AuthorCapError) as exc:
        p.widget("text", "w", rect=(200, 30, 10, 5))
    _assert_teaches(exc.value, "caps")
    assert exc.value.constant == "MAX_WIDGETS_PER_PAGE"
    assert exc.value.allowed == 32


def test_fields_pool(tmp_path):
    a = Author(255, 200)
    p = a.page("p1")
    for x, y in ((0, 0), (120, 0), (0, 20), (120, 20)):
        p.widget("text", "T" * 300, rect=(x, y, 100, 14))
    with pytest.raises(AuthorPoolError) as exc:
        a.write_spec(tmp_path / "doc.json")
    _assert_teaches(exc.value, "pool")
    assert exc.value.constant == "POOL_CAP"
    assert exc.value.actual == 1200
    assert exc.value.allowed == 1024


def test_fields_clear_rects(tmp_path):
    a = Author(255, 200)
    a.page("a").widget("text", "r", rect=(0, 0, 10, 10))
    far = a.page("far")
    for j in range(9):
        far.widget("text", "r", rect=((j % 3) * 30, (j // 3) * 10, 20, 6))
    with pytest.raises(AuthorClearRectError) as exc:
        a.write_spec(tmp_path / "doc.json")
    _assert_teaches(exc.value, "clear-rects")
    assert exc.value.constant == "MAX_CLR"
    assert exc.value.actual == 9
    assert exc.value.allowed == 8


def test_fields_visible_window(tmp_path):
    a = Author(255, 255)
    _one_page(a).widget("text", "FOOTER", rect=(8, 210, 10, 1))
    with pytest.raises(AuthorMailboxError) as exc:
        a.write_spec(tmp_path / "doc.json")
    _assert_teaches(exc.value, "visible-window")
    assert exc.value.constant in ("WIN_H", "WIN_W")
    assert exc.value.actual == 211
    assert exc.value.allowed == 200


def test_fields_target(tmp_path):
    a = Author(255, 200)
    _one_page(a).widget("btn", "GO", action="page:nowhere",
                        rect=(0, 0, 40, 10))
    with pytest.raises(AuthorTargetError) as exc:
        a.write_spec(tmp_path / "doc.json")
    _assert_teaches(exc.value, "target")


# ----------------------------------------------------------------------
# 3. check --json: a structured verdict in BOTH outcomes
# ----------------------------------------------------------------------
def _write_script(tmp_path, body):
    p = tmp_path / "script_under_test.py"
    p.write_text(textwrap.dedent(body))
    return p


FAILURE_KEYS = {"ok", "gate", "constant", "actual", "allowed", "fix",
                "error"}


def test_check_json_success(tmp_path, capsys):
    script = _write_script(tmp_path, GOOD_SCRIPT)
    rc = fx.main(["check", str(script), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["pages"] == 1
    assert payload["widgets"] == 1
    assert rc == 0


def test_check_json_author_error_failure(tmp_path, capsys):
    script = _write_script(tmp_path, """\
        from flashx_author import Author

        def build():
            a = Author(100, 100)
            a.page("main").widget("text", "HI", rect=(-1, 0, 4, 4))
            return a
    """)
    rc = fx.main(["check", str(script), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert FAILURE_KEYS <= set(payload)
    assert payload["ok"] is False
    assert payload["gate"] == "mailbox"
    assert isinstance(payload["fix"], str) and payload["fix"]
    assert "negative origin" in payload["error"]
    assert rc == 1


def test_check_json_syntax_error_is_gate_script(tmp_path, capsys):
    script = _write_script(tmp_path, SYNTAX_ERROR_SCRIPT)
    rc = fx.main(["check", str(script), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert FAILURE_KEYS <= set(payload)
    assert payload["ok"] is False
    assert payload["gate"] == "script"
    assert payload["error"]
    assert rc == 1


def test_check_json_missing_build_is_gate_script(tmp_path, capsys):
    script = _write_script(tmp_path, NO_BUILD_SCRIPT)
    rc = fx.main(["check", str(script), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert FAILURE_KEYS <= set(payload)
    assert payload["ok"] is False
    assert payload["gate"] == "script"
    assert payload["fix"]
    assert rc == 1


def test_check_json_wrong_return_type_is_gate_script(tmp_path, capsys):
    script = _write_script(tmp_path, WRONG_TYPE_SCRIPT)
    rc = fx.main(["check", str(script), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert FAILURE_KEYS <= set(payload)
    assert payload["ok"] is False
    assert payload["gate"] == "script"
    assert rc == 1


def test_check_plain_text_default_is_unchanged(tmp_path, capsys):
    script = _write_script(tmp_path, GOOD_SCRIPT)
    rc = fx.main(["check", str(script)])
    out = capsys.readouterr().out
    assert out.startswith("OK 1/1")
    assert rc == 0

    bad_path = tmp_path / "no_build.py"
    bad_path.write_text(textwrap.dedent(NO_BUILD_SCRIPT))
    rc = fx.main(["check", str(bad_path)])
    out = capsys.readouterr().out
    assert out.startswith("FAIL ")
    assert rc == 1
