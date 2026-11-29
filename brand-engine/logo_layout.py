#!/usr/bin/env python3
"""Plan approved raster logo placements in inches. Preserve original image bytes; optional alpha-only crop is separate and explicit."""
import argparse, hashlib, json, math
from pathlib import Path
from PIL import Image
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'design-system'))
from tokens import contrast,rgb

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def bounds(path):
    with Image.open(path) as im:
        if im.format not in ('PNG','JPEG','WEBP','TIFF'):raise ValueError('raster PNG/JPEG/WEBP/TIFF only; vector logos require trusted local render/approved variant')
        rgba=im.convert('RGBA');b=rgba.getchannel('A').getbbox()
        if not b:raise ValueError('empty transparent logo')
        return {'pixels':list(rgba.size),'visible_px':list(b),'has_alpha_padding':b!=(0,0,*rgba.size),'sha256':sha(path)}
def trim_alpha(source,dest,authorized=False):
    if not authorized:raise ValueError('transparent-margin removal requires permission')
    if Path(source).resolve()==Path(dest).resolve() or Path(dest).exists():raise ValueError('new output required')
    if Path(dest).suffix.lower()!='.png':raise ValueError('output must be PNG')
    with Image.open(source) as im:
        im=im.convert('RGBA');b=im.getchannel('A').getbbox()
        if not b:raise ValueError('empty logo')
        im.crop(b).save(dest,'PNG')
    return bounds(dest)
def intersects(a,b):return a[0]<b[0]+b[2] and b[0]<a[0]+a[2] and a[1]<b[1]+b[3] and b[1]<a[1]+a[3]
def expand(a,p):return [a[0]-p,a[1]-p,a[2]+2*p,a[3]+2*p]
def inside(a,W,H):return a[0]>=-1e-8 and a[1]>=-1e-8 and a[0]+a[2]<=W+1e-8 and a[1]+a[3]<=H+1e-8

