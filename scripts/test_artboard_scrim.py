"""Exercise the photo scrim through the actual HTML and PowerPoint writers."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image
from pptx import Presentation
from artboard_native import audit, build
from artboard_scrim import ANGLES, LABEL, fit, validate
from artboard_web import html


class ScrimTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        photo = self.root / "bright.png"
        Image.new("RGB", (600,300), "#ededed").save(photo)
        self.areas = {"photo":[0,0,600,300], "title":[35,90,265,65]}
        self.page = {
            "id":"one",
            "blocks":[{"id":"photo","kind":"photo","_path":photo},
                      {"id":"title","kind":"text","text":"A quiet route","style":{"ink":"FFF8EF","size":34}}],
            "scrim":{"photo":"photo","targets":["title"],"direction":"left","protect":[[480,40,105,170]]},
            "layouts":{"first":self.areas},
        }
        self.project = {"pages":[self.page],"canvas":[600,300]}

    def test_native_and_web_use_same_adjustable_layer(self):
        validate(self.page)
        decision = fit(self.project,self.page,self.areas)
        self.assertLess(decision["before_estimate"], 1.3)
        self.assertGreaterEqual(decision["after_estimate"], 4.5)
        self.assertLessEqual(decision["fade_end"],80000)
        preview = html(self.project,self.page,"first")
        self.assertLess(preview.index('data-id="photo"'),preview.index('linear-gradient(to right'))
        self.assertLess(preview.index('linear-gradient(to right'),preview.index('data-id="title"'))
        original = self.root/"native.pptx"
        build(self.project,{"one":self.areas},original)
        self.assertEqual(audit(self.project,{"one":self.areas},original),{"pages":1,"objects":3})
        deck = Presentation(original)
        self.assertEqual([s.name for s in deck.slides[0].shapes],["photo",LABEL,"title"])
        self.assertEqual(deck.slides[0].shapes[0].image.blob,self.page["blocks"][0]["_path"].read_bytes())

    def test_dark_text_over_light_background_does_not_need_extra_opacity(self):
        self.page["blocks"][1]["style"]["ink"]="151515"
        decision=fit(self.project,self.page,self.areas)
        self.assertEqual(decision["strength"],0)
        self.assertFalse(decision["review"])

    def test_foreground_protection_and_invalid_specs(self):
        self.page["scrim"]["protect"]=[[195,105,75,58]]
        with self.assertRaisesRegex(ValueError,"fade before the subject"):
            fit(self.project,self.page,self.areas)
        self.page["scrim"]["targets"]=["photo"]
        with self.assertRaisesRegex(ValueError,"text target"):
            validate(self.page)

    def test_explicit_right_and_vertical_directions_round_trip(self):
        self.page["scrim"].pop("protect")
        self.areas["title"] = [155, 90, 265, 65]
        for side in ("right", "top", "bottom"):
            with self.subTest(side=side):
                self.page["scrim"].update(direction=side,color="172030",strength=.55)
                decision=fit(self.project,self.page,self.areas)
                self.assertEqual(decision["direction"],side)
                out=self.root/(side+".pptx")
                build(self.project,{"one":self.areas},out)
                self.assertEqual(Presentation(out).slides[0].shapes[1].fill.gradient_angle,ANGLES[side])
