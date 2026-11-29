"""Run focused signed-gap, role width and provenance checks, without PowerPoint."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw
from optical_audit import check_optics, measure, visible_edge
from pptx_audit import NS


class OpticalChecks(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("RGB", (144, 72), "white")
        draw = ImageDraw.Draw(self.image)
        draw.rectangle([13, 12, 20, 19], fill="red")
        draw.rectangle([32, 11, 42, 22], fill="blue")
        draw.rectangle([54, 13, 59, 18], fill="red")
        self.regions = {
            "left": {"color": "#ff0000", "box": [0, 0, .19, .5]},
            "middle": {"color": "#0000ff", "box": [.19, .08, .35, .5]},
            "right": {"color": "#ff0000", "box": [.31, .08, .5, .5]},
        }

    def test_spaces_and_thicker_stroke_minimum(self):
        rule = {"kind": "balance", "axis": "x", "items": list(self.regions),
                "max_difference_pt": 1, "min_pt": 1, "min_widths": 3, "stroke": "main"}
        result, ok = measure(self.image, self.regions, rule, {"main": 2}, (2, 1))
        self.assertTrue(ok)
        self.assertEqual(result["gaps_px"], [11, 11])
        _, ok = measure(self.image, self.regions, rule, {"main": 4}, (2, 1))
        self.assertFalse(ok)

    def test_missing_or_clipped_ink(self):
        with self.assertRaisesRegex(ValueError, "no matching"):
            visible_edge(self.image, dict(self.regions["left"], color="#00ff00"), "left")
        with self.assertRaisesRegex(ValueError, "crop edge"):
            visible_edge(self.image, dict(self.regions["left"], box=[14 / 144, 0, .19, .5]), "left")

    def test_signed_intrusion(self):
        # As with an arrow entering a card, read their separate visible colors in parallel strips.
        ImageDraw.Draw(self.image).rectangle([17, 30, 30, 31], fill="blue")
        regions = dict(self.regions, tip={"box": [0, 25 / 72, .5, .5], "color": "#0000ff"})
        r, ok = measure(self.image, regions, {"kind": "gap", "axis": "x",
                            "items": ["left", "tip"], "min_pt": 1}, {}, (2, 1))
        self.assertFalse(ok)
        self.assertEqual(r["gaps_px"], [-4])

    def test_vertical_align_and_gap(self):
        draw = ImageDraw.Draw(self.image)
        draw.rectangle([32, 37, 42, 40], fill="blue")
        regions = dict(self.regions, lower={"box": [.19, .47, .35, .67], "color": "#0000ff"})
        r, ok = measure(self.image, regions, {"kind": "gap", "axis": "y",
                            "items": ["middle", "lower"], "min_pt": 3}, {}, (2, 1))
        self.assertTrue(ok)
        self.assertEqual(r["gaps_px"], [14])
        r, ok = measure(self.image, regions, {"kind": "align", "side": "left",
                              "items": ["middle", "lower"], "max_pt": .1}, {}, (2, 1))
        self.assertTrue(ok)
        self.assertEqual(r["signed_offset_px"], 0)

    def test_provenance_and_role_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frame = root / "1.png"
            self.image.save(frame)
            receipt = {"deck_sha256": "sample", "pages": {"1": {"path": frame.name,
                       "sha256": hashlib.sha256(frame.read_bytes()).hexdigest()}}}
            (root / "frames.json").write_text(json.dumps(receipt))
            stroke = {"role": "main", "shape": "arrow", "range_pt": [3, 4]}
            spec = {"render_receipt": "frames.json", "pages": {"1": {"strokes": [stroke]}}}
            manifest = root / "plan.json"
            manifest.write_text(json.dumps(spec))
            shape = ET.fromstring(f'<p:sp xmlns:p="{NS["p"]}" xmlns:a="{NS["a"]}">'
                                  '<p:spPr><a:ln w="25400"/></p:spPr></p:sp>')
            deck = {1: ({"arrow": (shape, None, None)}, set())}
            report = check_optics(manifest, "sample", deck, (2, 1), NS)
            self.assertTrue(report["errors"])
            self.assertEqual(report["checks"][0]["actual_pt"], 2)
            stroke["range_pt"] = [1, 3]
            manifest.write_text(json.dumps(spec))
            self.assertFalse(check_optics(manifest, "sample", deck, (2, 1), NS)["errors"])
            shape.find("p:spPr/a:ln", NS).attrib.pop("w")
            self.assertTrue(check_optics(manifest, "sample", deck, (2, 1), NS)["errors"])
            with self.assertRaisesRegex(ValueError, "another PPTX"):
                check_optics(manifest, "stale", deck, (2, 1), NS)
            self.image.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(frame)
            with self.assertRaisesRegex(ValueError, "replaced"):
                check_optics(manifest, "sample", deck, (2, 1), NS)


if __name__ == "__main__":
    unittest.main(verbosity=2)
