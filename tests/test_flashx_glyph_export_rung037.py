"""rung037 — flashx -> .glyph BTAB/UI-table exporter.

RED-first gate for the exporter module (src/flashx_glyph_export.py).
Lane rule [10]: when the module is absent this file must FAIL with an
explicit assertion (pytest rc=1), never a bare collection error (rc=2).

Packing law (pinned, from the rung037 ticket's measured ground truth —
pixel_calc.glyph's "button table BTAB 4656 (18 entries x 5 bytes)"):
  - one entry = 5 contiguous bytes: x, y, w, h, btn_id (one byte each)
  - the whole table's byte stream is chunked little-endian, 4 bytes
    per .data word; a partial final word is zero-padded
  - .equ BTAB declares the byte-address base (default 4656),
    .equ BTAB_ENTRIES the entry count
  - btn_id is assigned in placement order over the page's INTERACTIVE
    widgets (tab/btn: action is not None); static widgets are excluded
"""

import importlib.util
import os
import sys

import pytest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_HAS_EXPORTER = importlib.util.find_spec("flashx_glyph_export") is not None

# --- hand-computed golden fixture (derived from the packing law, not
# from the implementation): 4 interactive widgets in placement order
#   e0 tab START rect=(4,4,40,18)   e1 btn ADD rect=(50,4,30,18)
#   e2 tab CLR  rect=(4,26,40,18)   e3 btn EQ  rect=(50,26,30,18)
# byte stream = [4,4,40,18,0, 50,4,30,18,1, 4,26,40,18,2, 50,26,30,18,3]
# words (LE, 4 bytes/word, final word zero-padded) emitted as
# .glyph b0, b1, b2, b3 directives (glyph_assemble_words syntax,
# verified live rc=0, bit-identical LE32 — rung037 review fix):
GOLDEN_WORDS = [
    ".glyph 4, 4, 40, 18",
    ".glyph 0, 50, 4, 30",
    ".glyph 18, 1, 4, 26",
    ".glyph 40, 18, 2, 50",
    ".glyph 26, 30, 18, 3",
]
GOLDEN_CONTRACT_NAMES = [
    "tab__START__page_main",
    "btn__ADD__api_calc.add",
    "tab__CLR__page_main",
    "btn__EQ__api_calc.eq",
]

GOOD_APP = '''\
from flashx_author import Author


def build():
    author = Author(255, 200)
    page = author.page("main")
    page.widget("tab", "START", action="page:main", rect=(4, 4, 40, 18))
    page.widget("btn", "ADD", action="api:calc.add", rect=(50, 4, 30, 18))
    page.widget("txt", "HDR", rect=(100, 4, 60, 18))
    page.widget("tab", "CLR", action="page:main", rect=(4, 26, 40, 18))
    page.widget("btn", "EQ", action="api:calc.eq", rect=(50, 26, 30, 18))
    return author
'''

OVERLAP_APP = '''\
from flashx_author import Author


def build():
    author = Author(255, 200)
    page = author.page("main")
    page.widget("tab", "A", action="page:main", rect=(4, 4, 40, 18))
    page.widget("btn", "B", action="api:calc.add", rect=(4, 4, 40, 18))
    return author
'''

TWO_PAGE_APP = '''\
from flashx_author import Author


def build():
    author = Author(255, 200)
    main = author.page("main")
    main.widget("tab", "START", action="page:main", rect=(4, 4, 40, 18))
    alt = author.page("alt")
    alt.widget("btn", "BACK", action="page:main", rect=(4, 4, 40, 18))
    alt.widget("btn", "RUN", action="api:alt.run", rect=(50, 4, 30, 18))
    return author
'''


def _write(path, text):
    with open(path, "w", encoding="ascii") as handle:
        handle.write(text)
    return str(path)


def _run_export(tmp_path, app_text, *extra_args):
    app = _write(os.path.join(str(tmp_path), "app.py"), app_text)
    out = os.path.join(str(tmp_path), "glyph_ui.inc")
    import flashx_glyph_export
    rc = flashx_glyph_export.main([app, "--out", out, *extra_args])
    return rc, out


