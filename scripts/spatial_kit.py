"""Original editable 2.5D diagram primitives. Units: inches. No source artwork.
Optional dependency: python-pptx >=1.0.2. API: draw(slide, kind, box, spec, theme=None).
The `edges` result is compatible with pptx_audit.py when assigned a 1-based slide number.
Decorative elliptical plates encode no quantity. Native polygon paths are editable via Edit Points.
"""
from math import sin,cos,pi,hypot,isfinite
import json
from pathlib import Path
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE,MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement

THEME=dict(ink='143653',blue='127CB6',deep='07527E',mid='66B3D7',pale='E1F1F9',mist='F1F7FA',line='91BBD0',white='FFFFFF',muted='52718A',font='Microsoft YaHei')

def rgb(v):return RGBColor.from_string(v)
def boxi(b):return tuple(Inches(v) for v in b)
STROKES = json.loads((Path(__file__).resolve().parents[1] / 'design-system/connector-strokes.json').read_text(encoding='utf8'))

def stroke_width(role, width_pt):
 if role is not None and role not in STROKES['width_pt']:
  raise ValueError(f'unknown connector role: {role}')
 width = width_pt if width_pt is not None else STROKES['width_pt'].get(role, 1.5)
 if not isinstance(width, (float, int)) or isinstance(width, bool) or not isfinite(width) or width <= 0:
  raise ValueError('line width must be positive points')
 return width

def outside_gap_for(width_pt):
 return max(STROKES['outside_gap_floor_in'], width_pt * STROKES['gap_in_stroke_widths'] / 72)

def minimum_node_separation(role):
 """Distance in inches for two exterior end gaps, triangle and a visible shaft."""
 width = stroke_width(role, None)
 return 2 * outside_gap_for(width) + width * STROKES['min_directed_length_in_stroke_widths'] / 72

