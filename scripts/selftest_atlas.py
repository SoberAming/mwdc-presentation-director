"""Verify original cases, retrieval and native direction fixtures."""

import copy
import json
from pathlib import Path
import unittest

from find_model import run
from pptx_audit import audit


ROOT = Path(__file__).resolve().parents[1]
ATLAS = ROOT / "references" / "visual-atlas"


class Atlas(unittest.TestCase):
    def test_catalog(self):
        catalog = json.loads((ATLAS / "original-catalog.json").read_text(encoding="utf-8"))
        registry = json.loads((ATLAS / "family-registry.json").read_text(encoding="utf-8"))
        entries = catalog["entries"]
        families = {row["id"] for row in registry["families"]}
        self.assertEqual(families, {f"F{number:02d}" for number in range(1, 23)})
        self.assertEqual({row["family"] for row in entries}, families)
        self.assertEqual(len(entries), len({row["id"] for row in entries}))
        self.assertTrue(all(row["id"].startswith(f"SYN-{row['family']}") for row in entries))
        self.assertEqual(catalog["case_origin"], "original synthetic examples")
        for row in entries:
            self.assertTrue(all(row[field].strip() for field in (
                "name", "relation", "observed_structure", "review_rule")))

    def test_retrieval(self):
        for query, family in (("跨部门 交接", "F16"), ("客户旅程 触点", "F18"),
                              ("收敛 发散", "F09"), ("诊断 策略 映射", "F19"),
                              ("条件 分支", "F17")):
            results = run(query, limit=5, grouped=True)
            self.assertIn(family, [row["family"] for row in results], query)
        sequence = run(family="F13", batch="workflows", limit=100)
        self.assertEqual({"SYN-F13", "SYN-F13-STATE"}, {row["id"] for row in sequence})

    def test_native_edges(self):
        for group, expected in [("01", 15), ("02", 26)]:
            with self.subTest(group=group):
                folder = ROOT / f"examples/batch-{group}/verified"
                deck = folder / f"B{group}-editable-diagrams.pptx"
                manifest = json.loads((folder / "edges.json").read_text(encoding="utf-8"))
                report = audit(deck, manifest)
                self.assertFalse(report["errors"], report)
                self.assertEqual(report["edges_checked"], expected)
                reversed_manifest = copy.deepcopy(manifest)
                edge = reversed_manifest["edges"][0]
                edge["from"], edge["to"] = edge["to"], edge["from"]
                self.assertTrue(audit(deck, reversed_manifest)["errors"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
