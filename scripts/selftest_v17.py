import sys,tempfile,unittest,copy,json
from pathlib import Path
from zipfile import ZipFile
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'precision-engine'))
from precision import build_plan,apply,audit,snapshot,layout_grid,rd,wr,H
from render_alignment import verify
D=R/'examples/v17/verified';ST=D/'stress';LG=D/'legacy';SRC=ST/'before.pptx'
class Precision(unittest.TestCase):
 def test_grid(self):
  cells=layout_grid([55,194,850,223],1,3,19,0);self.assertAlmostEqual(cells[-1][0]+cells[-1][2],905);self.assertAlmostEqual(cells[1][0]-cells[0][0]-cells[0][2],19);self.assertEqual(cells[0][3],223)
  with self.assertRaises(ValueError):layout_grid([0,0,4,4],1,3,3,0)
 def test_repair(self):
  sp=rd(ST/'spec.json');p=build_plan(SRC,sp);self.assertEqual(p['status'],'READY');self.assertEqual(len(p['changes']),18);self.assertGreater(len(audit(SRC,p)['failures']),0)
  with tempfile.TemporaryDirectory() as d:
   out=Path(d)/'fixed.pptx';pl=Path(d)/'plan.json';wr(pl,p);result=apply(SRC,rd(pl),out);self.assertEqual(result['audit']['status'],'PASS_CONSTRAINTS_ONLY');self.assertEqual(result['changed_slide_parts'],3)
   a,_,_=snapshot(SRC);b,_,_=snapshot(out);self.assertEqual([(k,v['text']) for k,v in a.items()],[(k,v['text']) for k,v in b.items()])
   with ZipFile(SRC) as z,ZipFile(out) as zz:self.assertEqual(z.read('ppt/slides/slide1.xml'),zz.read('ppt/slides/slide1.xml'))
   with self.assertRaises(ValueError):apply(SRC,p,out)
   wrong=copy.deepcopy(p);wrong['source_sha256']='bad'
   with self.assertRaises(ValueError):apply(SRC,wrong,Path(d)/'bad.pptx')
 def test_conflict_protect_collision(self):
  sp=rd(ST/'spec.json');bad=copy.deepcopy(sp);bad['operations'].append({'kind':'align','metric':'left','target_pt':70,'items':[{'page':2,'name':'title'}]})
  with self.assertRaisesRegex(ValueError,'conflicting'):build_plan(SRC,bad)
  bad=copy.deepcopy(sp);bad['protected_pages']=[1,2];self.assertEqual(build_plan(SRC,bad)['status'],'BLOCKED')
  bad={'protected_pages':[1],'operations':[{'kind':'place','items':[{'page':2,'name':'title'}],'rect_pt':[55,194,850,58]}]};self.assertEqual(build_plan(SRC,bad)['status'],'BLOCKED')
 def test_distribute(self):
  spec={'operations':[{'kind':'distribute','axis':'y','start_pt':144,'gap_pt':14.4,'items':[{'page':2,'name':f'Rectangle {n}'} for n in (3,5,7)]}]}
  p=build_plan(LG/'after.pptx',spec);self.assertEqual(audit(LG/'after.pptx',p)['status'],'PASS_CONSTRAINTS_ONLY')
 def test_render_verified(self):
  import fitz
  from pptx.util import Pt
  from presentation_seed import blank_layout,new_presentation
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);pptx=root/'sample.pptx';pdf=root/'deck.pdf';receipt=root/'receipt.json'
   deck=new_presentation();s=deck.slides.add_slide(blank_layout(deck))
   for i,txt in enumerate(('First title','Second title')):
    box=s.shapes.add_textbox(Pt(60+i*290),Pt(50),Pt(240),Pt(45))
    box.name=txt;box.text=txt
   deck.save(pptx)
   spec={'render_alignment':[{'label':'Title baseline','metric':'baseline_y','tolerance_pt':.5,
                              'items':[{'page':1,'name':name} for name in ('First title','Second title')]}]}
   def fixture(second_y):
    with fitz.open() as doc:
     page=doc.new_page(width=960,height=540)
     page.insert_text((60,78),'First title')
     page.insert_text((350,second_y),'Second title')
     doc.save(pdf)
    wr(receipt,{'pptx_sha256':H(pptx),'pdf_sha256':H(pdf),'renderer':'generated measurement fixture'})
   fixture(78)
   self.assertEqual(verify(pptx,root,spec)['status'],'PASS_RENDER_ALIGNMENT_ONLY')
   fixture(87)
   self.assertEqual(verify(pptx,root,spec)['status'],'REVIEW_REQUIRED')
   with self.assertRaisesRegex(ValueError,'stale render receipt'):verify(SRC,root,spec)
 def test_connected_and_unknown_selector(self):
  flow=R/'examples/v16/verified/flow/flow-A.pptx';o,pg,_=snapshot(flow);self.assertTrue(pg[1]['edges']);k=next(k for k,v in o.items() if v['safe_geometry']);q=o[k]['rect_pt'].copy();q[0]+=2
  p=build_plan(flow,{'protected_pages':[],'operations':[{'kind':'place','items':[{'page':k[0],'id':k[1]}],'rect_pt':q}]});self.assertEqual(p['status'],'BLOCKED')
  with self.assertRaises(ValueError):build_plan(SRC,{'operations':[{'kind':'align','metric':'left','target_pt':55,'items':[{'page':99,'name':'x'}]}]})
if __name__=='__main__':unittest.main()