class Kit:
 def __init__(self,slide,box,theme=None,prefix='model'):
  self.s=slide;self.x,self.y,self.w,self.h=box;self.t={**THEME,**(theme or {})};self.n=0;self.prefix=prefix;self.edges=[]
  if self.w<=0 or self.h<=0:raise ValueError('invalid box')
 def name(self,tag):self.n+=1;return f'{self.prefix}-{tag}-{self.n}'
 def abs(self,b):
  x,y,w,h=b;return (self.x+x*self.w,self.y+y*self.h,w*self.w,h*self.h)
 def pt(self,p):return self.x+p[0]*self.w,self.y+p[1]*self.h
 def shape(self,b,fill,line=None,kind=MSO_SHAPE.RECTANGLE,tag='shape'):
  a=self.s.shapes.add_shape(kind,*boxi(self.abs(b)));a.name=self.name(tag);a.shadow.inherit=False;a.fill.solid();a.fill.fore_color.rgb=rgb(self.t.get(fill,fill));
  if line:a.line.color.rgb=rgb(self.t.get(line,line));a.line.width=Pt(.8)
  else:a.line.fill.background()
  return a
 def text(self,b,txt,sz=16,bold=False,color='ink',align='center',tag='text'):
  a=self.s.shapes.add_textbox(*boxi(self.abs(b)));a.name=self.name(tag);tf=a.text_frame;tf.clear();tf.word_wrap=True;tf.margin_left=tf.margin_right=Inches(.02);tf.margin_top=tf.margin_bottom=Inches(0);tf.vertical_anchor=MSO_ANCHOR.MIDDLE
  for j,line in enumerate(str(txt).split('\n')):
   p=tf.paragraphs[0] if j==0 else tf.add_paragraph();p.alignment={'center':PP_ALIGN.CENTER,'left':PP_ALIGN.LEFT,'right':PP_ALIGN.RIGHT}[align];p.space_after=Pt(0);r=p.add_run();r.text=line;r.font.name=self.t['font'];r.font.size=Pt(sz);r.font.bold=bold;r.font.color.rgb=rgb(self.t.get(color,color))
  return a
 def polygon(self,points,fill,line=None,tag='poly'):
  pts=[self.pt(p) for p in points];u,v=pts[0];b=self.s.shapes.build_freeform(Inches(u),Inches(v));b.add_line_segments([(Inches(x),Inches(y)) for x,y in pts[1:]],close=True);a=b.convert_to_shape();a.name=self.name(tag);a.shadow.inherit=False;a.fill.solid();a.fill.fore_color.rgb=rgb(self.t.get(fill,fill));
  if line:a.line.color.rgb=rgb(self.t.get(line,line));a.line.width=Pt(.7)
  else:a.line.fill.background()
  return a
 def ellipse(self,b,fill,line=None,tag='ellipse'):return self.shape(b,fill,line,MSO_SHAPE.OVAL,tag)
 def plate(self,cx,cy,w,h=.10,depth=.035,top='pale',side='mid',tag='plate'):
  self.ellipse((cx-w/2,cy-h/2+depth,w,h),side,tag=tag+'-side');return self.ellipse((cx-w/2,cy-h/2,w,h),top,'line',tag=tag+'-top')
 def node(self,b,label,fill='white',size=15,tag='node',color='ink'):
  a=self.shape(b,fill,'line',MSO_SHAPE.ROUNDED_RECTANGLE,tag);self.text(b,label,size,True,color);return a
 def line(self,p,q,color='line',arrow=False,tag='line',*,role=None,width_pt=None):
  x,y=self.pt(p);u,v=self.pt(q)
  if hypot(u-x,v-y)<1e-5:raise ValueError('zero-length edge')
  if arrow and role=='guide':raise ValueError('guides do not encode direction')
  width = stroke_width(role, width_pt)
  if arrow and role and hypot(u-x,v-y)*72 < width*STROKES['min_directed_length_in_stroke_widths']:
   raise ValueError('arrow has insufficient visible shaft length; increase node spacing or choose a narrower line')
  a=self.s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(x),Inches(y),Inches(u),Inches(v));a.name=self.name(tag);a.shadow.inherit=False;a.line.color.rgb=rgb(self.t.get(color,color));a.line.width=Pt(width)
  if arrow:
   ln=a._element.spPr.get_or_add_ln();el=OxmlElement('a:tailEnd');el.set('type','triangle');ln.append(el)
  return a
 def edge(self,src,dst,meaning='',*,role=None,width_pt=None,gap_in=None):
  width = stroke_width(role, width_pt)
  gap = gap_in
  if gap is None:
   gap = .06
   if role is not None:
    gap = outside_gap_for(width)
  if not isinstance(gap,(float,int)) or not isfinite(gap) or gap<0:raise ValueError('endpoint gap must be non-negative inches')
  def rect(a):return (a.left/914400,a.top/914400,a.width/914400,a.height/914400)
  f,t=rect(src),rect(dst)
  def endpoint(b,c):
   x,y,w,h=b;cx,cy=x+w/2,y+h/2;dx,dy=c[0]+c[2]/2-cx,c[1]+c[3]/2-cy;m=min(w/(2*abs(dx)) if dx else 1e9,h/(2*abs(dy)) if dy else 1e9);l=hypot(dx,dy)
   if l<1e-7:raise ValueError('coincident node centers')
   return ((cx+dx*m+dx/l*gap-self.x)/self.w,(cy+dy*m+dy/l*gap-self.y)/self.h)
  a,b=endpoint(f,t),endpoint(t,f);dx=(t[0]+t[2]/2)-(f[0]+f[2]/2);dy=(t[1]+t[3]/2)-(f[1]+f[3]/2)
  if ((b[0]-a[0])*self.w*dx+(b[1]-a[1])*self.h*dy)<=0:raise ValueError('overlapping nodes or insufficient edge clearance')
  c=self.line(a,b,'blue',True,'edge',role=role,width_pt=width);self.edges.append(dict(edge=c.name,**{'from':src.name,'to':dst.name},meaning=meaning,tolerance_in=.22));return c
 def labels(self,labels,limit):
  if not isinstance(labels,(list,tuple)) or not 2<=len(labels)<=limit:raise ValueError(f'expected 2–{limit} labels')
  if any(len(str(t))>24 for t in labels):raise ValueError('label too long; split the explanation')
  return labels

def stack(k,s):
 """2–5 peer or support tiers, bottom to top. Each tier has short text. Use title labels, not area magnitude."""
 ls=k.labels(s['layers'],5);n=len(ls);ys=[.79-i*.63/(n-1) for i in range(n)];ws=[.79-i*.25/(n-1) for i in range(n)]
 k.line((.5,.11),(.5,.90),'line',role='guide')
 for i,(label,y,w) in enumerate(zip(ls,ys,ws)):
  k.plate(.50,y,w,.13,.035,top='pale' if i<n-1 else 'blue',side='mid' if i<n-1 else 'deep');k.text((.5-w/2,y-.055,w,.11),label,18,True,'ink' if i<n-1 else 'white')
 k.text((.02,.90,.96,.07),s.get('caption','分层结构 · 椭圆大小不代表数量'),12,color='muted')

