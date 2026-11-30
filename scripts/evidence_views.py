"""Place native crops of the same source and keep annotations tied to source coordinates."""
from io import BytesIO
from pptx.enum.text import PP_ALIGN
from pptx.util import Pt
from ledger_layout import wraps,readable_ink
from visual_spec_type import select_faces
from viewing_layout import unit_box


def regions(page):
    f=page.get('figure') or {}
    rects=f.get('regions')
    if rects is None:return []
    if not isinstance(rects,list) or len(rects) not in (1,2) or len(page['items'])!=2:
        raise ValueError('Provide one detail or two comparison regions and two matching text items')
    return [unit_box(r,'figure.regions') for r in rects]


def fitted(region, source_size, slot):
    sx,sy,sw,sh=region;pw,ph=source_size
    x,y,w,h=slot
    scale=min(w/(sw*pw),h/(sh*ph));rw,rh=sw*pw*scale,sh*ph*scale
    return [x+(w-rw)/2,y+(h-rh)/2,rw,rh],[sx,sy,1-sx-sw,1-sy-sh]


def geometry(page, spec, dims):
    rects=regions(page)
    if len(rects)==2:
        # Equal crops from one camera frame preserve scale without guessing the dimensions of two subjects.
        width=max(r[2] for r in rects);height=max(r[3] for r in rects)
        rects=[[max(0,min(1-width,x+(w-width)/2)),max(0,min(1-height,y+(h-height)/2)),width,height]
               for x,y,w,h in rects]
    else:
        rects=[[0,0,1,1],rects[0]]
    w,h=spec['canvas_pt'];a=spec['anchors'];span=w-a['left']-a['right'];gap=.042*span
    cw=(span-gap)/2
    top=a['body_top']-4
    bottom=a['body_bottom']
    if not page.get('note') and not page.get('figure',{}).get('caption'):
        bottom=min(a['footer']-8,bottom+.08*h)
    t=spec['typography']
    sizes=[]
    for item in page['items']:
        head=t['node']*wraps(item['title'],cw,t['node'],select_faces(t,'body','node'),True)*1.45
        body=t['body']*wraps(item['body'],cw,t['body'],select_faces(t,'body'),False)*1.48 if item['body'] else 0
        sizes.append((head,body))
    labels=max(a+b for a,b in sizes)
    img_h=bottom-top-labels-11
    if img_h<.15*h:raise ValueError('Insufficient evidence area; shorten the explanation or split the slide')
    out=[]
    for n,rect in enumerate(rects):
        x=a['left']+n*(cw+gap)
        frame,crop=fitted(rect,dims,[x,top,cw,img_h])
        # Keep copy attached to visible pixels even when a square crop is contained in a wide column.
        min_label=min(cw,max(t['node']*3,cw*.74))
        label_w=min(cw,max(frame[2],min_label))
        label_x=min(x+cw-label_w, max(x,frame[0]))
        title_h=wraps(page['items'][n]['title'],label_w,t['node'],select_faces(t,'body','node'),True)*t['node']*1.45
        body_h=wraps(page['items'][n]['body'],label_w,t['body'],select_faces(t,'body'),False)*t['body']*1.48 if page['items'][n]['body'] else 0
        if top+img_h+5+title_h+body_h>bottom+.05:
            # Refit both figures with the same label reservation so photographic comparisons keep the same scale.
            label_x=x;label_w=cw;title_h,body_h=sizes[n]
        out.append({'frame':frame,'crop':crop,'label':[label_x,top+img_h+5,label_w,title_h,body_h]})
    return out


def add_picture(p,source,name,frame,crop,caption):
    shape=p.slide.shapes.add_picture(BytesIO(source),*[Pt(n) for n in frame])
    shape.name=name
    shape.crop_left,shape.crop_top,shape.crop_right,shape.crop_bottom=crop
    shape._element.nvPicPr.cNvPr.set('descr',caption)
    p.object_ids.append(name)
    return shape


def draw(p,image):
    page=p.page;fig=page['figure']
    geo=geometry(page,p.spec,image[2])
    for n,(data,item) in enumerate(zip(geo,page['items'])):
        add_picture(p,image[0],f'evidence-photo-{n+1}',data['frame'],data['crop'],item['title'])
        x,y,w,title_h,body_h=data['label']
        key='item-'+item['id']
        p.text(key+'-title',item['title'],x,y,w,title_h,p.type['node'],p.ink,bold=True,face_role='node')
        if body_h:p.text(key+'-body',item['body'],x,y+title_h,w,body_h,p.type['body'],p.muted)
    if len(regions(page))==1:
        x,y,w,h=geo[0]['frame'];sx,sy,sw,sh=fig['regions'][0]
        halo=p.shape('detail-halo',x+w*sx,y+h*sy,w*sw,h*sh,p.accent,'white')
        halo.fill.background();halo.line.width=Pt(4.5)
        indicator=p.shape('detail-location',x+w*sx,y+h*sy,w*sw,h*sh,p.accent,p.accent)
        indicator.fill.background();indicator.line.width=Pt(2)
    draw_mark(p,geo[0]['frame'],geo[0]['crop'])
    if fig.get('caption'):
        x,y,w,h=p.view['caption_box']
        p.text('figure-caption',fig['caption'],x,y,w,h,p.type['note']*.85,p.muted)


def marker_geometry(mark,frame,crop):
    if not isinstance(mark,dict) or not isinstance(mark.get('label'),str) or not mark['label'].strip():
        raise ValueError('figure.mark needs a point and a short text label')
    point=mark.get('point')
    if not isinstance(point,list) or len(point)!=2 or any(type(n) not in (float,int) or not 0<=n<=1 for n in point):
        raise ValueError('figure.mark.point must use normalized source coordinates')
    fx,fy,fw,fh=frame;l,t,r,b=crop
    u=(point[0]-l)/(1-l-r);v=(point[1]-t)/(1-t-b)
    if not (0<=u<=1 and 0<=v<=1):raise ValueError('Annotated detail falls outside the displayed crop')
    x=fx+fw*u;y=fy+fh*v
    label_w=min(fw*.48,max(65,len(mark['label'])*14+12));label_h=22
    lx=x+7 if x+7+label_w<=fx+fw else x-label_w-7
    return [x,y],[max(fx,min(lx,fx+fw-label_w)),max(fy,min(y-11,fy+fh-label_h)),label_w,label_h]


def draw_mark(p,frame,crop):
    mark=p.page['figure'].get('mark')
    if mark is None:return
    (x,y),(lx,ly,lw,lh)=marker_geometry(mark,frame,crop)
    p.shape('evidence-point',min(p.w-5,max(0,x-2.5)),min(p.h-5,max(0,y-2.5)),5,5,p.accent)
    p.shape('evidence-callout-field',lx,ly,lw,lh,p.accent)
    p.text('evidence-callout',mark['label'],lx+3,ly+2,lw-6,lh-2,12,readable_ink(p.palette,p.accent),align=PP_ALIGN.CENTER)

