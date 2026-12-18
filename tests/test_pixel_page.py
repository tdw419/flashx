"""rung013 — pixel_page spec emitter: naming contract, laws, page snapshots.

RED-LEG IDIOM: on the unpatched tree flashx_ir.export_pixel_page and the
PlacedInstance.name field are both absent; this file must then fail with
an assertion (pytest rc=1), never a collection error (rc=2).
"""

import dataclasses
import importlib.util
import json
import os
from pathlib import Path

import pytest

from flashx_ir.model import PlacedInstance, TransformMatrix

# Branch on the new module AND the new field together (ticket RED-leg idiom).
HAS_PP = (
    importlib.util.find_spec("flashx_ir.export_pixel_page") is not None
    and "name" in {f.name for f in dataclasses.fields(PlacedInstance)}
)

if not HAS_PP:

    def test_pixel_page_red_leg():
        assert False, "export_pixel_page not implemented yet (RED leg)"

else:
    from flashx_ir.export_pixel_page import (
        MailboxError,
        NamingError,
        ToolchainError,
        WhitelistError,
        compile_rts,
        export_pixel_page_spec,
        write_spec,
    )
    from flashx_ir.model import (
        Color,
        Document,
        Keyframe,
        Layer,
        LibrarySymbol,
        QuadraticEdge,
        Shape,
        Timeline,
    )

    # External toolchain (OUR code, geometry_os_glyph). The smoke test is
    # skipif-gated on presence; the failure test below is hermetic.
    GLYPH_REPO = Path(
        os.environ.get(
            "FLASHX_GLYPH_REPO",
            "/home/jericho/projects/zion/projects/geometry_os_glyph",
        )
    )
    _COMPILER = GLYPH_REPO / "programs" / "pixel_page_compile.py"
    _PAGE_GLYPH = GLYPH_REPO / "programs" / "pixel_page.glyph"
    _ASSEMBLER = (
        GLYPH_REPO
        / "systems"
        / "infinite_map_rs"
        / "target"
        / "release"
        / "glyph_assemble_words"
    )
    HAS_TOOLCHAIN = (
        _COMPILER.exists() and _PAGE_GLYPH.exists() and _ASSEMBLER.exists()
    )

    # ------------------------------------------------------------------
    # fixtures
    # ------------------------------------------------------------------
    def _rect_outline(x0, y0, x1, y1):
        return [
            QuadraticEdge(control=(x0, y0), end=(x1, y0)),
            QuadraticEdge(control=(x1, y0), end=(x1, y1)),
            QuadraticEdge(control=(x1, y1), end=(x0, y1)),
            QuadraticEdge(control=(x0, y1), end=(x0, y0)),
        ]

    def _add_symbol(doc, name, x0, y0, x1, y1):
        doc.scene.library[name] = LibrarySymbol(
            name=name,
            timeline=Timeline(
                frame_count=1,
                keyframes=[
                    Keyframe(
                        index=0,
                        shapes=[
                            Shape(fill=Color(255, 0, 0), outline=_rect_outline(x0, y0, x1, y1))
                        ],
                    )
                ],
            ),
        )

    def _doc():
        doc = Document(stage_width=240, stage_height=200)
        doc.scene.layers.append(Layer(name="main"))
        return doc

    def _place(doc, layer, sym, depth, name=None, transform=None):
        inst = PlacedInstance(
            symbol_name=sym,
            transform=(
                transform if transform is not None else TransformMatrix.identity()
            ),
            depth=depth,
            name=name,
        )
        # widget content lives in the layer timeline's frame-0 keyframe
        # (playhead_scrub reads keyframes, not the display-list slots)
        tl = layer.timeline
        kf0 = next((k for k in tl.keyframes if k.index == 0), None)
        if kf0 is None:
            kf0 = Keyframe(index=0)
            tl.keyframes.append(kf0)
            tl.keyframes.sort(key=lambda k: k.index)
        if any(p.depth == depth for p in kf0.placements):
            raise ValueError(f"depth {depth} already occupied on layer {layer.name!r}")
        kf0.placements.append(inst)
        return inst

    # ------------------------------------------------------------------
    # naming contract (tab/btn/txt/hdr/card)
    # ------------------------------------------------------------------
    def test_naming_contract_parsing_golden():
        doc = _doc()
        layer = doc.scene.layers[0]
        cases = [
            ("tab", "tab", "STATUS", "page:status", 0, 0, 80, 16),
            ("btn", "button", "OK", "api:ping", 0, 20, 40, 16),
            ("txt", "text", "Hello_World", "page:title", 0, 40, 100, 12),
            ("hdr", "header", "Title", "page:nav", 0, 56, 120, 16),
            ("card", "card", "INFO", "api:host_status", 0, 76, 60, 40),
        ]
        for i, (prefix, wtype, text, action, x, y, w, h) in enumerate(cases, start=1):
            _add_symbol(doc, f"sym{i}", x, y, x + w, y + h)
            _place(
                doc,
                layer,
                f"sym{i}",
                i,
                name=f"{prefix}__{text}__{action.replace(':', '_')}",
            )
        spec = export_pixel_page_spec(doc)
        # the tab targeting page:status self-identifies page 1 (SWF-route
        # page-naming parity — required for the compiler's tab law)
        assert [p["name"] for p in spec["pages"]] == ["status"]
        page = spec["pages"][0]
        # deterministic emit order: depth ascending within the layer
        assert [w["text"] for w in page["widgets"]] == [
            "STATUS", "OK", "Hello_World", "Title", "INFO",
        ]
        by_text = {w["text"]: w for w in page["widgets"]}
        assert by_text["STATUS"] == {
            "type": "tab", "x": 0, "y": 0, "w": 80, "h": 16,
            "text": "STATUS", "action": "page:status",
        }
        # prefix -> tenant type mapping (matches the compiler's contract)
        assert by_text["OK"]["type"] == "button"
        assert by_text["OK"]["action"] == "api:ping"
        # txt: text comes from the TEXT segment (IR has no text fields —
        # documented deviation from the SWF DefineEditText route); single
        # underscores inside the TEXT segment survive the __ split
        assert by_text["Hello_World"]["type"] == "text"
        assert by_text["Hello_World"]["text"] == "Hello_World"
        assert by_text["Hello_World"]["action"] == "page:title"
        assert by_text["Title"]["type"] == "header"
        assert by_text["INFO"]["type"] == "card"
        assert by_text["INFO"]["action"] == "api:host_status"
        assert spec["actions"] == [
            "page:status", "api:ping", "page:title", "page:nav", "api:host_status",
        ]

    def test_malformed_name_refusal():
        doc = _doc()
        _add_symbol(doc, "s", 0, 0, 20, 10)
        _place(doc, doc.scene.layers[0], "s", 1, name="tab__ONLY_TWO")
        with pytest.raises(NamingError):
            export_pixel_page_spec(doc)

    # ------------------------------------------------------------------
    # cumulative page snapshots (frame N = page N, rung007 hold rules)
    # ------------------------------------------------------------------
    def test_cumulative_page_snapshots_two_frames():
        doc = _doc()
        _add_symbol(doc, "tab_sym", 0, 0, 80, 16)
        _add_symbol(doc, "btn_sym", 0, 20, 40, 36)
        layer = doc.scene.layers[0]
        layer.timeline.frame_count = 2
        layer.timeline.keyframes = [
            Keyframe(
                index=0,
                placements=[
                    PlacedInstance(
                        "tab_sym", TransformMatrix.identity(), 1,
                        name="tab__STATUS__page_status",
                    )
                ],
            ),
            # F6 copy-previous: the later keyframe carries the merged
            # display list (cumulative per depth)
            Keyframe(
                index=1,
                placements=[
                    PlacedInstance(
                        "tab_sym", TransformMatrix.identity(), 1,
                        name="tab__STATUS__page_status",
                    ),
                    PlacedInstance(
                        "btn_sym", TransformMatrix.identity(), 2,
                        name="btn__OK__api_ping",
                    ),
                ],
            ),
        ]
        spec = export_pixel_page_spec(doc)
        assert [p["name"] for p in spec["pages"]] == ["status", "page2"]
        assert [w["text"] for w in spec["pages"][0]["widgets"]] == ["STATUS"]
        page2 = spec["pages"][1]["widgets"]
        assert [w["text"] for w in page2] == ["STATUS", "OK"]  # depth order
        assert [w["action"] for w in page2] == ["page:status", "api:ping"]

    def test_blank_keyframe_yields_empty_page():
        doc = _doc()
        _add_symbol(doc, "tab_sym", 0, 0, 80, 16)
        layer = doc.scene.layers[0]
        layer.timeline.frame_count = 3
        layer.timeline.keyframes = [
            Keyframe(
                index=0,
                placements=[
                    PlacedInstance(
                        "tab_sym", TransformMatrix.identity(), 1,
                        name="tab__STATUS__page_status",
                    )
                ],
            ),
            Keyframe(index=1, blank=True),
        ]
        spec = export_pixel_page_spec(doc)
        assert [p["name"] for p in spec["pages"]] == ["status", "page2", "page3"]
        assert len(spec["pages"][0]["widgets"]) == 1
        # F7 blank ends the carried content (rung007 hold rule)
        assert spec["pages"][1]["widgets"] == []
        assert spec["pages"][1]["skipped"] == 0
        assert spec["pages"][2]["widgets"] == []

    # ------------------------------------------------------------------
    # mailbox law — fail-closed at emit time
    # ------------------------------------------------------------------
    def test_mailbox_law_refusals():
        # x + w > 255 (mailbox law)
        doc = _doc()
        _add_symbol(doc, "big", 0, 0, 300, 300)
        _place(doc, doc.scene.layers[0], "big", 1, name="card__HUGE__page_big")
        with pytest.raises(MailboxError, match="HUGE"):
            export_pixel_page_spec(doc)
        # negative coords
        doc2 = _doc()
        _add_symbol(doc2, "neg", -5, 0, 20, 20)
        _place(doc2, doc2.scene.layers[0], "neg", 1, name="btn__NEG__page_neg")
        with pytest.raises(MailboxError, match="NEG"):
            export_pixel_page_spec(doc2)
        # degenerate dims (w == 0)
        doc3 = _doc()
        _add_symbol(doc3, "flat", 5, 5, 5, 5)
        _place(doc3, doc3.scene.layers[0], "flat", 1, name="txt__FLAT__page_flat")
        with pytest.raises(MailboxError, match="FLAT"):
            export_pixel_page_spec(doc3)

    # ------------------------------------------------------------------
    # action whitelist — the tenant refuses silently, so we refuse loudly
    # ------------------------------------------------------------------
    def test_action_whitelist_refusal():
        doc = _doc()
        _add_symbol(doc, "s", 0, 0, 20, 10)
        _place(doc, doc.scene.layers[0], "s", 1, name="tab__X__foo_bar")
        with pytest.raises(WhitelistError, match="foo:bar"):
            export_pixel_page_spec(doc)
        doc2 = _doc()
        _add_symbol(doc2, "s2", 0, 0, 20, 10)
        _place(doc2, doc2.scene.layers[0], "s2", 1, name="tab__X__page")
        with pytest.raises(WhitelistError):
            export_pixel_page_spec(doc2)

    # ------------------------------------------------------------------
    # skipped-count honesty: unnamed instances + shapes are counted
    # ------------------------------------------------------------------
    def test_skipped_count_honesty():
        doc = _doc()
        _add_symbol(doc, "sym", 0, 0, 30, 20)
        layer = doc.scene.layers[0]
        layer.timeline.keyframes = [
            Keyframe(
                index=0,
                placements=[PlacedInstance("sym", TransformMatrix.identity(), 1)],
                shapes=[
                    Shape(
                        fill=Color(0, 255, 0),
                        outline=_rect_outline(40, 0, 70, 20),
                    )
                ],
            )
        ]
        spec = export_pixel_page_spec(doc)
        page = spec["pages"][0]
        assert page["widgets"] == []
        assert page["skipped"] == 2  # 1 unnamed instance + 1 shape
        layer.timeline.keyframes = [
            Keyframe(
                index=0,
                placements=[
                    PlacedInstance(
                        "sym", TransformMatrix.identity(), 1,
                        name="tab__NAMED__page_a",
                    )
                ],
                shapes=[
                    Shape(
                        fill=Color(0, 255, 0),
                        outline=_rect_outline(40, 0, 70, 20),
                    )
                ],
            )
        ]
        spec = export_pixel_page_spec(doc)
        assert [w["text"] for w in spec["pages"][0]["widgets"]] == ["NAMED"]
        assert spec["pages"][0]["skipped"] == 1

    # ------------------------------------------------------------------
    # geometry: axis-aligned hull of TRANSFORMED control/end points
    # ------------------------------------------------------------------
    def test_widget_geometry_transformed_bbox():
        doc = _doc()
        _add_symbol(doc, "s", 0, 0, 20, 10)
        # 90-degree rotation (x, y) -> (-y, x) translated +30 in x:
        # corners map to (30,0) (30,20) (20,20) (20,10)
        m = TransformMatrix(a=0.0, b=1.0, c=-1.0, d=0.0, tx=30.0, ty=0.0)
        _place(
            doc, doc.scene.layers[0], "s", 1,
            name="card__ROT__page_rot", transform=m,
        )
        spec = export_pixel_page_spec(doc)
        w = spec["pages"][0]["widgets"][0]
        assert (w["x"], w["y"], w["w"], w["h"]) == (20, 0, 10, 20)

    # ------------------------------------------------------------------
    # deterministic emit order across layers: (layer_index, depth)
    # ------------------------------------------------------------------
    def test_cross_layer_deterministic_order():
        doc = _doc()
        _add_symbol(doc, "s", 0, 0, 20, 10)
        overlay = Layer(name="overlay")
        doc.scene.layers.append(overlay)
        _place(doc, doc.scene.layers[0], "s", 1, name="btn__L1__page_one")
        _place(doc, overlay, "s", 1, name="btn__L2__page_two")
        spec = export_pixel_page_spec(doc)
        assert [w["text"] for w in spec["pages"][0]["widgets"]] == ["L1", "L2"]

    def test_invisible_layer_skipped_entirely():
        doc = _doc()
        _add_symbol(doc, "s", 0, 0, 20, 10)
        hidden = Layer(name="hidden", visible=False)
        doc.scene.layers.append(hidden)
        _place(doc, doc.scene.layers[0], "s", 1, name="btn__VIS__page_a")
        hidden.timeline.keyframes = [
            Keyframe(
                index=0,
                placements=[
                    PlacedInstance(
                        "s", TransformMatrix.identity(), 1,
                        name="btn__HID__page_b",
                    )
                ],
                shapes=[
                    Shape(fill=Color(0, 0, 255), outline=_rect_outline(0, 0, 10, 10))
                ],
            )
        ]
        spec = export_pixel_page_spec(doc)
        page = spec["pages"][0]
        # eye-off layers contribute nothing AND are not counted as skipped
        assert [w["text"] for w in page["widgets"]] == ["VIS"]
        assert page["skipped"] == 0

    # ------------------------------------------------------------------
    # write_spec: deterministic bytes (sorted keys, indent 2, trailing \n)
    # ------------------------------------------------------------------
    def test_spec_byte_determinism(tmp_path):
        doc = _doc()
        _add_symbol(doc, "s", 0, 0, 80, 16)
        _place(doc, doc.scene.layers[0], "s", 1, name="tab__STATUS__page_status")
        p1 = tmp_path / "a.json"
        p2 = tmp_path / "b.json"
        write_spec(doc, p1)
        write_spec(doc, p2)
        b1 = p1.read_bytes()
        assert b1 == p2.read_bytes()
        text = b1.decode("utf-8")
        assert text.endswith("\n") and not text.endswith("\n\n")
        assert '\n  "' in text  # 2-space indent
        assert "timestamp" not in text.lower()
        assert json.loads(text) == export_pixel_page_spec(doc)
        spec = json.loads(text)
        assert list(spec.keys()) == sorted(spec.keys())

    # ------------------------------------------------------------------
    # IR extension round-trip: PlacedInstance.name
    # ------------------------------------------------------------------
    def test_placed_instance_name_round_trip():
        p = PlacedInstance(
            "sym", TransformMatrix.identity(), depth=3,
            name="tab__STATUS__page_status",
        )
        s1 = p.to_json()
        assert '"name"' in s1
        restored = PlacedInstance.from_json(s1)
        assert restored.name == "tab__STATUS__page_status"
        assert restored.to_json() == s1, "round-trip not byte-equal"

    def test_placed_instance_name_zero_churn_omitted_when_none():
        p = PlacedInstance("sym", TransformMatrix.identity(), depth=3)
        # golden-master zero-churn: unnamed instances serialize exactly as
        # they did before rung013 (matching the from_dict d.get idiom)
        assert "name" not in p.to_dict()
        assert p.name is None
        legacy = (
            '{"depth":1,"symbol_name":"s",'
            '"transform":{"a":1.0,"b":0.0,"c":0.0,"d":1.0,"tx":0.0,"ty":0.0}}'
        )
        assert PlacedInstance.from_json(legacy).name is None

    def test_placed_instance_name_validation():
        with pytest.raises(ValueError):
            PlacedInstance("s", TransformMatrix.identity(), depth=1, name="")
        with pytest.raises(ValueError):
            PlacedInstance("s", TransformMatrix.identity(), depth=1, name=7)

    def test_document_round_trip_carries_name():
        doc = _doc()
        _add_symbol(doc, "s", 0, 0, 80, 16)
        _place(doc, doc.scene.layers[0], "s", 1, name="tab__STATUS__page_status")
        rt = Document.from_json(doc.to_json())
        placed = rt.scene.layers[0].timeline.keyframes[0].placements[0]
        assert placed.name == "tab__STATUS__page_status"

    # ------------------------------------------------------------------
    # compile_rts: hermetic ToolchainError + toolchain-gated smoke
    # ------------------------------------------------------------------
    def test_compile_rts_toolchain_error_when_absent(tmp_path, monkeypatch):
        monkeypatch.setenv("FLASHX_GLYPH_REPO", str(tmp_path))
        with pytest.raises(ToolchainError):
            compile_rts(tmp_path / "spec.json", tmp_path / "out.rts.png")

    @pytest.mark.skipif(
        not HAS_TOOLCHAIN, reason="external pixel_page toolchain not present"
    )
    def test_compile_rts_smoke(tmp_path):
        doc = _doc()
        _add_symbol(doc, "s", 0, 0, 80, 16)
        _place(doc, doc.scene.layers[0], "s", 1, name="tab__STATUS__page_status")
        spec_path = tmp_path / "spec.json"
        write_spec(doc, spec_path)
        out = tmp_path / "spec.rts.png"
        result = compile_rts(spec_path, out)
        assert result == str(out)
        assert out.exists() and out.stat().st_size > 0
