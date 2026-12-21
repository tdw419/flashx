"""rung023 — compiler-cap parity gates + compile_rts assembler resolution.

Author-time gates must predict compiler acceptance EXACTLY (Tier 3
compile receipt, docs/TIER3_COMPILE_RECEIPT.md):

  - MAX_WIDGETS = 32 is a DOC-TOTAL cap (widget table fixed at 32*20
    bytes, pixel_page_compile.py:248) — 3 pages x 12 widgets passed
    check() and crashed the compiler.
  - POOL_CAP = 1024 (pixel_page_compile.py:60/:253): combined ASCII
    bytes of all widget text + api: endpoint names.
  - WIN_W/WIN_H = 256/200 (pixel_page_compile.py:75): mailbox coords
    allow 0..255 but only y < 200 renders.

RED-first idiom (lane rule [10]): the module-level import stays to
existing public names only; the not-yet-existing AuthorPoolError is
reached via attribute access (AttributeError -> assertion failure,
rc=1) on the unpatched tree, never a collection error (rc=2).
"""

import json
import textwrap
from pathlib import Path

import pytest

import flashx_author as fx
from flashx_author import Author, AuthorCapError, AuthorMailboxError
from flashx_ir.export_pixel_page import ToolchainError, compile_rts


# ----------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------
def _grid_page(author, count, text="row"):
    """A page with `count` disjoint 100x14 widgets (12/page max used)."""
    p = author.page(f"p{len(author.pages) + 1}")
    for j in range(count):
        p.widget(
            "text", text,
            rect=(0 if j < 6 else 120, (j % 6) * 20, 100, 14),
        )
    return p


# ----------------------------------------------------------------------
# 1. DOC-TOTAL widget cap 60 (rung034; per-page cap stays; golden 24
#    stays green). 6 pages x 12 = 72 > 60 — the new ceiling is real.
# ----------------------------------------------------------------------
def test_doc_total_cap_rejects_72_widgets_at_write_spec(tmp_path):
    a = Author(255, 200)
    for _ in range(6):
        _grid_page(a, 12)  # 12/page: per-page cap green, doc-total 72
    with pytest.raises(AuthorCapError) as exc:
        a.write_spec(tmp_path / "doc.json")
    msg = str(exc.value)
    assert "doc-total" in msg
    assert "72" in msg
    assert "60" in msg
    assert not (tmp_path / "doc.json").exists()


def test_doc_total_cap_keeps_24_widgets_green(tmp_path):
    a = Author(255, 200)
    for _ in range(2):
        _grid_page(a, 12)
    text = a.write_spec(tmp_path / "doc.json")
    # no first-tab targets: the emitter's pageN fallback names the pages
    assert json.loads(text)["pages"][0]["name"] == "page1"


# ----------------------------------------------------------------------
# 2. POOL_CAP 1024 (exact compiler formula; AuthorPoolError)
# ----------------------------------------------------------------------
def test_author_pool_error_is_author_mailbox_error_subclass():
    # ticket wording: AuthorPoolError is an AuthorMailboxError subclass
    assert issubclass(fx.AuthorPoolError, fx.AuthorMailboxError)
    assert issubclass(fx.AuthorPoolError, fx.AuthorError)


def test_pool_cap_rejects_overage_naming_bytes(tmp_path):
    a = Author(255, 200)
    _grid_page(a, 4, text="T" * 300)  # 4 x 300 = 1200 > 1024
    with pytest.raises(fx.AuthorPoolError) as exc:
        a.write_spec(tmp_path / "doc.json")
    msg = str(exc.value)
    assert "1200" in msg       # measured pool bytes
    assert "1024" in msg       # POOL_CAP
    assert "176" in msg        # the overage


def test_pool_cap_green_for_24_short_text_widgets(tmp_path):
    a = Author(255, 200)
    for _ in range(2):
        _grid_page(a, 12, text="row")
    a.write_spec(tmp_path / "doc.json")


# ----------------------------------------------------------------------
# 3. Visible-window law (y + h <= 200; WIN_W/WIN_H cited in the message)
# ----------------------------------------------------------------------
def test_widget_below_visible_window_rejected_at_write_spec(tmp_path):
    a = Author(255, 255)  # mailbox allows y + h up to 255 ...
    a.page("main").widget("text", "FOOTER", rect=(8, 210, 10, 1))
    with pytest.raises(AuthorMailboxError) as exc:
        a.write_spec(tmp_path / "doc.json")
    msg = str(exc.value)
    assert "WIN_H=200" in msg
    assert "WIN_W=256" in msg
    assert "pixel_page_compile.py:75" in msg


@pytest.mark.parametrize("rect,ok", [
    ((8, 188, 40, 12), True),   # y + h == 200 exactly: VISIBLE
    ((8, 199, 10, 1), True),    # y + h == 200 exactly: VISIBLE
    ((8, 195, 40, 12), False),  # y + h == 207: renders off-screen
    ((8, 210, 10, 1), False),   # y + h == 211: renders off-screen
])
def test_visible_window_boundary_law_y_plus_h_le_200(rect, ok, tmp_path):
    a = Author(255, 255)
    a.page("main").widget("text", "EDGE", rect=rect)
    if ok:
        a.write_spec(tmp_path / "doc.json")
    else:
        with pytest.raises(AuthorMailboxError):
            a.write_spec(tmp_path / "doc.json")


