"""Behavioral regressions from RC1's overlapping labels and incompatible references."""

import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from pptx import Presentation
from artboard_cases import plan
from artboard_model import load
from artboard_native import audit, build
from artboard_overlap import check
from reference_cases import select


class ReviewTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.doc = load(root / "examples/editable-artboards.json")
        self.p = self.doc["pages"][0]
        self.layout = self.p["layouts"]["rows"]

    def test_same_labels_block_native_and_measured(self):
        self.layout["second"] = self.layout["first"].copy()
        with self.assertRaisesRegex(ValueError, "first and second"):
            check(self.doc, self.p, "rows", self.layout)
        ink = {b["id"]: {"fragments": [self.layout[b["id"]]]} for b in self.p["blocks"]}
        with self.assertRaisesRegex(ValueError, "first and second"):
            check(self.doc, self.p, "rows", self.layout, ink)
        with tempfile.TemporaryDirectory() as root:
            deck = Path(root) / "overlap.pptx"
            layouts = {self.p["id"]: self.layout}
            build(self.doc, layouts, deck)
            with self.assertRaisesRegex(ValueError, "first and second"):
                audit(self.doc, layouts, deck)

    def test_exceptions_are_exact_pairs_and_layouts(self):
        self.layout["second"] = self.layout["first"].copy()
        self.p["intentional_overlaps"] = [
            {"layout": "columns", "objects": ["first", "second"], "reason": "same-word shadow"}
        ]
        with self.assertRaisesRegex(ValueError, "overlap between"):
            check(self.doc, self.p, "rows", self.layout)
        self.p["intentional_overlaps"][0]["layout"] = "rows"
        check(self.doc, self.p, "rows", self.layout)
        self.p["intentional_overlaps"][0]["reason"] = ""
        with self.assertRaisesRegex(ValueError, "Explain"):
            check(self.doc, self.p, "rows", self.layout)

    def test_whitespace_and_decorations_are_not_collisions(self):
        self.layout["second"] = self.layout["first"].copy()
        self.doc["roles"]["label"]["size"] = 14
        next(b for b in self.p["blocks"] if b["id"] == "second")["style"] = {"align": "right"}
        self.p["blocks"].append({"kind": "rect", "id": "plate"})
        self.layout["plate"] = self.layout["first"].copy()
        check(self.doc, self.p, "rows", self.layout)

    def test_missing_photo_hard_filters_both_paths(self):
        legacy = {"title": "手作工艺与材质刻槽的细节", "items": []}
        self.assertIsNone(select(legacy, {"request": "工艺"}, {"composition": "pairs"}))
        self.p["reading_task"] = legacy["title"]
        self.assertEqual(plan(self.doc, self.p)["status"], "no-match")

    def test_record_distinguishes_guidance_from_applied(self):
        self.p["reading_task"] = "查阅职责和执行条款"
        b = {
            "id": "conditions",
            "kind": "table",
            "rows": [
                ["岗位", "职责"],
                [
                    "记录人",
                    "记录本次取样中的判断、负责人、复查时间和交接过程，保留可供下一班核查的原始说明。",
                ],
            ],
            "widths": [1, 3],
        }
        self.p["blocks"].append(b)
        picked = plan(self.doc, self.p)
        self.assertEqual((picked["operation"], picked["status"]), ("record", "applied"))
        self.assertEqual(picked["changes"][0]["object"], "conditions")
        self.assertEqual(b["prose_columns"], [1])
        self.assertEqual(plan(self.doc, self.p)["status"], "guidance")

    def test_photo_change_reaches_reopened_native_crop(self):
        with tempfile.TemporaryDirectory() as root:
            photo = Path(root) / "evidence.png"
            Image.new("RGB", (800, 400), "blue").save(photo)
            self.p["reading_task"] = "手作工艺的材质和手部细节"
            self.p["layouts"] = {"rows": self.layout}
            self.p["blocks"].append(
                {"id": "evidence", "kind": "photo", "_path": photo, "subject_point": [0.85, 0.5]}
            )
            self.layout["evidence"] = [710, 400, 120, 120]
            pick = plan(self.doc, self.p)
            self.assertEqual(pick["operation"], "detail")
            self.assertEqual(pick["changes"][0]["object"], "evidence")
            deck = Path(root) / "photo.pptx"
            layouts = {self.p["id"]: self.layout}
            build(self.doc, layouts, deck)
            audit(self.doc, layouts, deck)
            pic = next(s for s in Presentation(deck).slides[0].shapes if s.name == "evidence")
            self.assertAlmostEqual(pic.crop_left, 0.50, places=4)

    def test_matching_is_possible_before_drawing_layouts(self):
        self.p.pop("layouts")
        self.p["reading_task"] = "对照异常记录"
        self.p["blocks"].append(
            {
                "id": "data",
                "kind": "table",
                "widths": [1, 1],
                "rows": [["项", "数量"], ["A", "1"]],
                "evidence_row": 1,
            }
        )
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "material.json"
            path.write_text(json.dumps(self.doc), encoding="utf-8")
            d = load(path, planning=True)
            pick = plan(d, d["pages"][0])
            self.assertEqual(pick["operation"], "exception")
            self.assertEqual(pick["changes"][0]["after"], [1])
            with self.assertRaisesRegex(ValueError, "needs a layout"):
                load(path)
