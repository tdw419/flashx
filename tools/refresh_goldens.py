#!/usr/bin/env python3
"""Regenerate flashx golden masters from real implementation bytes.

Implements the GOLDEN-MASTER LAW mechanically: masters are refreshed against
real post-implementation bytes (docs/E2E_FIXTURE.md recipe), never
hand-invented. The builder (or auto_salvage) runs this after implementing,
then runs the suite.

Refreshes:
  tests/test_e2e_golden.py     _GOLDEN_SURFACE_SHA
  tests/test_shell_surface.py  segment constants (_CHROME_HEAD, _TIMELINE_*,
      _CHROME_MID, _*_BUNDLE_ESCAPED, _TAIL_*) by re-cutting the new
      surface_html output at the old segment joints.

Refuses loudly (no partial writes) when a joint marker cannot be found in
the new bytes — the boundary itself moved and the master needs a
human-guided refresh. Also refuses when the old segments don't reproduce
the landed HEAD surface bytes (provenance sanity).
"""
import ast
import json
import os
import hashlib
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests"))

SEGMENTS_EMPTY = ["_CHROME_HEAD", "_TIMELINE_EMPTY", "_CHROME_MID",
                  "_EMPTY_BUNDLE_ESCAPED", "_TAIL_EMPTY"]
SEGMENTS_TRI = ["_CHROME_HEAD", "_TIMELINE_TRI", "_CHROME_MID",
                "_TRI_BUNDLE_ESCAPED", "_TAIL_TRI"]
MARKER = 64  # joint marker length


def die(msg):
    print(f"[refresh_goldens] REFUSING: {msg}")
    sys.exit(1)


def string_constants(path_text):
    """{name: string value} for module string constants (any scope).

    Handles implicit concatenation AND BinOp(+)-built values (e.g.
    _TAIL_EMPTY = "…" + _SHARED_TAIL) by evaluating assign expressions in
    source order; non-constant assigns are skipped.
    """
    assigns = []
    for node in ast.walk(ast.parse(path_text)):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            assigns.append((node.lineno, node.targets[0].id, node.value))
    assigns.sort(key=lambda a: a[0])
    env = {}

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            return n.value
        if isinstance(n, ast.Name):
            return env[n.id]
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            return ev(n.left) + ev(n.right)
        raise KeyError("not a static string")

    for _, name, val in assigns:
        try:
            env[name] = ev(val)
        except KeyError:
            pass
    return env


def head_file(rel):
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=REPO,
                       capture_output=True, text=True)
    if r.returncode != 0:
        die(f"cannot read HEAD:{rel}: {r.stderr.strip()}")
    return r.stdout


def surface_bytes(doc_name, builder):
    html = builder()
    return html.encode("utf-8")


def recut(old_segs, new_html, label):
    """Re-cut new_html into the old segment structure via joint markers."""
    new_segs, cursor = [], 0
    for i, name in enumerate(old_segs):
        old = old_segs[name]
        if i == len(old_segs) - 1:
            new_segs.append((name, new_html[cursor:]))
            break
        marker = old[-MARKER:]
        idx = new_html.find(marker, cursor)
        if idx < 0:
            die(f"{label}: joint marker for {name} (tail {MARKER} chars) "
                "not found in new bytes — boundary moved; refresh by hand")
        new_segs.append((name, new_html[cursor:idx + MARKER]))
        cursor = idx + MARKER
    return dict(new_segs)


def literal_block(name, value):
    chunks = value.split("\n")
    parts = []
    for i, chunk in enumerate(chunks):
        if i < len(chunks) - 1:
            parts.append(chunk + "\n")
        elif chunk:
            parts.append(chunk)
    body = "\n".join(f"        {p!r}" for p in parts)
    return f"    {name} = (\n{body}\n    )"


def replace_const(text, name, value, path):
    old_block_start = f"    {name} = ("
    start = text.find(old_block_start)
    if start < 0:
        die(f"{path}: constant {name} not found")
    end = text.find("\n    )", start)
    if end < 0:
        die(f"{path}: constant {name} block not terminated")
    end += len("\n    )")
    return text[:start] + literal_block(name, value) + text[end:]


