"""Apply screenshot-linked single-object feedback in an immutable, replayable project history."""
import argparse
from base64 import b64encode
from contextlib import closing
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'package-audit'))
sys.path.insert(0,str(HERE.parent/'quality'))
from package_audit import Package, by_id, encode, file_hash, inspect_scope, local, ns, nv, objects, replace_image, scope, shape_id
from deck_parts import presentation,project_file
from direction import box
from render_evidence import capture,read_receipt

def db(root):
    return sqlite3.connect(Path(root)/'history.sqlite',isolation_level=None,timeout=25)

def head(conn):
    row=conn.execute('select sha from current where id=1').fetchone()
    if row is None:raise ValueError('initialize the project first')
    return row[0]

def blob(root,sha):
    return Path(root)/'versions'/(sha+'.pptx')

def publish(source,root):
    digest=file_hash(source);dest=blob(root,digest)
    if dest.exists():
        if file_hash(dest)!=digest:raise ValueError('stored file has changed')
    else:os.link(source,dest)
    return digest

def init(root,deck):
    root=Path(root);root.mkdir(parents=True,exist_ok=True);(root/'versions').mkdir(exist_ok=True)
    with closing(db(root)) as conn, tempfile.TemporaryDirectory(dir=root) as tmp:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute('create table if not exists current(id integer primary key,sha text not null,initial text not null)')
        conn.execute('create table if not exists applied(id text primary key,request_sha text not null,result text not null)')
        target=Path(tmp)/'initial.pptx';shutil.copyfile(deck,target)
        with ZipFile(target) as z:presentation(z)
        previous=conn.execute('select initial from current where id=1').fetchone()
        if previous and previous[0]!=file_hash(target):raise ValueError('project already contains a different initial deck')
        digest=publish(target,root)
        if not previous:conn.execute('insert into current values(1,?,?)',(digest,digest))
        conn.commit()
        return {'initial':digest,'head':head(conn)}

def preview(root,page,engine,width):
    root=Path(root).resolve()
    with closing(db(root)) as conn:digest=head(conn)
    src=blob(root,digest); dest=root/'views'/digest/f'{page}-{engine}-{width}'
    if not dest.exists():
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            staging=Path(tmp)/'view'
            capture(src,staging,engine,width,[page])
            try:staging.rename(dest)
            except OSError:
                if not dest.exists():raise
    frames=dest/'frames.json';images=read_receipt(frames,digest)
    return {'deck_sha256':digest,'page':page,'receipt':frames.relative_to(root).as_posix(),'screenshot_sha256':file_hash(images[page])}

def top_objects(pkg,page,canvas):
    found={}
    for obj in objects(pkg.roots[pkg.page(page)]):
        try: bounds=box(obj,canvas)
        except (ValueError,TypeError,AttributeError):continue
        name=nv(obj)
        if name is None:continue
        text=''.join(obj.xpath('./p:txBody/a:p/a:r/a:t/text()',namespaces=ns))
        found[shape_id(obj)]={'id':shape_id(obj),'name':name.get('name') or name.get('descr') or local(obj),'text':text,'box':bounds,'kind':local(obj)}
    return found

def context(root,entry):
    digest=entry['deck_sha256']; page=entry['page']
    if not isinstance(digest,str) or len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest):raise ValueError('invalid version')
    if type(page)!=int or page<1:raise ValueError('invalid logical page')
    src=blob(root,digest)
    if file_hash(src)!=digest:raise ValueError('version file has changed')
    receipt=project_file(root,entry['receipt'])
    if not receipt.is_relative_to((Path(root)/'views'/digest).resolve()):raise ValueError('unregistered preview directory')
    image=read_receipt(receipt,digest)[page]
    if file_hash(image)!=entry['screenshot_sha256']:raise ValueError('stale screenshot')
    return src,image

def focus(boxval,region):
    if len(region)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in region):raise ValueError('invalid screenshot coordinates')
    l,t,r,b=region
    if not (0<=l<r<=1 and 0<=t<b<=1):raise ValueError('feedback region exceeds screenshot')
    x,y,w,h=boxval
    if min(r,x+w)<=max(l,x) or min(b,y+h)<=max(t,y):raise ValueError('selected region misses the specified object')

