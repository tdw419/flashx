"""flashx_author_blueprint — declarative JSON blueprint loader (rung027).

Lets AI agents and tooling author pixel_page UIs as pure declarative
JSON instead of Python code, while routing 100% of validation through
flashx_author: ONE canonical gate stack, never a second parallel
validator. This module owns NO gates of its own — it only translates
the blueprint structure into Author/Page calls and refuses structural
malformations (missing required keys, wrong container types, unknown
keys) BEFORE they reach the canonical gates, so a typo in a blueprint
key is a BlueprintError, not a silent drop.

Validation split (fail-closed both ways):

  BlueprintError (this module) — blueprint STRUCTURE: unknown top-level
  / page / widget keys, wrong container types, missing required keys,
  wrong-shape rect/color arrays.

  AuthorError family (flashx_author) — everything the SDK already
  gates: naming, mailbox, per-page geometry, page law, caps (per-page,
  doc-total 32), POOL_CAP, WIN_H visible window, MAX_CLR, dangling
  page: targets. from_blueprint() calls author.build_doc() before
  returning, so the full write-time gate stack runs even when the
  caller only builds.

Stdlib only; pure Python. Clean-room: authored from docs/ + the
committed flashx_author SDK surface only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from typing import List, Optional, Tuple

import flashx_author
from flashx_author import Author, AuthorError, WIN_H

__all__ = [
    "BlueprintError",
    "from_blueprint",
    "load_blueprint",
    "check_blueprint",
    "main",
]


class BlueprintError(AuthorError):
    """The blueprint JSON is structurally malformed (not a gate refusal):

    missing required keys, wrong container types, or unknown top-level /
    page / widget keys (fail-closed: no silent typo drops). Subclasses
    AuthorError so callers can catch the whole authoring family with one
    except clause while still being able to distinguish blueprint shape
    errors from SDK gate refusals.
    """


_TOP_LEVEL_KEYS = frozenset(
    {"width", "height", "nav_tabs", "nav_x_slots", "nav_colors", "pages"}
)
_PAGE_KEYS = frozenset({"name", "active_tab", "nav_x_slots", "widgets"})
_WIDGET_KEYS = frozenset({"type", "text", "rect", "action", "color"})
_NAV_COLOR_KEYS = frozenset({"active", "sibling"})


# ----------------------------------------------------------------------
# structural validation helpers (all raise BlueprintError)
# ----------------------------------------------------------------------
def _require_mapping(value, label):
    if not isinstance(value, dict):
        raise BlueprintError(
            f"{label} must be a JSON object, got {type(value).__name__}"
        )
    return value


def _require_int(value, label):
    if not isinstance(value, int) or isinstance(value, bool):
        raise BlueprintError(f"{label} must be an int, got {value!r}")
    return value


def _require_label(value, label):
    if not isinstance(value, str) or not value:
        raise BlueprintError(f"{label} must be a non-empty str, got {value!r}")
    return value


def _require_rect(value, label):
    if (not isinstance(value, list) or len(value) != 4
            or any(
                not isinstance(v, int) or isinstance(v, bool) for v in value
            )):
        raise BlueprintError(
            f"{label} must be an [x, y, w, h] int array of length 4, "
            f"got {value!r}"
        )
    return tuple(value)


def _require_color(value, label):
    if (not isinstance(value, list) or len(value) != 3
            or any(
                not isinstance(c, int) or isinstance(c, bool) for c in value
            )):
        raise BlueprintError(
            f"{label} must be an [r, g, b] int array of length 3, "
            f"got {value!r}"
        )
    return tuple(value)


def _validate_x_slots(value, label):
    _require_mapping(value, label)
    for key, x in value.items():
        _require_label(key, f"{label} key")
        _require_int(x, f"{label}[{key!r}]")
    return dict(value)


def _reject_unknown_keys(data, allowed, label):
    unknown = sorted(set(data) - set(allowed))
    if unknown:
        raise BlueprintError(
            f"{label}: unknown key(s) {unknown!r}; accepted keys: "
            f"{sorted(allowed)} (fail-closed: no silent typo drops)"
        )


# ----------------------------------------------------------------------
# public API
# ----------------------------------------------------------------------
def from_blueprint(data) -> Author:
    """Build a fully-gated Author from a blueprint dict.

    Every widget is placed via Author.page() / Page.nav_bar() /
    Page.widget() — never a direct Document or PlacedInstance — and
    author.build_doc() runs before returning, so the entire write-time
    gate stack (doc-total 32, POOL_CAP, WIN_H, MAX_CLR, dangling page:
    targets, ...) executes exactly once per load.
    """
    _require_mapping(data, "blueprint")
    _reject_unknown_keys(data, _TOP_LEVEL_KEYS, "blueprint")
    if "pages" not in data:
        raise BlueprintError("blueprint missing required key 'pages'")

    width = _require_int(data.get("width", 255), "'width'")
    height = _require_int(data.get("height", WIN_H), "'height'")

    nav_tabs = data.get("nav_tabs")
    if nav_tabs is not None:
        if (not isinstance(nav_tabs, list) or not nav_tabs
                or not all(
                    isinstance(t, str) and t for t in nav_tabs
                )):
            raise BlueprintError(
                "'nav_tabs' must be a non-empty list of non-empty str "
                f"labels, got {nav_tabs!r}"
            )

    nav_x_slots = data.get("nav_x_slots")
    if nav_x_slots is not None:
        nav_x_slots = _validate_x_slots(nav_x_slots, "'nav_x_slots'")

    active_color = sibling_color = None
    nav_colors = data.get("nav_colors")
    if nav_colors is not None:
        _require_mapping(nav_colors, "'nav_colors'")
        _reject_unknown_keys(nav_colors, _NAV_COLOR_KEYS, "'nav_colors'")
        if "active" in nav_colors:
            active_color = _require_color(
                nav_colors["active"], "'nav_colors.active'"
            )
        if "sibling" in nav_colors:
            sibling_color = _require_color(
                nav_colors["sibling"], "'nav_colors.sibling'"
            )

    pages = data["pages"]
    if not isinstance(pages, list) or not pages:
        raise BlueprintError(
            f"'pages' must be a non-empty list of page objects, got {pages!r}"
        )

    author = Author(width, height)
    for pi, page_data in enumerate(pages):
        _require_mapping(page_data, f"pages[{pi}]")
        _reject_unknown_keys(page_data, _PAGE_KEYS, f"pages[{pi}]")
        if "name" not in page_data:
            raise BlueprintError(f"pages[{pi}] missing required key 'name'")
        if "widgets" not in page_data:
            raise BlueprintError(
                f"pages[{pi}] missing required key 'widgets'"
            )
        name = _require_label(page_data["name"], f"pages[{pi}].name")
        widgets = page_data["widgets"]
        if not isinstance(widgets, list):
            raise BlueprintError(
                f"pages[{pi}].widgets must be a list of widget objects, "
                f"got {type(widgets).__name__}"
            )
        active_tab = page_data.get("active_tab", name)
        _require_label(active_tab, f"pages[{pi}].active_tab")
        page_x_slots = page_data.get("nav_x_slots")
        if page_x_slots is not None:
            page_x_slots = _validate_x_slots(
                page_x_slots, f"pages[{pi}].nav_x_slots"
            )

        page = author.page(name)
        if nav_tabs is not None:
            page.nav_bar(
                nav_tabs,
                active=active_tab,
                x_slots=(
                    page_x_slots
                    if page_x_slots is not None
                    else nav_x_slots
                ),
                active_color=active_color,
                sibling_color=sibling_color,
            )
        for wi, widget_data in enumerate(widgets):
            _require_mapping(widget_data, f"pages[{pi}].widgets[{wi}]")
            _reject_unknown_keys(
                widget_data, _WIDGET_KEYS, f"pages[{pi}].widgets[{wi}]"
            )
            for required in ("type", "text", "rect"):
                if required not in widget_data:
                    raise BlueprintError(
                        f"pages[{pi}].widgets[{wi}] missing required key "
                        f"{required!r}"
                    )
            rect = _require_rect(
                widget_data["rect"], f"pages[{pi}].widgets[{wi}].rect"
            )
            color = widget_data.get("color")
            if color is not None:
                color = _require_color(
                    color, f"pages[{pi}].widgets[{wi}].color"
                )
            # action=None rides flashx_author's static default; the
            # naming gate still validates whatever the JSON carried.
            page.widget(
                widget_data["type"],
                widget_data["text"],
                action=widget_data.get("action"),
                rect=rect,
                color=color,
            )

    author.build_doc()
    return author


def load_blueprint(path) -> Author:
    """Read UTF-8 JSON from path and delegate to from_blueprint()."""
    with open(str(path), "r", encoding="utf-8") as handle:
        data = json.load(handle)
    return from_blueprint(data)


def check_blueprint(path, out=None) -> Tuple[bool, str]:
    """Gate a blueprint file; mirrors flashx_author.check.

    Returns (True, "OK <pages>/<widgets>") when every gate is green —
    the emitted spec JSON is written to `out` when provided, and to a
    discarded temp file otherwise so the pinned emitter (and every
    write-time gate) always runs. Returns
    (False, "FAIL <ExcName>: <msg>") otherwise; `out` is never written
    on failure.
    """
    try:
        author = load_blueprint(path)
    except Exception as exc:
        return False, f"FAIL {type(exc).__name__}: {exc}"

    handle_fd, tmp_path = tempfile.mkstemp(
        prefix="flashx_blueprint_check_", suffix=".json"
    )
    os.close(handle_fd)
    try:
        author.write_spec(tmp_path)
        with open(tmp_path, "rb") as handle:
            spec_bytes = handle.read()
    except Exception as exc:
        return False, f"FAIL {type(exc).__name__}: {exc}"
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)

    if out is not None:
        with open(str(out), "wb") as handle:
            handle.write(spec_bytes)
    pages = len(author.pages)
    widgets = sum(len(page.widgets) for page in author.pages)
    return True, f"OK {pages}/{widgets}"


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point for `python3 -m flashx_author_blueprint`."""
    parser = argparse.ArgumentParser(
        prog="flashx_author_blueprint",
        description=(
            "flashx_author_blueprint: declarative JSON blueprint loader "
            "(rung027; gates via flashx_author)"
        ),
    )
    subparsers = parser.add_subparsers(dest="command")
    parser_check = subparsers.add_parser(
        "check", help="gate a JSON blueprint file"
    )
    parser_check.add_argument(
        "blueprint", help="path to a blueprint JSON file"
    )
    parser_check.add_argument(
        "--out", default=None,
        help="also write the emitted spec bytes to this path "
             "(never written on failure)",
    )
    args = parser.parse_args(argv)
    if args.command == "check":
        ok, message = check_blueprint(args.blueprint, out=args.out)
        print(message)
        return 0 if ok else 1
    parser.print_usage()
    return 2


if __name__ == "__main__":
    # Same delegation idiom as flashx_author: `python -m
    # flashx_author_blueprint` executes this file as __main__ — a module
    # object DISTINCT from sys.modules["flashx_author_blueprint"].
    # Delegating to the module's own main() keeps ONE Author class (and
    # ONE BlueprintError) shared with importers of the module, so
    # exception/Author class identity stays unified.
    from flashx_author_blueprint import main as _module_main

    sys.exit(_module_main())
