"""Verify editable foreground geometry independently of the generation receipt."""
from pptx.parts.image import Image
from pptx_audit import NS, pos
from viewing_layout import photo_frame


def check(view, page, style, nodes, spec, brief_path):
    errors=[]
    for key,name in [('marker','header-marker'),('footer_rule','footer-rule')]:
        if bool(nodes.get(name)) != view[key]: errors.append(name+' differs from the intended frame')
    title=nodes.get('page-title',[])
    if title:
        for para in title[0].findall('p:txBody/a:p',NS):
            props=para.find('a:pPr',NS)
            if props is None or props.get('algn')!={'left':'l','center':'ctr','right':'r'}[view['align']]:
                errors.append('title alignment differs from the selected frame')
            line=para.find('a:pPr/a:lnSpc/a:spcPct',NS)
            if line is None or int(line.get('val',0))!=round(view['leading']*100000):
                errors.append('title leading differs from the intended reading role')
            for run in para.findall('a:r/a:rPr',NS):
                if int(run.get('spc',0))!=round(view['tracking_pt']*100):
                    errors.append('title tracking differs from the intended reading role')
    fig=page.get('figure')
    if fig and fig.get('regions'):
        from evidence_readback import check_regions
        errors.extend(check_regions(page,spec,nodes,brief_path))
    elif fig:
        frame,crop=photo_frame(view['photo_box'],Image.from_file(str(brief_path.parent/fig['src'])).size,view['fit'],view['focus'],fig.get('protect'))
        photos=nodes.get('main-figure',[])
        if len(photos)!=1: return errors+['missing native foreground photo']
        box=pos(photos[0])
        if not box or any(abs(a*72-b)>.05 for a,b in zip(box[0],frame)):
            errors.append('foreground photo has the wrong bounds')
        src=photos[0].find('p:blipFill/a:srcRect',NS)
        actual=[int(src.get(k,'0')) if src is not None else 0 for k in ('l','t','r','b')]
        if any(abs(a-b*100000)>2 for a,b in zip(actual,crop)):
            errors.append('foreground photo has the wrong focal crop')
        caption=''.join(n.text or '' for shape in nodes.get('figure-caption',[]) for n in shape.findall('.//a:t',NS))
        if fig.get('mark'):
            from evidence_readback import check_mark
            errors.extend(check_mark(fig['mark'],frame,crop,nodes,spec))
        if caption!=fig.get('caption',''):
            errors.append('foreground caption differs from the brief')
    from reference_cases import emphasis
    for item_id in emphasis(page,style):
        band=nodes.get('item-'+item_id+'-label-band',[])
        color=band[0].find('p:spPr/a:solidFill/a:srgbClr',NS) if len(band)==1 else None
        tone=spec['backgrounds'][style['background']]['tone']
        token=style.get('highlight','blue_light' if tone=='dark' else 'blue')
        if color is None or color.get('val','').upper()!=spec['palette'][token].upper():
            errors.append('selected record lacks its declared evidence emphasis: '+item_id)
    if style['composition']=='bars':
        focus=page.get('emphasize_items',[])
        solo=[i for i in page['items'] if i['id'] in focus]
        expected=view['mode']=='stage' and len(focus)==1 and len(solo)==1 and len(solo[0]['body'])<=8

        for item in page['items']:
            shapes=nodes.get('item-'+item['id']+'-bar',[])
            track=nodes.get('item-'+item['id']+'-track',[])
            if len(shapes)!=1 or len(track)!=1: errors.append('missing comparison geometry');continue
            color=shapes[0].find('p:spPr/a:solidFill/a:srgbClr',NS)
            dark=spec['backgrounds'][style['background']]['tone']=='dark'
            accent=style.get('highlight','blue_light' if dark else 'blue')
            token=accent if not focus or item['id'] in focus else style.get('comparison_color','mist' if dark else 'muted')
            if color is None or color.get('val','').upper()!=spec['palette'][token].upper():
                errors.append('bar color differs from its data emphasis')
            b,t=pos(shapes[0]),pos(track[0])
            if b and expected and item is solo[0] and b[0][3]*72<14:
                errors.append('expected an expanded comparison bar on the selected item')
            if not b or not t or abs(b[0][2]-t[0][2]*item['value']/style['scale'])>.002:
                errors.append('bar length differs from its shared comparison scale')
    return errors
