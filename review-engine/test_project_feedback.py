import copy,json
from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from PIL import Image
import direction as visual
import feedback as fb
from package_audit import xml,encode

BASE=Path(__file__).resolve().parents[1]/'examples/p0-native/fixture.pptx'

def fake_view(directory,deck,rows):
    directory.mkdir(parents=True,exist_ok=True)
    frames={}
    for i in rows:
        img=directory/f'{i}.png';Image.new('RGB',(100,60),(30*i,40,60)).save(img)
        frames[str(i)]={'path':img.name,'sha256':fb.file_hash(img)}
    receipt=directory/'frames.json';receipt.write_text(json.dumps({'deck_sha256':fb.file_hash(deck),'renderer':{'application':'unit fixture'},'pages':frames}),'utf8')
    return receipt

class ProjectFlow(unittest.TestCase):
    def test_requests_are_versioned_and_replay_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp);state=fb.init(d,BASE);initial=state['head']
            view=fake_view(d/'views'/initial/'unit',BASE,[4])
            with ZipFile(BASE) as z:
                pkg=fb.Package(z);_,canvas=fb.presentation(z);o=fb.top_objects(pkg,4,canvas)['3']
            x,y,w,h=o['box']
            req={'id':'location-1','op':'move','offset':[.004,0],'object':3,'page':4,'region':[x,y,x+w,y+h],
                 'deck_sha256':initial,'receipt':view.relative_to(d).as_posix(),'screenshot_sha256':fb.file_hash(view.parent/'4.png')}
            applied=fb.apply(d,req);self.assertEqual(applied['scope'],'passed-delta')
            self.assertEqual(fb.apply(d,req)['status'],'already-applied')
            with self.assertRaisesRegex(ValueError,'stale'):fb.apply(d,{**req,'id':'new'})
            with self.assertRaisesRegex(ValueError,'different'):fb.apply(d,{**req,'offset':[.005,0]})
            self.assertEqual(fb.init(d,BASE)['head'],applied['head'])

    def test_visual_pair_compares_locked_facts_and_image_and_slide_roles(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            def make(dst,damage=False):
                with ZipFile(BASE) as source,ZipFile(dst,'w') as out:
                    original=source.read('ppt/slides/slide4.xml')
                    for item in source.infolist():
                        name=item.filename;data=source.read(item)
                        for i in range(1,5):
                            if name==f'ppt/slides/slide{i}.xml':
                                doc=xml(original)
                                shape=fb.by_id(doc,'3');body=copy.deepcopy(shape)
                                fb.nv(body).set('id','77');shape.getparent().append(body)
                                if i in (3,4):
                                    off=shape.find('p:spPr/a:xfrm/a:off',fb.ns);off.set('x',str(int(off.get('x'))+571500))
                                if damage and i==4:shape.find('.//a:t',fb.ns).text='Changed claim'
                                data=encode(doc)
                            if name==f'ppt/slides/_rels/slide{i}.xml.rels':data=source.read('ppt/slides/_rels/slide4.xml.rels')
                        out.writestr(item,data)
            config={'reason':'matched page trial','directions':{}}
            for key,n in [('A',1),('B',3)]:
                config['directions'][key]=[{'page':n+k,'role':role,'logical_id':role,'objects':{'title':3,'body':77,'hero':50}} for k,role in enumerate(('cover','evidence'))]
            for bad in (False,True):
                deck=d/f'case-{bad}.pptx';make(deck,bad)
                receipt=fake_view(d/str(bad),deck,range(1,5))
                if bad:
                    with self.assertRaisesRegex(ValueError,'content'):visual.select(deck,receipt,config,'B')
                else:
                    self.assertEqual(visual.select(deck,receipt,config,'B')['choice'],'B')
                    mechanism=copy.deepcopy(config)
                    mechanism['inner_role']='mechanism'
                    for rows in mechanism['directions'].values():
                        rows[1]['role']='mechanism'
                    selected=visual.select(deck,receipt,mechanism,'B')
                    self.assertEqual(selected['profile'],selected['trials']['B']['mechanism'])
                    mechanism['directions']['A'][1]['role']='evidence'
                    with self.assertRaisesRegex(ValueError,'matched mechanism'):
                        visual.select(deck,receipt,mechanism,'B')
            self.assertEqual(visual.select(BASE,None,{'mode':'quick','directions':{}},None)['status'],'keep-existing-direction')

if __name__=='__main__':unittest.main()
