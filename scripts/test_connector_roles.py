"""Round-trip role-weighted native lines and protect short shafts in both writers."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from pptx import Presentation
from spatial_kit import Kit, STROKES, target_path
from business_kit import roadmap
from pptx_audit import NS

ROOT = Path(__file__).resolve().parents[1]
ROLES = ('main', 'feedback', 'branch')

def saved_widths(deck):
    with ZipFile(deck) as z:
        root = ET.fromstring(z.read('ppt/slides/slide1.xml'))
    lines = root.findall('.//p:spPr/a:ln', NS)
    return [int(line.attrib['w']) / 12700 for line in lines if line.find('a:tailEnd', NS) is not None]

class ConnectorRoles(unittest.TestCase):
    def test_densest_supported_stages_still_connect(self):
        deck = Presentation()
        for fn, count in [(roadmap, 8), (target_path, 5)]:
            kit = Kit(deck.slides.add_slide(deck.slide_layouts[6]), (0, 0, 10, 4.35))
            fn(kit, {'stages':[str(i) for i in range(count)], 'goal':'目标'})
            self.assertEqual(len(kit.edges), count if fn is target_path else count-1)

    def test_python_writer(self):
        deck = Presentation()
        kit = Kit(deck.slides.add_slide(deck.slide_layouts[6]), (0, 0, 10, 6))
        for i, role in enumerate(ROLES):
            kit.line((.1, .1*i), (.8, .1*i), arrow=True, role=role)
        kit.line((.1, .4), (.8, .4), arrow=True, role='main', width_pt=2)
        kit.line((.1, .5), (.8, .5), arrow=True)
        saved_count=len(kit.s.shapes)
        with self.assertRaisesRegex(ValueError, 'shaft'):
            kit.line((.1, .6), (.101, .6), arrow=True, role='main')
        with self.assertRaisesRegex(ValueError, 'direction'):
            kit.line((.1, .7), (.8, .7), arrow=True, role='guide')
        self.assertEqual(len(kit.s.shapes),saved_count)
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/'native.pptx'
            deck.save(dest)
            self.assertEqual(saved_widths(dest),[STROKES['width_pt'][r] for r in ROLES]+[2,1.5])

    def test_js_writer(self):
        script = """
const pptxgen = require('pptxgenjs');
const assert = require('node:assert/strict');
const kit = require(process.argv[1]);
const deck = new pptxgen();
const slide = deck.addSlide();
const box = x => ({x, y:1, w:1, h:1});
for (const role of ['main','feedback','branch']) {
  kit.connect(slide,box(1),box(4),{name:role,role});
}
kit.connect(slide,box(1),box(4),{name:'override',role:'main',width:2});
kit.connect(slide,box(1),box(4),{name:'legacy'});
assert.throws(()=>kit.connect(slide,box(1),box(2.17),{name:'short',role:'main'}),/shaft/);
assert.throws(()=>kit.arrow(slide,[1,1],[2,2],{name:'bad',role:'guide'}),/guide/);
deck.writeFile({fileName:process.argv[2]});
"""
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/'native.pptx'
            subprocess.run(['node','-e',script,str(ROOT/'scripts/design-kit.cjs'),str(dest)],check=True,cwd=ROOT)
            self.assertEqual(saved_widths(dest),[STROKES['width_pt'][r] for r in ROLES]+[2,1.6])

if __name__=='__main__':
    unittest.main()