def main():
    # 1. old segments from HEAD's test file (provenance: landed bytes)
    old = string_constants(head_file("tests/test_shell_surface.py"))
    for name in set(SEGMENTS_EMPTY) | set(SEGMENTS_TRI):
        if name not in old:
            die(f"segment {name} missing from HEAD test_shell_surface.py")
    old_empty = "".join(old[n] for n in SEGMENTS_EMPTY)
    old_tri = "".join(old[n] for n in SEGMENTS_TRI)

    # 2. landed-bytes sanity: HEAD src must reproduce the old concat.
    #    Isolated subprocess so the CURRENT tree's flashx_shell (possibly
    #    mid-implementation) cannot leak into this check.
    wt = Path("/home/jericho/.hermes/cache/scratch/_goldens_head_check")
    subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=REPO,
                   capture_output=True)
    subprocess.run(["git", "worktree", "prune"], cwd=REPO, capture_output=True)
    wa = subprocess.run(["git", "worktree", "add", "--detach", str(wt), "HEAD"],
                        cwd=REPO, capture_output=True, text=True)
    if wa.returncode != 0:
        die(f"cannot create HEAD worktree: {wa.stderr.strip()}")
    try:
        probe = (
            "import sys, json\n"
            "import test_shell_surface as T\n"
            "from flashx_shell.surface import surface_html\n"
            "exp_empty, exp_tri = sys.argv[1], sys.argv[2]\n"
            "print(json.dumps([surface_html(T._empty_doc()) == exp_empty,\n"
            "                  surface_html(T._tri_doc()) == exp_tri]))\n")
        env = dict(os.environ,
                   PYTHONPATH=os.pathsep.join(
                       [str(wt / "src"), str(REPO / "src"), str(REPO / "tests")]))
        chk = subprocess.run([sys.executable, "-c", probe, old_empty, old_tri],
                             cwd=REPO, capture_output=True, text=True, env=env)
        if chk.returncode != 0:
            die(f"HEAD probe failed: {chk.stderr.strip()[-400:]}")
        ok_empty, ok_tri = json.loads(chk.stdout.strip().splitlines()[-1])
        if not (ok_empty and ok_tri):
            die("HEAD surface bytes do not reproduce the landed masters "
                "(landed-master provenance broken)")
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)],
                       cwd=REPO, capture_output=True)
        subprocess.run(["git", "worktree", "prune"], cwd=REPO,
                       capture_output=True)

    # 3. new bytes from the CURRENT (post-implementation) working tree
    import test_shell_surface as T
    import test_e2e_golden as G
    from flashx_shell.surface import surface_html
    new_empty = surface_html(T._empty_doc())
    new_tri = surface_html(T._tri_doc())
    new_rich = surface_html(G._rich_doc())
    new_sha = hashlib.sha256(new_rich.encode("utf-8")).hexdigest()

    if new_empty == old_empty and new_tri == old_tri:
        print(f"[refresh_goldens] masters already current (sha {new_sha[:12]}…); "
              "no changes")
        return

    # 4. re-cut at the old joints; shared segments must agree across docs
    cut_empty = recut({n: old[n] for n in SEGMENTS_EMPTY}, new_empty, "empty")
    cut_tri = recut({n: old[n] for n in SEGMENTS_TRI}, new_tri, "tri")
    for shared in ("_CHROME_HEAD", "_CHROME_MID"):
        if cut_empty[shared] != cut_tri[shared]:
            die(f"shared segment {shared} diverges between empty/tri cuts")

    # 5. write masters
    tpath = REPO / "tests" / "test_shell_surface.py"
    text = tpath.read_text()
    for name in set(SEGMENTS_EMPTY) | set(SEGMENTS_TRI):
        new_val = cut_empty.get(name, cut_tri.get(name))
        if new_val != old[name]:
            text = replace_const(text, name, new_val, "test_shell_surface.py")
    tpath.write_text(text)

    gpath = REPO / "tests" / "test_e2e_golden.py"
    gtext = gpath.read_text()
    import re
    gtext, n = re.subn(r'(_GOLDEN_SURFACE_SHA = ")[0-9a-f]{64}(")',
                       rf"\g<1>{new_sha}\g<2>", gtext)
    if n != 1:
        die(f"test_e2e_golden.py: expected 1 _GOLDEN_SURFACE_SHA, patched {n}")
    gpath.write_text(gtext)

    print(f"[refresh_goldens] masters refreshed from real bytes "
          f"(sha {new_sha[:12]}…); changed segments: "
          + ", ".join(n for n in set(SEGMENTS_EMPTY) | set(SEGMENTS_TRI)
                      if cut_empty.get(n, cut_tri.get(n)) != old[n]))


if __name__ == "__main__":
    main()