# ----------------------------------------------------------------------
# 4. The three authorized migrations, pinned by their exact tuples
# ----------------------------------------------------------------------
def test_rung020_migration_footer_tuple_at_255x200():
    a = Author(255, 200)
    p = a.page("MAIN")
    p.widget("tab", "MAIN", "page:main", rect=(8, 8, 24, 14))
    # was (0, 239, 255, 16) at Author(255, 255): off the visible window
    assert p.footer_band(16) == (0, 184, 255, 16)


def test_examples_doc_migration_footer_tuple_at_240x200():
    a = Author(240, 200)
    a.page("status")
    # was (0, 228, 240, 12) at Author(240, 240): off the visible window
    assert a.pages[0].footer_band(12) == (0, 188, 240, 12)


def test_examples_doc_documents_canonical_authoring_size():
    doc = (
        Path(__file__).resolve().parents[1]
        / "docs" / "AUTHOR_SDK_EXAMPLES.md"
    )
    text = doc.read_text()
    assert "Author(255, 200)" in text          # canonical size documented
    assert "WIN_H=200" in text                  # visible-window law cited
    assert "Author(240, 200)" in text           # migrated example present
    assert "Author(240, 240)" not in text       # off-window size gone


# ----------------------------------------------------------------------
# 5. compile_rts assembler resolution (release -> debug -> env override)
# ----------------------------------------------------------------------
_ASSEMBLER_STUB = textwrap.dedent(
    """\
    #!/bin/sh
    # argv: <page_glyph> <words_out> — records argv[0] into the words
    # file so tests can tell WHICH assembler binary compile_rts
    # resolved and executed.
    printf '%s' "$0" > "$2"
    """
)

_COMPILER_STUB = textwrap.dedent(
    """\
    import argparse
    from pathlib import Path

    p = argparse.ArgumentParser()
    p.add_argument("--spec")
    p.add_argument("--program")
    p.add_argument("--base-words")
    p.add_argument("--out")
    p.add_argument("--manifest")
    a = p.parse_args()
    Path(a.out).write_bytes(Path(a.base_words).read_bytes())
    Path(a.manifest).write_text("{}\\n")
    """
)


def _make_repo(tmp_path, release=False, debug=False):
    repo = tmp_path / "glyph_repo"
    (repo / "programs").mkdir(parents=True)
    (repo / "programs" / "pixel_page_compile.py").write_text(_COMPILER_STUB)
    (repo / "programs" / "pixel_page.glyph").write_text("")
    paths = {}
    target = repo / "systems" / "infinite_map_rs" / "target"
    for name, on in (("release", release), ("debug", debug)):
        if not on:
            continue
        stub = tmp_path / f"stub_{name}_assembler.sh"
        stub.write_text(_ASSEMBLER_STUB)
        stub.chmod(0o755)
        exe = target / name / "glyph_assemble_words"
        exe.parent.mkdir(parents=True)
        exe.symlink_to(stub)
        paths[name] = exe
    return repo, paths


def _spec(tmp_path):
    spec = tmp_path / "spec.json"
    spec.write_text("{}\n")
    return spec


def test_compile_rts_resolves_debug_path_assembler(tmp_path, monkeypatch):
    repo, paths = _make_repo(tmp_path, debug=True)
    monkeypatch.setenv("FLASHX_GLYPH_REPO", str(repo))
    monkeypatch.delenv("FLASHX_GLYPH_ASSEMBLER", raising=False)
    out = tmp_path / "out.rts.png"
    assert compile_rts(_spec(tmp_path), out) == str(out)
    assert out.exists() and out.stat().st_size > 0
    # the stub recorded its argv[0]: the DEBUG symlink was executed
    assert out.read_text() == str(paths["debug"])


def test_compile_rts_prefers_release_over_debug(tmp_path, monkeypatch):
    repo, paths = _make_repo(tmp_path, release=True, debug=True)
    monkeypatch.setenv("FLASHX_GLYPH_REPO", str(repo))
    monkeypatch.delenv("FLASHX_GLYPH_ASSEMBLER", raising=False)
    out = tmp_path / "out.rts.png"
    compile_rts(_spec(tmp_path), out)
    assert out.read_text() == str(paths["release"])


def test_compile_rts_honors_flashx_glyph_assembler_override(
        tmp_path, monkeypatch):
    repo, _paths = _make_repo(tmp_path)  # no target dirs at all
    override = tmp_path / "override_assembler"
    override.write_text(_ASSEMBLER_STUB)
    override.chmod(0o755)
    monkeypatch.setenv("FLASHX_GLYPH_REPO", str(repo))
    monkeypatch.setenv("FLASHX_GLYPH_ASSEMBLER", str(override))
    out = tmp_path / "out.rts.png"
    assert compile_rts(_spec(tmp_path), out) == str(out)
    assert out.read_text() == str(override)


def test_compile_rts_still_errors_when_no_assembler(tmp_path, monkeypatch):
    repo, _paths = _make_repo(tmp_path)
    monkeypatch.setenv("FLASHX_GLYPH_REPO", str(repo))
    monkeypatch.delenv("FLASHX_GLYPH_ASSEMBLER", raising=False)
    with pytest.raises(ToolchainError):
        compile_rts(_spec(tmp_path), tmp_path / "out.rts.png")
