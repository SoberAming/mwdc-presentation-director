"""Focused checks for figure-caption anchoring and intentional group balance."""
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from figure_layout import audit, physical_align, protect_inputs


def fixture(deck):
    drawing = "http://schemas.openxmlformats.org/drawingml/2006/main"
    presentation = "http://schemas.openxmlformats.org/presentationml/2006/main"
    relationships = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ns = f'xmlns:p="{presentation}" xmlns:a="{drawing}" xmlns:r="{relationships}"'
    shapes = []
    for sid, name, left, width, align in [
        (2, "specimen", 80, 120, None), (3, "specimen name", 80, 120, "ctr"),
        (4, "credit", 80, 120, "r"), (5, "description", 80, 120, "l"),
        (6, "offset column", 40, 80, None), (7, "oversized label", 80, 144, "ctr"),
    ]:
        tag = "sp" if align else "pic"
        nv = "nvSpPr" if align else "nvPicPr"
        text = (f'<p:txBody><a:bodyPr lIns="0" rIns="0"/><a:p><a:pPr algn="{align}"/>'
                f'<a:r><a:t>{name}</a:t></a:r></a:p></p:txBody>') if align else ""
        shapes.append(f'<p:{tag}><p:{nv}><p:cNvPr id="{sid}" name="{name}"/></p:{nv}>'
                      f'<p:spPr><a:xfrm><a:off x="{left * 12700}" y="130000"/>'
                      f'<a:ext cx="{width * 12700}" cy="254000"/></a:xfrm></p:spPr>{text}</p:{tag}>')
    with ZipFile(deck, "w") as f:
        f.writestr("ppt/presentation.xml", f'<p:presentation {ns}><p:sldIdLst><p:sldId r:id="rId1"/>'
                   '</p:sldIdLst><p:sldSz cx="3556000" cy="2540000"/></p:presentation>')
        f.writestr("ppt/_rels/presentation.xml.rels", '<Relationships><Relationship Id="rId1" Target="slides/slide4.xml"/></Relationships>')
        f.writestr("ppt/slides/slide4.xml", f'<p:sld {ns}><p:cSld><p:spTree>{"".join(shapes)}</p:spTree></p:cSld></p:sld>')


class FigureLayoutTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.deck = Path(self.folder.name) / "figure.pptx"
        fixture(self.deck)

    def test_caps_and_rails(self):
        plan = {"captions": [
            {"page": 1, "picture": 2, "caption": cap, "align": mode}
            for cap, mode in [("description", "left"), ("specimen name", "center"), ("credit", "right")]
        ], "groups": [{"page": 1, "members": [2], "balance": "center"},
                     {"page": 1, "members": [6], "balance": "offset", "offset_pt": -60, "reason": "key on right"}]}
        results, selection = audit(self.deck, plan)
        self.assertEqual(results["status"], "CHECK_SELECTED_BOUNDS")
        self.assertEqual(len(selection["objects"]), 3)
        self.assertEqual(results["groups"][0]["slide_left_gap_pt"], 80)
        self.assertEqual(results["groups"][0]["slide_right_gap_pt"], 80)
        self.assertEqual(physical_align({"align": "start", "direction": "rtl"}), "right")
        self.assertEqual(physical_align({"align": "end", "direction": "rtl"}), "left")

    def test_opt_in_art_requires_render(self):
        result, selection = audit(self.deck, {"captions": [
            {"page": 1, "picture": {"object": 2, "edge": "painted"}, "caption": 4, "align": "right"}
        ]})
        self.assertEqual(result["captions"][0]["state"], "review")
        self.assertEqual([r["measure"] for r in selection["objects"]], ["art", "text"])

    def test_bad_default_and_empty_offset(self):
        cap = {"page": 1, "picture": 2, "caption": "description", "align": "center"}
        long_box = dict(cap, caption="oversized label")
        group = {"page": 1, "members": [6], "balance": "center"}
        result, _ = audit(self.deck, {"captions": [cap, long_box], "groups": [group]})
        self.assertEqual([r["state"] for r in result["captions"]], ["fail", "fail"])
        self.assertEqual(result["captions"][1]["frame_error_pt"], 12)
        self.assertEqual(result["groups"][0]["target_center_error_pt"], -60)
        with self.assertRaises(ValueError):
            audit(self.deck, {"groups": [dict(group, balance="offset", offset_pt=-60)]})

    def test_preserve_inputs(self):
        with self.assertRaises(ValueError):
            protect_inputs([self.deck], [self.deck])
        out = Path(self.folder.name) / "new.json"
        with self.assertRaises(ValueError):
            protect_inputs([self.deck], [out, out])


if __name__ == "__main__":
    unittest.main()
