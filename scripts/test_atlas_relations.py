"""Regression cases for selecting a structural reference from business vocabulary."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from find_model import P, run, search


class StructuralRetrieval(unittest.TestCase):
    def test_reference_and_limit(self):
        examples = [
            ("发动机 发电机 驱动电机 车轮", "F20", "SYN-F20"),
            ("能量流", "F20", "SYN-F20"),
            ("drive energy flow", "F20", "SYN-F20"),
            ("查 → 补 → 追", "F13", "SYN-F13"),
            ("反馈 复测 闭环", "F07", "SYN-F07-SINGLE"),
            ("查 补 追：复测后更新问题组", "F07", "SYN-F07-SINGLE"),
            ("证据 支撑 结论", "F05", "SYN-F05"),
            ("四冲程", "F13", "SYN-F13-STATE"),
        ]
        for query, family, preferred in examples:
            with self.subTest(query=query):
                data = search(query, limit=1, grouped=True)
                self.assertEqual(data["status"], "structural_reference")
                self.assertEqual(data["candidates"][0]["family"], family)
                self.assertEqual(data["candidates"][0]["candidate"]["id"], preferred)
                self.assertTrue(data["routes"][0]["verify"])
                self.assertNotIn("edges", data)
                self.assertEqual(run(query, limit=1)[0]["id"], preferred)
        self.assertEqual(search("四冲程和二冲程的区别", grouped=True)["candidates"][0]["family"], "F15")
        self.assertEqual(search("四冲程与能量流")["status"], "multiple_relations")

    def test_catalog_and_honest_miss(self):
        entries = {row["id"]: row["family"] for file in P.glob("*-catalog.json")
                   for row in json.loads(file.read_text(encoding="utf-8"))["entries"]}
        routes = json.loads((P / "retrieval-routes.json").read_text(encoding="utf-8"))
        for rule in routes:
            self.assertEqual(entries[rule["prefer"]], rule["family"])
        for query in ("磷光噪声谱z58", "查"):
            self.assertEqual(search(query)["status"], "no_candidates")
            self.assertEqual(run(query), [])
        self.assertFalse(run("能量流", batch="B01"))
        self.assertEqual(run(family="F13", batch="B02"), run(family="F13", batch="workflows"))

    def test_checked_relation_before_keyword_miss(self):
        graph = {"kind": "sequence", "order": ["a","b"],
                 "nodes": [{"id":"a","label":"甲"},{"id":"b","label":"乙"}],
                 "edges": [{"from":"a","to":"b","meaning":"先后"}]}
        with tempfile.TemporaryDirectory() as temp:
            graph_path = Path(temp) / "relation.json"
            graph_path.write_text(json.dumps(graph), encoding="utf-8")
            output = subprocess.check_output([sys.executable, "-X", "utf8",
                str(Path(__file__).with_name("find_model.py")), "--query", "磷光噪声谱z58",
                "--relation", str(graph_path), "--explain", "--limit", "1"])
            result = json.loads(output)
            self.assertEqual(result["status"], "validated_family")
            self.assertEqual(result["candidates"][0]["family"], "F13")


if __name__ == "__main__":
    unittest.main()

