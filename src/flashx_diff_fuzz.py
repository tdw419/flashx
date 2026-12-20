"""rung030 — Hypothesis differential compiler fuzzer (Arc 5 / R030).

Hardening the flashx_author SDK, the JSON blueprint loader, and the
pixel_page_compile parity chain with property-based differential tests:

  1. ``valid_blueprint_strategy()`` — Hypothesis composite strategy that
     emits schema-VALID multi-page blueprints inside every hard wire cap
     (doc-total 32, 16 actions, 8 api endpoints, POOL_CAP 1024,
     clr_counts <= 8, visible window 256x200, own tab at lowest depth
     per page via nav_bar(active=own)).
  2. ``check_differential_parity(blueprint)`` — the differential oracle:
     the SAME blueprint is built twice (once through ``from_blueprint``,
     once through equivalent direct ``Author`` calls) and the two
     ``export_pixel_page_spec`` emissions must be byte-identical JSON
     with identical SHA-256. ``Author.budget()`` must match the emitted
     spec counts exactly, and the ASCII previewer must render Author and
     spec identically, deterministically, and pure-ASCII.
  3. ``compile_and_verify_separate(...)`` — the XOR-trap law
     (pixel_page_compile.py:700-704): ``--verify`` XOR ``--census`` —
     passing both flags in ONE command silently skips census. This
     harness runs TWO SEPARATE compiler invocations and raises loudly on
     either non-zero exit.

Clean-room law: pure Python + hypothesis + stdlib only; no Wine prefix,
no reference assets, no third-party binaries. hypothesis is imported
LAZILY (inside valid_blueprint_strategy / main) so the differential
oracle and the compile harness stay usable — and the test suite stays
collectable — in a stdlib-only interpreter.
"""

import argparse
import glob
import hashlib
import importlib.util
import itertools
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from flashx_author import (
    Author,
    AuthorError,
    MAX_ACTIONS,
    MAX_API_ENDPOINTS,
    MAX_CLR,
    MAX_WIDGETS_DOC_TOTAL,
    MAX_WIDGETS_PER_PAGE,
    POOL_CAP,
    WIN_H,
    WIN_W,
)
from flashx_author_blueprint import from_blueprint
from flashx_author_preview import render_spec_ascii
from flashx_ir.export_pixel_page import (
    compile_rts,
    export_pixel_page_spec,
)

_REPO_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_GLYPH_REPO = getattr(
    importlib.import_module("flashx_ir.export_pixel_page"),
    "_DEFAULT_GLYPH_REPO",
    _REPO_ROOT / "external" / "geometry_os_glyph",
)

__all__ = [
    "CompileCheckError",
    "build_author_direct",
    "check_differential_parity",
    "compile_and_verify_separate",
    "iter_valid_blueprints",
    "main",
    "materialize_case",
    "valid_blueprint_strategy",
]


class CompileCheckError(RuntimeError):
    """Raised when a separate --verify/--census compiler check fails."""


# ----------------------------------------------------------------------
# Valid-blueprint generation (shared by the Hypothesis strategy and the
# deterministic fallback sampler).
#
# Validity by CONSTRUCTION, not by filtering: every page reuses the SAME
# per-page rect pool (pairwise disjoint, inside the 256x200 window, all
# content below the NAV_BAR_* band), so
#   - per-page AABB disjointness holds,
#   - cross-page clear-rect counts are 0 (identical footprints are
#     mutual subsets; nav tabs land at identical deterministic slots),
#   - doc-total stays P*(k + P) <= 32 via k <= 32//P - P,
#   - actions <= 16 and api endpoints <= 8 by bounded pools,
#   - the active/own tab is emitted FIRST (lowest depth) by nav_bar.
# ----------------------------------------------------------------------

_PAGE_LABELS = ("alpha", "bravo", "charlie", "delta")
_WORDS = ("ALPHA", "BETA", "GRID", "PANEL", "SCAN", "TAIL", "ZONE", "FLOW")
_EP_NAMES = ("ep.alpha.scan", "ep.beta.export", "ep.ingest", "ep.logx")
_TEXT_ALPHABET = "ABCDEFGHIKLMNOPRSTUVWZ"


