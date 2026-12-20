"""flashx_author_preview — deterministic ASCII visual layout previewer (rung029).

Gives humans and AI agents an instant, deterministic terminal preview of
every page's (256, 200) widget layout BEFORE compiling or booting a
.rts.png. Overlaps, crowding, off-balance margins and tab slot
positions become visible in plain text.

Laws (rung029 ticket):
  - Read-only visualizer: never mutates the Author/Document and never
    bypasses any flashx_author gate. Author inputs render through
    build_doc() (full gate stack); .py script inputs go through the
    flashx_author check engine (gated temp emission) — never a direct
    build-and-trust path.
  - Pure stdlib; zero terminal/ANSI dependencies; 100% deterministic
    ASCII output; trailing newline.
  - Clean-room: behavior derived from docs/UI_SPEC.md +
    docs/CHARTER.md only.

CLI:
    python3 -m flashx_author_preview <script.py|blueprint.json|spec.json>
        [--cols 64] [--rows 25]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from typing import List, Optional

from flashx_ir.export_pixel_page import export_pixel_page_spec

__all__ = [
    "TYPE_BADGE",
    "render_page_ascii",
    "render_spec_ascii",
    "main",
]

TYPE_BADGE = {
    "tab": "T",
    "button": "B",
    "header": "H",
    "card": "C",
    "text": "t",
}

_DEFAULT_WIN_W = 256
_DEFAULT_WIN_H = 200


# ----------------------------------------------------------------------
# Grid mapping (pure, deterministic)
# ----------------------------------------------------------------------
def _clamp(value: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, value))


def _place_text(grid: List[List[str]], row: int, col: int, text: str) -> None:
    for i, ch in enumerate(text):
        grid[row][col + i] = ch


def _draw_widget(grid: List[List[str]], widget: dict, cols: int, rows: int,
                 win_w: int, win_h: int) -> None:
    """Map one widget rect into the cols x rows grid (last writer wins)."""
    badge = TYPE_BADGE.get(str(widget.get("type", "")), "?")
    text = str(widget.get("text", ""))
    try:
        x = int(widget.get("x", 0))
        y = int(widget.get("y", 0))
        w = int(widget.get("w", 0))
        h = int(widget.get("h", 0))
    except (TypeError, ValueError):
        return
    if w <= 0 or h <= 0:
        return

    x0 = _clamp(x * cols // win_w, 0, cols - 1)
    y0 = _clamp(y * rows // win_h, 0, rows - 1)
    x1 = _clamp((x + w) * cols // win_w - 1, 0, cols - 1)
    y1 = _clamp((y + h) * rows // win_h - 1, 0, rows - 1)
    if x1 < x0:
        x1 = x0
    if y1 < y0:
        y1 = y0
    bw = x1 - x0 + 1
    bh = y1 - y0 + 1

    if bw >= 3 and bh >= 3:
        # bordered box: + - | frame with the label inside
        for cx in range(x0, x1 + 1):
            grid[y0][cx] = "-"
            grid[y1][cx] = "-"
        for cy in range(y0, y1 + 1):
            grid[cy][x0] = "|"
            grid[cy][x1] = "|"
        grid[y0][x0] = "+"
        grid[y0][x1] = "+"
        grid[y1][x0] = "+"
        grid[y1][x1] = "+"
        # interior starts at (y0+1, x0+2) and must stop BEFORE x1 so the
        # right border '|' survives (relay nit: labels spilled onto it)
        avail = x1 - (x0 + 2)
        label = f"[{badge}] {text}"[:max(0, avail)].rstrip()
        if len(label) >= 3:
            _place_text(grid, y0 + 1, x0 + 2, label)
        elif avail >= 1:
            grid[y0 + 1][x0 + 2] = badge
    else:
        # minimal bounded label: box maps to < 3 rows/cols
        row = y0
        if bw >= 6:
            label = f"[{badge}] {text}"[:bw].rstrip()
            if label:
                _place_text(grid, row, x0, label)
        elif bw >= 1:
            grid[row][x0] = badge


# ----------------------------------------------------------------------
# Public rendering API
# ----------------------------------------------------------------------
def render_page_ascii(page: dict, cols: int = 64, rows: int = 25,
                      win_w: int = _DEFAULT_WIN_W,
                      win_h: int = _DEFAULT_WIN_H) -> str:
    """Render one page dict as a deterministic ASCII canvas block.

    Validates cols >= 16, rows >= 8, win_w > 0, win_h > 0 (ValueError
    otherwise). Output: header line, outer border (cols + 2 wide),
    rows canvas lines, trailing newline. Pure ASCII, no ANSI codes.
    """
    for label, value, minimum in (
        ("cols", cols, 16),
        ("rows", rows, 8),
    ):
        if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
            raise ValueError(
                f"invalid preview dimensions: {label}={value!r} "
                f"(must be an int >= {minimum})"
            )
    for label, value in (("win_w", win_w), ("win_h", win_h)):
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError(
                f"invalid preview dimensions: {label}={value!r} (must be an int > 0)"
            )

    if isinstance(page, dict):
        name = str(page.get("name", "?"))
        widgets = list(page.get("widgets") or [])
    else:
        name = "?"
        widgets = []

    grid = [[" "] * cols for _ in range(rows)]
    for widget in widgets:
        if isinstance(widget, dict):
            _draw_widget(grid, widget, cols, rows, win_w, win_h)

    top = "+" + "-" * cols + "+"
    lines = [f"=== page: {name} ({len(widgets)} widgets) ===", top]
    for row_cells in grid:
        lines.append("|" + "".join(row_cells) + "|")
    lines.append(top)
    return "\n".join(lines) + "\n"


def _is_emitted_spec(data: object) -> bool:
    if not isinstance(data, dict):
        return False
    pages = data.get("pages")
    if not isinstance(pages, list) or not pages:
        return False
    return all(
        isinstance(p, dict)
        and isinstance(p.get("widgets"), list)
        and "skipped" in p
        for p in pages
    )


def _spec_from_source(source) -> "tuple[dict, int, int]":
    """Accept an emitted spec dict OR a gated Author; never mutate either."""
    if isinstance(source, dict):
        if not _is_emitted_spec(source):
            raise ValueError(
                "spec dict must contain a non-empty 'pages' list whose pages "
                "have 'widgets' and 'skipped'"
            )
        return source, _DEFAULT_WIN_W, _DEFAULT_WIN_H
    # Author-shaped source: render through the ONE canonical gate stack.
    doc = source.build_doc()  # runs every gate; returns the live Document
    spec = export_pixel_page_spec(doc)
    return spec, int(getattr(source, "w", _DEFAULT_WIN_W)), int(
        getattr(source, "h", _DEFAULT_WIN_H)
    )


def render_spec_ascii(source, cols: int = 64, rows: int = 25) -> str:
    """Render every page of an Author or emitted spec dict, blank-line
    separated. Read-only; deterministic; trailing newline."""
    spec, win_w, win_h = _spec_from_source(source)
    pages = [p for p in spec["pages"] if isinstance(p, dict)]
    blocks = [
        render_page_ascii(p, cols=cols, rows=rows, win_w=win_w, win_h=win_h)
        for p in pages
    ]
    return "\n".join(blocks)


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------
def _load_input(path: str):
    """Load the render source for the CLI. .py inputs are GATED through
    the flashx_author check engine; emitted-spec JSON renders directly;
    other JSON loads via flashx_author_blueprint (gate stack)."""
    if path.endswith(".py"):
        import flashx_author

        fd, tmp_path = tempfile.mkstemp(
            prefix="flashx_preview_", suffix=".json"
        )
        os.close(fd)
        try:
            ok, message = flashx_author.check(path, out=tmp_path)
            if not ok:
                raise RuntimeError(message)
            with open(tmp_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if _is_emitted_spec(data):
        return data
    import flashx_author_blueprint

    return flashx_author_blueprint.load_blueprint(path)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="flashx_author_preview",
        description=(
            "Deterministic ASCII preview of pixel_page widget layouts "
            "(read-only; gates .py and blueprint inputs via flashx_author)."
        ),
    )
    parser.add_argument(
        "input", help="authoring script (.py), blueprint JSON, or emitted spec JSON"
    )
    parser.add_argument("--cols", type=int, default=64)
    parser.add_argument("--rows", type=int, default=25)
    args = parser.parse_args(
        list(sys.argv[1:] if argv is None else argv)
    )
    try:
        source = _load_input(args.input)
        sys.stdout.write(render_spec_ascii(source, cols=args.cols, rows=args.rows))
        return 0
    except Exception as exc:
        print(
            f"FAIL flashx_author_preview: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
