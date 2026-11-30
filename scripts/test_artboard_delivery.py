"""Regression checks for shared surfaces, role colors, chart scales and final-file identity."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pptx import Presentation
import artboard_appearance as appearance
from artboard_model import axis_step, sha
from artboard_web import chart_svg
from slide_delivery import identity, inventory, verify_identity


class DeliveryTests(TestCase):
    def test_texture_and_fallback_share_the_web_surface(self):
        settings = {"kind":"soft-light", "color":"F9F7F5", "light":"DDCDBB", "focal":[.85,.3],
                    "quiet":[.04,.12,.5,.7], "strength":.6, "angle":35}
        page = {"background":"F9F7F5", "_surface":settings}
        bitmap = appearance.background(page, [1280,720])
        self.assertTrue(bitmap.startswith(b"\x89PNG"))
        self.assertEqual(bitmap, appearance.background(page,[1280,720]))
        with patch.object(appearance, "material_bytes", side_effect=OSError("unavailable")):
            self.assertIn("linear-gradient(55deg", appearance.web_surface(page,[1280,720]))
        self.assertEqual(settings["fallback"],"OSError")
        self.assertEqual(page["background_end"],settings["light"])

    def test_reading_zone_and_text_role_contrast(self):
        page = {"blocks":[{"kind":"text","id":"body"}],
                "layouts":{"one":{"body":[650,190,510,360]}}}
        self.assertGreater(appearance.reading_field(page,[1280,720])[0],.45)
        for ground in ["F2EFE8","13211D"]:
            roles = appearance.palette("DCB49A",ground)
            for key in ("ink","muted","accent"):
                self.assertGreaterEqual(appearance.contrast(roles[key],ground),4.5)

    def test_count_axes_and_percentage_axes(self):
        count = {"categories":["A","B"],"values":[3,1],"max":5,"excel_format":"0","label":"records"}
        self.assertEqual(axis_step(count)%1,0)
        self.assertNotIn("1.7",chart_svg(count,{"ink":"000000","size":12},500,250))
        self.assertEqual(axis_step(dict(count,max=.6,values=[.1,.4],excel_format="0%")),.6/3)
        with self.assertRaisesRegex(ValueError,"whole"):
            axis_step(dict(count,major_unit=.5))
        with self.assertRaisesRegex(ValueError,"many"):
            axis_step(dict(count,integer_ticks=False,major_unit=.000001))

    def test_modified_final_and_wrong_producer_are_refused(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            deck = Presentation()
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            slide.shapes.add_textbox(0,0,700000,140000).text="Decision"
            path = folder / "renamed.pptx"
            deck.save(path)
            producer = folder / "receipt.json"
            producer.write_text(json.dumps({"pptx_sha256":sha(path)}))
            receipt = {"schema":"pptx-delivery/1","kind":"skill_build","skill":identity(),
                       "pptx_sha256":sha(path),"objects":inventory(path),"build_receipt_sha256":sha(producer)}
            out = folder / "delivery.json"
            out.write_text(json.dumps(receipt))
            verify_identity(path,out)
            producer.write_text("{}")
            with self.assertRaisesRegex(ValueError, "Build receipt"):
                verify_identity(path,out)
            slide.shapes[0].text="Different decision"
            deck.save(path)
            with self.assertRaisesRegex(ValueError, "bytes differ"):
                verify_identity(path,out)
