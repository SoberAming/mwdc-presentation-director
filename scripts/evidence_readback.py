"""Read back actual evidence geometry, crops, visible captions and editable callouts."""
from pptx.parts.image import Image
from pptx_audit import NS,pos
from evidence_views import geometry,regions,marker_geometry


def bounds(nodes,name,expected):
    found=nodes.get(name,[])
    box=pos(found[0]) if len(found)==1 else None
    return box and all(abs(a*72-b)<.07 for a,b in zip(box[0],expected))


def copy(nodes,name):
    return ''.join(t.text or '' for obj in nodes.get(name,[]) for t in obj.findall('.//a:t',NS))


def check_mark(mark,frame,crop,nodes,spec):
    (x,y),field=marker_geometry(mark,frame,crop)
    w,h=spec['canvas_pt']
    point=[min(w-5,max(0,x-2.5)),min(h-5,max(0,y-2.5)),5,5]
    if bounds(nodes,'evidence-point',point) and bounds(nodes,'evidence-callout-field',field) and copy(nodes,'evidence-callout')==mark['label']:
        return []
    return ['annotation differs from its source location or label']


def check_regions(page,spec,nodes,brief_path):
    fig=page['figure'];dims=Image.from_file(str(brief_path.parent/fig['src'])).size
    slots=geometry(page,spec,dims);errors=[]
    for idx,data in enumerate(slots,1):
        key=f'evidence-photo-{idx}'
        if not bounds(nodes,key,data['frame']):
            errors.append(key+' position or displayed scale differs');continue
        xml=nodes[key][0].find('p:blipFill/a:srcRect',NS)
        actual=[int(xml.get(k,0)) if xml is not None else 0 for k in ('l','t','r','b')]
        if any(abs(a-b*100000)>2 for a,b in zip(actual,data['crop'])):errors.append(key+' crop differs from evidence')
    if len(regions(page))==1:
        x,y,w,h=slots[0]['frame'];sx,sy,sw,sh=fig['regions'][0]
        if not bounds(nodes,'detail-location',[x+w*sx,y+h*sy,w*sw,h*sh]):errors.append('detail locator differs from the source region')
    if fig.get('mark'):
        errors.extend(check_mark(fig['mark'],slots[0]['frame'],slots[0]['crop'],nodes,spec))
    if copy(nodes,'figure-caption')!=fig.get('caption',''):errors.append('evidence caption differs')
    return errors

