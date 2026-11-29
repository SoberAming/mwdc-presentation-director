"""Rebuild one approved local HTML artboard on an empty slide of an approved template."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import tempfile
from urllib.parse import urlsplit
from zipfile import ZipFile,ZIP_DEFLATED
from lxml import etree as ET, html

P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PK='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
ns={'p':P,'a':A,'r':R,'pk':PK}
SCOPED='html-slide-transfer'
def digest(data):return hashlib.sha256(data).hexdigest()
def file_hash(path):return digest(Path(path).read_bytes())
def write(path,record):Path(path).write_text(json.dumps(record,ensure_ascii=False,indent=2),'utf8')
def load(path):return json.loads(Path(path).read_text('utf-8-sig'))
def ensure(test,message):
    if not test:raise ValueError(message)

def relative(root,name):
    ensure(isinstance(name,str) and name and not urlsplit(name).scheme and not any(c in name for c in ('\\',':','?','#','%')),'project-relative local path required')
    pure=PurePosixPath(name)
    ensure(not pure.is_absolute() and '..' not in pure.parts and name==pure.as_posix(),'local path must be canonical')
    root=Path(root).resolve();file=(root/name).resolve()
    ensure(file.is_relative_to(root),'resource leaves approved project')
    return file

def approved(file):
    root=file.resolve().parent;memo=load(file)
    ensure(memo.get('scope')==SCOPED and memo.get('decision')=='approved' and str(memo.get('basis','')).strip(),'record an explicit scoped approval before capture')
    ensure(type(memo.get('page')) is int and memo['page']>0,'target page required')
    ensure(len(memo['canvas'])==2 and all(type(v) is int and 160<=v<=4096 for v in memo['canvas']),'invalid canvas')
    ensure(type(memo['assets']) is list,'asset allowlist required')
    seen=set()
    for item in [memo['html'],memo['template'],*memo['assets']]:
        path=relative(root,item['path'])
        ensure(path not in seen,'duplicate input record');seen.add(path)
        ensure(item.get('approved') is True and item.get('basis','').strip() and file_hash(path)==item.get('sha256'),'source or approval changed: '+item['path'])
    ext={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg'}
    for item in memo['assets']:
        ensure(item.get('mime')==ext.get(Path(item['path']).suffix.lower()) and item.get('mime') in ext.values(),'expected locally approved PNG or JPEG')
    ensure(Path(memo['template']['path']).suffix.lower()=='.pptx','the supplied template must be a native PPTX')
    ensure(isinstance(memo.get('raster',{}),dict),'raster policy must be object-specific')
    for reason in memo.get('raster',{}).values():ensure(isinstance(reason,str) and reason.strip(),'record why the decoration should become pixels')
    return root,memo

def inspect_html(root,memo):
    src=relative(root,memo['html']['path']);doc=html.fromstring(src.read_bytes(),parser=html.HTMLParser(encoding='utf-8',no_network=True))
    allowed={'html','head','meta','title','style','body','main','section','div','p','span','h1','h2','img','br'}
    urls=set();allowed_images={item['path'] for item in memo['assets']}
    for node in doc.iter():
        if not isinstance(node.tag,str):continue
        ensure(node.tag in allowed,'unsupported active or unclassified HTML element: '+node.tag)
        ensure(set(node.attrib)<=set('id class data-slide data-ppt data-role src alt lang charset name content style'.split()),'unsupported HTML attribute on '+node.tag)
        ensure(node.tag=='img' or 'src' not in node.attrib,'only approved images may specify src')
        # Web fonts, URL backgrounds and imports require an explicit locally approved picture instead.
        styles=node.get('style','')+' '+(''.join(node.itertext()) if node.tag=='style' else '')
        ensure(not re.search(r'url\s*\(|@import|@font-face|@keyframes|(?:animation|transition)\s*:',styles,re.I),'external or time-varying CSS is outside this route')
        if node.tag=='img':
            name=node.get('src','')
            ensure(name and not urlsplit(name).scheme and not name.startswith('/') and '..' not in PurePosixPath(name).parts,'only project-local approved images supported')
            target=(src.parent/name).resolve()
            ensure(target.is_relative_to(root),'unapproved image outside project')
            key=target.relative_to(root).as_posix()
            ensure(key in allowed_images,'unapproved image omitted from conversion: '+key)
            urls.add(key)
    scenes=doc.xpath('//*[@data-slide]')
    bodies=doc.xpath('//body')
    ensure(len(scenes)==1 and len(bodies)==1 and list(bodies[0])==[scenes[0]],'expected a single artboard as the only body child')
    scene=scenes[0];ensure(not (scene.text or '').strip(),'unclassified artboard text')
    ids=set();rasters=set()
    for node in scene:
        ident=node.get('id','');kind=node.get('data-ppt','')
        ensure(re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}',ident) and ident not in ids,'each object needs a unique simple ID')
        ids.add(ident)
        ensure(not (node.tail or '').strip(),'unclassified text between objects')
        ensure(kind in ('text','rect','image','raster'),'unsupported unclassified object: '+ident)
        if kind=='image':ensure(node.tag=='img','image object must be an img element')
        if kind=='rect':ensure(not list(node) and not ''.join(node.itertext()).strip(),'native rectangles cannot silently absorb content')
        if kind=='text':ensure(all(child.tag=='br' and not len(child) for child in node),'rich text must be separated into explicitly styled objects')
        if kind=='raster':
            ensure(ident in memo.get('raster',{}) and not ''.join(node.itertext()).strip(),'only approved text-free decorative composites may be rasterized')
            rasters.add(ident)
    ensure(ids and rasters==set(memo.get('raster',{})),'raster allowlist and actual objects differ')
    return ids

def el(parent,namespace,tag,**attrs):
    return ET.SubElement(parent,f'{{{namespace}}}{tag}',{k:str(v) for k,v in attrs.items()})
def xmlbytes(root):return ET.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
def getxml(z,part):return ET.fromstring(z.read(part),parser=ET.XMLParser(no_network=True,resolve_entities=False))
def relpart(part):
    path=PurePosixPath(part);return (path.parent/'_rels'/(path.name+'.rels')).as_posix()
def resolved(part,target):
    return posixpath.normpath(posixpath.join(posixpath.dirname(part),target)) if not target.startswith('/') else target[1:]
def choose(z,page):
    doc=getxml(z,'ppt/presentation.xml');rels=getxml(z,relpart('ppt/presentation.xml'))
    pages=doc.findall('p:sldIdLst/p:sldId',ns);ensure(0<page<=len(pages),'template target page is missing')
    rid=pages[page-1].get(f'{{{R}}}id')
    links={e.get('Id'):e.get('Target') for e in rels if e.get('TargetMode')!='External'}
    part=resolved('ppt/presentation.xml',links[rid])
    size=doc.find('p:sldSz',ns)
    return part,[int(size.get('cx')),int(size.get('cy'))]

def rgb(token):
    if token=='transparent' or token=='rgba(0, 0, 0, 0)':return None
    m=re.fullmatch(r'rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)',token)
    ensure(m and all(int(v)<=255 for v in m.groups()),'use opaque sRGB colors or separate transparent raster')
    return ''.join(f'{int(v):02X}' for v in m.groups())

def fill(parent,color):
    if color is None:el(parent,A,'noFill')
    else:el(el(parent,A,'solidFill'),A,'srgbClr',val=color)

def props(node,bounds,scale,color=None,picture=False):
    x,y,w,h=bounds
    ensure(w>0 and h>0 and all(math.isfinite(v) for v in bounds),'invalid measured object bounds')
    sp=el(node,P,'spPr');xfrm=el(sp,A,'xfrm')
    el(xfrm,A,'off',x=round(x*scale),y=round(y*scale));el(xfrm,A,'ext',cx=round(w*scale),cy=round(h*scale))
    el(el(sp,A,'prstGeom',prst='rect'),A,'avLst')
    if not picture:fill(sp,color)
    return sp

def add_text(node,obj,scale):
    tx=el(node,P,'txBody')
    el(tx,A,'bodyPr',wrap='none',lIns=0,tIns=0,rIns=0,bIns=0,anchor='t')
    el(tx,A,'lstStyle')
    leading=round(obj['leading']*scale/127); size=round(obj['size']*scale/127)
    ensure(100<=size<=40000 and leading>0 and obj['lines'],'unusable typographic measurements')
    for line in obj['lines']:
        para=el(tx,A,'p');pp=el(para,A,'pPr',marL=0,indent=0,algn='l')
        el(el(pp,A,'lnSpc'),A,'spcPts',val=leading)
        for k in ('spcBef','spcAft'):el(el(pp,A,k),A,'spcPts',val=0)
        run=el(para,A,'r')
        rpr=el(run,A,'rPr',lang='zh-CN',sz=size,b=int(obj['bold']),i=int(obj['italic']),dirty=0)
        fill(rpr,rgb(obj['color']))
        for k in ('latin','ea','cs'):el(rpr,A,k,typeface=obj['font'])
        el(run,A,'t').text=line['text']
        el(para,A,'endParaRPr',lang='zh-CN',sz=size)

def make_shape(tree,obj,n,scale):
    s=el(tree,P,'sp');nv=el(s,P,'nvSpPr')
    el(nv,P,'cNvPr',id=n,name=obj['id']);el(nv,P,'cNvSpPr',**({'txBox':'1'} if obj['kind']=='text' else {}));el(nv,P,'nvPr')
    props(s,obj['box'],scale,rgb(obj['fill']))
    if obj['kind']=='text':add_text(s,obj,scale)

def image_geometry(obj):
    x,y,w,h=obj['box'];crop={}
    if obj['kind']=='image':
        iw,ih=obj['natural']; fit=obj['fit']
        if fit=='contain':
            size=min(w/iw,h/ih);dw,dh=iw*size,ih*size
            return [x+(w-dw)/2,y+(h-dh)/2,dw,dh],crop
        if fit=='cover':
            size=max(w/iw,h/ih)
            clipx=max(0,round(50000*(1-w/(size*iw))));clipy=max(0,round(50000*(1-h/(size*ih))))
            crop=dict(l=clipx,r=clipx,t=clipy,b=clipy)
    return [x,y,w,h],crop

def make_pic(tree,obj,n,scale,rid):
    pic=el(tree,P,'pic');nv=el(pic,P,'nvPicPr')
    el(nv,P,'cNvPr',id=n,name=obj['id'],descr=obj.get('alt','装饰性网页图层'))
    el(el(nv,P,'cNvPicPr'),A,'picLocks',noChangeAspect='1');el(nv,P,'nvPr')
    bf=el(pic,P,'blipFill');b=el(bf,A,'blip');b.set(f'{{{R}}}embed',rid)
    bounds,crop=image_geometry(obj)
    if crop:el(bf,A,'srcRect',**crop)
    el(el(bf,A,'stretch'),A,'fillRect')
    props(pic,bounds,scale,picture=True)

def rebuild(root,memo,model,scratch,destination):
    tpl=relative(root,memo['template']['path']);images={x['path']:x for x in memo['assets']}
    ensure(not destination.exists(),'choose a new target file')
    updates={};receipt=[];masters={}
    with ZipFile(tpl) as z:
        part,canvas=choose(z,memo['page']);slide=getxml(z,part);tree=slide.find('p:cSld/p:spTree',ns)
        ensure(all(ET.QName(ch).localname in ('nvGrpSpPr','grpSpPr') for ch in tree),'supply an empty native target slide in the approved template')
        members=set(z.namelist())
        ensure(not any(name.startswith('_xmlsignatures/') or name.endswith('vbaProject.bin') for name in members),'signed or macro-bearing templates require a dedicated editing workflow')
        relations=relpart(part);rels=getxml(z,relations)
        links={e.get('Id') for e in rels};layout=[resolved(part,e.get('Target')) for e in rels if e.get('Type','').endswith('/slideLayout')]
        ensure(len(layout)==1 and layout[0] in members,'missing layout relationship')
        masters={name:digest(z.read(name)) for name in members if name.startswith(('ppt/slideMasters/','ppt/slideLayouts/','ppt/theme/'))}
        content=getxml(z,'[Content_Types].xml');types={e.get('Extension'):e.get('ContentType') for e in content if e.tag==f'{{{CT}}}Default'}
        w,h=memo['canvas'];scale=canvas[0]/w
        ensure(abs(canvas[1]-h*scale)<100,'template and approved artboard aspect ratios differ')
        cs=slide.find('p:cSld',ns);bg=cs.find('p:bg',ns)
        if bg is not None:cs.remove(bg)
        bg=ET.Element(f'{{{P}}}bg');cs.insert(0,bg);bgpr=el(bg,P,'bgPr');fill(bgpr,rgb(model['background']))
        for n,obj in enumerate(model['objects'],2):
            kind=obj['kind'];reason=None
            if kind in ('rect','text'):make_shape(tree,obj,n,scale)
            else:
                if kind=='raster':
                    reason=memo['raster'][obj['id']];data=(scratch/(obj['id']+'.png')).read_bytes();ext='png'
                else:
                    asset=images[obj['source']];data=relative(root,asset['path']).read_bytes()
                    ensure(digest(data)==asset['sha256'],'selected image changed during transfer')
                    ext='png' if asset['mime']=='image/png' else 'jpeg'
                media=f'ppt/media/web-{digest(data)}.{ext}'
                if media in members:ensure(digest(z.read(media))==digest(data),'media name conflict')
                else:updates[media]=data
                rid=f'rIdWeb{n}'
                while rid in links:rid+='x'
                links.add(rid);el(rels,PK,'Relationship',Id=rid,Type=R+'/image',Target=posixpath.relpath(media,posixpath.dirname(part)))
                if ext not in types:
                    typ='image/'+ext;el(content,CT,'Default',Extension=ext,ContentType=typ);types[ext]=typ
                    updates['[Content_Types].xml']=xmlbytes(content)
                make_pic(tree,obj,n,scale,rid)
            rec={'id':obj['id'],'object_id':n,'kind':kind,'browser_box_px':obj['box'],'status':{'text':'native-text','rect':'native-rectangle','image':'editable-picture','raster':'local-raster'}[kind]}
            if kind=='text':rec['lines']=[r['text'] for r in obj['lines']]
            if kind in ('image','raster'):rec['embedded_sha256']=digest(data)
            if reason:rec['reason']=reason
            receipt.append(rec)
        updates[part]=xmlbytes(slide);updates[relations]=xmlbytes(rels)
        with ZipFile(destination,'w',compression=ZIP_DEFLATED) as dest:
            for item in z.infolist():dest.writestr(item,updates.pop(item.filename) if item.filename in updates else z.read(item))
            for name,data in updates.items():dest.writestr(name,data)
    with ZipFile(destination) as dest:
        ensure(all(digest(dest.read(name))==sig for name,sig in masters.items()),'protected template member changed')
        expected=getxml(dest,part);shapes={node.get('name'):node.getparent().getparent() for node in expected.xpath('.//p:cNvPr',namespaces=ns)}
        for item in receipt:
            actual=shapes[item['id']];tr=actual.find('p:spPr/a:xfrm',ns)
            off,ex=tr.find('a:off',ns),tr.find('a:ext',ns)
            item['native_box_px']=[round(int(v)/scale,4) for v in [off.get('x'),off.get('y'),ex.get('cx'),ex.get('cy')]]
            if item['kind']=='text':
                paras=[''.join(p.xpath('.//a:t/text()',namespaces=ns)) for p in actual.findall('p:txBody/a:p',ns)]
                ensure(paras==item['lines'],'native text readback differs')
    return {'version':1,'renderer':model['browser'],'html_sha256':memo['html']['sha256'],'template_sha256':memo['template']['sha256'],'output_sha256':file_hash(destination),'page':memo['page'],'layout_part':layout[0],'protected_master_layout_theme_parts':len(masters),'objects':receipt}

def convert(manifest,out):
    manifest=Path(manifest).resolve();out=Path(out).resolve();root,memo=approved(manifest);expected=inspect_html(root,memo)
    ensure(not out.exists(),'choose a new output folder')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        scratch=Path(tmp)/'output';scratch.mkdir()
        config=Path(tmp)/'capture.json';write(config,{'root':str(root),'approval':memo})
        subprocess.run(['node',str(Path(__file__).with_name('capture.cjs')),str(config),str(scratch)],check=True,timeout=100)
        model=load(scratch/'measured.json');ensure(expected=={o['id'] for o in model['objects']},'measured and declared objects differ')
        ensure(approved(manifest)[1]==memo,'approval changed during capture')
        receipt=rebuild(root,memo,model,scratch,scratch/'editable.pptx')
        ensure(approved(manifest)[1]==memo,'approval changed during conversion')
        write(scratch/'transfer.json',receipt);scratch.rename(out)
    return receipt

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approval',type=Path);p.add_argument('new_output',type=Path)
    args=p.parse_args();r=convert(args.approval,args.new_output);print(r['output_sha256'])

