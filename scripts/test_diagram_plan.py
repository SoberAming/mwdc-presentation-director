"""Regression coverage for declared relations and final native objects."""

import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches

from diagram_plan_audit import audit
from pptx_audit import NS, line_endpoints


class DiagramPlanTests(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.root = Path(self.workspace.name)
        self.deck = self.root / "example.pptx"
        self.plan = self.root / "diagram-plan.json"
        ppt = Presentation()
        slide = ppt.slides.add_slide(ppt.slide_layouts[6])
        group = slide.shapes.add_group_shape()
        for shapes, name, index in [(group.shapes, "Row axis", 0), (group.shapes, "Column axis", 1)]:
            box = shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(index + 1), Inches(1), Inches(1), Inches(0.5))
            box.name = name
            box.text = name
        group.name = "Matrix group"
        table = slide.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(4), Inches(1))
        table.name = "Access outcomes"
        series = CategoryChartData()
        series.categories = ["A", "B"]
        series.add_series("Evidence", [2, 5])
        chart = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(4),
                                       Inches(4), Inches(2), series)
        chart.name = "Observed counts"
        flow = ppt.slides.add_slide(ppt.slide_layouts[6])
        for index, name in enumerate(("Intake", "Verify", "Release")):
            el = flow.shapes.add_textbox(Inches(index + 1), Inches(1), Inches(1), Inches(1))
            el.name = name
            el.text = name
        ppt.save(self.deck)

    def evaluate(self, *entries):
        self.plan.write_text(json.dumps({"slides": entries}), encoding="utf-8")
        return audit(self.deck, self.plan)

    def matrix(self, **overrides):
        return dict(
            {
                "slide": 1, "relation": "matrix", "family": "F15", "reference": "SYN-F15",
                "source": "Collection use register", "question": "Which use is allowed by source?",
                "mode": "native", "objects": ["Row axis", "Column axis", "Access outcomes"],
            },
            **overrides,
        )

    def test_matrix_axes_inside_group_and_native_table(self):
        report = self.evaluate(self.matrix())
        self.assertEqual(report["status"], "PASS_PLAN_AND_OBJECTS_ONLY")
        self.assertEqual(report["native_objects_checked"], 3)

    def test_project_can_supply_historical_catalog(self):
        entry = self.matrix(reference="LEGACY-8")
        self.assertEqual(self.evaluate(entry)["status"], "FAIL")
        with tempfile.TemporaryDirectory() as local_atlas:
            catalog = {
                "batch": "legacy",
                "entries": [{"id": "LEGACY-8", "page": 8}],
                "families": [{"id": "F15", "source_pages": [8]}],
            }
            Path(local_atlas, "legacy-catalog.json").write_text(
                json.dumps(catalog), encoding="utf-8"
            )
            result = audit(self.deck, self.plan, atlas_dir=local_atlas)
        self.assertEqual(result["status"], "PASS_PLAN_AND_OBJECTS_ONLY")

    def test_matrix_does_not_accept_flow_family(self):
        report = self.evaluate(self.matrix(family="F13", reference="SYN-F13"))
        self.assertTrue(any("cannot be used for matrix" in error for error in report["errors"]))

    def test_missing_wrong_reference_or_decorative_object_fails(self):
        for entry in (
            self.matrix(reference="SYN-F13"),
            self.matrix(reference="SYN-missing"),
            self.matrix(objects=["Row axis", "Absent column"]),
            self.matrix(objects=["Access outcomes", "Matrix group"]),
            self.matrix(objects=["Row axis", "Row axis"]),
        ):
            with self.subTest(entry=entry):
                self.assertEqual(self.evaluate(entry)["status"], "FAIL")

    def test_pure_sequence_and_explained_plain_can_pass(self):
        sequence = {
            "slide": 2, "relation": "sequence", "family": "F13", "reference": "SYN-F13",
            "source": "Handling order", "question": "What must occur before release?",
            "mode": "native", "objects": ["Intake", "Verify", "Release"],
        }
        plain = {
            "slide": 1, "relation": "comparison", "source": "Access outcome records",
            "question": "Can each outcome be looked up directly?",
            "mode": "plain", "reason": "The native table permits direct lookup of independent conditions.",
        }
        self.assertEqual(self.evaluate(sequence)["status"], "PASS_PLAN_AND_OBJECTS_ONLY")
        self.assertEqual(self.evaluate(plain)["status"], "PASS_PLAN_AND_OBJECTS_ONLY")
        self.assertEqual(self.evaluate(dict(plain, reason=""))["status"], "FAIL")

    def test_original_native_redraw_requires_reason(self):
        original = self.matrix(
            relation="evidence", family="F22", reference="original",
            objects=["Observed counts", "Access outcomes"],
        )
        self.assertEqual(self.evaluate(original)["status"], "FAIL")
        original["reason"] = "The source has common categories but different measurements; two panels keep units distinct."
        self.assertEqual(self.evaluate(original)["status"], "PASS_PLAN_AND_OBJECTS_ONLY")

    def test_artifact_tool_native_preset_uses_same_direction_as_pptxgenjs(self):
        transform = ET.Element("xfrm", {"flipH": "1", "flipV": "1"})
        for preset in ("line", "straightConnector1"):
            edge = ET.fromstring(
                f'<p:cxnSp xmlns:p="{NS["p"]}" xmlns:a="{NS["a"]}">'
                f'<p:spPr><a:prstGeom prst="{preset}"/></p:spPr></p:cxnSp>'
            )
            self.assertEqual(line_endpoints(edge, (1, 2, 3, 4), transform), ((4, 6), (1, 2)))


if __name__ == "__main__":
    unittest.main()
