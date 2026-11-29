#!/usr/bin/env python3
"""Offline V1.4 regression and negative tests. Local optional installed tools, no font exports."""
import copy,json,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
for d in ('design-system','brand-engine','quality'):sys.path.insert(0,str(R/d))
from expressive import RECIPES,build_v14
from contrast_check import check
from typography import plan,inventory,apply_to_tokens,choose
from logo_layout import plan as lp,trim_alpha,bounds,add_logo,audit_pptx
from PIL import Image,ImageDraw
class Brand(unittest.TestCase):
 def test_palettes(self):
  self.assertEqual(len(RECIPES),12);self.assertEqual(len({x['mode'] for x in RECIPES.values()}),6)
  for r in RECIPES:
   for seed in (None,'#087CBC','#FFFF00','#000000','#FFFFFF'):
    x=build_v14('enterprise-tech',r,seed);self.assertEqual(len(check(x)),26);self.assertTrue(all(a['pass'] for a in check(x)),(r,seed));
    if seed:self.assertEqual(x['brand_seed'],seed)
   x=build_v14('enterprise-tech',r,'#087CBC',locked=True);self.assertEqual({v['fill'] for v in x['expression']['roles']['light'].values()},{'#087CBC'});self.assertTrue(all(a['pass'] for a in check(x)))
  x=build_v14('enterprise-tech','violet-lime','#087CBC','#FFEA00',True);self.assertTrue(all(a['pass'] for a in check(x)));self.assertEqual({v['fill'] for v in x['expression']['roles']['light'].values()},{'#087CBC','#FFEA00'});x['expression']['roles']['light']['accent']['on_fill']='#FFEA00';self.assertFalse(all(y['pass'] for y in check(x)))
 def test_fonts(self):
  rows=inventory();x=plan('enterprise-tech',{},rows);self.assertEqual(len(x['roles']),7)
  for v in x['roles'].values():
   for f in v['fonts'].values():
    if f['status']=='installed_glyphs_checked':self.assertEqual(f['metadata']['missing'],[]);self.assertEqual(f['rights_status'],'needs_exact_file_provenance_review')
  self.assertEqual(choose(['inter'],rows,{ord('A')},400,locked='Nonexistent Brand Typeface 9423')['status'],'blocked_locked_font')
  self.assertEqual(choose(['inter'],rows,{0x10FFFF},400)['status'],'no_verified_static_face')
  self.assertEqual(choose(['inter'],[],{65},400)['status'],'no_verified_static_face')
  t=apply_to_tokens(build_v14('enterprise-tech','cobalt-orange'),x);self.assertEqual(len(t['typography']['role_plan']),7)
 def test_font_xml_roundtrip(self):
  from pptx import Presentation
  from pptx.util import Inches
  from typography import set_run_font
  from typography_audit import audit
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'type.pptx';d=Presentation();slide=d.slides.add_slide(d.slide_layouts[6]);s=slide.shapes.add_textbox(Inches(1),Inches(1),Inches(6),Inches(1));s.name='PDText-1';r=s.text_frame.paragraphs[0].add_run();r.text='品牌 ABC';set_run_font(r,'Noto Sans CJK SC','Inter',700);d.save(p)
   manifest=[{'slide':1,'shape':'PDText-1','cjk':'Noto Sans CJK SC','latin':'Inter','bold':True}];self.assertEqual(audit(p,manifest)['status'],'PASS');manifest[0]['cjk']='InvalidExpectedFamily';self.assertEqual(audit(p,manifest)['status'],'FAIL')
 def test_logo_roundtrip(self):
  from pptx import Presentation
  from pptx.util import Inches
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);variants=[]
   for name,c in [('dark','#102D46'),('white','#FFFFFF')]:
    im=Image.new('RGBA',(800,200),(0,0,0,0));ImageDraw.Draw(im).rectangle((60,50,740,150),fill=c);f=p/(name+'.png');im.save(f);variants.append({'id':name,'path':str(f),'approved':True})
   self.assertTrue(bounds(variants[0]['path'])['has_alpha_padding'])
   with self.assertRaises(ValueError):trim_alpha(variants[0]['path'],p/'cropped.png')
   self.assertFalse(trim_alpha(variants[0]['path'],p/'cropped.png',True)['has_alpha_padding'])
   prs=Presentation();prs.slide_width=Inches(13.333333);prs.slide_height=Inches(7.5);plans=[]
   for i,bg in enumerate(('#FFFFFF','#102D46')):
    q=lp({'slide':i+1,'role':'body','background':bg,'anchor':'top-right','anchor_locked':True,'variants':variants});self.assertEqual(q['selected']['variant_id'],('dark','white')[i]);s=prs.slides.add_slide(prs.slide_layouts[6]);add_logo(s,q);plans.append(q)
   f=p/'demo.pptx';prs.save(f);self.assertEqual(audit_pptx(f,plans)['status'],'PASS');prs.slides[0].shapes[0].width+=Inches(.15);prs.save(f);self.assertEqual(audit_pptx(f,plans)['status'],'FAIL')
   self.assertEqual(lp({'role':'body','anchor':'top-right','anchor_locked':True,'background':'#FFFFFF','occupied':[{'box':[10,0,3.33,2]}],'variants':variants})['status'],'blocked')
   self.assertEqual(lp({'role':'body','background':'#FFFFFF','variants':[dict(variants[0],approved=False)]})['status'],'blocked')
if __name__=='__main__':unittest.main(verbosity=2)
