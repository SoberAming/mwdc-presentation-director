#!/usr/bin/env python3
"""Measure first-line PDF text origins/baselines from an actual local PPTX export.
PDF typographic extents are not pixel ink bounds. Nonunique, wrapped, rasterized,
unsupported, or missing text is UNVERIFIED; it is never treated as passing.
"""
import argparse,hashlib,math,subprocess,sys,unicodedata
from pathlib import Path
from precision import snapshot,select,H,rd,wr
ROOT=Path(__file__).resolve().parents[1]

def clean(t):return ''.join(unicodedata.normalize('NFC',t).split())
def render(pptx,folder):
 folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);before=H(pptx)
 subprocess.run([sys.executable,str(ROOT/'scripts/render.py'),str(pptx),'--out',str(folder)],check=True,timeout=240)
 if H(pptx)!=before:raise ValueError('source changed during render')
 r={'pptx_sha256':before,'pdf_sha256':H(folder/'deck.pdf'),'renderer':'local presentation export','pdf':'deck.pdf'};wr(folder/'receipt.json',r);return r

def verify(pptx,folder,spec):
 import fitz
 folder=Path(folder);receipt=rd(folder/'receipt.json');pdf=folder/'deck.pdf'
 if receipt['pptx_sha256']!=H(pptx) or receipt['pdf_sha256']!=H(pdf):raise ValueError('stale render receipt or changed file')
 objs,pg,canvas=snapshot(pptx);p=fitz.open(pdf);lines={}
 if len(p)!=len(pg):raise ValueError('slide count differs from render')
 for i,page in enumerate(p,1):
  if abs(page.rect.width-canvas[0])>.8 or abs(page.rect.height-canvas[1])>.8:raise ValueError('canvas does not match render')
  ls=[]
  for block in page.get_text('dict')['blocks']:
   for line in block.get('lines',[]):
    ss=line['spans'];txt=clean(''.join(s['text'] for s in ss));
    if not ss or not txt or abs(line.get('dir',(1,0))[1])>.01:continue
    ls.append({'text':txt,'origin_x':ss[0]['origin'][0],'baseline_y':ss[0]['origin'][1],'bbox_top':line['bbox'][1],'bbox':list(line['bbox']),'fonts':sorted({s['font'] for s in ss})})
  lines[i]=ls
 results=[]
 for rule in spec.get('render_alignment',[]):
  tol=float(rule.get('tolerance_pt',1));met=rule['metric'];rows=[];missing=[]
  if not 0<tol<=3 or met not in ('origin_x','baseline_y','bbox_top'):raise ValueError('invalid render rule')
  for ref in rule['items']:
   k=select(objs,ref);o=objs[k];first=clean(o['text'].split('\n')[0]);matches=[l for l in lines[k[0]] if l['text']==first] if first else []
   if len(matches)!=1:missing.append({'ref':ref,'reason':f'{len(matches)} exact first-paragraph matches; may be wrapped, split, duplicated, or rasterized'});continue
   rows.append({'ref':ref,'value_pt':round(matches[0][met],3),'fonts':matches[0]['fonts']})
  vals=[r['value_pt'] for r in rows];target=rule.get('target_pt');drift=(max(abs(v-target) for v in vals) if target is not None else max(vals)-min(vals)) if vals else None
  status='UNVERIFIED' if missing or not vals else 'PASS' if drift<=tol else 'FAIL'
  results.append({'label':rule['label'],'metric':met,'status':status,'drift_pt':round(drift,3) if drift is not None else None,'tolerance_pt':tol,'measurements':rows,'unverified':missing})
 p.close();return {'status':'PASS_RENDER_ALIGNMENT_ONLY' if results and all(r['status']=='PASS' for r in results) else 'REVIEW_REQUIRED','pptx_sha256':H(pptx),'pdf_sha256':H(pdf),'rules':results,'limits':'Actual PDF text origins, not visual ink or full overflow detection. Exact unique first paragraph only. Font fallback, clipping, complex slides and PowerPoint renderer parity still require visual review.'}
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('pptx');p.add_argument('--render-dir',required=True);p.add_argument('--spec',required=True);p.add_argument('--out',required=True);p.add_argument('--reuse-receipt',action='store_true');a=p.parse_args()
 if not a.reuse_receipt:render(a.pptx,a.render_dir)
 r=verify(a.pptx,a.render_dir,rd(a.spec));wr(a.out,r);print(r['status']);raise SystemExit(r['status']!='PASS_RENDER_ALIGNMENT_ONLY')