def legibility(path,bg):
    # Heuristic on opaque mark pixels vs background; logos are not WCAG text, gradients need rendered review.
    r,g,b=[round(v*255) for v in rgb(bg)]
    with Image.open(path) as im:
        im=im.convert('RGBA');im.thumbnail((256,256));vals=[];cache={}
        for x,y,z,a in im.getdata():
            if a<230:continue
            color='#%02X%02X%02X'%(round((x*a+r*(255-a))/255),round((y*a+g*(255-a))/255),round((z*a+b*(255-a))/255))
            if color not in cache:cache[color]=contrast(color,bg)
            vals.append(cache[color])
    if not vals:return {'status':'unknown','fraction_at_3':None}
    return {'status':'heuristic','fraction_at_3':round(sum(x>=3 for x in vals)/len(vals),4),'median':round(sorted(vals)[len(vals)//2],3),'note':'Raster mark vs uniform background, not certification. Opaque logo plate and brand-approved multi-color marks require visual review.'}

PRESETS={'cover':(.23,.105,['top-left','top-right','bottom-left','bottom-right']), 'section':(.17,.080,['top-left','top-right','bottom-right','bottom-left']), 'body':(.15,.070,['top-right','top-left','bottom-right','bottom-left']), 'evidence':(.14,.065,['top-right','top-left','bottom-right','bottom-left']), 'closing':(.23,.105,['center','top-left','top-right','bottom-right','bottom-left'])}

def plan(request):
    W,H=map(float,request.get('slide_size',[13.333333,7.5]));role=request.get('role','body');maxw,maxh,anchors=PRESETS[role];m=float(request.get('margin_in',.48));clear=float(request.get('clearspace_ratio',.25));minimum=float(request.get('min_visible_height_in',.16));occupied=request.get('occupied',[]);bg=request.get('background');anchor=request.get('anchor');strict=bool(request.get('anchor_locked'));scale=float(request.get('scale',1));threshold=float(request.get('min_fraction_at_3',.60));rejected=[];choices=[]
    if W<=0 or H<=0 or m<0 or clear<0 or minimum<=0 or scale<=0:raise ValueError('invalid layout dimensions')
    if strict and not anchor:raise ValueError('anchor_locked needs anchor')
    if anchor:anchors=[anchor]+([] if strict else [x for x in anchors if x!=anchor])
    for variant in request.get('variants',[]):
        vid=variant['id'];path=variant['path']
        if variant.get('approved') is not True:rejected.append([vid,'source not approved']);continue
        info=bounds(path);pw,ph=info['pixels'];x0,y0,x1,y1=info['visible_px'];vw,vh=x1-x0,y1-y0
        size=min(W*maxw*scale/vw,H*maxh*scale/vh)
        width,height=vw*size,vh*size;pad=height*clear
        if height<minimum:rejected.append([vid,'visible mark below minimum height; use approved alternate lockup or redesign']);continue
        leg=legibility(path,bg) if bg else {'status':'requires_rendered_background_review','fraction_at_3':None}
        if leg['fraction_at_3'] is not None and leg['fraction_at_3']<threshold:
            rejected.append([vid,'poor mark/background separation; use approved alternate or authorized quiet plate']);continue
        for rank,pos in enumerate(anchors):
            if pos=='center':x,y=(W-width)/2,(H-height)/2
            elif pos in ('top-left','top-right','bottom-left','bottom-right'):
                x=m+pad if pos.endswith('left') else W-m-pad-width;y=m+pad if pos.startswith('top') else H-m-pad-height
            else:raise ValueError('unknown anchor '+pos)
            visible=[x,y,width,height];whole=[x-x0*size,y-y0*size,pw*size,ph*size];safe=expand(visible,pad)
            if not inside(whole,W,H) or not inside(safe,W,H) or any(intersects(safe,o['box']) for o in occupied):
                rejected.append([vid,pos,'occupied or outside slide; move other elements or choose approved alternate']);continue
            ppi=vw/width;choices.append((rank,-(leg.get('fraction_at_3') or 0),vid,{'variant_id':vid,'path':str(path),'sha256':info['sha256'],'pixels':info['pixels'],'visible_px':info['visible_px'],'anchor':pos,'box_in':whole,'visible_box_in':visible,'clear_box_in':safe,'clearspace_in':pad,'visible_height_in':height,'ppi':round(ppi,1),'legibility':leg,'warnings':(['raster below 150ppi; request vector or better source'] if ppi<150 else [])+(['anchor changed; record exception, preserve approved master if locked'] if anchor and pos!=anchor else [])}))
    return {'version':'1.4','slide':request.get('slide',1),'logo_id':request.get('logo_id','primary'),'role':role,'status':'planned_requires_visual_review' if choices else 'blocked','selected':min(choices,key=lambda x:x[:3])[3] if choices else None,'rejected':rejected,'policy':'Default anchor and dimensions are proposals; approved brand rules override. No recoloring, stretch, or AI reconstruction. Unknown image background => actual render review. Occupied boxes must include title, evidence, hero and existing master objects.'}

def add_logo(slide,decision):
    from pptx.util import Inches
    s=decision['selected'];assert s and sha(s['path'])==s['sha256'],'missing or changed source logo'
    x,y,w,h=s['box_in'];p=slide.shapes.add_picture(s['path'],Inches(x),Inches(y),width=Inches(w),height=Inches(h));p.name='PDLogo:'+decision['logo_id'];return p

def audit_pptx(path,decisions):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    p=Presentation(path);issues=[];n=0
    for d in decisions:
        s=d.get('selected');page=int(d['slide']);name='PDLogo:'+d['logo_id']
        if not s:issues.append(f'slide {page}: blocked placement');continue
        if not 1<=page<=len(p.slides):issues.append(f'slide {page}: missing slide');continue
        matches=[x for x in p.slides[page-1].shapes if x.name==name]
        if len(matches)!=1 or matches[0].shape_type!=MSO_SHAPE_TYPE.PICTURE:issues.append(f'slide {page}: expected one named picture {name}');continue
        z=matches[0];n+=1;actual=[v/914400 for v in (z.left,z.top,z.width,z.height)]
        if any(abs(a-b)>.006 for a,b in zip(actual,s['box_in'])):issues.append(f'slide {page}: position/size drift')
        if hashlib.sha256(z.image.blob).hexdigest()!=s['sha256']:issues.append(f'slide {page}: image bytes differ')
        if any(abs(v)>1e-6 for v in (z.crop_left,z.crop_right,z.crop_top,z.crop_bottom,z.rotation)):issues.append(f'slide {page}: unexpected crop/rotation')
    return {'status':'PASS' if not issues else 'FAIL','checked':n,'issues':issues,'limits':'Named top-level images only; original masters, groups, additional marks, visual clearspace and all slide content must be reviewed separately.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--requests',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--audit-pptx',type=Path);a=p.parse_args();d=json.loads(a.requests.read_text(encoding='utf8'));rows=[plan(r) for r in (d if isinstance(d,list) else [d])];out={'plans':rows};out['audit']=audit_pptx(a.audit_pptx,rows) if a.audit_pptx else None;a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8');print(a.out);raise SystemExit(any(not r['selected'] for r in rows) or bool(out['audit'] and out['audit']['issues']))