def architecture(k,s):
 """Bottom-to-top dependency tiers, 2–4; optional cross-cutting control. Native editable 2.5D shelves."""
 ls=k.labels(s['layers'],4);n=len(ls);ys=[.78-i*.60/(n-1) for i in range(n)]
 nodes=[]
 # back spine with no implied runtime arrow, supports can be explicit between distinct nodes
 for i,(label,y) in enumerate(zip(ls,ys)):
  k.plate(.48,y,.74,.12,.032,top='pale',side='mid');nodes.append(k.node((.25,y-.085,.46,.095),label,'white',16))
 for a,b in zip(nodes,nodes[1:]):k.edge(a,b,'下层支撑上层')
 if s.get('constraint'):
  k.shape((.89,.15,.035,.66),'deep');k.text((.93,.16,.065,.64),'\n'.join(s['constraint']),12,True,'deep')
 k.text((.06,.91,.82,.06),s.get('caption','架构依赖方向 ≠ 运行时调用链'),12,color='muted')

def orbit(k,s):
 """Hub + parallel nodes, with optional directed-cycle flag. No arrows for mere membership."""
 labels=k.labels(s['nodes'],8);n=len(labels);cx,cy=.5,.47;rx,ry=.35,.31
 if s.get('cycle') and n<3:raise ValueError('cycle requires at least three distinct nodes')
 # decorative orbit flattened, no directional meaning
 k.ellipse((cx-rx,cy-ry,rx*2,ry*2),'mist','line'); k.ellipse((.37,.34,.26,.26),'blue',tag='hub');k.text((.37,.34,.26,.26),s['center'],19,True,'white')
 nodes=[]
 for i,l in enumerate(labels):
  a=-pi/2+2*pi*i/n; x,y=cx+rx*cos(a),cy+ry*sin(a)
  nodes.append(k.node((x-.105,y-.047,.21,.094),l,'white',14))
 if s.get('cycle'):
  for a,b in zip(nodes,nodes[1:]+nodes[:1]):k.edge(a,b,'按输入顺序循环')
 k.text((.06,.90,.88,.07),s.get('caption','中心能力 · 外围并列域'),12,color='muted')

def hourglass(k,s):
 """Horizontal many-to-one-to-many, semantic rather than proportional."""
 left=k.labels(s['inputs'],5);right=k.labels(s['outputs'],5)
 k.polygon([(0.17,.13),(.45,.42),(.45,.58),(.17,.87)],'pale');k.polygon([(.55,.42),(.83,.13),(.83,.87),(.55,.58)],'pale');
 k.ellipse((.42,.36,.16,.28),'blue');k.text((.42,.39,.16,.22),s['pivot'],18,True,'white')
 for ls,x in ((left,.015),(right,.805)):
  for i,l in enumerate(ls):k.node((x,.17+i*.66/(len(ls)-1)-.045,.18,.09),l,'white',13)
 k.text((.02,.01,.30,.08),s.get('left_title','收敛输入'),16,True,'deep');k.text((.68,.01,.30,.08),s.get('right_title','发散应用'),16,True,'deep');k.text((.18,.91,.64,.06),'概念流：输入 → 中介产物 → 输出',12,color='muted')

def funnel(k,s):
 """Sequential qualitative narrowing. Actual numeric funnels need actual values and a chart."""
 ls=k.labels(s['stages'],6);n=len(ls);h=.66/n
 for i,l in enumerate(ls):
  a=.78-i*.38/n;b=.78-(i+1)*.38/n;y=.13+i*h
  k.polygon([(.5-a/2,y),(.5+a/2,y),(.5+b/2,y+h-.012),(.5-b/2,y+h-.012)],'blue' if i==n-1 else 'pale',line='line');k.text((.5-min(a,b)/2,y+.012,min(a,b),h-.035),l,16,True,'white' if i==n-1 else 'ink')
 k.text((.08,.86,.84,.075),s.get('caption','概念漏斗 · 宽度不表示转化率'),12,color='muted')

