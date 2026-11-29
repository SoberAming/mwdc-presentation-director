"""Editable business diagrams with the same theme and manifest API as spatial_kit.
All items are conceptual unless actual data is supplied. No original template art is embedded.
"""
from spatial_kit import Kit, minimum_node_separation
from pptx.enum.shapes import MSO_SHAPE

def label(v,limit=24):
 if not isinstance(v,str) or not v.strip() or len(v)>limit:raise ValueError(f'expected nonempty string <= {limit} chars: {v!r}')
 return v

def labels(v,lo,hi,limit=24):
 if not isinstance(v,(list,tuple)) or not lo<=len(v)<=hi:raise ValueError(f'expected {lo}–{hi} items')
 return [label(x,limit) for x in v]

def node(k,x,y,w,h,t,fill='white',sz=17):
 return k.node((x,y,w,h),label(t),fill,sz,color='white' if fill in ('blue','deep','ink') else 'ink')

def roadmap(k,s):
 ts=labels(s['stages'],3,8,14);n=len(ts);cols=(n+1)//2;nodes=[]
 step=.89/cols
 # Reserve room for the main arrow and end gaps when many stages share one row.
 w=min(.78/cols,step-(minimum_node_separation('main')+.02)/k.w)
 if w<=0:raise ValueError('roadmap is too narrow for the stage count')
 for i,t in enumerate(ts):
  row=int(i>=cols);j=i if row==0 else cols-1-(i-cols);x=.055+j*(.89/cols);y=.18 if row==0 else .62
  k.text((x,y-.10,w,.08),f'{i+1:02d}',18,True,'blue','left')
  nodes.append(node(k,x,y,w,.18,t,'deep' if i==n-1 else 'pale',18))
 for a,b in zip(nodes,nodes[1:]):k.edge(a,b,'阶段顺序',role='main')
 k.text((.06,.88,.88,.08),label(s.get('caption','阶段顺序以编号为准'),48),15,False,'muted','left')

def tree(k,s):
 branches=s['branches'];n=len(branches)
 if not 2<=n<=5:raise ValueError('2–5 branches')
 root=node(k,.32,.035,.36,.14,s['root'],'deep',20);xs=[.03+(i+.5)*.94/n for i in range(n)];cy=.33
 k.line((.5,.175),(.5,.25));k.line((xs[0],.25),(xs[-1],.25))
 for i,b in enumerate(branches):
  x=xs[i];w=.87/n;ch=labels(b['items'],1,3,16)
  k.line((x,.25),(x,cy));node(k,x-w/2,cy,w,.15,b['title'],'pale',17)
  k.line((x,cy+.15),(x,.57));k.shape((x-w/2,.57,w,.35),'mist','line');
  for j,t in enumerate(ch):k.text((x-w/2+.01,.60+j*.10,w-.02,.085),t,15,False,'ink')

def matrix(k,s):
 rows=labels(s['rows'],2,5,12);cols=labels(s['cols'],2,5,12);cells=s['cells'];
 if len(cells)!=len(rows) or any(len(r)!=len(cols) for r in cells):raise ValueError('matrix dimension mismatch')
 x0=.18;y0=.20;cw=.79/len(cols);rh=.72/len(rows)
 for j,c in enumerate(cols):k.shape((x0+j*cw,.035,cw-.012,.135),'deep');k.text((x0+j*cw,.035,cw-.012,.135),c,16,True,'white')
 for i,r in enumerate(rows):
  y=y0+i*rh;k.shape((.025,y,.14,rh-.014),'pale');k.text((.03,y,.13,rh-.014),r,16,True,'deep')
  for j,v in enumerate(cells[i]):
   if v is None:v='—'
   k.shape((x0+j*cw,y,cw-.012,rh-.014),'white' if i%2==0 else 'mist','line');k.text((x0+j*cw+.01,y,cw-.032,rh-.014),label(v,26),15,False,'ink')

def swimlane(k,s):
 roles=labels(s['roles'],2,4,12);stages=labels(s['stages'],2,5,12);actions=s['actions'];
 if len(actions)!=len(roles) or any(len(r)!=len(stages) for r in actions):raise ValueError('action grid mismatch')
 cw=.80/len(stages);rh=.73/len(roles);nodes={};
 for j,t in enumerate(stages):k.text((.18+j*cw,.02,cw-.015,.12),t,17,True,'deep')
 for i,r in enumerate(roles):
  y=.17+i*rh;k.shape((.015,y,.97,rh-.014),'mist');k.text((.025,y,.145,rh-.014),r,16,True,'deep')
  for j,t in enumerate(actions[i]):
   if t is not None:nodes[(i,j)]=node(k,.18+j*cw+.02,y+.065,cw-.055,rh-.14,t,'white',16)
 for a,b,meaning in s['edges']:
  if tuple(a) not in nodes or tuple(b) not in nodes:raise ValueError('unknown swimlane endpoint')
  k.edge(nodes[tuple(a)],nodes[tuple(b)],label(meaning,40))

