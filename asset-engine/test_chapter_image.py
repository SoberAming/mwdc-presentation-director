import copy
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from PIL import Image, ImageDraw

import chapter_image as art
from package_audit import xml, encode

FIXTURE=Path(__file__).resolve().parents[1]/'examples/p0-native/fixture.pptx'

def record(path):
    return {'path':path.name,'sha256':art.file_sha(path)}

def seed(folder):
    deck=folder/'original.pptx'
    with ZipFile(FIXTURE) as old,ZipFile(deck,'w') as out:
        for row in old.infolist():
            data=old.read(row)
            if row.filename=='ppt/slides/slide4.xml':
                root=xml(data);title=art.by_id(root,'3')
                transform=title.find('p:spPr/a:xfrm',art.ns)
                transform.find('a:off',art.ns).set('x','200000');transform.find('a:ext',art.ns).set('cx','3000000')
                data=encode(root)
            out.writestr(row,data)
    with ZipFile(deck) as z:
        pkg=art.Package(z);part=pkg.page(4)
        media=pkg.native(part,art.by_id(pkg.roots[part],50))['media_part']
        ref=folder/'reference.png';ref.write_bytes(z.read(media))
    rule={'page':4,'picture_id':50,'native_text_ids':[3],'asset':record(ref),
          'subject':'example panel','purpose':'chapter-concept','previous_prompt':'study the original subject','previous_version':'profile-v1'}
    spec={'series':[rule],'target_page':4,'style':'ivory series','new_version':'profile-v2','new_prompt':'closer view',
          'references':[{**record(ref),'generation_allowed':True,'source':'unit fixture','basis':'unit test only'}]}
    selected=folder/'candidate.png';Image.new('RGB',(160,90),(180,160,145)).save(selected)
    g=folder/'generation.json'
    art.write(g,{'revision':'profile-v2','provider':'unit-simulated','prompt':'closer view',
                 'reference_sha256s':[record(ref)['sha256']],'result_sha256':record(selected)['sha256']})
    candidate={'prompt_version':'profile-v2','use':'chapter-concept','generation_record':record(g),'generator':'unit-simulated',
               'source':record(selected),'crop':[0,0,1,1],'style_review':'matched palette','crop_review':'inside frame',
               'use_review':'concept example','selected_by':'unit test'}
    return deck,spec,candidate

class ChapterRevision(unittest.TestCase):
    def test_scoped_media_change_shared_origin_and_stale_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);deck,spec,candidate=seed(d);plan=art.prepare(deck,spec,d);new=d/'after.pptx'
            applied=art.adopt(deck,plan,candidate,d,new)
            with ZipFile(deck) as a,ZipFile(new) as b:
                self.assertEqual(a.read('ppt/slides/slide1.xml'),b.read('ppt/slides/slide1.xml'))
                before=art.Package(a);part=before.page(1)
                media=before.native(part,art.by_id(before.roots[part],50))['media_part']
                self.assertEqual(a.read(media),b.read(media))
            # Controlled pixel fixtures isolate differences from a renderer; the integration demo uses WPS.
            receipts=[]
            for idx,source in enumerate((deck,new)):
                sub=d/f'frames-{idx}';sub.mkdir();pages={}
                for n in range(1,5):
                    f=sub/f'{n}.png';im=Image.new('RGB',(160,90),'white')
                    if idx and n==4:
                        x,y,w,h=plan['target']['frame'];im.putpixel((round((x+w/2)*160),round((y+h/2)*90)),(0,0,0))
                    im.save(f);pages[str(n)]=record(f)
                p=sub/'frames.json';art.write(p,{'deck_sha256':art.file_sha(source),'renderer':'unit','pages':pages});receipts.append(p)
            self.assertEqual(art.verify(deck,new,plan,applied,*receipts)['changed_pages'],[4])
            last=receipts[1];doc=art.read(last);png=last.parent/'3.png'
            Image.new('RGB',(160,90),'black').save(png);doc['pages']['3']=record(png);art.write(last,doc)
            with self.assertRaises(ValueError):art.verify(deck,new,plan,applied,*receipts)
            (d/'reference.png').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'stale file'):art.adopt(deck,plan,candidate,d,d/'other.pptx')

    def test_refuses_unauthorized_inputs_and_mismatched_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);deck,spec,candidate=seed(d);plan=art.prepare(deck,spec,d)
            denied=copy.deepcopy(spec);denied['references'][0]['generation_allowed']=False
            with self.assertRaisesRegex(ValueError,'not cleared'):art.prepare(deck,denied,d)
            protected=copy.deepcopy(spec);protected['series'][0]['purpose']='official evidence'
            with self.assertRaisesRegex(ValueError,'not evidence'):art.prepare(deck,protected,d)
            with self.assertRaisesRegex(ValueError,'aspect'):art.adopt(deck,plan,{**candidate,'crop':[0,0,.5,1]},d,d/'bad.pptx')
            with self.assertRaisesRegex(ValueError,'prompt revision'):art.adopt(deck,plan,{**candidate,'prompt_version':'old'},d,d/'bad.pptx')
            generation=d/'generation.json';bad=art.read(generation);bad['reference_sha256s']=[];art.write(generation,bad)
            with self.assertRaisesRegex(ValueError,'different references'):
                art.adopt(deck,plan,{**candidate,'generation_record':record(generation)},d,d/'bad.pptx')

if __name__=='__main__':unittest.main()
