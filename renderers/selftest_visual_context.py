from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
from PIL import Image, ImageDraw
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'brand-engine'))
from rendered_fonts import observe
from quiet_regions import measure
from icon_svg import GLYPHS,lookup,render_icon,note_use
from icon_set import verify

class Tests(unittest.TestCase):
    def test_missing_and_overflow(self):
        class Page:
            width=100;height=100
            chars=[dict(text='A',x0=12,x1=57,top=10,bottom=25,fontname='ABCDEF+Fallback',matrix=[1,0,0,1,12,80])]
        source={'rect':[.1,.08,.9,.3],'text':'A'}
        result=observe(Page,source)
        self.assertEqual(result['actual_fonts'],{'Fallback':1});self.assertEqual(result['status'],'fits')
        self.assertEqual(observe(Page,{**source,'rect':[.1,.08,.4,.3]})['status'],'outside')
        self.assertEqual(observe(Page,{**source,'text':'B'})['status'],'unverified')

    def test_measure_rendered_strokes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);back=Image.new('RGB',(200,50),'white');back.save(d/'b.png')
            im=back.copy();ImageDraw.Draw(im).rectangle((10,8,160,30),'black');im.save(d/'a.png')
            self.assertEqual(measure(d/'a.png',d/'b.png',[0,0,1,1])['observed_stroke_contrast_p05'],21.0)
            self.assertIsNone(measure(d/'b.png',d/'b.png',[0,0,1,1])['observed_stroke_contrast_p05'])
            im=back.copy();ImageDraw.Draw(im).rectangle((10,8,160,30),'#eeeeee');im.save(d/'a.png')
            self.assertLess(measure(d/'a.png',d/'b.png',[0,0,1,1])['observed_stroke_contrast_p05'],2)

    def test_selected_meanings_and_sources(self):
        theme={'themes':{'light':{'background':'#FFFFFF','text':'#101010','primary_text':'#173533'}}}
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);ledger=d/'icons.json'
            for word,glyph in [('预约','booking'),('质检','inspect'),('发货','dispatch')]:
                result=lookup(word,'action','制造')
                self.assertEqual(result[0]['glyph'],glyph);p=d/(glyph+'.svg');p.write_text(render_icon(theme,glyph),'utf8')
                note_use(ledger,p,glyph,'light',[1]);note_use(ledger,p,glyph,'light',[4])
            self.assertEqual(set(GLYPHS),set(json.loads((HERE/'icon_meanings.json').read_text('utf8'))))
            self.assertFalse(lookup('质检','status'));self.assertFalse(lookup('未索引的概念'))
            self.assertTrue(all(r['status']=='pass' for r in verify(ledger)))
            obj=json.loads(ledger.read_text('utf8'));self.assertEqual(obj['inspect.svg']['slides'],[1,4])
            obj['inspect.svg']['provenance']='project-import';ledger.write_text(json.dumps(obj))
            self.assertEqual(verify(ledger)[1]['status'],'review')

if __name__=='__main__':unittest.main()
