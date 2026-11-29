import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from PIL import Image, ImageDraw

from motion import at_frame,check_links,check_schedule,file_sha,read_states

DRAW='http://schemas.openxmlformats.org/drawingml/2006/main'
PRES='http://schemas.openxmlformats.org/presentationml/2006/main'
OFFICE='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
RELS='http://schemas.openxmlformats.org/package/2006/relationships'

def shape(i,name,x):
    return f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{name}"/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{x*9525}" y="95250"/><a:ext cx="95250" cy="95250"/></a:xfrm></p:spPr><p:txBody><a:p><a:r><a:t>{name}</a:t></a:r></a:p></p:txBody></p:sp>'

def scene(root,spill=False):
    deck=root/'two.pptx';receipt=root/'frames.json'
    with ZipFile(deck,'w') as z:
        z.writestr('ppt/presentation.xml',f'<p:presentation xmlns:p="{PRES}" xmlns:r="{OFFICE}"><p:sldIdLst><p:sldId r:id="r1"/><p:sldId r:id="r2"/></p:sldIdLst><p:sldSz cx="1219200" cy="685800"/></p:presentation>')
        z.writestr('ppt/_rels/presentation.xml.rels',f'<Relationships xmlns="{RELS}"><Relationship Id="r1" Type="{OFFICE}/slide" Target="slides/slide1.xml"/><Relationship Id="r2" Type="{OFFICE}/slide" Target="slides/slide2.xml"/></Relationships>')
        for i in (1,2):
            content=shape(2,'main',10)+(shape(3,'reading',42) if i==2 else '')
            z.writestr(f'ppt/slides/slide{i}.xml',f'<p:sld xmlns:p="{PRES}" xmlns:a="{DRAW}"><p:cSld><p:spTree>{content}</p:spTree></p:cSld></p:sld>')
    pages={}
    for i in (1,2):
        frame=Image.new('RGB',(128,72),'black');pen=ImageDraw.Draw(frame)
        pen.rectangle((10,10,19,19),fill='white')
        if i==2:
            pen.rectangle((42,10,51,19),fill='gold')
            if spill:pen.point((98,34),fill='white')
        png=root/f'{i}.png';frame.save(png);pages[str(i)]={'path':png.name,'sha256':file_sha(png)}
    h=file_sha(deck);receipt.write_text(json.dumps({'deck_sha256':h,'pages':pages}))
    plan={'deck_sha256':h,'fps':25,'duration_s':2,'steps':[{'targets':['reading'],'start_s':.5,'end_s':1.,'effect':'reveal','cue':'show the reading'}],'dependencies':[['main','reading']]}
    screen={'approval':'simulated','canvas':[128,72],'zones':[{'name':'captions','bounds':[0,60,128,12]}]}
    return deck,receipt,plan,screen

class MotionTests(unittest.TestCase):
    def test_native_states_and_semantic_endpoints(self):
        with tempfile.TemporaryDirectory() as t:
            deck,receipt,plan,screen=scene(Path(t))
            frames,steps,length=read_states(deck,receipt,plan,screen)
            self.assertEqual(length,50)
            self.assertEqual(at_frame(frames,steps,0).getpixel((44,12)),(0,0,0))
            for kind in ('hierarchy','reveal','focus'):
                steps[0]['effect']=kind
                mid=at_frame(frames,steps,20)
                self.assertNotEqual(mid.tobytes(),frames[0].tobytes())
                self.assertNotEqual(mid.tobytes(),frames[1].tobytes())
                self.assertEqual(at_frame(frames,steps,49).tobytes(),frames[-1].tobytes())
                self.assertEqual(mid.getpixel((11,11)),(255,255,255))
            screen['zones'][0]['bounds']=[40,9,12,13]
            with self.assertRaisesRegex(ValueError,'stage collisions'):read_states(deck,receipt,plan,screen)
    def test_guard_undeclared_change_prerequisites_and_cue_timing(self):
        with tempfile.TemporaryDirectory() as t:
            deck,receipt,plan,screen=scene(Path(t),True)
            with self.assertRaisesRegex(ValueError,'outside the declared'):read_states(deck,receipt,plan,screen)
            plan['steps'][0]['end_s']=2
            with self.assertRaisesRegex(ValueError,'final hold'):check_schedule(plan,2)
        with self.assertRaisesRegex(ValueError,'without'):check_links([{'child':1},{'child':1,'parent':2}],[['parent','child']])
        with self.assertRaisesRegex(ValueError,'cycle'):check_links([{'a':1,'b':2}],[['a','b'],['b','a']])

if __name__=='__main__':unittest.main()