def decision(k,s):
 src=node(k,.025,.40,.18,.18,s['input'],'pale',17)
 d=k.shape((.29,.32,.23,.34),'deep',kind=MSO_SHAPE.DIAMOND,tag='decision');k.text((.335,.39,.14,.20),label(s['question'],12),17,True,'white')
 a=node(k,.72,.16,.245,.19,s['yes'],'blue',17);b=node(k,.72,.66,.245,.19,s['no'],'pale',17)
 k.edge(src,d,'进入判断');k.edge(d,a,'满足条件');k.edge(d,b,'不满足条件');k.text((.54,.22,.15,.09),label(s.get('yes_label','满足'),12),15,True,'blue');k.text((.54,.69,.15,.09),label(s.get('no_label','不满足'),12),15,True,'muted')
 k.text((.025,.89,.93,.08),'判断条件必须互斥；例外路径单独处理。',14,False,'muted','left')

def journey(k,s):
 stages=labels(s['stages'],3,5,10);tracks=s['tracks'];n=len(stages);m=len(tracks)
 if not 2<=m<=4:raise ValueError('2–4 tracks')
 cw=.80/n;rh=.68/m
 for j,t in enumerate(stages):
  x=.18+j*cw;k.shape((x,.04,cw-.012,.14),'deep');k.text((x,.04,cw-.012,.14),t,17,True,'white')
 for i,tr in enumerate(tracks):
  vals=labels(tr['values'],n,n,24);y=.215+i*rh;k.shape((.015,y,.15,rh-.016),'pale');k.text((.019,y,.142,rh-.016),label(tr['name'],10),15,True,'deep')
  for j,v in enumerate(vals):
   x=.18+j*cw;k.shape((x,y,cw-.012,rh-.016),'white' if i%2==0 else 'mist','line');k.text((x+.012,y,cw-.036,rh-.016),v,15,False,'ink')
 k.text((.02,.91,.95,.065),'共同阶段轴｜纵向读取每阶段的行为、触点与交付',14,False,'muted','left')

def mapping(k,s):
 hs=labels(s['headers'],3,3,12);rows=s['rows'];n=len(rows)
 if not 2<=n<=4 or any(len(r)!=3 for r in rows):raise ValueError('2–4 three-column rows')
 xs=[.025,.365,.705];w=.26;rh=.76/n
 for x,v in zip(xs,hs):k.shape((x,.03,w,.115),'deep');k.text((x,.03,w,.115),v,17,True,'white')
 for i,row in enumerate(rows):
  y=.185+i*rh;ns=[node(k,x,y,w,rh-.055,v,'pale' if j==0 else 'white' if j==1 else 'mist',16) for j,(x,v) in enumerate(zip(xs,row))]
  k.edge(ns[0],ns[1],'问题对应策略');k.edge(ns[1],ns[2],'策略对应交付/验收')

def exchange(k,s):
 roles=labels(s['roles'],3,3,16);forward=labels(s['forward'],2,2,16);back=labels(s['back'],2,2,16)
 xs=[.04,.39,.74];w=.22
 top=[node(k,x,.18,w,.18,r,'deep' if i==1 else 'pale',17) for i,(x,r) in enumerate(zip(xs,roles))]
 bottom=[node(k,x,.64,w,.18,r,'deep' if i==1 else 'pale',17) for i,(x,r) in enumerate(zip(xs,roles))]
 for i in range(2):
  k.edge(top[i],top[i+1],forward[i]);k.text((xs[i]+w,.09,xs[i+1]-xs[i]-w,.075),forward[i],13,True,'blue')
  k.edge(bottom[i+1],bottom[i],back[i]);k.text((xs[i]+w,.83,xs[i+1]-xs[i]-w,.075),back[i],13,True,'muted')
 for x in xs:k.line((x+w/2,.36),(x+w/2,.64),'line')
 k.text((.03,.015,.92,.055),'正向交付 / 上行请求',13,False,'muted','left');k.text((.03,.51,.92,.065),'反向回传 / 反馈',13,False,'muted','left')

def triad(k,s):
 factors=labels(s['factors'],3,3,14);center=node(k,.36,.43,.28,.22,s['center'],'deep',19)
 anchors=[(.37,.035),(.025,.73),(.745,.73)];ns=[]
 for (x,y),t in zip(anchors,factors):ns.append(node(k,x,y,.23,.16,t,'pale',17))
 for a in ns:k.edge(a,center,'共同支撑')
 k.text((.04,.33,.24,.12),'三类要素共同作用',14,False,'muted','left');k.text((.73,.33,.24,.12),'不按面积表示权重',14,False,'muted','right')

MODELS={f.__name__:f for f in (roadmap,tree,matrix,swimlane,decision,journey,mapping,exchange,triad)}
def draw(slide,kind,box,spec,theme=None,prefix='b02'):
 if kind not in MODELS:raise ValueError(f'unknown B02 kind {kind}')
 k=Kit(slide,box,theme,prefix);MODELS[kind](k,spec);return k.edges
