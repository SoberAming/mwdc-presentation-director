"""Exercise bound elbows, vertical hierarchy and failure without changing the supplied deck."""
import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from lxml import etree as ET
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Pt

from native_links import NS, attribute, check_link, draw_link, one, run, shape_map
from pptx_audit import audit, check_report_path


def fixture(folder):
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    labels = [("Collection", 285, 70, MSO_SHAPE.OVAL),
              ("Field records", 90, 240, MSO_SHAPE.ROUNDED_RECTANGLE),
              ("Lab reports", 490, 240, MSO_SHAPE.RECTANGLE)]
    for name, x, y, kind in labels:
        shape = slide.shapes.add_shape(kind, Pt(x), Pt(y), Pt(120), Pt(48))
        shape.name = name
        shape.text = name
    deck.slides.add_slide(deck.slide_layouts[6])
    source = folder/"archive.pptx"
    deck.save(source)
    specs = []
    for label in ["Field records","Lab reports"]:
        specs.append({"slide":1,"edge":"Contains "+label,"from":"Collection","to":label,"connection":"native",
                      "meaning":"archive classification","directed":False,"route":"elbow","from_port":"bottom","to_port":"top"})
    return source, {"edges":specs}


class NativeLinks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.source, self.plan = fixture(self.folder)
        self.output = self.folder/"finished.pptx"

    def build(self):
        result = run("build",self.source,self.plan,self.output)
        self.assertEqual([],result["errors"])
        return result

    def test_native_hierarchy_and_ellipse_index(self):
        report = self.build()
        self.assertEqual(2,len(report["links"]))
        with ZipFile(self.source) as source, ZipFile(self.output) as finished:
            changed = [k for k in source.namelist() if source.read(k) != finished.read(k)]
            self.assertEqual(["ppt/slides/slide1.xml"],changed)
            root = ET.fromstring(finished.read(changed[0]))
        for line in root.findall(".//p:cxnSp",NS):
            self.assertEqual("4",line.find(".//a:stCxn",NS).get("idx"))  # Office ellipse bottom
            self.assertIsNone(line.find(".//a:tailEnd",NS))
        self.assertEqual([],audit(self.output,self.plan)["errors"])

    def test_wrong_ports_arrows_and_drawn_endpoints(self):
        self.build()
        with ZipFile(self.output) as z:
            root=ET.fromstring(z.read("ppt/slides/slide1.xml"))
        objects=shape_map(root.find("p:cSld/p:spTree",NS));spec=self.plan["edges"][0]
        edge,source,target=(one(objects,spec[k]) for k in ("edge","from","to"))
        attach=edge.find(".//a:stCxn",NS);attach.set("idx","2")
        with self.assertRaisesRegex(ValueError,"ports differ"):check_link(spec,edge,source,target)
        attach.set("idx","4")
        with self.assertRaisesRegex(ValueError,"arrowhead"):check_link(dict(spec,directed=True),edge,source,target)
        offset=edge.find(".//a:xfrm/a:off",NS);offset.set("x",str(int(offset.get("x"))+127000))
        with self.assertRaisesRegex(ValueError,"do not land"):check_link(spec,edge,source,target)

    def test_elbow_one_bend_and_same_side_return(self):
        cases = [("one", "left", "top", 3), ("rail", "bottom", "bottom", 4)]
        for key, departure, arrival, points in cases:
            original = self.plan["edges"][0]
            spec=dict(original,edge=key,from_port=departure,to_port=arrival,directed=True)
            dest=self.folder/(key+".pptx")
            result=run("build",self.source,{"edges":[spec]},dest)
            self.assertEqual([],result["errors"])
            self.assertEqual(points,len(result["links"][0]["path_pt"]))

    def test_new_output_and_report_paths(self):
        self.build()
        with self.assertRaises(FileExistsError):run("build",self.source,self.plan,self.output)
        self.plan["edges"][1]["to"]="missing"
        invalid=self.folder/"invalid.pptx"
        self.assertTrue(run("build",self.source,self.plan,invalid)["errors"])
        self.assertFalse(invalid.exists())
        alias=self.folder/"report.json"; os.link(self.source,alias)
        with self.assertRaises(ValueError):check_report_path(alias,self.source)
        with self.assertRaises(ValueError):check_report_path(invalid,invalid)

    def test_partial_binding_extensions_and_hidden_strokes(self):
        self.build()
        with ZipFile(self.output) as z:
            root=ET.fromstring(z.read("ppt/slides/slide1.xml"))
        tree=root.find("p:cSld/p:spTree",NS)
        objects=shape_map(tree)
        spec=self.plan["edges"][0]
        edge,source,target=(one(objects,spec[k]) for k in ("edge","from","to"))
        cp=edge.find("p:nvCxnSpPr/p:cNvCxnSpPr",NS)
        cp.remove(cp.find("a:stCxn",NS))
        ET.SubElement(cp,attribute("a","extLst"))
        sp=edge.find("p:spPr",NS)
        sp.remove(sp.find("a:ln",NS))
        ET.SubElement(sp,attribute("a","effectLst"))
        draw_link(tree,objects,dict(spec,color="223344"))
        self.assertEqual(["stCxn","endCxn","extLst"],[ET.QName(c).localname for c in cp])
        self.assertEqual(["xfrm","prstGeom","ln","effectLst"],[ET.QName(c).localname for c in sp])
        color=sp.find("a:ln/a:solidFill/*",NS)
        ET.SubElement(color,attribute("a","alpha"),val="0")
        with self.assertRaisesRegex(ValueError,"visible stroke"):check_link(spec,edge,source,target)
        color.remove(color[0])
        edge.find(".//p:cNvPr",NS).set("hidden","1")
        with self.assertRaisesRegex(ValueError,"hidden"):check_link(spec,edge,source,target)


if __name__ == "__main__":
    unittest.main()
