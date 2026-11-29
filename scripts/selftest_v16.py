import sys,json,copy,tempfile,unittest
from pathlib import Path
from zipfile import ZipFile
R=Path(__file__).resolve().parents[1]
for k in ('review-engine','normalize-engine'):sys.path.insert(0,str(R/k))
from competition import schedule,select,repair_queue,read,canon
from normalize import inspect,suggest,make_plan,apply
E=R/'examples/v16/normalize/verified';C=R/'examples/v16/verified'
class V16(unittest.TestCase):
 def test_schedule(self):
  s=read(R/'examples/v15/storyboard.json');p=schedule(s,'standard',3);self.assertLessEqual(p['extra_allocated'],3);self.assertEqual(schedule(s,'quick')['extra_allocated'],0);self.assertEqual(len(p['tasks']),len(s['slides']))
 def test_competition(self):
  for kind in ('cover','flow'):
   d=C/kind;b=read(d/'bundle.json');result=select(b,d);self.assertEqual(result['status'],'SELECTED_FOR_ASSEMBLY',result);self.assertEqual(result['selected'],kind+'-A')
   broken=copy.deepcopy(b);broken['candidates'][0]['review']['render_sha256']='bad';r=select(broken,d);self.assertEqual(r['status'],'PROVISIONAL_ONLY');self.assertEqual(r['results'][0]['status'],'REJECTED');self.assertEqual(repair_queue(r,2,2)['status'],'STOP_DISCLOSE_UNRESOLVED')
   dup=copy.deepcopy(b);dup['candidates'][1]=copy.deepcopy(dup['candidates'][0]);dup['candidates'][1]['id']='duplicate';self.assertEqual(select(dup,d)['status'],'DUPLICATE_RENDER')
 def test_normalize(self):
  src=E/'before.pptx';spec=read(E/'spec.json');p=make_plan(src,spec);self.assertEqual(len(p['changes']),6);self.assertEqual(len(suggest(src,spec)['statistics']),2)
  with tempfile.TemporaryDirectory() as d:
   o=Path(d)/'new.pptx';r=apply(src,p,o);self.assertEqual(r['changed_slide_parts'],3);a=inspect(src,spec);b=inspect(o,spec);self.assertEqual([[(x['id'],x['text']) for x in p['items']] for p in a['pages']],[[(x['id'],x['text']) for x in p['items']] for p in b['pages']]);
   with ZipFile(src) as z,ZipFile(o) as zz:self.assertEqual(z.read('ppt/slides/slide1.xml'),zz.read('ppt/slides/slide1.xml'))
   for s in b['pages'][1:]:
    for i in s['items']:
     if i['role'] in ('title','body'):self.assertEqual(i['font_size_pt'],spec['roles']['standard'][i['role']]['size_pt']);self.assertTrue(all(abs(a-b)<1e-5 for a,b in zip(i['rect_in'],spec['roles']['standard'][i['role']]['rect_in'])))
   with self.assertRaises(ValueError):apply(src,p,src)
   bad=copy.deepcopy(p);bad['changes'][0]['target']['rect_in']=[0,0,20,20]
   with self.assertRaises(ValueError):apply(src,bad,Path(d)/'bad.pptx')
 def test_collision_and_fit(self):
  src=E/'before.pptx';s=read(E/'spec.json');s['roles']['standard']['body']['rect_in']=[7.3,2,4.5,3.5];p=make_plan(src,s);self.assertEqual(len([c for c in p['changes'] if c['role']=='body']),0)
  s['roles']['standard']['body']['rect_in']=[.72,2.05,2,.3];p=make_plan(src,s);self.assertEqual(len([c for c in p['changes'] if c['role']=='body']),0)
  s=read(E/'spec.json');s['skip_pages']=[3];p=make_plan(src,s);self.assertEqual(len(p['changes']),4)
if __name__=='__main__':unittest.main()
