"""Resolve the viewing task into editable geometry, using the brief and the page's content."""
import math
import re
from io import BytesIO

from pptx.util import Pt
from pptx.enum.text import PP_ALIGN

from ledger_layout import wraps
from visual_spec_type import select_faces


def intent(brief):
    mode = brief.get('viewing_task')
    if mode is not None:
        if mode not in ('stage', 'reading', 'standard'):
            raise ValueError('viewing_task must be stage, reading or standard')
        return mode
    request = brief.get('request', '')
    stage = re.search(r'舞台|现场(?:讲解|演讲|发布|放映)|大屏|keynote|on[- ]stage', request, re.I)
    reading = re.search(r'会后(?:阅读|发给)|独立(?:阅读|传阅)|自行(?:阅读|传阅)|leave[- ]behind|read[- ]ahead', request, re.I)
    if bool(stage) == bool(reading):
        return 'standard'
    return 'stage' if stage else 'reading'


def unit_box(rect, name):
    if (not isinstance(rect,list) or len(rect)!=4 or
        any(type(v) not in (int,float) or not math.isfinite(v) for v in rect)
        or min(rect[:2])<0 or min(rect[2:])<=0 or rect[0]+rect[2]>1.000001 or rect[1]+rect[3]>1.000001):
        raise ValueError(name+' must be a normalized [left,top,width,height] within the canvas')
    return rect


def photo_frame(box, dimensions, fit, focus, protect=None):
    x, y, w, h = box
    iw, ih = dimensions
    fx, fy = focus
    if fit == 'contain':
        scale = min(w/iw, h/ih)
        pw, ph = iw*scale, ih*scale
        return [x+(w-pw)/2, y+(h-ph)/2, pw, ph], [0]*4
    vw, vh = min(1, w/h/(iw/ih)), min(1, h/w*(iw/ih))
    l = max(0, min(1-vw, fx-vw/2))
    t = max(0, min(1-vh, fy-vh/2))
    if protect:
        px,py,pw,ph=unit_box(protect,'figure.protect')
        if pw>vw+1e-9 or ph>vh+1e-9:
            return photo_frame(box,dimensions,'contain',focus)
        l=max(px+pw-vw,min(px,l))
        t=max(py+ph-vh,min(py,t))
    return list(box), [l,t,max(0,1-vw-l),max(0,1-vh-t)]


