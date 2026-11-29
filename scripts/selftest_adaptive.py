#!/usr/bin/env python3
"""Offline V1.3 regression tests; host profiles are simulated, not service invocations."""
import copy, hashlib, json, sys, tempfile, unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
for d in ('design-system','asset-engine','renderers','quality'):sys.path.insert(0,str(R/d))
from tokens import build,contrast,oklch,tone,legacy_kit_theme
from asset_router import route
from manifest_audit import audit
from contrast_check import check
from visual_svg import svg
from review_check import check as review_check, WEIGHTS
from xml.etree import ElementTree as ET

def profile(*available):return {'capabilities':{k:{'state':'available','evidence':'synthetic fixture'} for k in available}}
BASE={'id':'hero','role':'abstract_hero','external_allowed':True,'web_search_allowed':True}
class Adaptive(unittest.TestCase):
 def test_colors_all_styles(self):
  styles=json.loads((R/'design-system/style-library.json').read_text(encoding='utf8'))['styles']
  original={'enterprise-tech','consulting','keynote-minimal','editorial','industrial','premium-brand','digital-service','research'}
  additions={'editorial-book','cinematic-stage','fabrication-lab','beauty-studio'}
  self.assertEqual({s['id'] for s in styles},original|additions)
  self.assertEqual(len(styles),len(original|additions))
  for s in styles:
   for seed in (None,'#FFFF00','#000000','#FFFFFF','#087CBC','#E60049'):
    d=build(s['id'],seed);self.assertTrue(all(x['pass'] for x in check(d)),(s['id'],seed));self.assertEqual(len(d['ramp']),12)
    if seed:self.assertEqual(d['brand_seed'],seed)
    k=legacy_kit_theme(d);self.assertTrue(all(contrast('#'+k[v],'#'+k['white'])>=4.5 for v in ('blue','deep','ink','muted')))
  self.assertEqual(contrast('#000000','#FFFFFF'),21);self.assertAlmostEqual(oklch('#FFFFFF')[0],1,places=5)
  for x in ('#FF0000','#00FF00','#0000FF','#087CBC','#708090'):
   self.assertEqual(tone(*oklch(x)),x)
  d=build('consulting');d['themes']['light']['text']=d['themes']['light']['background'];self.assertFalse(all(x['pass'] for x in check(d)))
 def test_routes_four_profiles_and_failures(self):
  self.assertEqual(route(BASE,profile('image_generation','python_pptx'))['selected'],'imagegen')
  self.assertEqual(route(BASE,profile('svg_source','svg_raster','python_pptx'))['selected'],'svg')
  self.assertEqual(route(BASE,profile('web_search'))['selected'],'stock_research')
  self.assertEqual(route(BASE,profile('python_pptx'))['selected'],'native')
  self.assertIsNone(route(BASE,profile())['selected'])
  self.assertEqual(route({**BASE,'failed_backends':['imagegen']},profile('image_generation','svg_source','svg_raster'))['selected'],'svg')
  self.assertEqual(route({**BASE,'contains_private':True},profile('image_generation','web_search','svg_source','svg_raster'))['selected'],'svg')
  self.assertEqual(route({**BASE,'external_allowed':False},profile('image_generation','web_search','python_pptx'))['selected'],'native')
  for state in ('unknown','permission_required','failed','unavailable'):
   c=profile();c['capabilities']['image_generation']={'state':state};self.assertIsNone(route(BASE,c)['selected'])
  self.assertIsNone(route({**BASE,'role':'evidence'},profile('image_generation','web_search'))['selected'])
  self.assertIsNone(route({**BASE,'role':'logo'},profile('svg_source','svg_raster'))['selected'])
  self.assertEqual(route({**BASE,'role':'evidence','approved_existing':True,'existing_asset_id':'auth-1'},profile())['selected'],'existing')
  self.assertIsNone(route({**BASE,'role':'data'},profile('image_generation','svg_source','svg_raster'))['selected'])
  self.assertEqual(route({**BASE,'role':'semantic_diagram','preferred_backend':'imagegen'},profile('python_pptx','image_generation'))['selected'],'native')
  self.assertIsNone(route({**BASE,'role':'generic_photo','must_be_photographic_record':True},profile('image_generation'))['selected'])
  self.assertEqual(route({**BASE,'role':'complex_3d'},profile('three_render','svg_source','svg_raster'))['selected'],'three')
 def test_manifest_gates(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);p=root/'asset.svg';p.write_text('<svg/>');x={'id':'a','path':'asset.svg','sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'backend':'svg','role':'abstract_hero','slides':[1],'status':'approved','rights':{'license_id':'original','license_url':'','source_url':'','author':'fixture','checked_at':'2026-11-25','reviewer':'fixture','commercial_ok':True,'redistribution_ok':True,'third_party_cleared':True,'attribution_required':False,'attribution':'','modifications':[],'basis':'original synthetic fixture'}};m={'schema_version':'1.3','assets':[x]};self.assertFalse(audit(m,root))
   for key,val in [('status','pending'),('path','../asset.svg'),('sha256','0'*64),('role','evidence')]:
    bad=copy.deepcopy(m);bad['assets'][0][key]=val;self.assertTrue(audit(bad,root),key)
   for key,val in [('commercial_ok',False),('third_party_cleared',False),('redistribution_ok',False),('attribution_required',True)]:
    bad=copy.deepcopy(m);bad['assets'][0]['rights'][key]=val;self.assertTrue(audit(bad,root),key)
   bad=copy.deepcopy(m);bad['assets'][0]['backend']='stock';bad['assets'][0]['rights']['license_id']='CC BY-NC 4.0';self.assertTrue(audit(bad,root))
 def test_svg(self):
  d=build('enterprise-tech');
  for motif in ('orbital','layered','monolith','editorial'):
   for side in ('left','right'):
    x=svg(d,motif=motif,side=side);r=ET.fromstring(x);self.assertEqual(r.attrib['width'],'1920');self.assertNotIn('<text',x);self.assertNotIn('<script',x);self.assertEqual(x,svg(d,motif=motif,side=side))
 def test_review_stale_and_hard_veto(self):
  f=R/'examples/verified-demo/demo.pptx';x={'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'inspected_slides':[1,2,3],'reviewer_type':'human','renderer':'synthetic fixture (not actual review)','hard_vetoes':[],'dimensions':{k:{'score':4.5,'reason':'test fixture only'} for k in WEIGHTS}};self.assertEqual(review_check(x,f)['status'],'FAIL')
  for k,v in [('hard_vetoes',['wrong arrows']),('sha256','0'*64),('inspected_slides',[1,2])]:
   bad=copy.deepcopy(x);bad[k]=v;self.assertEqual(review_check(bad,f)['status'],'FAIL')
if __name__=='__main__':unittest.main(verbosity=2)

