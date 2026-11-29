#!/usr/bin/env python3
"""Conservative in-place OOXML text-frame normalization into a NEW file. Plan first; no master rebuild."""
import argparse, hashlib, json, math, posixpath, re, statistics, unicodedata
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as E
N={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
EMU=914400
Q=lambda p,t:'{%s}%s'%(N[p],t)
X=lambda e,p:e.xpath(p,namespaces=N)
H=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rd(p):return json.loads(Path(p).read_text(encoding='utf8'))
def wr(p,o):p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def slides(z):
 root=E.fromstring(z.read('ppt/presentation.xml')); rel=E.fromstring(z.read('ppt/_rels/presentation.xml.rels'));r={x.get('Id'):x.get('Target') for x in rel}; sz=X(root,'./p:sldSz')[0]; paths=[]
 for el in X(root,'./p:sldIdLst/p:sldId'):
  t=r[el.get(Q('r','id'))];paths.append(t.lstrip('/') if t.startswith('/') else posixpath.normpath(posixpath.join('ppt',t)))
 return paths,[int(sz.get('cx'))/EMU,int(sz.get('cy'))/EMU]
def rect(el):
 t=X(el,'./p:spPr/a:xfrm|./p:xfrm');
 if len(t)!=1 or any(t[0].get(k,'0') not in ('0','false') for k in ('rot','flipH','flipV')):return None
 off=X(t[0],'./a:off');ext=X(t[0],'./a:ext')
 if not off or not ext:return None
 v=[int(off[0].get('x'))/EMU,int(off[0].get('y'))/EMU,int(ext[0].get('cx'))/EMU,int(ext[0].get('cy'))/EMU]
 return v if v[2]>0 and v[3]>0 else None
def cinfo(el):
 q=X(el,'./*/p:cNvPr');return (q[0].get('id'),q[0].get('name','')) if q else (None,'')
def text(el):return '\n'.join(''.join(X(p,'.//a:t/text()')) for p in X(el,'./p:txBody/a:p'))
def overlap(a,b):return max(0,min(a[0]+a[2],b[0]+b[2])-max(a[0],b[0]))*max(0,min(a[1]+a[3],b[1]+b[3])-max(a[1],b[1]))
def source_size(el):
 s=[int(v)/100 for v in X(el,'./p:txBody//a:rPr/@sz|./p:txBody//a:defRPr/@sz') if v.isdigit()];return round(statistics.median(s),2) if s else None

def inspect(pptx,spec):
 out=[]
 with ZipFile(pptx) as z:
  paths,canvas=slides(z)
  for page,path in enumerate(paths,1):
   root=E.fromstring(z.read(path));tree=X(root,'./p:cSld/p:spTree')[0];connected=set(X(root,'.//a:stCxn/@id|.//a:endCxn/@id'));items=[]
   special=page in spec.get('skip_pages',[]) or (page==1 and spec.get('protect_first',True));
   group=spec.get('groups',{}).get(str(page),'standard')
   for el in tree:
    if E.QName(el).localname in ('nvGrpSpPr','grpSpPr','extLst'):continue
    sid,name=cinfo(el);b=rect(el);txt=text(el);ph=X(el,'./p:nvSpPr/p:nvPr/p:ph/@type');isbox=bool(X(el,'./p:nvSpPr/p:cNvSpPr[@txBox="1"]|./p:nvSpPr/p:nvPr/p:ph'))
    role=None;reason='';explicit=spec.get('assignments',{}).get(f'{page}:{sid}')
    if explicit is not None:role=explicit;reason='operator/agent explicit mapping'
    elif ph and ph[0] in ('title','ctrTitle'):role='title';reason='title placeholder'
    elif ph and ph[0]=='subTitle':role='subtitle';reason='subtitle placeholder'
    elif ph and ph[0] in ('body','obj') and txt:role='body';reason='body placeholder'
    elif re.search(r'^(title|标题|page[-_ ]?title)(\b|[-_ ]|\d|$)',name,re.I) and b and b[1]<canvas[1]*.25:role='title';reason='explicit title-like name in header'
    elif re.search(r'^(body|正文|content[-_ ]?body)(\b|[-_ ]|\d|$)',name,re.I) and b and b[1]>canvas[1]*.13:role='body';reason='explicit body-like name in content area'
    elif re.search(r'^(subtitle|副标题)(\b|[-_ ]|\d|$)',name,re.I):role='subtitle';reason='subtitle-like name'
    elif txt and isbox and b and b[1]<canvas[1]*.22 and len(txt.replace('\n',''))<65 and (source_size(el) or 0)>=24:reason='possible title; ambiguous unless explicitly mapped'
    elif txt and isbox and b and len(txt)>45 and b[1]>canvas[1]*.16:reason='possible body; verify column or diagram semantics'
    bp=X(el,'./p:txBody/a:bodyPr');has_special=bool(X(el,'./p:txBody//a:fld|./p:txBody//a:br|./p:txBody//a:rPr[@baseline and @baseline!="0"]|./p:txBody//a:prstTxWarp')) or (bp and bp[0].get('vert','horz')!='horz');
    eligible=E.QName(el).localname=='sp' and isbox and bool(txt.strip()) and b is not None and sid not in connected and not has_special and not special
    items.append({'id':sid,'name':name,'role':role,'reason':reason,'editable_candidate':bool(eligible),'rect_in':b,'font_size_pt':source_size(el),'font_faces':sorted(set(X(el,'./p:txBody//a:latin/@typeface|./p:txBody//a:ea/@typeface'))),'alignments':sorted(set(X(el,'./p:txBody/a:p/a:pPr/@algn'))),'text':txt,'type':E.QName(el).localname})
   out.append({'page':page,'part':path,'group':group,'protected':special,'items':items})
 return {'source_sha256':H(pptx),'canvas_in':canvas,'pages':out}

def fit_estimate(item,target):
 # Conservative coarse wrapping estimate; does not replace target renderer or actual font metrics.
 _,_,w,h=target['rect_in'];pt=target.get('size_pt',item.get('font_size_pt') or 20);cap=max(1,(w-.18)*72/pt);lines=0
 for para in item['text'].split('\n'):
  units=sum(1 if unicodedata.east_asian_width(c) in ('W','F','A') else .57 for c in para)
  lines+=max(1,math.ceil(units/cap))
 return lines*pt*1.32/72+.16<=h

def suggest(pptx,spec):
 # Source consensus is a proposal, never an automatic approval. Do not infer new font rights.
 inv=inspect(pptx,spec);sets={}
 for p in inv['pages']:
  for i in p['items']:
   if i['editable_candidate'] and i['role'] and sum(j['role']==i['role'] for j in p['items'])==1:sets.setdefault((p['group'],i['role']),[]).append(i)
 result={};stats=[]
 for (group,role),items in sets.items():
  if len(items)<2:continue
  med=[round(statistics.median([i['rect_in'][j] for i in items]),3) for j in range(4)];sizes=[i['font_size_pt'] for i in items if i['font_size_pt']];t={'rect_in':med}
  if sizes:t['size_pt']=round(statistics.median(sizes))
  result.setdefault(group,{})[role]=t
  stats.append({'group':group,'role':role,'count':len(items),'min_max_size_pt':[min(sizes),max(sizes)] if sizes else None,'source_faces':sorted(set(f for i in items for f in i['font_faces'])),'max_origin_drift_in':round(max(math.dist(i['rect_in'][:2],med[:2]) for i in items),3)})
 return {'proposal':{**spec,'roles':result},'statistics':stats,'note':'Review grouping and the median against brand tokens/reference and actual render. Explicitly select verified fonts before adding cjk/latin. No automatic font substitution.'}

def make_plan(pptx,spec):
 inv=inspect(pptx,spec);targets=spec.get('roles',{});changes=[];skips=[];W,Hh=inv['canvas_in'];
 for p in inv['pages']:
  cnt={}
  for i in p['items']:
   if i['role']:cnt[i['role']]=cnt.get(i['role'],0)+1
  proposed={}
  for i in p['items']:
   role=i['role'];target=targets.get(p['group'],{}).get(role) if role else None
   if not role or not target or not i['editable_candidate'] or cnt[role]!=1:
    if role or 'possible' in i['reason']:skips.append({'page':p['page'],'id':i['id'],'name':i['name'],'reason':'protected/ambiguous/unsupported/repeated role/no group target: '+i['reason']})
    continue
   t=dict(target);t.setdefault('rect_in',i['rect_in']);b=t['rect_in'];
   if len(b)!=4 or not all(isinstance(x,(float,int)) and math.isfinite(x) for x in b) or b[0]<0 or b[1]<0 or b[2]<=0 or b[3]<=0 or b[0]+b[2]>W+.0001 or b[1]+b[3]>Hh+.0001:raise ValueError('invalid target rectangle')
   if 'size_pt' in t and not 8<=t['size_pt']<=100:raise ValueError('invalid font size')
   if ('cjk' in t or 'latin' in t) and spec.get('font_policy_acknowledged') is not True:raise ValueError('verify actual local font/rights and acknowledge policy before font substitution')
   if t.get('align') not in (None,'l','ctr','r','just') or t.get('anchor') not in (None,'t','ctr','b'):raise ValueError('invalid alignment')
   if not fit_estimate(i,t):skips.append({'page':p['page'],'id':i['id'],'name':i['name'],'reason':'coarse text-fit risk; redesign or manual review'});continue
   proposed[i['id']]=(i,t)
  for sid,(i,t) in proposed.items():
   conflicts=[]
   for j in p['items']:
    if j['id']==sid:continue
    other=proposed[j['id']][1]['rect_in'] if j['id'] in proposed else j['rect_in']
    if other is None:
     if j['type'] in ('grpSp','graphicFrame','cxnSp'):conflicts.append('unsupported geometry '+j['name'])
     continue
    if other[2]*other[3]>=W*Hh*.88:continue # full-slide backdrop candidate; must visually review
    if overlap(t['rect_in'],other)>.015 and (j['id'] in proposed or overlap(t['rect_in'],other)>overlap(i['rect_in'],j['rect_in'])+.01):conflicts.append(j['name'])
   if conflicts:skips.append({'page':p['page'],'id':sid,'name':i['name'],'reason':'collision/unsupported geometry: '+', '.join(conflicts)});continue
   changes.append({'page':p['page'],'part':p['part'],'id':sid,'name':i['name'],'role':i['role'],'old_rect_in':i['rect_in'],'old_size_pt':i['font_size_pt'],'target':t})
 # If one of two proposed changes was blocked, recheck against actual retained geometry.
 changed={(c['page'],c['id']) for c in changes}
 while True:
  kept=[];removed=False
  for c in changes:
   pp=inv['pages'][c['page']-1];bad=any(j['id']!=c['id'] and (c['page'],j['id']) not in changed and j['rect_in'] and j['rect_in'][2]*j['rect_in'][3]<W*Hh*.88 and overlap(c['target']['rect_in'],j['rect_in'])>max(.015,overlap(c['old_rect_in'],j['rect_in'])+.01) for j in pp['items'])
   if bad:skips.append({'page':c['page'],'id':c['id'],'name':c['name'],'reason':'collision with retained object'});removed=True
   else:kept.append(c)
  changes=kept;changed={(c['page'],c['id']) for c in changes}
  if not removed:break
 return {'source_sha256':inv['source_sha256'],'spec':spec,'canvas_in':inv['canvas_in'],'changes':changes,'skipped':skips,'inventory':inv['pages'],'limits':'Plan is conservative and requires visual review; target fonts must be verified through brand-engine. No master/group/chart/image/connector rewrite. Roles/group targets from approved reference or design tokens.'}

def put_font(rpr,tag,face):
 if not face:return
 for el in X(rpr,'./a:'+tag):rpr.remove(el)
 el=E.Element(Q('a',tag),typeface=face)
 # a:latin, a:ea, a:cs precede a:sym and hyperlinks/ext in DrawingML.
 order=['latin','ea','cs','sym','hlinkClick','hlinkMouseOver','extLst'];rank=order.index(tag)
 for i,ch in enumerate(rpr):
  if E.QName(ch).localname in order and order.index(E.QName(ch).localname)>rank:rpr.insert(i,el);return
 rpr.append(el)
def patch(el,t):
 x=X(el,'./p:spPr/a:xfrm')[0];o=X(x,'./a:off')[0];e=X(x,'./a:ext')[0];a,b,w,h=[str(round(n*EMU)) for n in t['rect_in']];o.set('x',a);o.set('y',b);e.set('cx',w);e.set('cy',h)
 for p in X(el,'./p:txBody/a:p'):
  pp=X(p,'./a:pPr');pr=pp[0] if pp else E.Element(Q('a','pPr'))
  if not pp:p.insert(0,pr)
  if t.get('align'):pr.set('algn',t['align'])
  default=X(pr,'./a:defRPr');d=default[0] if default else E.Element(Q('a','defRPr'))
  if not default:
   ext=X(pr,'./a:extLst');pr.insert(pr.index(ext[0]),d) if ext else pr.append(d)
  props=[d]+X(p,'./a:endParaRPr')
  for r in X(p,'./a:r'):
   old=X(r,'./a:rPr');rp=old[0] if old else E.Element(Q('a','rPr'))
   if not old:r.insert(0,rp)
   props.append(rp)
  for rp in props:
   if 'size_pt' in t:rp.set('sz',str(round(t['size_pt']*100)))
   if 'bold' in t:rp.set('b','1' if t['bold'] else '0')
   put_font(rp,'latin',t.get('latin'));put_font(rp,'ea',t.get('cjk'))
 bp=X(el,'./p:txBody/a:bodyPr')[0]
 if t.get('anchor'):bp.set('anchor',t['anchor'])
 if 'size_pt' in t: # disable inherited shrink-to-fit for normalized explicit sizes
  for old in X(bp,'./a:noAutofit|./a:normAutofit|./a:spAutoFit'):bp.remove(old)
  af=E.Element(Q('a','noAutofit'));after=X(bp,'./a:prstTxWarp');bp.insert(bp.index(after[0])+1 if after else 0,af)

def apply(source,plan,output):
 source=Path(source);output=Path(output)
 if source.resolve()==output.resolve() or output.exists():raise ValueError('choose a new, nonexisting output')
 if H(source)!=plan['source_sha256']:raise ValueError('stale source hash')
 if 'spec' not in plan or make_plan(source,plan['spec'])['changes']!=plan['changes']:raise ValueError('plan not reproducible from validated spec; regenerate')
 by={};
 for c in plan['changes']:by.setdefault(c['part'],[]).append(c)
 output.parent.mkdir(parents=True,exist_ok=True)
 with ZipFile(source) as z,ZipFile(output,'w') as out:
  for info in z.infolist():
   raw=z.read(info.filename)
   if info.filename in by:
    rt=E.fromstring(raw);tree=X(rt,'./p:cSld/p:spTree')[0];alltxt=X(rt,'.//a:t/text()');ids=[cinfo(e) for e in tree];
    for c in by[info.filename]:
     es=[e for e in tree if cinfo(e)[0]==c['id'] and E.QName(e).localname=='sp'];
     if len(es)!=1:raise ValueError('missing/duplicate shape')
     patch(es[0],c['target'])
    assert X(rt,'.//a:t/text()')==alltxt and [cinfo(e) for e in tree]==ids
    raw=E.tostring(rt,encoding='UTF-8',xml_declaration=True,standalone=True)
   out.writestr(info,raw)
 with ZipFile(source) as a,ZipFile(output) as b:
  assert a.namelist()==b.namelist();non=[p for p in a.namelist() if p not in by];assert all(a.read(p)==b.read(p) for p in non)
 return {'status':'NORMALIZED_PENDING_RENDER_REVIEW','changes':len(plan['changes']),'skipped':len(plan['skipped']),'changed_slide_parts':len(by),'byte_identical_other_parts':len(non),'source_sha256':H(source),'output_sha256':H(output)}

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
 for cmd in ('inspect','suggest','plan'):
  s=sub.add_parser(cmd);s.add_argument('pptx');s.add_argument('--spec',required=True);s.add_argument('--out',required=True)
 s=sub.add_parser('apply');s.add_argument('pptx');s.add_argument('--plan',required=True);s.add_argument('--output',required=True);s.add_argument('--report',required=True)
 a=p.parse_args()
 if a.cmd=='inspect':wr(a.out,inspect(a.pptx,rd(a.spec)))
 elif a.cmd=='suggest':wr(a.out,suggest(a.pptx,rd(a.spec)))
 elif a.cmd=='plan':wr(a.out,make_plan(a.pptx,rd(a.spec)))
 else:wr(a.report,apply(a.pptx,rd(a.plan),a.output))
