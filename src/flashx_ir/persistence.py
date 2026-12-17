"""flashx_ir.persistence — the clone's own document format (rung010).

The canonical on-disk format wraps the rung001 IR round-trip dict in a
versioned envelope:

    {
      "document": { ...Document.to_dict()... },
      "format": "flashx-json",
      "version": 1
    }

Serialization rules (byte-stable, no timestamps):
- sorted keys, 2-space indent, ensure_ascii, no NaN, trailing newline,
- UTF-8 encoded bytes on disk.

Contract:
- save() is atomic: bytes go to ``<path>.tmp`` first, then os.replace —
  a failed save never truncates the existing document.
- save() writes a sha256 sidecar ``<path>.sha256`` (hex + newline);
  verify() re-hashes the document and compares. The sidecar is advisory
  integrity, not a security claim.
- load() validates the envelope header: missing/unknown ``format`` or a
  ``version`` this build does not read (forward versions included)
  raise the named FormatError — extensibility without silent misparse.

Stdlib only, pure Python.
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Union

from flashx_ir import Document

__all__ = [
    "FormatError",
    "FORMAT_NAME",
    "FORMAT_VERSION",
    "SIDECAR_SUFFIX",
    "canonical_text",
    "canonical_bytes",
    "save",
    "load",
    "loads",
    "verify",
]

FORMAT_NAME = "flashx-json"
FORMAT_VERSION = 1
SIDECAR_SUFFIX = ".sha256"


class FormatError(ValueError):
    """A document file's format header is absent, unknown, or unreadable."""


def canonical_text(doc: Document) -> str:
    """The canonical document format text (sorted keys, indent 2, \\n-terminated)."""
    if not isinstance(doc, Document):
        raise TypeError(f"canonical_text expects a flashx_ir Document, got {type(doc)!r}")
    envelope = {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "document": doc.to_dict(),
    }
    return json.dumps(envelope, sort_keys=True, indent=2, allow_nan=False) + "\n"


def canonical_bytes(doc: Document) -> bytes:
    """The exact bytes save() writes: canonical_text UTF-8 encoded."""
    return canonical_text(doc).encode("utf-8")


def save(doc: Document, path: Union[str, "os.PathLike[str]"]) -> str:
    """Atomically write doc; write the sha256 sidecar; return the hex digest.

    Write order: canonical bytes -> ``<path>.tmp`` -> os.replace -> sidecar.
    If anything raises before os.replace, the existing document (and its
    sidecar) are untouched; the ``.tmp`` file may remain and is harmless.
    """
    if not isinstance(doc, Document):
        raise TypeError(f"save expects a flashx_ir Document, got {type(doc)!r}")
    path = os.fspath(path)
    data = canonical_bytes(doc)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    digest = hashlib.sha256(data).hexdigest()
    with open(path + SIDECAR_SUFFIX, "w", encoding="utf-8") as f:
        f.write(digest + "\n")
    return digest


def loads(raw: bytes) -> Document:
    """Parse canonical bytes with header validation; FormatError on refusal."""
    try:
        envelope = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FormatError(f"not a {FORMAT_NAME} document: {exc}") from exc
    if not isinstance(envelope, dict):
        raise FormatError("document envelope must be a JSON object")
    if envelope.get("format") != FORMAT_NAME:
        raise FormatError(f"unknown format: {envelope.get('format')!r}")
    version = envelope.get("version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise FormatError(f"missing or malformed version: {version!r}")
    if version != FORMAT_VERSION:
        raise FormatError(
            f"unsupported version: {version!r} (this build reads {FORMAT_VERSION})"
        )
    if "document" not in envelope:
        raise FormatError("envelope has no 'document' member")
    return Document.from_dict(envelope["document"])


def load(path: Union[str, "os.PathLike[str]"]) -> Document:
    """Read and parse a canonical document file."""
    path = os.fspath(path)
    with open(path, "rb") as f:
        raw = f.read()
    return loads(raw)


def verify(path: Union[str, "os.PathLike[str]"]) -> bool:
    """Re-hash the document and compare against the sidecar digest.

    Returns False (does not raise) when the sidecar is absent, unreadable,
    or the digests differ.
    """
    path = os.fspath(path)
    sidecar = path + SIDECAR_SUFFIX
    if not os.path.exists(sidecar):
        return False
    with open(path, "rb") as f:
        data = f.read()
    try:
        with open(sidecar, "r", encoding="utf-8") as f:
            expected = f.read().strip()
    except OSError:
        return False
    return hashlib.sha256(data).hexdigest() == expected
