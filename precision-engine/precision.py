#!/usr/bin/env python3
"""V1.7 explicit, atomic layout constraints for native PowerPoint shapes (units: points)."""
import argparse, copy, itertools, math, sys, tempfile, os, json
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as E
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'normalize-engine'))
from normalize import X,Q,N,slides,cinfo,text,rect,H,rd,wr,EMU,overlap,source_size
PPEMU=12700
TOL=.5
METRICS={'left':(0,0),'right':(0,2),'top':(1,0),'bottom':(1,3),'cx':(0,2),'cy':(1,3),'width':(2,0),'height':(3,0)}

def get_metric(b,m):
 if m=='left':return b[0]
 if m=='right':return b[0]+b[2]
 if m=='top':return b[1]
 if m=='bottom':return b[1]+b[3]
 if m=='cx':return b[0]+b[2]/2
 if m=='cy':return b[1]+b[3]/2
 if m=='width':return b[2]
 if m=='height':return b[3]
 raise ValueError('unknown metric '+str(m))

def snapshot(pptx):
 objs={}; pageinfo={}
 with ZipFile(pptx) as z:
  ps,sz=slides(z)
  for pg,part in enumerate(ps,1):
   root=E.fromstring(z.read(part));tree=X(root,'./p:cSld/p:spTree')[0]
   edges=bool(X(tree,'.//p:cxnSp|.//a:stCxn|.//a:endCxn|.//a:prstGeom[@prst="line"]'))
   opaque_geometry=False
   for el in tree:
    typ=E.QName(el).localname; sid,name=cinfo(el)
    if sid is None:continue
    key=(pg,sid); b=rect(el); bp=X(el,'./p:txBody/a:bodyPr');bp=bp[0] if bp else None
    # Preserve native shape identity and avoid invisible complexity. Group transforms, chart boxes,
    # rotated/flip shapes, linked connectors and inherited geometry require manual review.
    preset=X(el,'./p:spPr/a:prstGeom/@prst'); native=typ=='sp' and (preset in (['rect'],['roundRect']) or bool(X(el,'./p:nvSpPr/p:cNvSpPr[@txBox="1"]')))
    special=bool(X(el,'./p:txBody//a:fld|./p:txBody//a:br|./p:txBody//a:prstTxWarp|./p:txBody//a:rPr[@baseline and @baseline!="0"]')) or (bp is not None and bp.get('vert','horz')!='horz')
    # Inheritance / bullets / multi-style runs not automatically reformatted.
    locked=bool(X(el,'./p:nvSpPr/p:cNvSpPr/a:spLocks[@noMove="1" or @noResize="1" or @noTextEdit="1" or @noMove="true" or @noResize="true" or @noTextEdit="true"]')); plain=bp is not None and not special and not locked and not X(el,'./p:nvSpPr/p:nvPr/p:ph|./p:txBody//a:buChar|./p:txBody//a:buAutoNum|./p:txBody//a:tabLst')
    if b is None and typ in ('sp','pic','graphicFrame','grpSp','cxnSp'):opaque_geometry=True
    if typ=='grpSp':opaque_geometry=True # group transforms may protrude; don't repair automatically
    margins=[int(bp.get(k,str(d)))/PPEMU for k,d in [('lIns',91440),('tIns',45720),('rIns',91440),('bIns',45720)]] if bp is not None else None
    objs[key]={'page':pg,'part':part,'id':sid,'name':name,'type':typ,'rect_pt':[v*72 for v in b] if b else None,'text':text(el),'size_pt':source_size(el),'safe_geometry':bool(native and b is not None and not special and not locked and not X(el,'./p:nvSpPr/p:nvPr/p:ph')),'safe_text':bool(plain and native and b is not None and text(el).strip()),'margins_pt':margins,'anchor':bp.get('anchor','t') if bp is not None else None,'alignments':X(el,'./p:txBody/a:p/a:pPr/@algn'),'paragraph_count':len(X(el,'./p:txBody/a:p')),'format':{'para_before_pt':X(el,'./p:txBody/a:p/a:pPr/a:spcBef/a:spcPts/@val'),'para_after_pt':X(el,'./p:txBody/a:p/a:pPr/a:spcAft/a:spcPts/@val'),'line_spacing_percent':X(el,'./p:txBody/a:p/a:pPr/a:lnSpc/a:spcPct/@val')}}
   pageinfo[pg]={'edges':edges,'opaque_geometry':opaque_geometry}
 return objs,pageinfo,[v*72 for v in sz]