def _slot_rects(rng):
    """Six pairwise-disjoint content slots inside x+w<=255, y+h<=200,
    all below the nav band (NAV_BAR_Y=8, NAV_BAR_H=14 -> content y>=26)."""
    return [
        (2, 26, rng.randint(60, 250), 12),           # header band
        (2, 42, rng.randint(60, 110), rng.randint(40, 58)),
        (118, 42, rng.randint(60, 136), rng.randint(40, 58)),
        (2, 106, rng.randint(50, 120), 18),
        (2, 130, rng.randint(60, 150), 14),
        (2, 150, rng.randint(80, 200), rng.randint(20, 48)),
    ]


def _gen_blueprint(rng, n_pages=None, k=None):
    """Generate one schema-VALID blueprint dict deterministically."""
    if n_pages is None:
        n_pages = rng.randint(1, 4)
    if k is None:
        k_cap = max(2, MAX_WIDGETS_DOC_TOTAL // n_pages - n_pages)
        k = rng.randint(2, min(6, k_cap))
    labels = list(_PAGE_LABELS[:n_pages])
    rects = _slot_rects(rng)
    slots = sorted(rng.sample(range(len(rects)), k))
    n_eps = rng.randint(0, len(_EP_NAMES))
    endpoints = list(_EP_NAMES[:n_eps])

    pages = []
    for label in labels:
        widgets = []
        for slot in slots:
            x, y, w, h = rects[slot]
            text = rng.choice(_WORDS) + str(slot)
            wd = {
                "type": rng.choice(["header", "card", "text"]),
                "text": text,
                "rect": [x, y, w, h],
                "color": [rng.randint(0, 255) for _ in range(3)],
            }
            if endpoints and rng.random() < 0.2:
                wd["type"] = "button"
                wd["action"] = "api:" + rng.choice(endpoints)
            widgets.append(wd)
        pages.append(
            {
                "name": label,
                "active_tab": label.upper(),
                "widgets": widgets,
            }
        )

    blueprint = {
        "width": 255,
        "height": 200,
        "nav_tabs": [label.upper() for label in labels],
        "pages": pages,
    }
    if rng.random() < 0.5:
        blueprint["nav_colors"] = {
            "active": [rng.randint(0, 255) for _ in range(3)],
            "sibling": [rng.randint(0, 255) for _ in range(3)],
        }
    return blueprint


def iter_valid_blueprints(n, seed=0):
    """Deterministic stdlib fallback: n DISTINCT valid blueprints."""
    rng = random.Random(seed)
    seen = set()
    while len(seen) < n:
        bp = _gen_blueprint(rng)
        key = json.dumps(bp, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        yield bp


def valid_blueprint_strategy():
    """Hypothesis composite strategy over schema-valid blueprints.

    Requires hypothesis (lazy import). Real hypothesis draws choose the
    page count, content density, and generation salt; validity is then
    guaranteed by construction (never filtered, so shrinkage stays
    meaningful and no example is silently dropped).
    """
    import hypothesis  # lazy: keeps the module usable without it

    st = hypothesis.strategies

    @st.composite
    def _blueprints(draw):
        n_pages = draw(st.integers(min_value=1, max_value=4))
        k_cap = max(2, MAX_WIDGETS_DOC_TOTAL // n_pages - n_pages)
        k = draw(
            st.integers(min_value=2, max_value=min(6, k_cap))
        )
        salt = draw(st.integers(min_value=0, max_value=2**64 - 1))
        return _gen_blueprint(
            random.Random(f"{n_pages}:{k}:{salt}"), n_pages=n_pages, k=k
        )

    return _blueprints()


# ----------------------------------------------------------------------
# Differential parity oracle
# ----------------------------------------------------------------------

def build_author_direct(data):
    """Build an Author via DIRECT Author/Page calls (no from_blueprint).

    Mirrors from_blueprint's semantics call-for-call so the two builds
    exercise the same gate stack through different entry points.
    """
    author = Author(int(data.get("width", 255)), int(data.get("height", WIN_H)))
    nav_tabs = data.get("nav_tabs")
    nav_x_slots = data.get("nav_x_slots")
    nav_colors = data.get("nav_colors") or {}
    active_color = (
        tuple(nav_colors["active"]) if "active" in nav_colors else None
    )
    sibling_color = (
        tuple(nav_colors["sibling"]) if "sibling" in nav_colors else None
    )
    for pdata in data["pages"]:
        page = author.page(pdata["name"])
        if nav_tabs is not None:
            page.nav_bar(
                nav_tabs,
                active=pdata.get("active_tab", pdata["name"]),
                x_slots=(
                    pdata.get("nav_x_slots")
                    if pdata.get("nav_x_slots") is not None
                    else nav_x_slots
                ),
                active_color=active_color,
                sibling_color=sibling_color,
            )
        for wd in pdata["widgets"]:
            color = wd.get("color")
            page.widget(
                wd["type"],
                wd["text"],
                action=wd.get("action"),
                rect=tuple(wd["rect"]),
                color=tuple(color) if color is not None else None,
            )
    author.build_doc()
    return author


def _spec_text(spec):
    return json.dumps(spec, sort_keys=True, indent=2, allow_nan=False) + "\n"


def check_differential_parity(blueprint):
    """Differential oracle over one valid blueprint.

    Raises AssertionError (or the SDK's own AuthorError family) on ANY
    parity violation; returns a structured summary dict on success.
    """
    author_bp = from_blueprint(blueprint)
    author_direct = build_author_direct(blueprint)

    spec_bp = export_pixel_page_spec(author_bp.build_doc())
    spec_direct = export_pixel_page_spec(author_direct.build_doc())

    text_bp = _spec_text(spec_bp)
    text_direct = _spec_text(spec_direct)
    assert text_bp == text_direct, (
        "differential mismatch: from_blueprint and direct-Author "
        "emissions differ (byte-identical JSON law)"
    )
    sha_bp = hashlib.sha256(text_bp.encode("utf-8")).hexdigest()
    sha_direct = hashlib.sha256(text_direct.encode("utf-8")).hexdigest()
    assert sha_bp == sha_direct, "SHA-256 differential mismatch"

    spec = spec_bp
    pages = spec["pages"]
    n_pages = len(pages)
    n_widgets = sum(len(p["widgets"]) for p in pages)

    budget = author_direct.budget()
    assert budget["pages"] == n_pages, (
        f"budget pages {budget['pages']} != emitted {n_pages}"
    )
    assert budget["widgets"]["used"] == n_widgets, (
        f"budget widgets {budget['widgets']['used']} != emitted {n_widgets}"
    )
    assert n_widgets <= MAX_WIDGETS_DOC_TOTAL, "doc-total cap violated"
    for p in pages:
        assert len(p["widgets"]) <= MAX_WIDGETS_PER_PAGE, "per-page cap"

    actions = spec["actions"]
    apis = [a for a in actions if a.startswith("api:")]
    assert budget["actions"]["used"] == len(actions), "action count mismatch"
    assert len(actions) <= MAX_ACTIONS, "MAX_ACTIONS violated"
    assert budget["api_endpoints"]["used"] == len(set(apis)), (
        "api endpoint count mismatch"
    )
    assert len(set(apis)) <= MAX_API_ENDPOINTS, "MAX_API_ENDPOINTS violated"

    pool_from_spec = (
        sum(len(w["text"].encode("ascii")) for p in pages for w in p["widgets"])
        + sum(len(a[len("api:"):].encode("ascii")) for a in set(apis))
    )
    assert budget["pool_bytes"]["used"] == pool_from_spec, (
        f"pool bytes {budget['pool_bytes']['used']} != spec-derived "
        f"{pool_from_spec}"
    )
    assert pool_from_spec <= POOL_CAP, "POOL_CAP violated"

    for p in pages:
        for w in p["widgets"]:
            assert w["x"] + w["w"] <= WIN_W and w["y"] + w["h"] <= WIN_H, (
                f"visible-window law violated by {w}"
            )

    clr = budget["clear_rects_per_page"]
    assert clr == author_bp.clear_rect_counts(), "clr count mismatch"
    assert all(c <= MAX_CLR for c in clr), "MAX_CLR violated"

    rendered_author = render_spec_ascii(author_direct)
    rendered_spec = render_spec_ascii(spec)
    assert rendered_author == rendered_spec, (
        "render_spec_ascii(author) != render_spec_ascii(spec)"
    )
    assert render_spec_ascii(author_direct) == rendered_author, (
        "render_spec_ascii(author) not deterministic"
    )
    assert render_spec_ascii(spec) == rendered_spec, (
        "render_spec_ascii(spec) not deterministic"
    )
    assert rendered_author.isascii(), "rendered preview is not pure ASCII"

    return {
        "spec_sha256": sha_bp,
        "n_pages": n_pages,
        "n_widgets": n_widgets,
        "n_actions": len(actions),
        "n_apis": len(set(apis)),
        "pool_bytes": pool_from_spec,
        "clr_counts": clr,
    }


# ----------------------------------------------------------------------
# Separate --verify / --census compile harness (XOR trap law)
# ----------------------------------------------------------------------

def compile_and_verify_separate(
    spec_path, out_dir, *, glyph_repo=None, runner=subprocess.run
):
    """compile_rts, then TWO SEPARATE compiler checks: --verify, then --census.

    pixel_page_compile.py:700-704 dispatches --verify XOR --census —
    both flags in ONE argv silently skips census. This harness never
    combines them: subprocess call 1 carries --verify (no --census),
    call 2 carries --census (no --verify). Either non-zero exit raises
    CompileCheckError loudly.
    """
    spec_path = Path(spec_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_png = out_dir / (spec_path.stem + ".rts.png")

    prev_env = os.environ.get("FLASHX_GLYPH_REPO")
    if glyph_repo is not None:
        os.environ["FLASHX_GLYPH_REPO"] = str(glyph_repo)
    try:
        compiled = compile_rts(spec_path, out_png)
    finally:
        if glyph_repo is not None:
            if prev_env is None:
                os.environ.pop("FLASHX_GLYPH_REPO", None)
            else:
                os.environ["FLASHX_GLYPH_REPO"] = prev_env

    repo = Path(glyph_repo) if glyph_repo is not None else Path(
        os.environ.get("FLASHX_GLYPH_REPO", str(_DEFAULT_GLYPH_REPO))
    )
    compiler = repo / "programs" / "pixel_page_compile.py"

    verify_argv = [sys.executable, str(compiler), "--spec", str(spec_path), "--verify"]
    census_argv = [sys.executable, str(compiler), "--spec", str(spec_path), "--census"]
    # hard internal assertion of the XOR law before any exec
    assert "--census" not in verify_argv and "--verify" not in census_argv

    r1 = runner(verify_argv, capture_output=True, text=True)
    if getattr(r1, "returncode", 1) != 0:
        raise CompileCheckError(
            f"--verify check FAILED rc={getattr(r1, 'returncode', '?')}: "
            f"{getattr(r1, 'stderr', '')}"
        )
    r2 = runner(census_argv, capture_output=True, text=True)
    if getattr(r2, "returncode", 1) != 0:
        raise CompileCheckError(
            f"--census check FAILED rc={getattr(r2, 'returncode', '?')} "
            f"(--verify was clean rc=0; census skipped silently in a "
            f"combined argv would have MISSED this): "
            f"{getattr(r2, 'stderr', '')}"
        )
    return {
        "spec": str(spec_path),
        "out_png": str(compiled),
        "verify_argv": verify_argv,
        "census_argv": census_argv,
        "verify_returncode": r1.returncode,
        "census_returncode": r2.returncode,
    }


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------

def materialize_case(case_dir, blueprint):
    """Write one fuzz case (blueprint.json + spec.json) into case_dir."""
    case_dir = Path(case_dir)
    case_dir.mkdir(parents=True, exist_ok=True)
    bp_path = case_dir / "blueprint.json"
    bp_path.write_text(
        json.dumps(blueprint, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    author = from_blueprint(blueprint)
    spec = export_pixel_page_spec(author.build_doc())
    spec_path = case_dir / "spec.json"
    spec_path.write_text(_spec_text(spec), encoding="utf-8")
    return bp_path, spec_path


def _hypothesis_available():
    return importlib.util.find_spec("hypothesis") is not None


def _run_hypothesis_cases(examples, cases_dir, seed):
    import hypothesis  # lazy

    from hypothesis import given, seed as hyp_seed, settings, HealthCheck

    counter = itertools.count()

    def _case(bp):
        i = next(counter)
        materialize_case(cases_dir / f"case_{i:04d}", bp)
        check_differential_parity(bp)  # hypothesis requires None return

    runner_fn = given(valid_blueprint_strategy())(_case)
    runner_fn = settings(
        max_examples=examples,
        database=None,
        deadline=None,
        suppress_health_check=list(HealthCheck),
    )(runner_fn)
    runner_fn = hyp_seed(seed)(runner_fn)
    runner_fn()


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="flashx_diff_fuzz",
        description=(
            "Hypothesis differential compiler fuzzer (rung030): parity "
            "oracle over valid blueprints + separate --verify/--census "
            "compile harness."
        ),
    )
    parser.add_argument("--examples", type=int, default=50,
                        help="number of fuzz cases (default 50)")
    parser.add_argument("--seed", type=int, default=0,
                        help="deterministic seed (default 0)")
    parser.add_argument("--compile-verify", action="store_true",
                        help="also run live separate --verify + --census "
                             "compiler checks on the last spec")
    args = parser.parse_args(argv)
    examples = max(1, args.examples)
    failures = 0
    backend = "deterministic"

    with tempfile.TemporaryDirectory(prefix="flashx_fuzz_") as scratch:
        scratch_root = Path(scratch)
        cases_dir = scratch_root / "cases"
        try:
            if _hypothesis_available():
                backend = "hypothesis"
                _run_hypothesis_cases(examples, cases_dir, args.seed)
            else:
                for i, bp in enumerate(
                    iter_valid_blueprints(examples, seed=args.seed)
                ):
                    materialize_case(cases_dir / f"case_{i:04d}", bp)
                    check_differential_parity(bp)
        except Exception as exc:  # counterexample or oracle failure
            print(f"FUZZ COUNTEREXAMPLE: {type(exc).__name__}: {exc}",
                  file=sys.stderr)
            failures += 1

        if args.compile_verify:
            specs = sorted(cases_dir.glob("case_*/spec.json"))
            if specs:
                try:
                    result = compile_and_verify_separate(
                        specs[-1], scratch_root / "rts", runner=subprocess.run
                    )
                except Exception as exc:
                    print(f"COMPILE-VERIFY LEG FAILED: {exc}", file=sys.stderr)
                    failures += 1
                else:
                    print(json.dumps(
                        {"compile_verify": {
                            "out_png": result["out_png"],
                            "verify_returncode": result["verify_returncode"],
                            "census_returncode": result["census_returncode"],
                        }}, sort_keys=True))

    leftovers = sorted(glob.glob(os.path.join(tempfile.gettempdir(),
                                              "flashx_fuzz_*")))
    print(json.dumps(
        {
            "backend": backend,
            "examples": examples,
            "seed": args.seed,
            "failures": failures,
            "leftover_scratch_dirs": len(leftovers),
        },
        sort_keys=True,
    ))
    return 0 if failures == 0 else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
