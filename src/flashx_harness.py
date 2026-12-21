"""flashx_harness — rung036 Stage 1 orchestrator.

prompt -> model adapter -> gate retry loop -> verified .rts.png + receipt.

Thin by law: this module NEVER reimplements check/build/budget — it calls
flashx_author's in-process APIs (_check_detailed, check, _compile_rts) so
tests stay hermetic and fast. Stage 2 (live boot + click verification) and
Stage 3 (api:harness.generate on the host pump) are OUT OF SCOPE.

Model adapter law: credentials via the EXISTING env convention only —
HFS_LLM_URL, HFS_LLM_KEY, HFS_LLM_MODEL (OpenAI-compatible chat
completions; works with local Ollama localhost:11434/v1 or frontier
endpoints). No config files, no secrets in code, no network in tests
(the adapter is injected/mocked).

Fail-closed: no receipt without gates green; no output file on failure.
"""

import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

import flashx_author
from flashx_author_preview import render_spec_ascii
from flashx_ir.export_pixel_page import ToolchainError
from flashx_ir.export_pixel_page import export_pixel_page_spec

CONTRACT_PATH = Path(__file__).resolve().parent.parent / "docs" / \
    "AGENT_CONTRACT.md"

_FENCE_RE = re.compile(r"```(?:python|py)?[ \t]*\r?\n(.*?)```", re.DOTALL)

_STRUCTURED_KEYS = ("gate", "constant", "actual", "allowed", "fix", "error")


class HarnessError(RuntimeError):
    """A harness-level failure (missing contract, missing credentials)."""


# ----------------------------------------------------------------------
# contract injection (live doc, never a stale copy)
# ----------------------------------------------------------------------
def load_contract(path=None) -> str:
    """Read docs/AGENT_CONTRACT.md — the system prompt generated LIVE
    from flashx_author (drift-pinned by the rung033 suite). Fails loudly
    if the doc is missing or blank."""
    resolved = Path(path) if path is not None else CONTRACT_PATH
    if not resolved.exists():
        raise HarnessError(
            f"AGENT_CONTRACT.md missing at {resolved}; regenerate with "
            "`python3 -m flashx_author contract > docs/AGENT_CONTRACT.md`"
        )
    text = resolved.read_text(encoding="utf-8")
    if not text.strip():
        raise HarnessError(
            f"AGENT_CONTRACT.md at {resolved} is blank; regenerate with "
            "`python3 -m flashx_author contract > docs/AGENT_CONTRACT.md`"
        )
    return text


def extract_script(response: str) -> str:
    """Strip a markdown code fence from a model response. Local models
    (qwen2.5-coder) fence by default; without this, attempt 1 burns on a
    SyntaxError and wastes the retry budget. Fallback: raw response."""
    match = _FENCE_RE.search(response)
    return match.group(1).rstrip("\n") if match is not None else response


def structured_error(info: dict) -> dict:
    """The gate/constant/actual/allowed/fix JSON an AI parser reads on
    failure (rung031 law: never fall back to prose)."""
    return {key: info.get(key) for key in _STRUCTURED_KEYS}


def render_preview(script_path) -> "str | None":
    """Best-effort ASCII preview — ONLY meaningful when the script
    actually constructed an Author with >= 1 page. A SyntaxError or
    pre-Author failure has nothing to render: returns None."""
    try:
        script_spec = importlib.util.spec_from_file_location(
            "_flashx_harness_preview", str(script_path)
        )
        module = importlib.util.module_from_spec(script_spec)
        script_spec.loader.exec_module(module)
        build = getattr(module, "build", None)
        if not callable(build):
            return None
        author = build()
        if not isinstance(author, flashx_author.Author):
            return None
        if not author.pages:
            return None
        # Render from the emitted spec WITHOUT re-running write-time
        # gates: the harness's own gates already ran and their failure
        # is exactly what the retry feedback must show. render_spec_
        # ascii(author) would call build_doc() and re-raise on a
        # write-time gate failure (AuthorTargetError etc.), swallowing
        # the preview into the except-None path (rung036 review nit).
        return render_spec_ascii(export_pixel_page_spec(author._doc))
    except Exception:
        return None