def select(objs,ref):
 if set(ref)-{'page','id','name'} or ('id' in ref)==('name' in ref) or 'page' not in ref:raise ValueError('selector requires page and exactly one of id/name')
 found=[k for k,v in objs.items() if v['page']==int(ref['page']) and (v['id']==str(ref['id']) if 'id' in ref else v['name']==ref['name'])]
 if len(found)!=1:raise ValueError(f'missing/ambiguous selector {ref}')
 return found[0]

def check_num(v):
 if not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v):raise ValueError('expected finite number')
 return float(v)
def near(a,b,tol=TOL):return abs(a-b)<=tol

def layout_grid(frame,rows,cols,gap_x,gap_y):
 x,y,w,h=map(check_num,frame);gx,gy=map(check_num,(gap_x,gap_y));
 if not isinstance(rows,int) or not isinstance(cols,int) or not 1<=rows<=30 or not 1<=cols<=30 or min(gx,gy)<0:raise ValueError('bad grid dimensions')
 cw=(w-(cols-1)*gx)/cols;ch=(h-(rows-1)*gy)/rows
 if min(cw,ch)<=0:raise ValueError('nonpositive cells')
 return [[x+c*(cw+gx),y+r*(ch+gy),cw,ch] for r in range(rows) for c in range(cols)]

