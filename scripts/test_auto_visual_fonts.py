"""Check normal launcher font selection and reproduce it from a build receipt."""

from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from build_visual_spec import build
from plan_visual_fonts import effective_sha, fonts_from_receipt, resolve_default_fonts
from run_visual_spec import main
from test_visual_spec_background import fixture
from verify_visual_spec import verify


def example_plan(profile, texts, _rows, _locks, *, preferences, weights):
    assert texts["title"] and weights["title"] == 400
    assert preferences["title"]["cjk"][0] == ("STZhongsong" if profile == "editorial-book" else "DengXian")
    output = {}
    for role in ("title", "subtitle", "label", "body", "number"):
        if role in ("subtitle", "number"):
            choices = {"cjk": {"status": "not_required"}, "latin": {"status": "not_required"}}
        else:
            family = preferences[role]["cjk"][0]
            choices = {"cjk": {"status": "installed_glyphs_checked", "family": family},
                       "latin": {"status": "no_verified_static_face"}}
        output[role] = {"fonts": choices}
    return {"roles": output}


class AutoVisualFontsTests(unittest.TestCase):
    def setUp(self):
        self.brief, self.contract = fixture()
        self.contract["roles"][self.brief["pages"][0]["role"]]["title_weight"] = "regular"
        self.contract["roles"][self.brief["pages"][1]["role"]]["title_weight"] = "regular"

    def test_launcher_defaults_and_exact_replay(self):
        for args, flags in (
            (["build"], ["--auto-background", "--auto-fonts"]),
            (["build", "--exact-fonts"], ["--auto-background"]),
            (["build", "--exact-backgrounds"], []),
            (["verify"], ["--auto-background"]),
            (["verify", "--exact-backgrounds"], ["--exact-fonts"]),
            (["review"], []),
        ):
            with self.subTest(args=args), patch("sys.argv", ["runner", *args]), (
                patch("run_visual_spec.compatible_python", return_value={"python": "py"})
            ), patch("run_visual_spec.subprocess.call", return_value=0) as execute:
                self.assertEqual(main(), 0)
                self.assertEqual(execute.call_args.args[0][3:], flags)

    def test_task_direction_changes_editable_font_faces(self):
        with patch("plan_visual_fonts.typography.inventory", return_value=[]), (
            patch("plan_visual_fonts.typography.plan", side_effect=example_plan)
        ):
            for direction, wanted in (("editorial-book", "STZhongsong"), ("industrial", "DengXian")):
                brief = dict(self.brief, visual_direction=direction)
                spec = deepcopy(self.contract)
                receipt = resolve_default_fonts(brief, spec)
                self.assertEqual(receipt["profile"], direction)
                self.assertEqual(receipt["profile_reason"], "visual_direction")
                self.assertEqual(spec["typography"]["faces"]["title"]["east_asian"], wanted)
                self.assertEqual(receipt["roles"]["body"]["latin"], "existing_family_unverified")

    def test_build_and_verify_plan_without_looking_up_fonts_again(self):
        brief = dict(self.brief, visual_direction="editorial-book")
        spec = deepcopy(self.contract)
        spec["typography"]["faces"] = {"node": {"east_asian": "Explicit Font"}}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = Namespace(brief=root/"brief.json", contract=root/"contract.json",
                             out=root/"demo.pptx", deck=root/"demo.pptx", receipt=root/"build.json",
                             skill_root=None, check=False, auto_fonts=True, auto_background=True)
            for path, data in ((args.brief, brief), (args.contract, spec)):
                path.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
            with patch("plan_visual_fonts.typography.inventory", return_value=[]), (
                patch("plan_visual_fonts.typography.plan", side_effect=example_plan)
            ), redirect_stdout(StringIO()):
                build(args)
            original = args.contract.read_bytes()
            with patch("plan_visual_fonts.typography.inventory", side_effect=AssertionError("verify must not scan")):
                report = verify(args, brief, {})
            self.assertEqual(report["status"], "PASS_STRUCTURAL_ONLY")
            self.assertEqual(report["used_typography"]["faces"]["node"]["east_asian"], "Explicit Font")
            self.assertEqual(report["font_selection"]["roles"]["node"]["east_asian"], "explicit_contract")
            self.assertEqual(args.contract.read_bytes(), original)
            receipt = json.loads(args.receipt.read_text("utf-8"))
            receipt["used_typography"]["faces"]["node"]["east_asian"] = "Tampered"
            receipt["font_selection"]["effective_spec_sha256"] = effective_sha(dict(spec, typography=receipt["used_typography"]))
            with self.assertRaisesRegex(ValueError, "font selection receipt disagrees"):
                fonts_from_receipt(brief, spec, receipt)

    def test_locked_families_do_not_trigger_inventory(self):
        brief = dict(self.brief, visual_direction="industrial")
        spec = deepcopy(self.contract)
        spec["typography"]["font_selection"] = {"mode": "locked"}
        unchanged = deepcopy(spec)
        with patch("plan_visual_fonts.typography.inventory", side_effect=AssertionError("font lock")):
            record = resolve_default_fonts(brief, spec)
        self.assertEqual(record["result"], "contract_locked")
        self.assertEqual(spec, unchanged)


if __name__ == "__main__":
    unittest.main()
