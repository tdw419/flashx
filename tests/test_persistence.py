"""rung010 — flashx_ir.persistence: the clone's own document format.

RED-first: on the unpatched tree (no flashx_ir.persistence module) the
RED leg fires with an assertion failure (pytest rc=1), never a
collection error. The real legs cover: canonical bytes, save->load->save
byte equality, atomic-write discipline, sidecar sha256 verify, and the
format-version refusal path (named FormatError).
"""

import importlib.util

import pytest

HAS_P = importlib.util.find_spec("flashx_ir.persistence") is not None

if not HAS_P:

    def test_persistence_red_leg():
        assert False, "flashx_ir.persistence not implemented yet (RED leg)"

else:

    from flashx_ir import (
        Color,
        Document,
        Keyframe,
        Layer,
        LibrarySymbol,
        PlacedInstance,
        QuadraticEdge,
        Scene,
        Shape,
        Timeline,
        TransformMatrix,
        TweenSpan,
    )
    from flashx_ir.persistence import (
        FormatError,
        canonical_bytes,
        canonical_text,
        load,
        loads,
        save,
        verify,
    )


def _rich_doc():
    """The fixed rich fixture: multi-layer, shapes, nested symbols, tweens.

    NAMED FIXTURE: this is the milestone document docs/E2E_FIXTURE.md
    pins -- every golden master below was computed from this exact
    document. Library "gem" places "dot" (symbol-in-symbol nesting); the
    root scene places "gem" and "spark"; layer bg carries a motion tween
    with ease_in, layer fx a shape span with ease_out ending on a blank
    keyframe.
    """
    spark = Shape(
        fill=Color(255, 224, 64),
        outline=[
            QuadraticEdge(control=(8.0, 0.0), end=(0.0, 8.0)),
            QuadraticEdge(control=(-8.0, 0.0), end=(-8.0, 0.0)),
            QuadraticEdge(control=(0.0, -8.0), end=(8.0, 0.0)),
        ],
        stroke_width=1.5,
        stroke_color=Color(64, 32, 0),
    )
    dot = Shape(
        fill=Color(255, 0, 0, 200),
        outline=[
            QuadraticEdge(control=(4.0, 0.0), end=(0.0, 4.0)),
            QuadraticEdge(control=(-4.0, 0.0), end=(-4.0, 0.0)),
            QuadraticEdge(control=(0.0, -4.0), end=(4.0, 0.0)),
        ],
    )
    gem = Shape(
        fill=Color(0, 128, 255, 180),
        outline=[
            QuadraticEdge(control=(30.0, 0.0), end=(0.0, 30.0)),
            QuadraticEdge(control=(-30.0, 0.0), end=(-30.0, 0.0)),
            QuadraticEdge(control=(0.0, -30.0), end=(30.0, 0.0)),
        ],
    )
    library = {
        "spark": LibrarySymbol(
            "spark", Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[spark])])
        ),
        "dot": LibrarySymbol(
            "dot", Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[dot])])
        ),
        "gem": LibrarySymbol(
            "gem",
            Timeline(
                frame_count=1,
                keyframes=[
                    Keyframe(
                        index=0,
                        shapes=[gem],
                        placements=[
                            PlacedInstance(
                                "dot", TransformMatrix(0.5, 0, 0, 0.5, 12, -12),
                                depth=1, alpha=220.0,
                            ),
                            PlacedInstance(
                                "dot", TransformMatrix(0.5, 0, 0, 0.5, -12, 12),
                                depth=2, alpha=160.0,
                            ),
                        ],
                    )
                ],
            ),
        ),
    }
    bg = Layer(
        "bg",
        timeline=Timeline(
            frame_count=10,
            keyframes=[
                Keyframe(index=0, placements=[PlacedInstance("gem", TransformMatrix(1, 0, 0, 1, 80, 60), depth=1)]),
                Keyframe(index=5, placements=[PlacedInstance("gem", TransformMatrix(1.5, 0, 0, 1.5, 180, 100), depth=1, alpha=128.0)]),
            ],
            spans=[TweenSpan("motion", 0, 5, easing="ease_in")],
        ),
    )
    bg.place(PlacedInstance("gem", TransformMatrix(1, 0, 0, 1, 80, 60), depth=1))
    fx = Layer(
        "fx",
        timeline=Timeline(
            frame_count=10,
            keyframes=[
                Keyframe(index=2, placements=[PlacedInstance("spark", TransformMatrix(2, 0, 0, 2, 240, 180), depth=1, alpha=200.0)]),
                Keyframe(index=8, blank=True),
            ],
            spans=[TweenSpan("shape", 2, 8, easing="ease_out")],
        ),
    )
    fx.place(PlacedInstance("spark", TransformMatrix(2, 0, 0, 2, 240, 180), depth=1, alpha=200.0))
    return Document(
        stage_width=320,
        stage_height=240,
        frame_rate=24,
        background_color=Color(16, 32, 64),
        scene=Scene(library=library, layers=[bg, fx]),
    )


    def _small_doc():
        tri = Shape(
            fill=Color(255, 0, 0),
            outline=[
                QuadraticEdge(control=(10.0, 10.0), end=(90.0, 10.0)),
                QuadraticEdge(control=(90.0, 10.0), end=(50.0, 80.0)),
                QuadraticEdge(control=(50.0, 80.0), end=(10.0, 10.0)),
            ],
        )
        sym = LibrarySymbol(
            "tri",
            Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[tri])]),
        )
        doc = Document(
            stage_width=200,
            stage_height=100,
            background_color=Color(0, 0, 0),
            scene=Scene(library={"tri": sym}, layers=[Layer("bottom")]),
        )
        doc.scene.layers[0].place(
            PlacedInstance("tri", TransformMatrix(1, 0, 0, 1, 100, 20), depth=1)
        )
        return doc

    # ------------------------------------------------------------------
    # canonical format text
    # ------------------------------------------------------------------

    def _rich_doc():
        """The fixed rich fixture: multi-layer, shapes, nested symbols, tweens.

        NAMED FIXTURE: this is the milestone document docs/E2E_FIXTURE.md
        pins -- every golden master below was computed from this exact
        document. Library "gem" places "dot" (symbol-in-symbol nesting); the
        root scene places "gem" and "spark"; layer bg carries a motion tween
        with ease_in, layer fx a shape span with ease_out ending on a blank
        keyframe.
        """
        spark = Shape(
            fill=Color(255, 224, 64),
            outline=[
                QuadraticEdge(control=(8.0, 0.0), end=(0.0, 8.0)),
                QuadraticEdge(control=(-8.0, 0.0), end=(-8.0, 0.0)),
                QuadraticEdge(control=(0.0, -8.0), end=(8.0, 0.0)),
            ],
            stroke_width=1.5,
            stroke_color=Color(64, 32, 0),
        )
        dot = Shape(
            fill=Color(255, 0, 0, 200),
            outline=[
                QuadraticEdge(control=(4.0, 0.0), end=(0.0, 4.0)),
                QuadraticEdge(control=(-4.0, 0.0), end=(-4.0, 0.0)),
                QuadraticEdge(control=(0.0, -4.0), end=(4.0, 0.0)),
            ],
        )
        gem = Shape(
            fill=Color(0, 128, 255, 180),
            outline=[
                QuadraticEdge(control=(30.0, 0.0), end=(0.0, 30.0)),
                QuadraticEdge(control=(-30.0, 0.0), end=(-30.0, 0.0)),
                QuadraticEdge(control=(0.0, -30.0), end=(30.0, 0.0)),
            ],
        )
        library = {
            "spark": LibrarySymbol(
                "spark", Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[spark])])
            ),
            "dot": LibrarySymbol(
                "dot", Timeline(frame_count=1, keyframes=[Keyframe(index=0, shapes=[dot])])
            ),
            "gem": LibrarySymbol(
                "gem",
                Timeline(
                    frame_count=1,
                    keyframes=[
                        Keyframe(
                            index=0,
                            shapes=[gem],
                            placements=[
                                PlacedInstance(
                                    "dot", TransformMatrix(0.5, 0, 0, 0.5, 12, -12),
                                    depth=1, alpha=220.0,
                                ),
                                PlacedInstance(
                                    "dot", TransformMatrix(0.5, 0, 0, 0.5, -12, 12),
                                    depth=2, alpha=160.0,
                                ),
                            ],
                        )
                    ],
                ),
            ),
        }
        bg = Layer(
            "bg",
            timeline=Timeline(
                frame_count=10,
                keyframes=[
                    Keyframe(index=0, placements=[PlacedInstance("gem", TransformMatrix(1, 0, 0, 1, 80, 60), depth=1)]),
                    Keyframe(index=5, placements=[PlacedInstance("gem", TransformMatrix(1.5, 0, 0, 1.5, 180, 100), depth=1, alpha=128.0)]),
                ],
                spans=[TweenSpan("motion", 0, 5, easing="ease_in")],
            ),
        )
        bg.place(PlacedInstance("gem", TransformMatrix(1, 0, 0, 1, 80, 60), depth=1))
        fx = Layer(
            "fx",
            timeline=Timeline(
                frame_count=10,
                keyframes=[
                    Keyframe(index=2, placements=[PlacedInstance("spark", TransformMatrix(2, 0, 0, 2, 240, 180), depth=1, alpha=200.0)]),
                    Keyframe(index=8, blank=True),
                ],
                spans=[TweenSpan("shape", 2, 8, easing="ease_out")],
            ),
        )
        fx.place(PlacedInstance("spark", TransformMatrix(2, 0, 0, 2, 240, 180), depth=1, alpha=200.0))
        return Document(
            stage_width=320,
            stage_height=240,
            frame_rate=24,
            background_color=Color(16, 32, 64),
            scene=Scene(library=library, layers=[bg, fx]),
        )

    # ------------------------------------------------------------------
    # canonical format text
    # ------------------------------------------------------------------
    def test_canonical_text_is_versioned_envelope():
        text = canonical_text(_small_doc())
        assert text.endswith("\n")
        import json as _json
        env = _json.loads(text)
        assert env["format"] == "flashx-json"
        assert env["version"] == 1
        assert env["document"]["stage_width"] == 200
        # sorted keys at the top level of the pretty-printed text
        keys = [ln.strip().split(":")[0].strip('"') for ln in text.splitlines() if ln.startswith("  \"")]
        assert keys == sorted(keys)
        assert keys == ["document", "format", "version"]

    def test_canonical_text_deterministic_and_input_sensitive():
        a = canonical_text(_small_doc())
        b = canonical_text(_small_doc())
        assert a == b  # deterministic
        other = _small_doc()
        other.stage_width = 201
        assert canonical_text(other) != a  # distinct inputs, distinct bytes

    # ------------------------------------------------------------------
    # save -> load -> save byte equality
    # ------------------------------------------------------------------
    def test_save_load_save_byte_equality_rich_fixture(tmp_path):
        p1 = tmp_path / "rich.flashx"
        save(_rich_doc(), str(p1))
        raw1 = p1.read_bytes()
        doc2 = load(str(p1))
        assert doc2 == _rich_doc()
        p2 = tmp_path / "rich2.flashx"
        save(doc2, str(p2))
        raw2 = p2.read_bytes()
        assert raw1 == raw2  # save -> load -> save byte equality

    def test_save_writes_canonical_bytes_and_no_tmp(tmp_path):
        p = tmp_path / "doc.flashx"
        digest = save(_small_doc(), str(p))
        assert p.read_bytes() == canonical_bytes(_small_doc())
        assert not (tmp_path / "doc.flashx.tmp").exists()
        assert digest and len(digest) == 64

    # ------------------------------------------------------------------
    # atomic write discipline
    # ------------------------------------------------------------------
    def test_interrupted_save_leaves_old_document_intact(tmp_path, monkeypatch):
        import flashx_ir.persistence as persistence

        p = tmp_path / "doc.flashx"
        save(_small_doc(), str(p))
        old_raw = p.read_bytes()
        assert len(old_raw) > 0  # non-zero activity before the interrupted write

        def _interrupted(src, dst):
            raise OSError("simulated crash between tmp write and replace")

        monkeypatch.setattr(persistence.os, "replace", _interrupted)
        with pytest.raises(OSError):
            save(_rich_doc(), str(p))
        monkeypatch.undo()
        # the old document bytes (and sidecar verdict) are untouched
        assert p.read_bytes() == old_raw
        assert verify(str(p)) is True

    # ------------------------------------------------------------------
    # integrity sidecar
    # ------------------------------------------------------------------
    def test_verify_passes_then_fails_after_tamper(tmp_path):
        p = tmp_path / "doc.flashx"
        save(_small_doc(), str(p))
        assert verify(str(p)) is True
        raw = p.read_bytes()
        p.write_bytes(raw.replace(b'"stage_width": 200', b'"stage_width": 201'))
        assert verify(str(p)) is False
        # and a missing sidecar is a False, not a crash
        (tmp_path / "doc.flashx.sha256").unlink()
        assert verify(str(p)) is False

    # ------------------------------------------------------------------
    # format-version refusal path (named FormatError)
    # ------------------------------------------------------------------
    def _env(raw_env: bytes):
        import json as _json

        return _json.loads(raw_env.decode("utf-8"))

    def _dumps(env) -> bytes:
        import json as _json

        return (
            _json.dumps(env, sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode("utf-8")

    def test_forward_version_refused_with_formaterror(tmp_path):
        env = _env(canonical_bytes(_small_doc()))
        env["version"] = 2
        with pytest.raises(FormatError):
            loads(_dumps(env))

    def test_malformed_headers_refused(tmp_path):
        base = _env(canonical_bytes(_small_doc()))
        cases = []
        e = dict(base); e["version"] = "1"; cases.append(e)  # non-int version
        e = dict(base); e["format"] = "flashx-json2"; cases.append(e)  # unknown format
        e = dict(base); del e["format"]; cases.append(e)  # missing format
        e = dict(base); del e["version"]; cases.append(e)  # missing version
        e = dict(base); del e["document"]; cases.append(e)  # no document member
        for env in cases:
            with pytest.raises(FormatError):
                loads(_dumps(env))

    def test_non_json_bytes_refused(tmp_path):
        with pytest.raises(FormatError):
            loads(b"this is not json\n")
        with pytest.raises(FormatError):
            loads(b"[1, 2, 3]\n")  # a JSON array is not an envelope
