"""Offline acceptance probes for evidence replacement, duplicate titles and project fixtures."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

from PIL import Image
from deck_parts import file_sha
from regression import compare, freeze
from render_evidence import crop_evidence
from review_check import WEIGHTS, check

HERE=Path(__file__).resolve().parents[1]
DECK=HERE/'examples/verified-demo/demo.pptx'

def replace_part(src,dst,part,transform):
    with ZipFile(src) as before, ZipFile(dst,'w') as after:
        for obj in before.infolist():
            data=before.read(obj)
            after.writestr(obj,transform(data) if obj.filename==part else data)

class Evidence(unittest.TestCase):
    def test_render_bindings(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); pages={}
            for n in range(1,4):
                im=root/f'{n}.png'; Image.new('RGB',(80,45),(45*n,42,12)).save(im)
                pages[str(n)]={'path':im.name,'sha256':file_sha(im)}
            (root/'frames.json').write_text(json.dumps({'pages':pages,'deck_sha256':file_sha(DECK)}))
            box=[0.1,0.2,0.5,0.8]; r={'sha256':file_sha(DECK),'inspected_slides':[1,2,3],'reviewer_type':'human',
               'renderer':'controlled test pixels','hard_vetoes':[],'render_receipt':'frames.json',
               'observations':[{'id':'r','slide':1,'observed':'uniform dark rectangle at left','kind':'observation',
                'region':box,'region_sha256':crop_evidence(root/'1.png',box)}],
               'dimensions':{k:{'score':4.5,'reason':'controlled fixture','observations':['r']} for k in WEIGHTS}}
            self.assertEqual(check(r,DECK,root)['status'],'PASS')
            broken=copy.deepcopy(r);del broken['observations']
            self.assertIsNone(check(broken,DECK,root)['score'])
            broken=copy.deepcopy(r);broken['observations'][0]['region_sha256']='0'*64
            self.assertEqual(check(broken,DECK,root)['status'],'FAIL')
            Image.new('RGB',(80,45),'white').save(root/'2.png')
            self.assertIn('page 2',str(check(r,DECK,root)['errors']))

    def test_geometry_workbook_and_protected_page_fail_separately(self):
        spec={'name':'existing native fixture','shapes':[{'page':1,'id':2},{'page':3,'id':4}],'protected_pages':[2]}
        baseline=freeze(DECK,spec)
        self.assertEqual(compare(DECK,baseline)['status'],'MATCH')
        with tempfile.TemporaryDirectory() as temp:
            changed=Path(temp)/'changed.pptx'
            with ZipFile(DECK) as z: book=next(p for p in z.namelist() if p.startswith('ppt/embeddings/') and p.endswith('.xlsx'))
            from io import BytesIO
            import re
            def alter_value(book_data):
                raw=BytesIO()
                with ZipFile(BytesIO(book_data)) as src, ZipFile(raw,'w') as out:
                    for f in src.infolist():
                        data=src.read(f)
                        if f.filename=='xl/worksheets/sheet1.xml':
                            data,n=re.subn(rb'<c r="B2"><v>\d+(?:\.\d+)?</v></c>',b'<c r="B2"><v>71</v></c>',data,count=1)
                            assert n==1
                        out.writestr(f,data)
                return raw.getvalue()
            replace_part(DECK,changed,book,alter_value)
            self.assertIn('page 3 / object 4 / '+book,[e['location'] for e in compare(changed,baseline)['differences']])
            def move_title(data):
                from xml.etree import ElementTree as ET
                from deck_parts import NS
                root=ET.fromstring(data); off=root.find(".//p:sp/p:spPr/a:xfrm/a:off",NS)
                off.set('x',str(int(off.get('x'))+91440))
                return ET.tostring(root)
            replace_part(DECK,changed,'ppt/slides/slide1.xml',move_title)
            self.assertIn('page 1 / object 2',[e['location'] for e in compare(changed,baseline)['differences']])
            replace_part(DECK,changed,'ppt/slides/slide2.xml',move_title)
            self.assertTrue(any(x['location'].startswith('protected page 2 /') for x in compare(changed,baseline)['differences']))

if __name__=='__main__':unittest.main()