def patch(src,dst,req):
    with ZipFile(src) as z:
        pkg=Package(z);_,canvas=presentation(z);page=req['page'];part=pkg.page(page)
        root=pkg.roots[part];obj=by_id(root,req['object'])
        if req['op']=='title':
            paras=obj.findall('./p:txBody/a:p',ns);runs=obj.findall('./p:txBody/a:p/a:r/a:t',ns)
            if len(paras)!=1 or len(runs)!=1 or paras[0].find('a:br',ns) is not None or paras[0].find('a:fld',ns) is not None:
                raise ValueError('rich or multiline title needs run-level review')
            if not req.get('text','').strip() or '\n' in req['text'] or runs[0].text!=req['expected_text']:raise ValueError('title precondition or replacement invalid')
            runs[0].text=req['text']
        elif req['op']=='move':
            x,y,w,h=box(obj,canvas);dx,dy=req['offset']
            if any(type(i) not in (int,float) or not math.isfinite(i) for i in (dx,dy)):
                raise ValueError('invalid page-fraction offset')
            if min(x+dx,y+dy)<0 or x+dx+w>1.000001 or y+dy+h>1.000001:raise ValueError('move would leave page')
            off=obj.find('p:spPr/a:xfrm/a:off',ns)
            for k,change,size in zip(('x','y'),(dx,dy),canvas):off.set(k,str(int(off.get(k))+round(change*size)))
        else:raise ValueError('unknown edit operation')
        content=encode(root)
        with ZipFile(dst,'w') as new:
            for entry in z.infolist():new.writestr(entry,content if entry.filename==part else z.read(entry))

def apply(root,req,image=None):
    root=Path(root).resolve();key=req['id']
    if not isinstance(key,str) or not key.strip() or len(key)>128:raise ValueError('feedback ID is required')
    signature=sha256(json.dumps(req,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    with closing(db(root)) as conn,tempfile.TemporaryDirectory(dir=root) as tmp:
        conn.execute('begin immediate')
        prior=conn.execute('select request_sha,result from applied where id=?',(key,)).fetchone()
        if prior:
            if prior[0]!=signature:raise ValueError('feedback ID previously used for different instructions')
            return {**json.loads(prior[1]),'status':'already-applied','head':head(conn)}
        if head(conn)!=req['deck_sha256']:raise ValueError('stale feedback: capture the current head and reselect the object')
        src,_=context(root,req);page=req['page'];oid=str(req['object'])
        with ZipFile(src) as z:
            pkg=Package(z);_,canvas=presentation(z);meta=top_objects(pkg,page,canvas).get(oid)
            if not meta:raise ValueError('unavailable object for screenshot feedback')
            focus(meta['box'],req['region'])
        dst=Path(tmp)/'draft.pptx'
        if req['op']=='image':
            if not image or file_hash(image)!=req.get('image_sha256'):raise ValueError('replacement image is missing or has changed')
            audit=replace_image(src,dst,page,oid,image,req['deck_sha256'])
        else:
            intent=scope(src,page,oid);patch(src,dst,req); audit=inspect_scope(src,dst,intent)
        if audit['status']!='passed-delta':raise ValueError('object scope failed: '+json.dumps(audit,ensure_ascii=False))
        output=publish(dst,root)
        result={'status':'applied','id':key,'version':output,'parent':req['deck_sha256'],'affected_pages':[page],'object':oid,
                'operation':req['op'],'scope':audit['status'],'changed_parts':audit['changed_parts']}
        conn.execute('insert into applied values(?,?,?)',(key,signature,json.dumps(result)))
        conn.execute('update current set sha=? where id=1',(output,));conn.commit()
        return {**result,'head':output}

def board(root,entry,path):
    src,im=context(Path(root).resolve(),entry)
    with ZipFile(src) as z:
        pkg=Package(z);_,canvas=presentation(z);items=list(top_objects(pkg,entry['page'],canvas).values())
    template=(HERE/'feedback-board.html').read_text('utf8')
    payload=json.dumps({'view':entry,'objects':items},ensure_ascii=False).replace('<','\\u003c')
    Path(path).write_text(template.replace('[[DATA]]',payload).replace('[[PNG]]',b64encode(im.read_bytes()).decode()),'utf8')

def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='action',required=True)
    i=s.add_parser('init');i.add_argument('deck',type=Path)
    v=s.add_parser('preview');v.add_argument('--page',type=int,required=True);v.add_argument('--engine',choices=['native','artifact'],default='native');v.add_argument('--width',type=int,default=1280);v.add_argument('--board',type=Path,required=True)
    a=s.add_parser('apply');a.add_argument('request',type=Path);a.add_argument('--image',type=Path)
    x=s.add_parser('export');x.add_argument('out',type=Path)
    for cmd in (i,v,a,x):cmd.add_argument('--project',type=Path,required=True)
    args=p.parse_args()
    if args.action=='init':record=init(args.project,args.deck)
    elif args.action=='preview':
        record=preview(args.project,args.page,args.engine,args.width);board(args.project,record,args.board)
    elif args.action=='apply':record=apply(args.project,json.loads(args.request.read_text('utf-8-sig')),args.image)
    else:
        with closing(db(args.project)) as conn:h=head(conn)
        with open(blob(args.project,h),'rb') as src,open(args.out,'xb') as dst:shutil.copyfileobj(src,dst)
        record={'head':h,'out':str(args.out)}
    print(json.dumps(record,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
