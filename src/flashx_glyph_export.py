"""flashx_glyph_export -- flashx Author -> .glyph BTAB include (rung037).

Export ONE page's interactive widgets (tab/btn: action is not None) as
a .glyph include fragment: an .equ address block plus byte-PACKED BTAB
data words, drop-in compatible with the native .glyph address scheme
(pixel_calc.glyph's "button table BTAB 4656 (18 entries x 5 bytes:
x, y, w, h, btn_id)").

Packing law (pinned by tests/test_flashx_glyph_export_rung037.py):
  - one entry = 5 contiguous bytes: x, y, w, h, btn_id (one byte each)
  - the whole table's byte stream is chunked little-endian, 4 bytes per
    .data word (rung247-era law); a partial final word is zero-padded
  - btn_id is assigned in placement order over the page's interactive
    widgets; static widgets (action=None) never reach the table
  - every entry comment carries the widget's generated contract name
    (prefix__TEXT__action) so the .glyph author wires actions without
    re-deriving names

Gate-first: `python3 -m flashx_glyph_export <app.py> --out glyph_ui.inc`
runs the SAME check() gate stack as flashx_author; a failing doc exits
1 and NO output file is ever written (fail-closed, additive -- the
.rts.png path and flashx_author emission are untouched).

Multi-page: --page NAME exports exactly one page; without it every
page gets an independent per-page section (native .glyph apps own
their pages; cross-page clear-rect constraints do not apply here).
"""

import argparse
import importlib.util
import os
import sys
from typing import List, Optional, Sequence, Tuple

from flashx_author import Author, check as author_check

DEFAULT_BTAB_BASE = 4656  # pixel_calc.glyph's existing BTAB layout
BYTES_PER_WORD = 4        # rung247-era packing law: LE, 4 bytes/word
BYTES_PER_ENTRY = 5       # x, y, w, h, btn_id

# The interactive surface per the SDK naming contract
# (flashx_author: tab/btn REQUIRE an explicit action; every other
# widget type is static -- its emitter auto-filled page:<own page>
# action is naming boilerplate, not a hit-test target).
INTERACTIVE_PREFIXES = ("tab", "btn")


def _load_author(script_path: str) -> Author:
    """Re-load a script that already PASSED check() and return its Author.

    check() gates the document (full write_spec() leg); this second,
    pure read of the same build() only extracts the widget model.
    """
    script_spec = importlib.util.spec_from_file_location(
        "_flashx_glyph_export_script", script_path
    )
    if script_spec is None or script_spec.loader is None:
        raise ValueError(f"cannot load script {script_path!r}")
    module = importlib.util.module_from_spec(script_spec)
    script_spec.loader.exec_module(module)
    build = getattr(module, "build", None)
    if not callable(build):
        raise ValueError("script must define a module-level build()")
    author = build()
    if not isinstance(author, Author):
        raise ValueError("build() did not return an Author")
    return author


def _interactive_widgets(page) -> List:
    """The page's interactive widgets in placement order (rung037:
    tab/btn ARE the interactive surface per the SDK naming contract;
    every other widget type is static and never reaches the hit-test
    table -- even though the emitter auto-fills static widgets'
    action with page:<own page>, the auto-fill is naming boilerplate,
    not interactivity)."""
    return [w for w in page.widgets if w.prefix in INTERACTIVE_PREFIXES]


def _pack_btab_chunks(entries: Sequence[Tuple[int, int, int, int, int]]
                      ) -> List[List[int]]:
    """Pack entry byte stream [x, y, w, h, btn_id] contiguously, chunked
    into BYTES_PER_WORD groups, final chunk zero-padded. The chunk
    lists are the ground truth; words derive from them (LE)."""
    stream: List[int] = []
    for x, y, w, h, btn_id in entries:
        stream.extend((x, y, w, h, btn_id))
    chunks: List[List[int]] = []
    for index in range(0, len(stream), BYTES_PER_WORD):
        chunk = stream[index:index + BYTES_PER_WORD]
        while len(chunk) < BYTES_PER_WORD:
            chunk.append(0)
        chunks.append(chunk)
    return chunks


