"""Choose on matched covers and evidence pages. Carry measured layout properties into another page."""
import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'package-audit'));sys.path.insert(0,str(ROOT/'quality'))
from package_audit import Package, local, ns, nv, shape_id, objects, by_id
from deck_parts import presentation, sha, file_sha
from render_evidence import read_receipt

def box(element,canvas):
    if any(local(p)=='grpSp' for p in element.iterancestors()):
        raise ValueError('grouped geometry requires a flattened coordinate transform')
    tr=element.find('p:spPr/a:xfrm',ns)
    if tr is None or int(tr.get('rot','0')): raise ValueError('expected an explicit unrotated object box')
    pos,size=tr.find('a:off',ns),tr.find('a:ext',ns)
    return [round(int(item.get(key))/scale,6) for item,key,scale in zip([pos,pos,size,size],['x','y','cx','cy'],canvas*2)]

def page_state(pkg,page,canvas):
    part=pkg.page(page); root=pkg.roots[part]; shape_list=list(objects(root))
    names={shape_id(s):nv(s).get('name','') for s in shape_list if nv(s) is not None}
    texts=[];images=[]; edges=[]
    for obj in shape_list:
        if local(obj)=='sp':
            for para in obj.findall('p:txBody/a:p',ns):
                t=''.join(para.xpath('.//a:t/text()',namespaces=ns))
                if t.strip():texts.append(t.strip())
        if local(obj)=='pic':
            info=pkg.native(part,obj);media=info.get('media_part')
            if not media or media not in pkg.names: raise ValueError('image must resolve to its original embedded media')
            images.append(sha(pkg.z.read(media)))
        if local(obj)=='graphicFrame':raise ValueError('chart/table/drawing frame: use a separate data-level evidence check before selection')
        if local(obj)=='cxnSp':
            head=obj.find('.//a:stCxn',ns);tail=obj.find('.//a:endCxn',ns)
            if head is None or tail is None:raise ValueError('unattached relationship requires visual review')
            line=obj.find('p:spPr/a:ln',ns)
            directions=[(local(x),x.get('type','none')) for x in line] if line is not None else []
            endpoints=[names.get(head.get('id')),names.get(tail.get('id'))]
            if any(not n or list(names.values()).count(n)!=1 for n in endpoints):raise ValueError('ambiguous connector identity')
            edges.append([*endpoints,sorted(x for x in directions if x[0] in ('headEnd','tailEnd'))])
    return {'paragraphs':sorted(texts),'pictures':sorted(images),'relationships':sorted(edges)}

def geometry(pkg,row,canvas):
    part=pkg.page(row['page']);root=pkg.roots[part]; slots={}
    for key,identifier in row['objects'].items():
        slots[key]=box(by_id(root,identifier),canvas)
    if not {'title','hero','body'}<=slots.keys():raise ValueError('title, hero and body are required')
    hero=slots['hero']; body=slots['body']
    metrics={'title_left':slots['title'][0],'picture_area':round(hero[2]*hero[3],5),
             'body_area':round(body[2]*body[3],5),'picture_center':round(hero[0]+hero[2]/2,5)}
    return {'slots':slots,'measured':metrics}

def select(deck,frames,config,choice):
    if config.get('mode')=='quick':return {'status':'keep-existing-direction'}
    groups=config['directions']
    inner_role=config.get('inner_role','evidence')
    if inner_role not in ('evidence','mechanism'):raise ValueError('inner_role must be evidence or mechanism')
    if not str(config.get('reason','')).strip():raise ValueError('provide the selection rationale')
    if not 2<=len(groups)<=3 or choice not in groups:raise ValueError('compare two or three directions')
    with ZipFile(deck) as z:
        pkg=Package(z);slides,canvas=presentation(z)
        images=read_receipt(frames,file_sha(deck),len(slides))
        locks={};trials={};seen_pages=set()
        for key,rows in groups.items():
            if {r['role'] for r in rows}!={'cover',inner_role} or len(rows)!=2:raise ValueError(f'a candidate needs a cover and a matched {inner_role} page')
            trials[key]={}
            for row in rows:
                page,role=row['page'],row['role']
                if page in seen_pages:raise ValueError('a candidate page is reused')
                seen_pages.add(page)
                state=page_state(pkg,page,canvas)
                if role in locks and state!=locks[role]:raise ValueError(role+': content, media or relation differs between candidates')
                locks[role]=state
                trials[key][role]={'page':page,'logical_id':row['logical_id'],'render_sha256':file_sha(images[page]),**geometry(pkg,row,canvas)}
        for role in locks:
            if len({v[role]['logical_id'] for v in trials.values()})!=1:raise ValueError('candidate role uses different logical pages')
        if len({json.dumps(v[inner_role]['measured'],sort_keys=True) for v in trials.values()})!=len(groups):
            raise ValueError(f'no distinct {inner_role} compositions to choose from')
    return {'status':'selected','choice':choice,'reason':config['reason'],'deck_sha256':file_sha(deck),
            'trials':trials,'inner_role':inner_role,'profile':trials[choice][inner_role],'locked_evidence':locks[inner_role]}

def verify(deck,plan,selection):
    row=plan['page']
    if row['logical_id']==selection['profile']['logical_id']:raise ValueError('holdout page reuses the evidence example')
    with ZipFile(deck) as z:
        pkg=Package(z);_,canvas=presentation(z);actual=geometry(pkg,row,canvas)
        if page_state(pkg,row['page'],canvas)['paragraphs']==selection['locked_evidence']['paragraphs']:
            raise ValueError('holdout repeats the exact evidence-page content')
    tol=plan.get('tolerance',.02)
    if not 0<tol<=.1:raise ValueError('tolerance must be a small fraction of the page')
    diffs={k:round(abs(v-actual['measured'][k]),6) for k,v in selection['profile']['measured'].items()}
    return {'status':'matched' if all(d<=tol for d in diffs.values()) else 'review','actual':actual['measured'],'deviations':diffs}

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);sub=cli.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('select');a.add_argument('deck',type=Path);a.add_argument('frames',type=Path);a.add_argument('config',type=Path);a.add_argument('--choice',required=True)
    v=sub.add_parser('verify');v.add_argument('deck',type=Path);v.add_argument('selection',type=Path);v.add_argument('config',type=Path)
    for parser in (a,v):parser.add_argument('--out',type=Path,required=True)
    args=cli.parse_args()
    def load(p):return json.loads(p.read_text('utf-8-sig'))
    result=select(args.deck,args.frames,load(args.config),args.choice) if args.cmd=='select' else verify(args.deck,load(args.config),load(args.selection))
    args.out.write_text(json.dumps(result,indent=2,ensure_ascii=False),'utf8')
    raise SystemExit(result['status']=='review')