def dual_journey(k,s):
 """Pre-transaction and post-transaction ordered journeys; both run top to bottom."""
 pre=k.labels(s['pre'],4);post=k.labels(s['post'],4);n=len(pre);m=len(post)
 k.polygon([(.08,.06),(.62,.06),(.39,.40),(.31,.40)],'pale','line');k.polygon([(.31,.60),(.39,.60),(.62,.94),(.08,.94)],'pale','line')
 for i,l in enumerate(pre):k.text((.12,.08+i*.30/n,.46,.28/n),l,15,True)
 for i,l in enumerate(post):k.text((.12,.62+i*.30/m,.46,.28/m),l,15,True)
 center=k.node((.24,.415,.22,.17),s['pivot'],'blue',17,color='white')
 a=k.node((.73,.09,.23,.13),'销售旅程','white',15);b=k.node((.73,.42,.23,.13),'成交','white',15);c=k.node((.73,.76,.23,.13),'客户成功','white',15);k.edge(a,b,'销售旅程至成交');k.edge(b,c,'成交至客户成功')

def dual_loop(k,s):
 """Two independent explicit loops + common support. Each cycle has 3–5 nodes."""
 for j,key in enumerate(['left','right']):
  ls=k.labels(s[key]['nodes'],5)
  if len(ls)<3:raise ValueError('loop requires at least 3 nodes')
  cx=.25+j*.50;cy=.37;rx=.17;ry=.22
  k.ellipse((cx-rx,cy-ry,2*rx,2*ry),'mist','line');k.ellipse((cx-.07,cy-.08,.14,.16),'blue');k.text((cx-.075,cy-.08,.15,.16),s[key]['center'],12,True,'white')
  nodes=[]
  for i,l in enumerate(ls):
   a=-pi/2+2*pi*i/len(ls);x,y=cx+rx*cos(a),cy+ry*sin(a);nodes.append(k.node((x-.07,y-.036,.14,.072),l,'white',11))
  for a,b in zip(nodes,nodes[1:]+nodes[:1]):k.edge(a,b,'循环下一阶段')
 k.plate(.5,.79,.82,.13,.045,'blue','deep');k.text((.12,.73,.76,.12),s.get('base','共同数据底座'),17,True,'white');k.text((.06,.90,.88,.06),'两个闭环，共享底座；不代表数量乘积',12,color='muted')

def target_path(k,s):
 """Goal-directed staged path; ordered bottom to top, no dates implied."""
 ls=k.labels(s['stages'],5);n=len(ls);nodes=[]
 gap=(minimum_node_separation('main')+.02)/k.h
 span=min(.70,max(.54,(n-1)*(.10+gap)))
 step=span/(n-1)
 node_h=min(.10,step-gap)
 if node_h*k.h*72<20:raise ValueError('target path needs more height for legible stage labels and arrows')
 # offset shelves, increasing height; actual arrows anchored to native nodes
 for i,l in enumerate(ls):
  y=.78-i*step;x=.15+i*.14/(n-1);w=.58-i*.18/(n-1)
  k.plate(x+w/2,y+.055,w+.16,.11,.025,'pale','mid');nodes.append(k.node((x,y-node_h/2,w,node_h),l,'white',16))
 for a,b in zip(nodes,nodes[1:]):k.edge(a,b,'阶段推进',role='main')
 goal=k.node((.75,.035,.24,.12),s['goal'],'blue',16,color='white');k.edge(nodes[-1],goal,'阶段结果指向目标',role='main')
 k.text((.03,.92,.94,.06),s.get('caption','起点 → 阶段推进 → 目标'),12,color='muted')

def stage(k,s):
 """Evidence stage with 2–4 equally weighted support pillars. No numeric size encoding."""
 ls=k.labels(s['pillars'],4);n=len(ls);k.plate(.5,.48,.86,.20,.045,'pale','mid');k.ellipse((.28,.15,.44,.32),'blue');k.text((.30,.20,.40,.22),s['hero'],24,True,'white')
 for i,l in enumerate(ls):
  w=.76/n;x=.12+i*w;k.line((x+w/2,.56),(x+w/2,.69));k.node((x+.018,.68,w-.036,.13),l,'white',14)
 k.text((.07,.88,.86,.08),s.get('caption','中央结论 · 下方支撑证据（同级）'),12,color='muted')

MODELS={f.__name__:f for f in (stack,architecture,orbit,hourglass,funnel,dual_journey,dual_loop,target_path,stage)}
def draw(slide,kind,box,spec,theme=None,prefix='model'):
 if kind not in MODELS:raise ValueError(f'unknown component {kind}')
 k=Kit(slide,box,theme,prefix);MODELS[kind](k,spec);return k.edges