def plan(brief, page, spec):
    mode = intent(brief)
    role = spec['roles'][page['role']]
    figure = page.get('figure')
    study=page.get('_case') or {}
    if figure is not None and 'regions' in figure:
        from evidence_views import regions
        regions(page)
        if role.get('frame_locked') or role['composition']!='pairs':
            raise ValueError('Use an unlocked pairs role for photographic evidence views')
        header=dict(page);header.pop('figure')
        resolved=plan(dict(brief,viewing_task=mode if mode!='standard' else 'reading'),header,spec)
        a=spec['anchors'];width,height=spec['canvas_pt']
        resolved.update(kind='evidence',caption_box=[a['left'],a['body_bottom']+2,width-a['left']-a['right'],max(2,a['note']-a['body_bottom']-2)])
        return resolved
    if mode == 'standard' and figure is None and 'frame' not in role and not study:
        return None
    if role.get('frame_locked') and not figure:
        return None
    w,h = spec['canvas_pt']
    a,t = spec['anchors'],spec['typography']
    left,right = a['left'],w-a['right']
    stage = mode == 'stage'
    cover = role['composition'] == 'cover'
    settings = role.get('frame', {})
    keys={'title_box','lead_box','footer_box','note_box','details_box'}
    if (not isinstance(settings,dict) or set(settings)-keys-{'marker','footer_rule','align'} or
        any(type(settings[k]) is not bool for k in ('marker','footer_rule') if k in settings)):
        raise ValueError('invalid optional frame settings')
    align=settings.get('align','left')
    if align not in ('left','center','right'):
        raise ValueError('unsupported title alignment')
    base = {'mode': mode, 'marker': settings.get('marker', False), 'footer_rule': settings.get('footer_rule', not stage),
            'leading': 1.00 if stage else 1.09, 'tracking_pt': -.2 if stage else 0,
            'align':align, 'kind': 'body', 'footer_box': [left,a['footer'],right-left,h-a['footer']],
            'note_box': [left,a['note'],right-left,a['footer']-a['note']-10]}
    if figure is not None:
        if role.get('frame_locked'):
            raise ValueError('an editorial figure needs an unlocked layout or a dedicated figure slot in the master')
        if not isinstance(figure,dict) or not isinstance(figure.get('src'),str) or not figure['src'].strip():
            raise ValueError('figure needs a local src')
        if role['composition'] not in ('cover','pairs'):
            raise ValueError('use a photo spread or separate evidence slide to retain the full native diagram')
        focus=figure.get('focus',[.5,.5])
        if (not isinstance(focus,list) or len(focus)!=2 or
            any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in focus)):
            raise ValueError('figure.focus needs two normalized coordinates')
        fit=figure.get('fit','contain' if figure.get('evidence') else 'cover')
        if fit not in ('cover','contain') or not isinstance(figure.get('caption',''),str):
            raise ValueError('invalid figure fit or caption')
        if not stage and not cover and study.get('operation') in ('detail','callout') and 'slot' not in figure:
            photo=[left,.085*h,.48*w,.67*h]
            tx=.58*w;tw=right-tx
        elif stage and not cover:
            photo=[0,0,.51*w,.89*h]
            tx=.556*w; tw=right-tx
        elif stage:
            photo=[.51*w,0,.49*w,h]
            tx=left; tw=.46*w-tx
        else:
            photo=[.585*w,.115*h,right-.585*w,.67*h]
            tx=left; tw=.535*w-left
        if 'protect' in figure:
            unit_box(figure['protect'],'figure.protect')
        custom_slot=figure.get('slot')
        if custom_slot is not None:
            photo=[v*d for v,d in zip(unit_box(custom_slot,'figure.slot'),[w,h,w,h])]
        has_caption=bool(figure.get('caption'))
        if has_caption and stage and cover and custom_slot is None:
            photo[3] -= .095*h
        base.update(kind='figure',photo_box=photo,fit=fit,focus=focus,
                    caption_box=[photo[0]+9,min(photo[1]+photo[3]+4,h-.075*h),photo[2]-18,.06*h])
        # Copy and mandatory attribution stay together on the text rail.
        base['footer_box']=[tx,a['footer'],tw,h-a['footer']]
        base['note_box']=[tx,.828*h,tw,.09*h]
        top=(.24 if stage and cover else .123)*h
        title_bottom=(.52 if stage and cover else .375)*h
        lead_y=title_bottom+.015*h
        base['lead_box']=[tx,lead_y,tw,.115*h]
        base['details_box']=[tx,.525*h,tw,.28*h]
    elif cover:
        tx=left;tw=right-left;top=.245*h;title_bottom=.54*h
        base['lead_box']=[tx,.58*h,tw,.14*h]
    else:
        tx=left;tw=right-left;top=.055*h if stage else a['title']*.68
        title_bottom=a['lead']-8
        base['lead_box']=[tx,a['lead']-4,tw,a['body_top']-a['lead']]
    if page.get('asset'):
        # Reserve space for an independently declared small trademark on pages without a photograph.
        if not figure:
            tw -= .09*w
    starting=t['cover' if cover else 'title']*(1.23 if stage else .90)
    if study and 'title_box' not in settings and 'title_weight' not in role:
        dense=len(page['items'])>=3 or sum(len(i['body']) for i in page['items'])>100
        if study['operation'] in ('record','exception') and dense:
            starting*=.94
            base['leading']=1.08
        elif study['operation']=='pause' and not page['items'] and len(page['title'])<=16:
            starting*=1.06
    if 'title_box' in settings:
        tx,top,tw,height=[v*d for v,d in zip(unit_box(settings['title_box'],'frame.title_box'),[w,h,w,h])]
    else:
        height=title_bottom-top
    faces=select_faces(t,'title')
    prefix=role.get('title_break_after')
    if prefix and (not page['title'].startswith(prefix) or prefix==page['title']):
        raise ValueError('title_break_after must be an exact nonfinal prefix')
    # Prefer a phrase boundary when the display face would otherwise wrap a few final characters.
    if not prefix and figure and stage:
        prefix=next((page['title'][:m.end()] for m in re.finditer('[，、：]',page['title'])
                     if 2 <= m.end() < len(page['title'])-1),None)
    title=page['title'] if not prefix else prefix+'\n'+page['title'][len(prefix):]
    size=starting
    while wraps(title,tw*.97,size,faces,True)*size*1.36>height:
        size-=1
        if size<max(11,starting*.54):
            raise ValueError(f"page {page['number']}: reserve more title space or edit the heading")
    if figure:
        title_depth=wraps(title,tw*.97,size,faces,True)*size*1.36
        base['lead_box'][1]=min(base['lead_box'][1],top+title_depth+.025*h)
        if not cover:
            lead_depth=wraps(page['lead'],tw,t['lead'],select_faces(t,'lead'),False)*t['lead']*1.45
            detail_y=min(base['details_box'][1], base['lead_box'][1]+lead_depth+.093*h)
            base['details_box'][3]+=base['details_box'][1]-detail_y
            base['details_box'][1]=detail_y
    base.update(title_box=[tx,top,tw,height],title_size=round(size,2),break_after=prefix)
    for key in keys-{'title_box'}:
        if key in settings:
            base[key]=[v*d for v,d in zip(unit_box(settings[key],'frame.'+key),[w,h,w,h])]
    if study and 'frame' not in role and not role.get('frame_locked') and not page.get('footer',brief.get('footer','')):
        base['footer_rule']=False
    return base


