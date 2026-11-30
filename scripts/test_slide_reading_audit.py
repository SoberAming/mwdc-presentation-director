"""Check declared facts and object properties without treating approximations as failures."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_CONNECTOR
from pptx.util import Pt
from slide_reading_audit import audit, main


def example_checks():
    return {
        "target_fonts": ["Arial"],
        "checks": [
            {
                "id": "release",
                "type": "task",
                "pages": [2],
                "requires": [
                    {"label": "limit", "any_of": ["最多两段异响"]},
                    {"label": "witness", "any_of": ["双人复听"]},
                    {"label": "hold", "any_of": ["未满足即封存"]},
                ],
            },
            {
                "id": "handover",
                "type": "task",
                "pages": [1, 2],
                "scope": "group",
                "requires": [
                    {"label": "record", "any_of": ["借出编号"]},
                    {"label": "hold", "any_of": ["未满足即封存"]},
                ],
            },
            {
                "id": "body",
                "type": "text",
                "page": 2,
                "object": "tape",
                "min_pt": 18,
                "fonts": {"latin": ["Arial"]},
            },
            {
                "id": "counts",
                "type": "chart",
                "page": 1,
                "object": "chart",
                "legend": True,
                "integer_ticks": True,
            },
            {
                "id": "ledger",
                "type": "table",
                "page": 2,
                "object": "ledger",
                "rows": 3,
                "columns": 2,
                "min_pt": 15,
            },
            {
                "id": "wire",
                "type": "connector",
                "page": 2,
                "object": "wire",
                "avoid": ["tape"],
            },
        ],
    }


def make_fixture(path, broken=False):
    deck = Presentation()
    deck.slide_width, deck.slide_height = Pt(720), Pt(405)

    def paragraph(frame, text, size=20, face="Arial"):
        run = frame.paragraphs[0].add_run()
        run.text = text
        run.font.size = Pt(size)
        run.font.name = face

    def textbox(slide, name, text, x, y, w, h, size=20, face="Arial"):
        shape = slide.shapes.add_textbox(*(Pt(v) for v in (x, y, w, h)))
        shape.name = name
        paragraph(shape.text_frame, text, size, face)
        return shape

    first = deck.slides.add_slide(deck.slide_layouts[6])
    textbox(first, "register", "报时钟声音档案 · 借出编号", 30, 15, 604, 45, 28)
    if broken:
        textbox(first, "elsewhere", "未满足即封存", 35, 390, 290, 40)
    data = CategoryChartData()
    data.categories = ["原盘", "复本"]
    data.add_series("复听前", [3, 1])
    data.add_series("复听后", [2, 1])
    ch = first.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Pt(35), Pt(95), Pt(430), Pt(250), data
    )
    ch.name = "chart"
    ch.chart.has_legend = not broken
    ch.chart.value_axis.minimum_scale = 0
    ch.chart.value_axis.major_unit = 0.5 if broken else 1
    second = deck.slides.add_slide(deck.slide_layouts[6])
    textbox(
        second,
        "decision",
        "最多两段异响；双人复听" + ("。" if broken else "；未满足即封存。"),
        30,
        12,
        620,
        49,
        25,
    )
    textbox(
        second,
        "tape",
        "Archive ID 17",
        85,
        120,
        230,
        46,
        11 if broken else 20,
        "Uninstalled Tester" if broken else "Arial",
    )
    y = 130 if broken else 101
    edge = second.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Pt(35), Pt(y), Pt(355), Pt(y)
    )
    edge.name = "wire"
    table = second.shapes.add_table(3, 2, Pt(35), Pt(245), Pt(570), Pt(150))
    table.name = "ledger"
    for i, items in enumerate(
        [("借出编号", "复听结果"), ("A17", "两段异响"), ("A18", "需复核")]
    ):
        for j, value in enumerate(items):
            if broken and (i, j) == (1, 1):
                value = "复听备注需要经过现场人员逐段复核并填写完整说明才能交接。" * 5
            paragraph(
                table.table.cell(i, j).text_frame,
                value,
                11 if broken and (i, j) == (2, 1) else 16,
            )
    if broken:
        table.table.columns[1].width = Pt(52)
    deck.save(path)


class ReadingAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.good = self.base / "ok.pptx"
        self.bad = self.base / "bad.pptx"
        make_fixture(self.good)
        make_fixture(self.bad, True)
        self.spec = example_checks()

    def test_positive_and_all_declared_failures(self):
        self.assertEqual(audit(self.good, self.spec)["counts"], {"pass": 6})
        report = audit(self.bad, self.spec)
        results = {r["id"]: r for r in report["checks"]}
        self.assertEqual(results["handover"]["status"], "review")
        self.assertEqual(
            results["handover"]["issues"][0]["code"], "inspect_task_text_bounds"
        )
        self.assertEqual([i["label"] for i in results["release"]["issues"]], ["hold"])
        codes = {i["code"] for r in results.values() for i in r["issues"]}
        self.assertTrue(
            {
                "legend_presence",
                "fractional_axis_major_unit",
                "below_min_pt",
                "unexpected_explicit_face",
                "possible_target_font_substitution",
                "connector_intersects_text_frame",
                "possible_table_overflow",
            }
            <= codes
        )
        self.assertEqual(results["wire"]["status"], "review")

    def test_automatic_axis_and_theme_are_review(self):
        deck = Presentation(self.good)
        ch = next(s for s in deck.slides[0].shapes if s.has_chart).chart
        ch.value_axis.major_unit = None
        shape = next(s for s in deck.slides[1].shapes if s.name == "tape")
        f = shape.text_frame.paragraphs[0].runs[0].font
        f.name = None
        f.size = None
        deck.save(self.good)
        results = audit(self.good, self.spec)["checks"]
        self.assertEqual(results[2]["status"], "review")
        self.assertEqual(results[3]["status"], "review")

    def test_each_page_and_forbidden_cross_object_word_join(self):
        check = {
            "type": "task",
            "pages": [1, 2],
            "scope": "each",
            "requires": [{"label": "fragment", "any_of": ["借出编号最多两段异响"]}],
        }
        row = audit(self.good, {"checks": [check]})["checks"][0]
        self.assertEqual(len(row["issues"]), 2)

    def test_hidden_sources_do_not_satisfy_a_decision(self):
        deck = Presentation(self.good)
        decision = next(s for s in deck.slides[1].shapes if s.name == "decision")
        decision._element.xpath("./p:nvSpPr/p:cNvPr")[0].set("hidden", "1")
        deck.save(self.good)
        row = audit(self.good, {"checks": [self.spec["checks"][0]]})["checks"][0]
        self.assertEqual(len(row["issues"]), 3)

    def test_edge_contact_and_table_dimensions(self):
        deck = Presentation(self.good)
        wire = next(s for s in deck.slides[1].shapes if s.name == "wire")
        body = next(s for s in deck.slides[1].shapes if s.name == "tape")
        wire.top = body.top
        deck.save(self.good)
        spec = deepcopy(self.spec)
        spec["checks"][4]["rows"] = 4
        report = audit(self.good, spec)["checks"]
        self.assertEqual(report[4]["issues"][0]["code"], "table_dimension")
        self.assertEqual(report[5]["status"], "pass")

    def test_cli_protects_input_and_invalid_schema(self):
        cfg = self.base / "audit.json"
        cfg.write_text(json.dumps(self.spec))
        result = self.base / "out.json"

        def run(path, output):
            return main(
                ["--pptx", str(path), "--checks", str(cfg), "--out", str(output)]
            )

        self.assertEqual(run(self.good, result), 0)
        self.assertEqual(run(self.bad, result), 1)
        self.assertEqual(run(self.good, self.good), 2)
        changed = deepcopy(self.spec)
        changed["checks"][0]["scope"] = "maybe"
        with self.assertRaises(ValueError):
            audit(self.good, changed)


if __name__ == "__main__":
    unittest.main()
