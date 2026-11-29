#!/usr/bin/env python3
"""Deterministic contain/cover crop plan; no image mutation. x/y/w/h use inches; source rect fractions use 0..1."""
import argparse,json,math
from pathlib import Path
def fit(request):
    x,y,w,h=map(float,request['target_box']);iw,ih=map(float,request['source_pixels']);fx,fy=map(float,request.get('focal_point',[.5,.5]));mode=request.get('mode','contain');role=request.get('role','illustration');
    if not all(map(math.isfinite,[x,y,w,h,iw,ih,fx,fy])) or min(w,h,iw,ih)<=0 or not (0<=fx<=1 and 0<=fy<=1) or mode not in ('contain','cover'):raise ValueError('invalid dimensions, focal point or fit mode')
    protected=request.get('protected_box');
    if protected is not None:
        a,b,c,d=map(float,protected)
        if min(a,b)<0 or min(c,d)<=0 or a+c>1.000001 or b+d>1.000001 or not all(map(math.isfinite,[a,b,c,d])):raise ValueError('invalid protected source box')
    reason='requested contain';
    if mode=='cover' and (role in ('logo','evidence','screenshot','chart') or request.get('crop_authorized') is not True):mode='contain';reason='meaningful / protected asset or crop not approved'
    if mode=='cover':
        scale=max(w/iw,h/ih);cw,ch=w/scale/iw,h/scale/ih
        lo_x,hi_x=0,max(0,1-cw);lo_y,hi_y=0,max(0,1-ch)
        if protected is not None:
            lo_x=max(lo_x,a+c-cw);hi_x=min(hi_x,a);lo_y=max(lo_y,b+d-ch);hi_y=min(hi_y,b)
        if lo_x>hi_x+1e-8 or lo_y>hi_y+1e-8:mode='contain';reason='protected subject cannot fit cover crop; recompose or use contain'
        else:
            l=max(lo_x,min(hi_x,fx-cw/2));t=max(lo_y,min(hi_y,fy-ch/2));return {'mode':'cover','box_in':[x,y,w,h],'crop':{'left':l,'top':t,'right':max(0,1-l-cw),'bottom':max(0,1-t-ch)},'reason':'approved crop preserves declared protected region','source_visible':[l,t,cw,ch],'manual_review':'Inspect actual image, focal point, and text-safe areas; protected region is provided by agent, not detected.'}
    scale=min(w/iw,h/ih);pw,ph=iw*scale,ih*scale;return {'mode':'contain','box_in':[x+(w-pw)/2,y+(h-ph)/2,pw,ph],'crop':{'left':0,'top':0,'right':0,'bottom':0},'reason':reason,'source_visible':[0,0,1,1],'manual_review':'Review legibility and letterboxing; never stretch to fill.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('request',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=fit(json.loads(a.request.read_text(encoding='utf8')));a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');print(a.out)