@pytest.mark.skipif(not _HAS_EXPORTER, reason="rung037 RED leg")
class TestExporter:
    def test_one_page_four_widgets_btab_golden(self, tmp_path):
        """4-widget one-page app exports the hand-computed byte-packed
        BTAB: exact .equ block, exact LE word literals, exact entry
        comments, static widget excluded."""
        rc, out = _run_export(tmp_path, GOOD_APP)
        assert rc == 0
        with open(out, "r", encoding="ascii") as handle:
            text = handle.read()
        assert ".equ BTAB 4656" in text
        assert ".equ BTAB_ENTRIES 4" in text
        for word in GOLDEN_WORDS:
            assert word in text, word
        for contract in GOLDEN_CONTRACT_NAMES:
            assert contract in text, contract
        # static (non-interactive) widgets never reach the BTAB
        assert "txt__HDR" not in text
        # contiguous packing: 5 bytes/entry x 4 entries = 20 bytes
        # = exactly 5 whole .glyph words (no stray 6th word)
        assert sum(1 for l in text.splitlines()
                   if l.startswith(".glyph ")) == 5
        # glyph syntax law (rung037 review fix): no ';' comments, no
        # comma in .equ, no .data hex literals
        assert ";" not in text
        assert ".data " not in text
        assert ".equ BTAB," not in text

    def test_failing_check_refuses_export(self, tmp_path):
        """A doc the gate stack refuses -> exit 1, NO output file."""
        rc, out = _run_export(tmp_path, OVERLAP_APP)
        assert rc == 1
        assert not os.path.exists(out), (
            "exporter emitted output from a failing check()"
        )

    def test_btn_id_placement_order_and_contract_comments(self, tmp_path):
        rc, out = _run_export(tmp_path, GOOD_APP)
        assert rc == 0
        with open(out, "r", encoding="ascii") as handle:
            text = handle.read()
        entries = [line for line in text.splitlines()
                   if line.startswith("// entry ")]
        assert len(entries) == 4
        ids = []
        for index, (line, contract) in enumerate(
                zip(entries, GOLDEN_CONTRACT_NAMES)):
            assert contract in line, (index, line)
            ids.append(int(line.rsplit("btn_id=", 1)[1]))
        # placement order: 4 DISTINCT btn_ids, strictly increasing from 0
        assert ids == [0, 1, 2, 3]
        assert len(set(ids)) == 4

    def test_btab_base_changes_addresses_not_entry_bytes(self, tmp_path):
        rc_base, out_base = _run_export(tmp_path, GOOD_APP)
        assert rc_base == 0
        rc_alt, out_alt = _run_export(
            tmp_path, GOOD_APP, "--btab-base", "8192")
        assert rc_alt == 0
        with open(out_base) as h1, open(out_alt) as h2:
            base_text, alt_text = h1.read(), h2.read()
        assert ".equ BTAB 8192" in alt_text
        base_words = [l for l in base_text.splitlines()
                      if l.startswith(".glyph ")]
        alt_words = [l for l in alt_text.splitlines()
                     if l.startswith(".glyph ")]
        assert base_words == alt_words == GOLDEN_WORDS

    def test_page_flag_selects_one_page(self, tmp_path):
        rc, out = _run_export(tmp_path, TWO_PAGE_APP, "--page", "alt")
        assert rc == 0
        with open(out) as handle:
            text = handle.read()
        assert "btn__BACK__page_main" in text
        assert "btn__RUN__api_alt.run" in text
        assert "tab__START__page_main" not in text
        assert ".equ BTAB_ENTRIES 2" in text

    def test_unknown_page_refused(self, tmp_path):
        rc, out = _run_export(tmp_path, TWO_PAGE_APP, "--page", "nope")
        assert rc == 1
        assert not os.path.exists(out)


def test_red_leg_module_absent():
    """Lane rule [10]: the RED leg must be a REAL failure (rc=1) while
    the module is absent — never a collection error (rc=2)."""
    if not _HAS_EXPORTER:
        pytest.fail(
            "rung037 RED: src/flashx_glyph_export.py does not exist yet"
        )
