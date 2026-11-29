"""Measure contrast and quiet areas on the native full slide + same-slide erased-object render."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageFilter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'quality'))
from deck_parts import file_sha, project_file

def luminance(arr):
    s=np.asarray(arr,dtype=float)/255
    lin=np.where(s<=.04045,s/12.92,((s+.055)/1.055)**2.4)
    return lin@np.array([.2126,.7152,.0722])

def measure(visible, erased, box):
    with Image.open(visible) as f, Image.open(erased) as h:
        if f.size!=h.size:raise ValueError('render sizes differ')
        w,hgt=f.size;x,y,r,b=box
        if not 0<=x<r<=1 or not 0<=y<b<=1:raise ValueError('region outside slide')
        crop=(int(x*w),int(y*hgt),min(w,int(np.ceil(r*w))),min(hgt,int(np.ceil(b*hgt))))
        ink=f.convert('RGB').crop(crop);back=h.convert('RGB').crop(crop)
    fore=np.asarray(ink,dtype=float); bg=np.asarray(back,dtype=float)
    if min(bg.shape[:2])<4:raise ValueError('region too small')
    delta=np.max(abs(fore-bg),axis=2)
    diff=delta[delta>1];actual=None
    if diff.size>=8:
        # Prefer the centers of strokes over antialias edge samples.
        solid=delta>=np.percentile(diff,85)
        la,lb=luminance(fore)[solid],luminance(bg)[solid]
        ratios=(np.maximum(la,lb)+.05)/(np.minimum(la,lb)+.05)
        actual=float(np.percentile(ratios,5))
    luma=np.asarray(back.convert('L'),dtype=float)
    med=np.asarray(back.convert('L').filter(ImageFilter.MedianFilter(3)),dtype=float)
    residual=abs(luma-med)
    # Smooth slopes give short or zero plateaus; repeated runs bounded by visible
    # jumps on multiple transects flag possible posterization for full-size review.
    flagged=0
    for row in luma[np.linspace(0,len(luma)-1,7,dtype=int)]:
        diffrow=np.diff(row)
        boundaries=np.flatnonzero(abs(diffrow)>=2)
        intervals=np.diff(boundaries)
        if len(intervals)>=3 and np.count_nonzero((intervals>=4)&(intervals<max(12,len(row)//3)))>=3:
            flagged+=1
    return {'observed_stroke_contrast_p05':round(actual,2) if actual is not None else None,
            'tested_pixels':int(diff.size),'quiet_luma_p05_p95':[float(v) for v in np.percentile(luma,[5,95])],
            'high_frequency_residual_p95':float(np.percentile(residual,95)),
            'possible_banding_rows':flagged,'banding_rows_sampled':7}

def audit(deck, render_folder, rules):
    folder=Path(render_folder)
    render=json.loads((folder/'optical-render.json').read_text('utf-8-sig'))
    if render['source_sha256']!=file_sha(deck):raise ValueError('PPTX differs from the recorded native render')
    by_id={(r['page'],r['id']):r for r in render['objects']}
    results=[];pw,ph=render['slide_size_pt']
    for item in rules:
        p,i=item['page'],item['id'];row=by_id.get((p,i)); result={'page':p,'id':i,'role':item['role']}
        if row is None:results.append({**result,'status':'unverified','reason':'erased picture missing'});continue
        base=project_file(folder,row['visible']);old=project_file(folder,row['erased'])
        if file_sha(base)!=row['visible_sha256'] or file_sha(old)!=row['erased_sha256']:raise ValueError('render hash mismatch')
        x,y,w,h=row['rect_pt'];metrics=measure(base,old,[x/pw,y/ph,(x+w)/pw,(y+h)/ph])
        ratio=metrics['observed_stroke_contrast_p05']
        issues=[]
        if ratio is None:issues.append('no measurable foreground')
        elif ratio<item.get('minimum_contrast',4.5):issues.append('contrast below project threshold')
        if metrics['high_frequency_residual_p95']>item.get('max_residual',3):issues.append('review high-frequency texture')
        if metrics['possible_banding_rows']>=4:issues.append('inspect gradient at projection size')
        results.append({**result,**metrics,'status':'review' if issues else 'pass','findings':issues})
    return results

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pptx');p.add_argument('render_folder');p.add_argument('spec',type=Path)
    p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    result=audit(a.pptx,a.render_folder,json.loads(a.spec.read_text('utf-8-sig')))
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    return int(any(v['status']!='pass' for v in result))
if __name__=='__main__':raise SystemExit(main())
