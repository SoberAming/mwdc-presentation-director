#!/usr/bin/env python3
import copy,json,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'composition-engine'))
from planner import plan,LIB,ROLES
from image_fit import fit
from audit import audit
class TestComposition(unittest.TestCase):
 def row(self,role,**kw):return {'id':'a','role':role,'takeaway':'真实结论',**kw}
 def one(self,role,**kw):return plan({'slides':[self.row(role,**kw)]})['slides'][0]
 def test_catalog(self):
  self.assertEqual(len(LIB),13)
  for k,v in LIB.items():
   s=self.one(v['roles'][0],layout=k,verified_flags=['verified_metric','authentic_evidence'],visual_available=True);self.assertEqual(s['layout'],k)
  for r in ROLES:self.assertTrue(self.one(r)['slots'])
 def test_context(self):
  self.assertEqual(self.one('cover')['layout'],'hero-centered');self.assertEqual(self.one('cover',visual_available=True)['layout'],'hero-asymmetric')
  self.assertEqual(self.one('data',verified_flags=['verified_metric'])['layout'],'metric-led');self.assertNotEqual(self.one('data')['layout'],'metric-led');self.assertTrue(self.one('evidence')['issues'])
  p=plan({'slide_size':[10,7.5],'slides':[self.row('compare')]});self.assertEqual(p['slides'][0]['layout'],'stacked-compare')
  p=plan({'allowed_themes':['light'],'slides':[self.row('cover')]});self.assertEqual(p['slides'][0]['theme'],'light')
  with self.assertRaises(ValueError):plan({'allowed_themes':['light'],'slides':[self.row('cover',theme='dark')]})
  self.assertGreater(self.one('cover',visual_available=True,mirror=True)['slots']['title'][0],6)
  self.assertTrue(self.one('cover',copy='文'*100)['issues'])
  self.assertIn('logo_clearance',self.one('diagram',slot_overrides={'header':[.055,.05,.66,.14]},reserved_slots={'logo_clearance':[.75,.05,.195,.14]})['slots'])
  with self.assertRaises(ValueError):self.one('diagram',reserved_slots={'logo_clearance':[.75,.05,.195,.14]})
  with self.assertRaises(ValueError):self.one('data',layout='metric-led')
 def test_rhythm(self):
  rows=[{'id':str(i),'role':'architecture','takeaway':str(i),'density':'high'} for i in range(4)]
  p=plan({'slides':rows});self.assertEqual([s['id'] for s in p['slides']],[s['id'] for s in rows]);self.assertGreaterEqual(len(p['rhythm_notes']),2)
  with self.assertRaises(ValueError):plan({'slides':[rows[0],rows[0]]})
 def test_image_fit(self):
  r={'source_pixels':[2000,1000],'target_box':[0,0,4,4],'mode':'cover','crop_authorized':True,'focal_point':[.8,.5],'protected_box':[.65,.1,.3,.8]}
  q=fit(r);self.assertEqual(q['mode'],'cover');x,y,w,h=q['source_visible'];self.assertLessEqual(x,.65);self.assertGreaterEqual(x+w,.95-1e-8);self.assertAlmostEqual(w,.5)
  for patch in ({'role':'logo'},{'role':'evidence'},{'crop_authorized':False},{'protected_box':[.1,.1,.8,.8]}):
   z=fit({**r,**patch});self.assertEqual(z['mode'],'contain');self.assertEqual(z['box_in'],[0,1,4,2])
 def test_export_audit(self):
  from pptx import Presentation
  from pptx.util import Inches
  d=R/'examples/v15/verified';ppt=d/'composition-narrative-demo.pptx';p=json.loads((d/'composition-plan.json').read_text(encoding='utf8'));m=json.loads((d/'composition-manifest.json').read_text(encoding='utf8'))
  r=audit(ppt,p,m);self.assertEqual(r['status'],'PASS_GEOMETRY_ONLY');self.assertEqual(r['objects_checked'],154)
  with tempfile.TemporaryDirectory() as tmp:
   f=Path(tmp)/'bad.pptx';deck=Presentation(ppt);deck.slides[0].shapes[0].left=Inches(12);deck.save(f);self.assertEqual(audit(f,p,m)['status'],'FAIL')
   deck=Presentation(ppt);s=deck.slides[0];z=s.shapes.add_textbox(Inches(0),Inches(0),Inches(1),Inches(1));z.text='unregistered';deck.save(f);self.assertTrue(any('unassigned' in e for e in audit(f,p,m)['errors']))
   # place subtitle within title zone, intentionally overlap title and edit manifest to simulate bad placement
   deck=Presentation(ppt);s=deck.slides[0];e=next(e for e in m['objects'] if e['slide']==1 and e['slot']=='title');b=next(e for e in m['objects'] if e['slide']==1 and e['slot']=='subtitle');a=next(z for z in s.shapes if z.name==e['shape']);z=next(z for z in s.shapes if z.name==b['shape']);z.left,z.top,z.width,z.height=a.left,a.top,a.width,a.height;deck.save(f);mm=copy.deepcopy(m);next(v for v in mm['objects'] if v['shape']==b['shape'])['slot']='title';self.assertTrue(any('text overlap' in e for e in audit(f,p,mm)['errors']))
if __name__=='__main__':unittest.main(verbosity=2)