def build_plan(pptx,spec):
 if 'source_sha256' in spec and spec['source_sha256']!=H(pptx):raise ValueError('stale source-bound specification')
 objs,pages,canvas=snapshot(pptx);state={k:copy.deepcopy(v) for k,v in objs.items()};checks=[];format_targets={};protected=set(spec.get('protected_pages',[1]));W,Hh=canvas
 tol=check_num(spec.get('tolerance_pt',TOL));
 if not 0<tol<=1:raise ValueError('tolerance must be 0 < tol <= 1 pt')
 def refs(op):
  ks=[select(objs,r) for r in op['items']];
  if not ks or len(ks)!=len(set(ks)):raise ValueError('empty/duplicate items')
  return ks
 def b(k):
  if state[k]['rect_pt'] is None:raise ValueError('unknown geometry '+str(k))
  return state[k]['rect_pt']
 def place(k,v):state[k]['rect_pt']=list(map(check_num,v))
 for op in spec['operations']:
  typ=op['kind'];ks=refs(op); name=op.get('label',typ)
  if typ=='place':
   for k in ks:place(k,op['rect_pt'])
   checks.append(('rect',name,ks,list(map(check_num,op['rect_pt']))))
  elif typ=='align':
   m=op['metric'];target=check_num(op['target_pt']) if 'target_pt' in op else get_metric(b(ks[0]),m)
   if m not in ('left','right','top','bottom','cx','cy'):raise ValueError('align moves positions, not sizes')
   ax=0 if m in ('left','right','cx') else 1
   for k in ks:
    q=b(k).copy();q[ax]+=target-get_metric(q,m);place(k,q)
   checks.append(('align',name,ks,(m,target)))
  elif typ=='grid':
   if len({k[0] for k in ks})!=1:raise ValueError('grid belongs to one slide')
   cells=layout_grid(op['frame_pt'],op['rows'],op['cols'],op.get('gap_x_pt',0),op.get('gap_y_pt',0))
   if len(cells)!=len(ks):raise ValueError('grid requires all cells, row-major explicit order')
   for k,v in zip(ks,cells):place(k,v);checks.append(('rect',name,[k],v))
  elif typ=='distribute':
   axis=op['axis'];gap=check_num(op['gap_pt']);start=check_num(op['start_pt']);
   if axis not in ('x','y') or gap<0 or len({k[0] for k in ks})!=1:raise ValueError('invalid distribution')
   ax=0 if axis=='x' else 1
   for k in ks:
    q=b(k).copy();q[ax]=start;place(k,q);start+=q[ax+2]+gap
   checks.append(('gap',name,ks,(ax,gap)))
  elif typ=='text_layout':
   t=op['style'];allowed={'margins_pt','anchor','align','para_before_pt','para_after_pt','line_spacing_percent'}
   if set(t)-allowed:raise ValueError('text_layout cannot change fonts or text; use normalization engine')
   if 'margins_pt' in t and (len(t['margins_pt'])!=4 or min(map(check_num,t['margins_pt']))<0):raise ValueError('invalid margins')
   if t.get('anchor','t') not in ('t','ctr','b') or t.get('align','l') not in ('l','ctr','r','just'):raise ValueError('bad anchor/alignment')
   for n in ('para_before_pt','para_after_pt'):
    if n in t and not 0<=check_num(t[n])<=48:raise ValueError('invalid paragraph spacing')
   if 'line_spacing_percent' in t and not 85<=check_num(t['line_spacing_percent'])<=200:raise ValueError('invalid line spacing')
   for k in ks:
    old=format_targets.setdefault(k,{})
    for f,v in t.items():
     if f in old and old[f]!=v:raise ValueError('conflicting text layout constraints')
     old[f]=v
   checks.append(('style',name,ks,t))
  else:raise ValueError('unknown operation '+typ)
 # Final states must satisfy every geometric intent; do not silently let a later operation override an earlier one.
 for typ,label,ks,t in checks:
  if typ=='rect':ok=all(all(near(a,bb,tol) for a,bb in zip(b(k),t)) for k in ks)
  elif typ=='align':ok=all(near(get_metric(b(k),t[0]),t[1],tol) for k in ks)
  elif typ=='gap':ok=all(near(b(v)[t[0]]-b(u)[t[0]]-b(u)[t[0]+2],t[1],tol) for u,v in zip(ks,ks[1:]))
  else:ok=True
  if not ok:raise ValueError('conflicting layout constraints: '+label)
 changes=[];blocked=[]
 for k,s in state.items():
  o=objs[k];geom=s['rect_pt']!=o['rect_pt'];sty=format_targets.get(k,{})
  if not geom and not sty:continue
  reasons=[]
  if k[0] in protected:reasons.append('protected page')
  if geom and (not o['safe_geometry'] or pages[k[0]]['edges'] or pages[k[0]]['opaque_geometry']):reasons.append('unsupported/connected/group geometry; manual redesign required')
  if sty and not o['safe_text']:reasons.append('unsupported text formatting or inherited/complex text')
  q=b(k)
  if len(q)!=4 or min(q)<0 or min(q[2:])<=0 or q[0]+q[2]>W+.02 or q[1]+q[3]>Hh+.02:reasons.append('off-canvas or invalid size')
  if o['text'] and (geom or sty):
   m=sty.get('margins_pt',o['margins_pt'] or [7.2,3.6,7.2,3.6]);
   if q[2]<=m[0]+m[2] or q[3]<=m[1]+m[3]:reasons.append('nonpositive text area')
   # Reject aggressive shrink for existing text. Exact fit is a render gate, not an estimate.
   if geom and (q[2]<o['rect_pt'][2]*.90 or q[3]<o['rect_pt'][3]*.90):reasons.append('text-box shrink exceeds 10%; reflow manually')
  if reasons:blocked.append({'page':k[0],'id':k[1],'name':o['name'],'reasons':reasons})
  changes.append({'page':k[0],'part':o['part'],'id':k[1],'name':o['name'],'before_pt':o['rect_pt'],'after_pt':q,'geometry_changed':geom,'text_layout':sty})
 # Explicitly allow only documented overlays (e.g. title on background), not blanket exceptions.
 allowed=set()
 for a in spec.get('intentional_overlaps',[]):
  if not a.get('reason','').strip():raise ValueError('overlap exception needs reason')
  allowed.add(frozenset((select(objs,a['a']),select(objs,a['b']))))
 for k,l in itertools.combinations(objs,2):
  if k[0]!=l[0] or not (state[k]['rect_pt']!=objs[k]['rect_pt'] or state[l]['rect_pt']!=objs[l]['rect_pt']):continue
  a,b0=objs[k]['rect_pt'],objs[l]['rect_pt'];c,d=state[k]['rect_pt'],state[l]['rect_pt']
  if None in (a,b0,c,d):continue
  if frozenset((k,l)) in allowed:continue
  # Background exempt only if explicitly declared as an overlay exception.
  if overlap(c,d)>max(4,overlap(a,b0)+4):blocked.append({'page':k[0],'names':[objs[k]['name'],objs[l]['name']],'reasons':['new/increased overlap (>4 pt²)']})
 return {'status':'BLOCKED' if blocked else 'READY','source_sha256':H(pptx),'canvas_pt':canvas,'spec':spec,'changes':changes,'blocked':blocked,'checks':[{'kind':a,'label':b,'items':[{'page':k[0],'id':k[1]} for k in c],'target':d} for a,b,c,d in checks]}

