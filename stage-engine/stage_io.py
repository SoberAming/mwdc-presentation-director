"""Small, source-preserving package operations for stage editions."""
from copy import deepcopy
from pathlib import Path
from lxml import etree as ET
from zipfile import ZipFile, ZIP_DEFLATED
import os
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'quality'))
from deck_parts import NS, presentation, relations, file_sha
EMU_PER_PIXEL = 9525

def tag(prefix,name): return '{'+NS[prefix]+'}'+name
def child(parent,prefix,local,**attrs):
    return ET.SubElement(parent,tag(prefix,local),{k:str(v) for k,v in attrs.items()})
def dump(root):return ET.tostring(root,encoding='utf-8',xml_declaration=True,standalone=True)
def tree(root):return root.find('p:cSld/p:spTree',NS)
def layers(root):
    result={}
    for shape in tree(root):
        if ET.QName(shape).localname not in ('sp','pic','graphicFrame','grpSp','cxnSp'):continue
        prop=next((c.find('p:cNvPr',NS) for c in shape if ET.QName(c).localname.startswith('nv')),None)
        if prop is not None: result[int(prop.get('id'))]=shape
    return result

def transform(shape):
    return next((shape.find(path,NS) for path in ('p:spPr/a:xfrm','p:grpSpPr/a:xfrm','p:xfrm') if shape.find(path,NS) is not None),None)

def box(shape):
    t=transform(shape)
    if t is None:raise ValueError('inherited or unresolved geometry')
    o=t.find('a:off',NS); e=t.find('a:ext',NS)
    return [int(o.get('x'))/EMU_PER_PIXEL,int(o.get('y'))/EMU_PER_PIXEL,int(e.get('cx'))/EMU_PER_PIXEL,int(e.get('cy'))/EMU_PER_PIXEL]
def move(shape,bounds):
    if len(bounds)!=4 or min(bounds[2:])<=0:raise ValueError('invalid shape bounds')
    t=transform(shape)
    if t is None:raise ValueError('unresolved placement')
    o=t.find('a:off',NS);e=t.find('a:ext',NS)
    for obj,attr,value in zip([o,o,e,e],['x','y','cx','cy'],bounds):
        obj.set(attr,str(round(value*EMU_PER_PIXEL)))

def texts(shape):return [] if shape is None else shape.xpath('.//a:t/text()',namespaces=NS)

def note_part(z,slide):
    hits=[n for n in relations(z,slide).values() if n.startswith('ppt/notesSlides/')]
    if len(hits)!=1:raise ValueError(slide+': stage source needs one notes page')
    return hits[0]
def body_notes(root):
    members=root.xpath('.//p:sp[p:nvSpPr/p:nvPr/p:ph[@type="body"]]/p:txBody',namespaces=NS)
    if len(members)!=1:raise ValueError('missing unique notes body')
    return members[0]
def add_notes(root,lines):
    body=body_notes(root)
    for line in lines:
        par=child(body,'a','p');run=child(par,'a','r');child(run,'a','rPr',lang='zh-CN')
        child(run,'a','t').text=line
def notes_text(root):return '\n'.join(body_notes(root).xpath('.//a:t/text()',namespaces=NS))
def add_caption(root,shape_id,spec):
    shape=child(tree(root),'p','sp');nv=child(shape,'p','nvSpPr')
    child(nv,'p','cNvPr',id=shape_id,name='会后阅读说明');child(nv,'p','cNvSpPr',txBox='1');child(nv,'p','nvPr')
    sp=child(shape,'p','spPr');xf=child(sp,'a','xfrm')
    child(xf,'a','off',x=0,y=0);child(xf,'a','ext',cx=1,cy=1)
    geom=child(sp,'a','prstGeom',prst='rect');child(geom,'a','avLst')
    body=child(shape,'p','txBody');child(body,'a','bodyPr',lIns='0',rIns='0',tIns='0',bIns='0',wrap='square',anchor='ctr');child(body,'a','lstStyle')
    for text in spec['text'].split('\n'):
        par=child(body,'a','p');run=child(par,'a','r')
        rp=child(run,'a','rPr',lang='zh-CN',sz=round(spec['pt']*100))
        fill=child(rp,'a','solidFill');child(fill,'a','srgbClr',val=spec['color'])
        child(rp,'a','latin',typeface='Microsoft YaHei');child(rp,'a','ea',typeface='Microsoft YaHei');child(run,'a','t').text=text
    move(shape,spec['box'])
    return shape

def stage_reveal(root,ids):
    if root.find('p:timing',NS) is not None:raise ValueError('existing animation requires reconciliation; original timing retained in source')
    if not ids:return
    timing=ET.Element(tag('p','timing'))
    ext=root.find('p:extLst',NS)
    if ext is None:root.append(timing)
    else:root.insert(root.index(ext),timing)
    seq_root=child(child(timing,'p','tnLst'),'p','par')
    root_ct=child(seq_root,'p','cTn',id=1,dur='indefinite',restart='never',nodeType='tmRoot')
    seq=child(child(root_ct,'p','childTnLst'),'p','seq',concurrent=1,nextAc='seek')
    main=child(seq,'p','cTn',id=2,dur='indefinite',nodeType='mainSeq')
    effects=child(main,'p','childTnLst')
    for i,sid in enumerate(ids):
        base=3+i*4
        on_click=child(child(effects,'p','par'),'p','cTn',id=base,fill='hold')
        child(child(on_click,'p','stCondLst'),'p','cond',delay='indefinite')
        branch=child(child(child(on_click,'p','childTnLst'),'p','par'),'p','cTn',id=base+1,fill='hold')
        child(child(branch,'p','stCondLst'),'p','cond',delay=0)
        effect=child(child(child(branch,'p','childTnLst'),'p','par'),'p','cTn',id=base+2,dur=1,fill='hold',presetID=1,presetClass='entr',presetSubtype=0,nodeType='clickEffect')
        child(child(effect,'p','stCondLst'),'p','cond',delay=0)
        anim=child(child(effect,'p','childTnLst'),'p','set')
        beh=child(anim,'p','cBhvr');ct=child(beh,'p','cTn',id=base+3,dur=1,fill='hold')
        child(child(ct,'p','stCondLst'),'p','cond',delay=0)
        child(child(beh,'p','tgtEl'),'p','spTgt',spid=sid)
        child(child(beh,'p','attrNameLst'),'p','attrName').text='style.visibility'
        child(child(anim,'p','to'),'p','strVal',val='visible')
    for name,event in [('prevCondLst','onPrev'),('nextCondLst','onNext')]:
        cond=child(child(seq,'p',name),'p','cond',evt=event,delay=0);child(child(cond,'p','tgtEl'),'p','sldTgt')
    builds=child(timing,'p','bldLst')
    for sid in ids:child(builds,'p','bldP',spid=sid,grpId=0)

def replace_parts(source,dest,parts):
    if Path(source).resolve()==Path(dest).resolve():raise ValueError('output must be a new edition')
    Path(dest).parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=Path(dest).parent,suffix='.tmp',delete=False) as stub: tmp=Path(stub.name)
    try:
        with ZipFile(source) as src,ZipFile(tmp,'w') as dst:
            for info in src.infolist():dst.writestr(info,parts.get(info.filename,src.read(info.filename)))
            for name in sorted(set(parts)-set(src.namelist())):
                dst.writestr(name,parts[name],compress_type=ZIP_DEFLATED)
        os.replace(tmp,dest)
    finally:
        tmp.unlink(missing_ok=True)