def draw_frame(p, view):
    b=view['title_box']; t=p.type
    if view['marker']:
        p.shape('header-marker',b[0],max(0,b[1]-10),28,2,p.accent)
    p.text('page-title',p.page['title'],*b,view['title_size'],p.ink,family='title',
           align={'left':PP_ALIGN.LEFT,'center':PP_ALIGN.CENTER,'right':PP_ALIGN.RIGHT}[view['align']],
           bold=p.style.get('title_weight','regular' if p.style['composition']=='cover' else 'bold')=='bold',break_after=view['break_after'])
    p.text('page-lead',p.page['lead'],*view['lead_box'],t['lead'],p.muted,family='lead')
    foot=view['footer_box']
    if view['footer_rule']:
        p.shape('footer-rule',foot[0],foot[1]-8,foot[2],.65,p.rule)
    p.text('footer',p.footer,*foot,t['footer'],p.muted)
    p.text('page-note',p.page['note'],*view['note_box'],t['note'],p.muted)


def draw_figure(p, view, image):
    figure=p.page['figure']
    data, path, dims=image
    frame, crop=photo_frame(view['photo_box'],dims,view['fit'],view['focus'],figure.get('protect'))
    p.check_bounds('main-figure',*frame)
    pic=p.slide.shapes.add_picture(BytesIO(data),*[Pt(x) for x in frame])
    pic.name='main-figure'
    pic.crop_left,pic.crop_top,pic.crop_right,pic.crop_bottom=crop
    pic._element.nvPicPr.cNvPr.set('descr',figure.get('caption') or path.name)
    p.object_ids.append(pic.name)
    from evidence_views import draw_mark
    draw_mark(p,frame,crop)
    x,y,w,h=view['caption_box']
    if view['fit']=='contain' or frame != view['photo_box']:
        x,w=frame[0],frame[2]
        y=frame[1]+frame[3]+4
    p.text('figure-caption',figure.get('caption',''),x,y,w,h,p.type['note']*.90,p.muted)
    x,y,w,h=view['details_box']
    for item in p.page['items']:
        key='item-'+item['id']
        title,body=p.type['node'],p.type['body']
        ht=wraps(item['title'],w,title,select_faces(p.type,'body','node'),True)*title*1.42
        hb=wraps(item['body'],w,body,select_faces(p.type,'body'),False)*body*1.48 if item['body'] else 0
        if y+ht+hb>view['details_box'][1]+h:
            raise ValueError(f"page {p.number}: the photo column needs more room for its copy")
        p.text(key+'-title',item['title'],x,y,w,ht,title,p.accent,bold=True,face_role='node')
        if hb: p.text(key+'-body',item['body'],x,y+ht,w,hb,body,p.ink)
        y+=ht+hb+7