def _pack_btab_words(entries) -> List[int]:
    chunks = _pack_btab_chunks(entries)
    return [
        c[0] | (c[1] << 8) | (c[2] << 16) | (c[3] << 24) for c in chunks
    ]


def export_page_section(page, btab_base: int) -> Optional[str]:
    """Emit one page's BTAB section, or None when the page has no
    interactive widgets. Addresses derive from btab_base; entry bytes
    never depend on it."""
    widgets = _interactive_widgets(page)
    if not widgets:
        return None
    entries = []
    for btn_id, widget in enumerate(widgets):
        x, y, w, h = widget.rect
        entries.append((x, y, w, h, btn_id))
    chunks = _pack_btab_chunks(entries)
    lines = [
        f"// === page: {page.name} ===",
        f".equ BTAB {btab_base}",
        f".equ BTAB_ENTRIES {len(entries)}",
    ]
    for btn_id, (widget, entry) in enumerate(zip(widgets, entries)):
        x, y, w, h, _ = entry
        lines.append(
            f"// entry {btn_id}: {widget.name}"
            f"  rect=({x}, {y}, {w}, {h})  btn_id={btn_id}"
        )
    # glyph syntax (verified live against glyph_assemble_words,
    # rc=0, bit-identical LE32): .glyph b0, b1, b2, b3 emits one LE
    # word; .equ takes NO comma; comments are // (not ;)
    for chunk in chunks:
        lines.append(".glyph " + ", ".join(str(b) for b in chunk))
    return "\n".join(lines) + "\n"


def export_glyph_ui(script_path: str, page: Optional[str] = None,
                    btab_base: int = DEFAULT_BTAB_BASE) -> str:
    """Gate the script with the SAME check() stack, then return the
    .glyph include fragment. Raises ValueError on a failing check, an
    unknown --page, or a selected page with no interactive widgets."""
    ok, message = author_check(script_path)
    if not ok:
        raise ValueError(f"check() refused the document: {message}")
    author = _load_author(script_path)
    pages = list(author.pages)
    if page is not None:
        pages = [p for p in pages if p.name == page]
        if not pages:
            raise ValueError(f"unknown page {page!r}")
    sections = []
    for candidate in pages:
        section = export_page_section(candidate, btab_base)
        if section is None:
            if page is not None:
                raise ValueError(
                    f"page {candidate.name!r} has no interactive widgets"
                )
            continue
        sections.append(section)
    header = (
        "// glyph_ui.inc -- generated by flashx_glyph_export (rung037)\n"
        f"// source: {os.path.basename(script_path)}  "
        f"packing: contiguous [x, y, w, h, btn_id] bytes/entry, "
        f"LE {BYTES_PER_WORD} bytes per .glyph word "
        "(pixel_calc BTAB law)\n"
    )
    return header + "\n".join(sections)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Entry point for `python3 -m flashx_glyph_export`; returns the
    exit code. Fail-closed: a refused document never writes --out."""
    parser = argparse.ArgumentParser(
        prog="flashx_glyph_export",
        description=(
            "export a flashx Author page's interactive widgets as a "
            ".glyph BTAB include fragment (rung037)"
        ),
    )
    parser.add_argument("script", help="path to an authoring script")
    parser.add_argument(
        "--out", required=True,
        help="path of the .glyph include fragment to write "
             "(fail-closed: never a partial output)",
    )
    parser.add_argument(
        "--page", default=None,
        help="export exactly this page (default: one independent "
             "section per page with interactive widgets)",
    )
    parser.add_argument(
        "--btab-base", type=int, default=DEFAULT_BTAB_BASE,
        help=".equ BTAB byte-address base "
             f"(default {DEFAULT_BTAB_BASE}, pixel_calc's layout)",
    )
    args = parser.parse_args(argv)
    try:
        text = export_glyph_ui(
            args.script, page=args.page, btab_base=args.btab_base
        )
    except ValueError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    with open(args.out, "w", encoding="ascii") as handle:
        handle.write(text)
    print(f"OK wrote {args.out}")
    return 0


if __name__ == "__main__":  # pragma: no cover - module entry
    sys.exit(main())