def _feedback_message(error: dict, preview) -> str:
    """The retry feedback appended to the conversation: the structured
    error JSON (ALWAYS) plus the ASCII preview (only when built)."""
    parts = [
        "Your script failed the flashx_author gates. Fix the script and "
        "return the COMPLETE corrected build() script.",
        "Structured error JSON (the AI parser reads THIS, never prose):",
        json.dumps(error, sort_keys=True),
    ]
    if preview:
        parts.append("ASCII preview of the pages the script built so far:")
        parts.append(preview)
    else:
        parts.append("(no ASCII preview: the script never constructed a "
                     "valid Author)")
    return "\n".join(parts)


# ----------------------------------------------------------------------
# model adapter (OpenAI-compatible chat completions; env credentials)
# ----------------------------------------------------------------------
class OpenAIChatAdapter:
    """Minimal OpenAI-compatible chat-completions client.

    Credentials via the EXISTING env convention: HFS_LLM_URL (base URL,
    e.g. http://localhost:11434/v1), HFS_LLM_KEY (bearer token; optional
    for local servers), HFS_LLM_MODEL. CLI --model/--url/--key override.
    """

    def __init__(self, url=None, key=None, model=None, timeout=120):
        self.url = url or os.environ.get("HFS_LLM_URL")
        self.key = key or os.environ.get("HFS_LLM_KEY")
        self.model = model or os.environ.get("HFS_LLM_MODEL")
        self.timeout = timeout
        if not self.url:
            raise HarnessError(
                "no model endpoint: set HFS_LLM_URL (or pass --url)"
            )
        if not self.model:
            raise HarnessError(
                "no model name: set HFS_LLM_MODEL (or pass --model)"
            )

    def __call__(self, messages) -> str:
        payload = json.dumps(
            {"model": self.model, "messages": list(messages)}
        ).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        request = urllib.request.Request(
            self.url.rstrip("/") + "/chat/completions",
            data=payload, headers=headers, method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body["choices"][0]["message"]["content"]


# ----------------------------------------------------------------------
# the retry loop
# ----------------------------------------------------------------------
def generate(prompt, *, model_adapter, max_retries=3, out_path=None,
             compile_fn=None) -> dict:
    """Stage 1: prompt -> model -> gate-loop -> verified .rts.png.

    Returns a receipt dict on success:
      {ok, prompt, model, retries_used, pages, widgets, budget,
       sha256_rts_png, sha256_spec, out_path, compiled}
    or a failure dict after exhausting retries:
      {ok: False, error: {gate, constant, actual, allowed, fix, error},
       retries_used}

    Fail-closed: no receipt without gates green; no output file on
    failure. ToolchainError (absent geometry_os toolchain) degrades to a
    colorless success: gates green, spec emitted + hashed, no .rts.png.
    """
    if max_retries < 0:
        raise ValueError("max_retries must be >= 0")
    contract = load_contract()
    messages = [
        {"role": "system", "content": contract},
        {"role": "user", "content": prompt},
    ]
    attempts_allowed = max_retries + 1
    last_error = None
    for _attempt in range(attempts_allowed):
        response = model_adapter(messages)
        script_source = extract_script(response)
        script_fd, script_path = tempfile.mkstemp(
            prefix="flashx_harness_", suffix=".py"
        )
        spec_fd, spec_path = tempfile.mkstemp(
            prefix="flashx_harness_", suffix=".json"
        )
        os.close(script_fd)
        os.close(spec_fd)
        try:
            with open(script_path, "w", encoding="utf-8") as handle:
                handle.write(script_source)
            ok, _message, budget, info = \
                flashx_author._check_detailed(script_path, want_budget=True)
            if not ok:
                error = structured_error(info)
                preview = render_preview(script_path)
                messages.append({"role": "assistant", "content": response})
                messages.append({
                    "role": "user",
                    "content": _feedback_message(error, preview),
                })
                last_error = error
                continue
            # gates green: emit the spec through the SAME code path
            # `python3 -m flashx_author build` uses (check writes the
            # spec bytes; the _compile_rts seam compiles them).
            ok, message = flashx_author.check(script_path, out=spec_path)
            if not ok:  # cannot happen after _check_detailed green
                return {"ok": False, "error": structured_error(
                    {"gate": "internal", "fix": None,
                     "error": f"check regression: {message}"}),
                    "retries_used": _attempt}
            with open(spec_path, "rb") as handle:
                spec_bytes = handle.read()
            pages, widgets = info["pages"], info["widgets"]
            compiled = False
            sha_rts = None
            if out_path is not None:
                compiler = compile_fn or flashx_author._compile_rts
                try:
                    compiler(spec_path, str(out_path))
                    compiled = True
                except ToolchainError:
                    compiled = False  # colorless: spec still emitted
                except Exception as exc:
                    return {"ok": False, "error": structured_error({
                        "gate": "compile", "fix": None,
                        "error": f"{type(exc).__name__}: {exc}"}),
                        "retries_used": _attempt}
                if compiled:
                    with open(str(out_path), "rb") as handle:
                        sha_rts = hashlib.sha256(handle.read()).hexdigest()
            return {
                "ok": True,
                "prompt": prompt,
                "model": getattr(model_adapter, "model", None) or "unknown",
                "retries_used": _attempt,
                "pages": pages,
                "widgets": widgets,
                "budget": budget,
                "sha256_rts_png": sha_rts,
                "sha256_spec": hashlib.sha256(spec_bytes).hexdigest(),
                "out_path": str(out_path) if out_path is not None else None,
                "compiled": compiled,
            }
        finally:
            for temp in (script_path, spec_path):
                if os.path.exists(temp):
                    os.unlink(temp)
    return {
        "ok": False,
        "error": last_error,
        "retries_used": max_retries,
    }


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------
def main(argv=None) -> int:
    """Entry point for `python3 -m flashx_harness`; returns exit code."""
    parser = argparse.ArgumentParser(
        prog="flashx_harness",
        description=(
            "flashx_harness Stage 1 (rung036): prompt -> model -> "
            "gate retry loop -> verified .rts.png + receipt"
        ),
    )
    subparsers = parser.add_subparsers(dest="command")
    parser_gen = subparsers.add_parser(
        "generate",
        help="prompt a model for a build() script and gate it to green",
    )
    parser_gen.add_argument("prompt", help="the authoring prompt")
    parser_gen.add_argument(
        "--out", required=True,
        help="path of the .rts.png to write (fail-closed)",
    )
    parser_gen.add_argument("--model", default=None, help="model name")
    parser_gen.add_argument("--url", default=None, help="endpoint base URL")
    parser_gen.add_argument("--key", default=None, help="bearer token")
    parser_gen.add_argument(
        "--retries", type=int, default=3,
        help="max retries after the first attempt (default 3)",
    )
    args = parser.parse_args(argv)
    if args.command != "generate":
        parser.print_usage()
        return 2
    try:
        adapter = OpenAIChatAdapter(
            url=args.url, key=args.key, model=args.model
        )
    except HarnessError as exc:
        print(json.dumps({"ok": False, "error": {
            "gate": "credentials", "fix": None, "error": str(exc)}}))
        return 1
    result = generate(
        args.prompt, model_adapter=adapter, max_retries=args.retries,
        out_path=args.out,
    )
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    # `python -m flashx_harness` executes this file as __main__ — a module
    # object DISTINCT from sys.modules["flashx_harness"]. Delegating to the
    # module's own main() keeps one shared implementation.
    from flashx_harness import main as _module_main

    sys.exit(_module_main())