def draw_comparison(p,view):
    items=p.page['items']
    focus=p.page.get('emphasize_items',[])
    picked=next((i for i in items if i['id'] in focus),None) if len(focus)==1 else None
    top,bottom=p.guide['body_top'],p.guide['body_bottom']
    x,w=p.x,p.span
    prominent=view['mode']=='stage' and picked is not None and len(picked['body'])<=8
    step=(bottom-top)/len(items)
    if prominent:
        from ledger_layout import readable_ink
        from pptx.enum.text import PP_ALIGN
        label_w=.22*w
        plot_x=x+label_w
        plot_w=.75*w
        for n,item in enumerate(items):
            key='item-'+item['id']
            selected=item is picked
            ratio=item['value']/p.style['scale']
            bar_w=plot_w*ratio
            bh=step*(.74 if selected else .12)
            cy=top+(n+.5)*step
            p.text(key+'-title',item['title'],x,cy-p.type['node']*.74,label_w-12,step*.75,
                   p.type['node'],p.ink,bold=selected,face_role='node')
            p.shape(key+'-track',plot_x,cy-2,plot_w,4,p.style['track'])
            fill=p.accent if selected else p.style.get('comparison_color',p.muted)
            p.shape(key+'-bar',plot_x,cy-bh/2,bar_w,bh,fill)
            size=min(step*.47,44) if selected else p.type['body']
            inside=selected and bar_w>size*(len(item['body'])+.8)
            tx=plot_x+10 if inside else plot_x
            ty=cy-size*.68 if inside else cy-size*1.65
            ink=readable_ink(p.palette,fill) if inside else p.ink
            p.text(key+'-value',item['body'],tx,ty,bar_w-15 if inside else plot_w,1.5*size,
                   size,ink,bold=selected,align=PP_ALIGN.LEFT if inside else PP_ALIGN.RIGHT,face_role='number')
        return
    for n,item in enumerate(items):
        key='item-'+item['id']
        accent=p.accent if item['id'] in focus or not focus else p.style.get('comparison_color',p.muted)
        y=top+step*n
        p.text(key+'-title',item['title'],x,y,w*.69,step*.53,p.type['body'],p.ink,face_role='node')
        if not (prominent and item is picked):
            from pptx.enum.text import PP_ALIGN
            p.text(key+'-value',item['body'],x+w*.7,y,w*.3,step*.55,p.type['node'],p.ink,
                   bold=True,align=PP_ALIGN.RIGHT,face_role='number')
        by=y+.61*step
        p.shape(key+'-track',x,by,w,6,p.style['track'])
        p.shape(key+'-bar',x,by,w*item['value']/p.style['scale'],6,accent)


def draw_stage_sequence(p, relation):
    from pptx.enum.text import MSO_ANCHOR
    items=p.page['items']
    gap=max(.045*p.span,p.style['gutter'])
    width=(p.span-gap*(len(items)-1))/len(items)
    top,bottom=p.guide['body_top'],p.guide['body_bottom']
    size=p.type['node']*1.27
    body=p.type['body']*1.10
    inset=10
    heights=[wraps(i['title'],width-2*inset,size,select_faces(p.type,'title','node'),True)*size*1.45+
             wraps(i['body'],width-2*inset,body,select_faces(p.type,'body'),False)*body*1.45+24 for i in items]
    height=max(heights)
    if height>bottom-top:
        p.connected(relation)
        return
    y=top+(bottom-top-height)*.49
    for index,item in enumerate(items):
        x=p.x+index*(width+gap)
        key='item-'+item['id']
        shape=p.shape(key,x,y,width,height,p.style['panel'])
        shape.fill.background()
        selected=index+1==p.style.get('accent_node')
        color=p.accent if selected else p.ink
        p.shape(key+'-top-rule',x,y-8,width,3 if selected else .7,p.accent if selected else p.rule)
        p.put(shape.text_frame,[(item['title'],size,color,'title',True,4),
                                (item['body'],body,p.muted,'body',False,0)],
              vertical=MSO_ANCHOR.MIDDLE,inset=inset)
    p.link_objects(relation)


def draw_stage_records(p):
    from ledger_layout import fitted_rows
    items=p.page['items']
    top,bottom=p.guide['body_top'],p.guide['body_bottom']
    lw=p.span*p.style['label_fraction']
    body_width=p.span-lw-16
    title_size=p.type['node']*1.13
    text_size=p.type['body']*1.16
    heights=fitted_rows(items,lw-12,body_width,title_size,text_size,
                        select_faces(p.type,'title','node'),select_faces(p.type,'body'))
    if sum(heights)>bottom-top:
        p.ledger()
        return
    y=top
    for item,height in zip(items,heights):
        key='item-'+item['id']
        p.shape(key+'-rule',p.x,y,p.span,.8,p.rule)
        p.text(key+'-title',item['title'],p.x,y+5,lw-12,height-7,title_size,p.ink,
               family='title',bold=True,face_role='node')
        p.text(key+'-body',item['body'],p.x+lw,y+5,body_width,height-7,text_size,p.ink)
        y+=height
