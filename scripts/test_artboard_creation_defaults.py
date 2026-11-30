"""Keep ordinary drafting flexible while replaying approved and historical artboards."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.enum.dml import MSO_FILL

from artboard_appearance import appearance_receipt, contrast, mix
from artboard_cases import plan
from artboard_model import asset_hashes, load, sha
from artboard_native import build
from artboard_project import run
from artboard_scrim import LABEL, fit


def text(key, copy, **style):
    return {
        "id": key,
        "kind": "text",
        "text": copy,
        "style": {"font": "Arial", "font_latin": "Arial", "ink": "243236", **style},
    }


def page(key, role, blocks, layout, surface=None):
    result = {
        "id": key,
        "page_role": role,
        "route": "native",
        "background": "FAF5EE",
        "blocks": blocks,
        "layouts": {"single": layout},
    }
    if surface is not None:
        result["surface"] = surface
    return result


class CreationDefaultTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        photo = self.root / "header.png"
        source = Image.new("RGB", (640, 360), "lightyellow")
        ImageDraw.Draw(source).rectangle((430, 0, 639, 359), fill="darkslategray")
        source.save(photo)
        title = text("title", "Prepare the rehearsal", size=40, bold=True)
        proof_table = {
            "id": "intervals",
            "kind": "table",
            "rows": [["Item", "Owner"], ["Check supply", "Host"]],
            "widths": [1, 1],
            "style": {"font": "Arial", "font_latin": "Arial"},
        }
        self.raw = {
            "format": "editable-artboards/1",
            "canvas": [640, 360],
            "request": "请根据素材做一份供志愿者练习使用的演示文稿。",
            "pages": [
                page(
                    "opening",
                    "cover",
                    [
                        {"id": "photo", "kind": "photo", "src": photo.name},
                        text("title", "A clear start", ink="FFFFFF", size=46, bold=True),
                    ],
                    {"photo": [0, 0, 640, 360], "title": [36, 108, 275, 76]},
                    {"kind": "flat"},
                ),
                page(
                    "plan",
                    "body",
                    [title, text("summary", "Set out the supplies before noon", size=22)],
                    {"title": [40, 36, 470, 66], "summary": [40, 138, 430, 60]},
                    {"kind": "flat"},
                ),
                page(
                    "evidence",
                    "evidence",
                    [text("title", "Check each owner", size=40), proof_table],
                    {"title": [40, 35, 510, 68], "intervals": [40, 142, 510, 166]},
                    {"kind": "flat"},
                ),
            ],
        }
        self.raw["pages"][0]["scrim"] = {
            "photo": "photo",
            "targets": ["title"],
            "direction": "left",
            "protect": [[430, 0, 210, 360]],
        }
        for item in self.raw["pages"]:
            item["frame_locked"] = True
        self.spec = self.root / "artboards.json"

    def save(self):
        self.spec.write_text(json.dumps(self.raw, ensure_ascii=False), encoding="utf-8")

    def render(self, doc, target):
        layouts = {p["id"]: p["layouts"]["single"] for p in doc["pages"]}
        build(doc, layouts, target)
        return layouts

    def test_ordinary_request_repairs_blanket_lock_and_flat_defaults(self):
        self.save()
        old = load(self.spec, enable_creation=False)
        new = load(self.spec)
        before = appearance_receipt(old)
        after = appearance_receipt(new)
        self.assertEqual(
            [before[k]["surface"]["kind"] for k in ("opening", "plan", "evidence")],
            ["flat", "flat", "flat"],
        )
        self.assertTrue(all(p.get("frame_locked") for p in old["pages"]))
        self.assertTrue(all(not p.get("frame_locked") for p in new["pages"]))
        self.assertEqual(plan(old, old["pages"][1])["status"], "disabled")
        self.assertNotEqual(plan(new, new["pages"][1])["status"], "disabled")
        self.assertEqual(after["opening"]["surface"]["kind"], "flat")
        self.assertEqual(after["evidence"]["surface"]["kind"], "flat")
        self.assertEqual(after["plan"]["surface"]["kind"], "soft-light")
        self.assertTrue(after["plan"]["background_sha256"])
        self.assertTrue(after["plan"]["design_decision"])
        self.assertEqual(after["plan"]["palette"]["paper"], "FAF5EE")

        before_path, after_path = self.root / "old.pptx", self.root / "new.pptx"
        self.render(old, before_path)
        self.render(new, after_path)
        before_deck, after_deck = Presentation(before_path), Presentation(after_path)
        self.assertEqual(before_deck.slides[1].background.fill.type, MSO_FILL.SOLID)
        self.assertEqual(after_deck.slides[1].background.fill.type, MSO_FILL.PICTURE)
        self.assertEqual(after_deck.slides[2].background.fill.type, MSO_FILL.SOLID)
        for a,b in zip(before_deck.slides,after_deck.slides):
            self.assertEqual(
                [(s.name,s.shape_type,s.left,s.top,s.width,s.height) for s in a.shapes],
                [(s.name,s.shape_type,s.left,s.top,s.width,s.height) for s in b.shapes],
            )
        after_cover = {s.name: s for s in after_deck.slides[0].shapes}
        self.assertTrue(after_cover[LABEL].fill.gradient_stops)
        self.assertEqual(after_cover["photo"].image.blob, (self.root / "header.png").read_bytes())
        self.assertEqual(after_cover["title"].text, "A clear start")
        self.assertEqual(after_deck.slides[2].shapes[1].table.cell(1, 0).text, "Check supply")
        self.assertEqual(after_deck.slides[1].shapes[0].text_frame.paragraphs[0].runs[0].font.name, "Arial")

    def test_plain_base_color_does_not_select_a_flat_surface(self):
        ordinary = self.raw["pages"][1]
        ordinary.pop("surface")
        self.save()
        old = appearance_receipt(load(self.spec, enable_creation=False))["plan"]
        new = appearance_receipt(load(self.spec))["plan"]
        self.assertEqual(old["surface"]["kind"], "flat")
        self.assertNotEqual(new["surface"]["kind"], "flat")
        self.assertEqual(new["surface"]["color"], old["surface"]["color"])

    def test_automatic_roles_remain_readable_over_the_lighting_envelope(self):
        self.raw["visual_design"] = {"brand_color":"527764"}
        self.raw["pages"][1]["blocks"][1]["style"]["ink"] = "$accent"
        self.save()
        doc = load(self.spec)
        observed = appearance_receipt(doc)["plan"]
        surface = observed["surface"]
        peak = mix(surface["color"], surface["light"], surface["strength"])
        actual = doc["pages"][1]["blocks"][1]["style"]["ink"]
        self.assertIn("accent", observed["design_decision"]["text_colors_adjusted"])
        self.assertGreaterEqual(contrast(actual, peak), 4.5)

    def test_approved_master_and_intentional_quiet_page_are_respected(self):
        cover, ordinary, _ = self.raw["pages"]
        cover["frame_lock"] = {"source": "existing-master", "reason": "Approved template geometry"}
        ordinary["surface"]["reason"] = "Requested quiet holding screen, matching the venue design"
        self.save()
        doc = load(self.spec)
        observed = appearance_receipt(doc)
        self.assertTrue(doc["pages"][0].get("frame_locked"))
        self.assertEqual(plan(doc, doc["pages"][0])["status"], "disabled")
        self.assertFalse(doc["pages"][1].get("frame_locked"))
        for name in ("opening", "plan"):
            self.assertEqual(observed[name]["surface"]["kind"], "flat")

    def test_revision_preserves_legacy_authored_layout(self):
        self.raw["design_intent"] = "revision"
        self.save()
        doc = load(self.spec)
        self.assertTrue(all(p.get("frame_locked") for p in doc["pages"]))
        self.assertEqual(appearance_receipt(doc)["plan"]["surface"]["kind"], "flat")

    def test_older_spec_without_a_request_keeps_its_authored_background(self):
        self.raw.pop("request")
        self.save()
        doc = load(self.spec)
        self.assertTrue(all(p.get("frame_locked") for p in doc["pages"]))
        self.assertEqual(appearance_receipt(doc)["plan"]["surface"]["kind"], "flat")

    def test_current_receipt_records_and_replays_the_default_policy(self):
        self.save()
        args = SimpleNamespace(
            action="build", artboards=self.spec, trial_receipt=[], preview_native=False
        )
        run(args, self.root)
        rec = json.loads((self.root / "receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["artboard_revision"], 4)
        self.assertEqual(
            rec["appearance"]["plan"]["design_decision"]["frame"], "released-unsourced"
        )
        self.assertEqual(rec["appearance"]["plan"]["surface"]["kind"], "soft-light")
        args.action = "verify"
        run(args, self.root)

    def test_revision_three_receipt_replays_the_old_appearance(self):
        self.save()
        old_doc = load(self.spec, enable_creation=False)
        picks = {p["id"]: plan(old_doc, p) for p in old_doc["pages"]}
        pptx = self.root / "final.pptx"
        bounds = self.render(old_doc, pptx)
        rec = {
            "artboard_revision": 3,
            "appearance": appearance_receipt(old_doc),
            "photo_scrims": {
                p["id"]: fit(old_doc, p, bounds[p["id"]]) for p in old_doc["pages"] if "scrim" in p
            },
            "source_sha256": sha(self.spec),
            "assets": asset_hashes(old_doc),
            "pptx_sha256": sha(pptx),
            "bounds": bounds,
            "reference_cases": picks,
        }
        (self.root / "receipt.json").write_text(json.dumps(rec), encoding="utf-8")
        args = SimpleNamespace(action="verify", artboards=self.spec)
        run(args, self.root)