def patch_text(el,style):
 bp=X(el,'./p:txBody/a:bodyPr')[0]
 if 'margins_pt' in style:
  for k,v in zip(('lIns','tIns','rIns','bIns'),style['margins_pt']):bp.set(k,str(round(v*PPEMU)))
 if 'anchor' in style:bp.set('anchor',style['anchor'])
 for p in X(el,'./p:txBody/a:p'):
  pp=X(p,'./a:pPr');pr=pp[0] if pp else E.Element(Q('a','pPr'))
  if not pp:p.insert(0,pr)
  if 'align' in style:pr.set('algn',style['align'])
  # lnSpc, spcBef, spcAft must precede bullet/defRPr children.
  fields=[('line_spacing_percent','lnSpc','spcPct',1000),('para_before_pt','spcBef','spcPts',100),('para_after_pt','spcAft','spcPts',100)]
  for idx,(key,tag,sub,mul) in enumerate(fields):
   if key not in style:continue
   for e in X(pr,'./a:'+tag):pr.remove(e)
   e=E.Element(Q('a',tag));E.SubElement(e,Q('a',sub),val=str(round(style[key]*mul)))
   tags=[v[1] for v in fields[:idx]];pos=sum(1 for c in pr if E.QName(c).localname in tags);pr.insert(pos,e)

def apply(source,plan,output):
 source=Path(source);output=Path(output)
 if output.exists() or source.resolve()==output.resolve():raise ValueError('new output path required')
 if H(source)!=plan['source_sha256']:raise ValueError('stale plan')
 fresh=build_plan(source,plan['spec']);
 if fresh['status']!='READY' or fresh['changes']!=plan['changes'] or json.dumps(fresh['checks'],sort_keys=True)!=json.dumps(plan['checks'],sort_keys=True):raise ValueError('blocked, changed or nonreproducible plan')
 by={};
 for c in fresh['changes']:by.setdefault(c['part'],[]).append(c)
 output.parent.mkdir(parents=True,exist_ok=True)
 fd,tmp=tempfile.mkstemp(suffix='.pptx',dir=output.parent);os.close(fd)
 try:
  with ZipFile(source) as z,ZipFile(tmp,'w') as zz:
   for inf in z.infolist():
    raw=z.read(inf.filename)
    if inf.filename in by:
     root=E.fromstring(raw);tree=X(root,'./p:cSld/p:spTree')[0];txt=X(root,'.//a:t/text()');ids=[cinfo(e) for e in tree]
     for c in by[inf.filename]:
      el=next(e for e in tree if cinfo(e)[0]==c['id'])
      if c['geometry_changed']:
       x=X(el,'./p:spPr/a:xfrm')[0];off=X(x,'./a:off')[0];ext=X(x,'./a:ext')[0];a,b,w,h=[str(round(n*PPEMU)) for n in c['after_pt']];off.set('x',a);off.set('y',b);ext.set('cx',w);ext.set('cy',h)
      if c['text_layout']:patch_text(el,c['text_layout'])
     if txt!=X(root,'.//a:t/text()') or ids!=[cinfo(e) for e in tree]:raise ValueError('content or shape identities changed')
     raw=E.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
    zz.writestr(inf,raw)
  with ZipFile(source) as z,ZipFile(tmp) as zz:
   unchanged=[n for n in z.namelist() if n not in by];assert z.namelist()==zz.namelist() and all(z.read(n)==zz.read(n) for n in unchanged)
  a=audit(tmp,plan)
  if a['status']!='PASS_CONSTRAINTS_ONLY':raise ValueError('post-write geometry audit failed: '+str(a['failures']))
  os.replace(tmp,output)
  return {'status':'REPAIRED_PENDING_RENDER_REVIEW','output_sha256':H(output),'objects_changed':len(fresh['changes']),'changed_slide_parts':len(by),'unchanged_parts':len(unchanged),'audit':a}
 finally:
  if os.path.exists(tmp):os.unlink(tmp)

