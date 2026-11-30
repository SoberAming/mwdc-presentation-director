import unittest
from pathlib import Path
import tempfile
from zipfile import ZipFile

from viewing_layout import intent, photo_frame, unit_box
from review_scope import compare, P, R


class ViewingTests(unittest.TestCase):
    def test_request(self):
        self.assertEqual(intent({'request':'用于年度舞台大屏'}),'stage')
        self.assertEqual(intent({'request':'请给同事会后阅读'}),'reading')
        self.assertEqual(intent({'request':'舞台和会后阅读兼用'}),'standard')
        self.assertEqual(intent({'viewing_task':'reading','request':'舞台'}),'reading')
        with self.assertRaises(ValueError): intent({'viewing_task':'???'})

    def test_crop(self):
        frame,crop=photo_frame([0,0,100,100],(400,100),'cover',[.95,.5])
        self.assertEqual(frame,[0,0,100,100])
        self.assertEqual(crop,[.75,0,0,0])
        frame,crop=photo_frame([0,0,100,100],(400,100),'cover',[.95,.5],[0,0,.9,.9])
        self.assertEqual(frame,[0,37.5,100,25])
        self.assertEqual(crop,[0,0,0,0])
        _,crop=photo_frame([0,0,100,100],(400,100),'cover',[.95,.5],[.25,0,.12,.9])
        self.assertLessEqual(crop[0],.25)
        self.assertGreaterEqual(1-crop[2],.37)
        with self.assertRaises(ValueError): unit_box([.6,.6,.6,.2],'slot')

    def test_rerender_scope(self):
        def rel(rows):
            return '<Relationships>'+''.join(f'<Relationship Id="{i}" Type="type/{t}" Target="{p}"/>' for i,t,p in rows)+'</Relationships>'
        parts={'ppt/presentation.xml':f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst>'+
               ''.join(f'<p:sldId r:id="r{i}"/>' for i in range(1,4))+'</p:sldIdLst></p:presentation>',
               'ppt/_rels/presentation.xml.rels':rel([(f'r{i}','slide',f'slides/slide{i}.xml') for i in range(1,4)]),
               'ppt/media/asset.jpg':'same','ppt/media/single.jpg':'other'}
        for i in range(1,4):
            parts[f'ppt/slides/slide{i}.xml']=f'page {i}'
            parts[f'ppt/slides/_rels/slide{i}.xml.rels']=rel([('pic','image','../media/'+('asset' if i!=2 else 'single')+'.jpg')])
        def write(path,delta):
            with ZipFile(path,'w') as z:
                for name,data in (parts|delta).items():z.writestr(name,data)
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a.pptx',Path(d)/'b.pptx'
            write(a,{})
            self.assertEqual(compare(a,a)['affected_pages'],[])
            write(b,{'ppt/slides/slide2.xml':'edit'})
            self.assertEqual(compare(a,b)['neighbor_pages'],[1,3])
            self.assertEqual(compare(a,b)['affected_pages'],[2])
            write(b,{'ppt/media/asset.jpg':'changed'})
            self.assertEqual(compare(a,b)['affected_pages'],[1,3])
            write(b,{'ppt/presentation.xml':parts['ppt/presentation.xml'].replace('</p:presentation>','<p:sldSz cx="9"/></p:presentation>')})
            self.assertEqual(compare(a,b)['scope'],'full')

