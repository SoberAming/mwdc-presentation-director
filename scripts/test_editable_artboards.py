"""Regression cases unique to mixing browser proofs and editable native pages."""

from argparse import Namespace
from copy import deepcopy
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch
from artboard_model import crop, demand, load, needs_browser
from artboard_project import page_hash, run
from artboard_web import BrowserUnavailable


class Artboards(unittest.TestCase):
    def setUp(self):
        self.example = Path(__file__).resolve().parents[1] / "examples/editable-artboards.json"
        self.doc = load(self.example)
        self.page = self.doc["pages"][0]

    def test_choice_is_independent_of_future_slides(self):
        expected = page_hash(self.doc, self.page)
        self.page["choice"] = "columns"
        self.doc["pages"].append({"id": "new"})
        self.assertEqual(expected, page_hash(self.doc, self.page))
        self.page["blocks"][1]["text"] += " changed"
        self.assertNotEqual(expected, page_hash(self.doc, self.page))

    def test_auto_route_and_crop(self):
        self.assertFalse(needs_browser({"blocks": [{"kind": "table"}], "layouts": {"main": {}}}))
        self.assertTrue(needs_browser({"blocks": [{"kind": "photo"}], "layouts": {"main": {}}}))
        self.assertEqual(crop(2, 1, [1, 0.5]), (0.5, 0, 0, 0))
        self.assertEqual(crop(0.5, 1, [0.5, 1]), (0, 0.5, 0, 0))

    def test_native_fallback_and_mandatory_browser(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            spec = folder / "input.json"
            p = self.page
            p["layouts"] = {"rows": p["layouts"]["rows"]}
            p["blocks"][0]["fit_height"] = True
            args = Namespace(action="build", artboards=spec, preview_native=False, trial_receipt=[])
            for route in ("auto", "browser"):
                p["route"] = route
                spec.write_text(json.dumps(self.doc), encoding="utf-8")
                with patch(
                    "artboard_project.browser_session",
                    side_effect=BrowserUnavailable("disabled for test"),
                ):
                    if route == "browser":
                        with self.assertRaises(BrowserUnavailable):
                            run(args, folder)
                    else:
                        run(args, folder)
                        receipt = json.loads((folder / "receipt.json").read_text())
                        self.assertEqual(receipt["routes"]["compare"]["used"], "native")
                        self.assertIn("disabled", receipt["routes"]["compare"]["fallback"])
                        verify = deepcopy(args)
                        verify.action = "verify"
                        run(verify, folder)
                        (folder / "final.pptx").write_bytes(b"unrelated")
                        with self.assertRaisesRegex(ValueError, "changed"):
                            run(verify, folder)

    def test_unproved_choice_is_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            args = Namespace(
                action="build", artboards=self.example, preview_native=False, trial_receipt=[]
            )
            with self.assertRaisesRegex(ValueError, "matching"):
                run(args, Path(root))