def audit(pptx,plan):
 objs,_,canvas=snapshot(pptx);tol=plan['spec'].get('tolerance_pt',TOL);results=[]
 def check(label,kind,err,details):results.append({'label':label,'kind':kind,'error_pt':round(err,4),'pass':err<=tol,'detail':details})
 for ch in plan['checks']:
  ks=[select(objs,r) for r in ch['items']];t=ch['target'];typ=ch['kind'];bs=[objs[k]['rect_pt'] for k in ks];label=ch['label']
  if any(v is None for v in bs):check(label,typ,999999,'unknown geometry');continue
  if typ=='rect':check(label,typ,max(abs(a-b) for q in bs for a,b in zip(q,t)),{'actual':bs,'target':t})
  elif typ=='align':check(label,typ,max(abs(get_metric(q,t[0])-t[1]) for q in bs),{'actual':[get_metric(q,t[0]) for q in bs],'target':t[1]})
  elif typ=='gap':
   gaps=[v[t[0]]-u[t[0]]-u[t[0]+2] for u,v in zip(bs,bs[1:])];check(label,typ,max([abs(g-t[1]) for g in gaps] or [0]),{'actual':gaps,'target':t[1]})
  elif typ=='style':
   errs=[]
   for k in ks:
    o=objs[k]
    for f,v in t.items():
     if f=='margins_pt':errs.extend(abs(a-b) for a,b in zip(o[f],v))
     elif f=='anchor':errs.append(0 if o[f]==v else 999)
     elif f=='align':errs.append(0 if len(o['alignments'])==o['paragraph_count'] and all(a==v for a in o['alignments']) else 999)
     else:
      arr=o['format'][f];mult=1000 if f=='line_spacing_percent' else 100;errs.append(max([abs(int(a)/mult-v) for a in arr] or [999]) if len(arr)==o['paragraph_count'] else 999)
   check(label,typ,max(errs or [0]),{'target':t})
 fails=[r for r in results if not r['pass']]
 return {'status':'PASS_CONSTRAINTS_ONLY' if results and not fails else 'FAIL','file_sha256':H(pptx),'tolerance_pt':tol,'checks':len(results),'failures':fails,'results':results,'limits':'Only explicit layout constraints; no inferred semantic edges, actual text fitting, optical alignment, group/master/chart-internal geometry, or aesthetic approval.'}

def main():
 p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
 for c in ('plan','audit','apply','inventory'):
  q=s.add_parser(c);q.add_argument('pptx');q.add_argument('--out',required=True)
  if c=='plan':q.add_argument('--spec',required=True)
  if c in ('audit','apply'):q.add_argument('--plan',required=True)
  if c=='apply':q.add_argument('--output',required=True)
 a=p.parse_args()
 if a.cmd=='inventory':o,pg,sz=snapshot(a.pptx);r={'objects':list(o.values()),'pages':pg,'canvas_pt':sz}
 elif a.cmd=='plan':r=build_plan(a.pptx,rd(a.spec))
 elif a.cmd=='audit':r=audit(a.pptx,rd(a.plan))
 else:r=apply(a.pptx,rd(a.plan),a.output)
 wr(a.out,r);print(r.get('status','INVENTORY'));return int(r.get('status') in ('FAIL','BLOCKED'))
if __name__=='__main__':raise SystemExit(main())

