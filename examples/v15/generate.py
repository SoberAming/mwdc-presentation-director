#!/usr/bin/env python3
"""Cohesive synthetic keynote, not a universal template. Original code visuals, no external media."""
import json,sys,math,hashlib
from pathlib import Path
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE,MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement
R=Path(__file__).resolve().parents[2]
for d in ('composition-engine','design-system','brand-engine','scripts'):sys.path.insert(0,str(R/d))
from presentation_seed import blank_layout, new_presentation
from planner import plan
from image_fit import fit
from audit import audit as layout_audit
from typography import inventory,plan as font_plan,set_run_font
from typography_audit import audit as font_audit
from expressive import build_v14
from tokens import safe_fg,contrast
from pptx_audit import audit as structural_audit

def main(out):
 out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
 story=json.loads((Path(__file__).parent/'storyboard.json').read_text(encoding='utf8'));pl=plan(story);P=new_presentation();P.slide_width=Inches(pl['slide_size'][0]);P.slide_height=Inches(pl['slide_size'][1]);tokens=build_v14('enterprise-tech','cobalt-orange');F=font_plan('enterprise-tech',{},inventory());font_entries=[];objects=[];edges=[];role_text={};colors=tokens['expression']['roles']['light'];blue=colors['primary']['fill'];orange=colors['accent']['fill'];
 for v in F['roles'].values():
  if any(x['status']!='installed_glyphs_checked' for x in v['fonts'].values()):raise RuntimeError('Required demo fonts not installed; use V1.4 font resolver before generation')
 def rgb(c):return RGBColor.from_string(c.lstrip('#'))
 def rect_of(slot,b):
  X,Y,W,H=cur['slots'][slot];x,y,w,h=b;return X+x*W,Y+y*H,w*W,h*H
 def reg(z,slot,kind='content',text=False):
  z.name=f'PD15-{len(objects)+1:03d}';objects.append({'slide':cur['page'],'shape':z.name,'slot':slot,'layer':kind,'must_have_text':text});return z
 def rect(slot,b,fill,stroke=None,shape=MSO_SHAPE.RECTANGLE):
  z=s.shapes.add_shape(shape,*map(Inches,rect_of(slot,b)));reg(z,slot);z.shadow.inherit=False;z.fill.solid();z.fill.fore_color.rgb=rgb(fill);z.line.fill.background() if stroke is None else setattr(z.line.color,'rgb',rgb(stroke));return z
 def polygon(slot,pts,fill,stroke=None):
  X,Y,W,H=cur['slots'][slot];q=[(X+x*W,Y+y*H) for x,y in pts];f=s.shapes.build_freeform(Inches(q[0][0]),Inches(q[0][1]));f.add_line_segments([(Inches(x),Inches(y)) for x,y in q[1:]],close=True);z=f.convert_to_shape();reg(z,slot);z.shadow.inherit=False;z.fill.solid();z.fill.fore_color.rgb=rgb(fill);z.line.fill.background() if stroke is None else setattr(z.line.color,'rgb',rgb(stroke));return z
 def tx(slot,b,t,role='body',size=None,fg=None,align='left',bold=None):
  r=F['roles'][role];C=r['fonts']['cjk']['family'];L=r['fonts']['latin']['family'];w=r['weight'] if bold is None else (700 if bold else 400);z=s.shapes.add_textbox(*map(Inches,rect_of(slot,b)));reg(z,slot,text=True);tf=z.text_frame;tf.clear();tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0;tf.word_wrap=True;tf.vertical_anchor=MSO_ANCHOR.MIDDLE
  for i,line in enumerate(t.split('\n')):
   q=tf.paragraphs[0] if i==0 else tf.add_paragraph();q.alignment={'left':PP_ALIGN.LEFT,'center':PP_ALIGN.CENTER,'right':PP_ALIGN.RIGHT}[align];q.space_before=q.space_after=Pt(0);run=q.add_run();run.text=line;set_run_font(run,C,L,w);run.font.size=Pt(size or r['size_pt']);run.font.color.rgb=rgb(fg or c['text'])
  font_entries.append({'slide':cur['page'],'shape':z.name,'cjk':C,'latin':L,'bold':w>=600});role_text[role]=role_text.get(role,'')+' '+t;return z
 def connector(slot,a,b,src=None,dst=None,meaning=None,color=None):
  X,Y,W,H=cur['slots'][slot];x,y=a;u,v=b;z=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(X+x*W),Inches(Y+y*H),Inches(X+u*W),Inches(Y+v*H));reg(z,slot);z.line.color.rgb=rgb(color or blue);z.line.width=Pt(1.8)
  if src is not None:
   arrow=OxmlElement('a:tailEnd');arrow.set('type','triangle');z._element.spPr.get_or_add_ln().append(arrow);edges.append({'slide':cur['page'],'edge':z.name,'from':src.name,'to':dst.name,'meaning':meaning,'tolerance_in':.21})
  return z
 def identity():tx('identity',(.0,.05,1,.65),'PRESENTATION DIRECTOR    /    1.5','label',12,c['muted'])
 def footer():
  tx('footer',(0,0,.85,1),'PD / LAB     —     COMPOSITION & NARRATIVE','footnote',10,c['muted']);tx('footer',(.90,0,.10,1),f'{cur["page"]:02d} / 09','footnote',10,c['muted'],'right')
 def header(kicker,title):
  tx('header',(0,0,1,.31),kicker,'label',12,c['primary_text']);tx('header',(0,.35,1,.65),title,'title',31,c['text'])
 def pic(slot,path):
  from PIL import Image
  with Image.open(path) as im:sz=im.size
  q=fit({'source_pixels':list(sz),'target_box':cur['slots'][slot],'mode':'contain','role':'illustration'});z=s.shapes.add_picture(str(path),*map(Inches,q['box_in']));reg(z,slot,'illustration');return z
 # Custom portrait asset, used only in the right-hand hero zone; no text or fake evidence.
 svg='''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 910 1000"><defs><linearGradient id="b" x2="1" y2="1"><stop stop-color="#121F39"/><stop offset="1" stop-color="#0A1422"/></linearGradient><linearGradient id="p" x2="1" y2="1"><stop stop-color="#7291FF"/><stop offset=".53" stop-color="#244DFF"/><stop offset="1" stop-color="#142B80"/></linearGradient><linearGradient id="o" x2="0" y2="1"><stop stop-color="#FFB376"/><stop offset="1" stop-color="#FF6A1A"/></linearGradient><radialGradient id="gl"><stop stop-color="#244DFF" stop-opacity=".45"/><stop offset="1" stop-color="#244DFF" stop-opacity="0"/></radialGradient></defs><rect width="910" height="1000" rx="0" fill="url(#b)"/><circle cx="480" cy="455" r="430" fill="url(#gl)"/><g fill="none" stroke="#80AAFF" stroke-opacity=".32"><circle cx="475" cy="474" r="344"/><circle cx="475" cy="474" r="292" stroke-dasharray="5 12"/><circle cx="475" cy="474" r="236"/><path d="M70 474H840M475 75V890" stroke-dasharray="5 10"/></g><g stroke-linejoin="round"><path d="M120 642 513 474 793 588 404 756 404 791 120 677Z" fill="#101B46" stroke="#5074DB"/><path d="M120 642 513 474 793 588 404 756Z" fill="url(#p)" stroke="#98B4FF" stroke-width="2"/><path d="M120 494 513 326 793 440 404 608 404 643 120 529Z" fill="#122B64" stroke="#6D9EF2"/><path d="M120 494 513 326 793 440 404 608Z" fill="#3475CF" fill-opacity=".70" stroke="#8FC2FF" stroke-width="2"/><path d="M120 346 513 178 793 292 404 460 404 495 120 381Z" fill="#93BAEC" fill-opacity=".35" stroke="#A8C7FF"/><path d="M120 346 513 178 793 292 404 460Z" fill="#D6E9FF" fill-opacity=".92" stroke="#DCEBFF" stroke-width="2"/><path d="M183 347 489 216 583 254 278 385Z" fill="#14264D"/><path d="M246 381 502 271 530 283 274 393Z" fill="#8199BF"/><path d="M540 316 645 271 703 295 598 340Z" fill="url(#o)"/></g><g stroke="#ABC6FD" stroke-opacity=".62" stroke-dasharray="7 9"><path d="M120 346V642M404 460V756M793 292V588"/></g><circle cx="793" cy="292" r="7" fill="#FF6A1A"/><circle cx="120" cy="642" r="6" fill="#D8E8FF"/><path d="M70 875H840" stroke="#657CAA" stroke-opacity=".5"/><g fill="#7D94BB">'''+''.join(f'<rect x="{90+22*i}" y="{858 if i%4==0 else 866}" width="1.5" height="{17 if i%4==0 else 9}"/>' for i in range(34))+'''</g></svg>'''
 (out/'hero.svg').write_text(svg,encoding='utf8');import cairosvg;cairosvg.svg2png(bytestring=svg.encode(),write_to=str(out/'hero.png'),output_width=910,output_height=1000)
 for cur in pl['slides']:
  s=P.slides.add_slide(blank_layout(P));c=tokens['themes'][cur['theme']];s.background.fill.solid();s.background.fill.fore_color.rgb=rgb(c['background']);page=cur['page'];white='#FFFFFF';text=c['text'];muted=c['muted'];primary=c['primary_text'];accent=c['accent_text'];surface=c['surface'];border=c['border'];
  if page==1:
   identity();tx('title',(0,0,1,1),'让内容\n成为视觉。','hero',49,text);tx('subtitle',(0,.05,1,.80),'整页构图 × 视觉叙事 × 专业交付','subtitle',19,muted);pic('hero',out/'hero.png')
  elif page==2:
   identity();tx('title',(0,0,1,.98),'视觉的专业度，\n来自信息的秩序。','hero',51,text);tx('subtitle',(0,.02,1,.80),'不是填满一页，而是让观众知道先看什么、再理解什么。','subtitle',21,muted);rect('subtitle',(0,.86,.075,.033),orange)
  elif page==3:
   header('01 / FROM LAYOUT TO MEANING','同一信息，不同的阅读路径。')
   for slot,good in [('left',False),('right',True)]:
    tx(slot,(0,0,1,.105),'专业表达' if good else '元素堆砌','title',20,primary if good else muted);rect(slot,(0,.135,1,.68),surface,border)
    if good:
     tx(slot,(.07,.17,.86,.13),'先看结论，再看支撑。','title',18,text);rect(slot,(.07,.34,.84,.028),blue);tx(slot,(.07,.40,.86,.10),'核心观点','label',13,primary)
     for j,(k,l) in enumerate([('01','关系'),('02','证据'),('03','结论')]):
      x=.07+j*.29;rect(slot,(x,.55,.245,.15),blue if j==0 else '#D7E1FC');tx(slot,(x,.56,.245,.13),l,'body',16,colors['primary']['on_fill'] if j==0 else '#14264D','center')
    else:
     for j in range(3):
      for k in range(3):
       x=.06+k*.30;y=.19+j*.19;rect(slot,(x,y,.26,.145),'#E0E6EC','#C5D1D9');rect(slot,(x+.035,y+.039,.16,.025),'#7B93A6');rect(slot,(x+.035,y+.082,.12,.016),'#A5B5C2')
    tx(slot,(0,.87,1,.10),'焦点明确，阅读顺序清楚' if good else '相同权重，观众自行寻找重点','label',15,text if good else muted)
  elif page==4:
   identity();tx('number',(0,0,1,1),'02','number',86,accent);tx('title',(0,0,1,1),'从单页设计\n到整套叙事','hero',42,text);tx('subtitle',(0,.08,1,.80),'品牌一致，节奏有变化。','subtitle',24,muted)
  elif page==5:
   header('02 / DECISION SYSTEM','构图决策先于制作。');labels=[('01','页面职责','先明确要讲什么'),('02','视觉焦点','决定阅读优先级'),('03','实现路径','选择图形与素材'),('04','独立审查','检查成品并返工')];nodes=[]
   for i,(num,title,sub) in enumerate(labels):
    x=.02+i*.25;tx('visual',(x,.055,.21,.13),num,'number',28,primary);z=rect('visual',(x,.28,.21,.24),blue if i==1 else surface,None if i==1 else border);nodes.append(z);tx('visual',(x+.015,.30,.18,.20),title,'title',21,colors['primary']['on_fill'] if i==1 else text,'center');tx('visual',(x,.62,.21,.15),sub,'label',16,muted,'center')
   for i in range(3):connector('visual',(.02+i*.25+.217,.40),(.02+(i+1)*.25-.006,.40),nodes[i],nodes[i+1],'决策推进')
   tx('takeaway',(0,0,1,1),'结构先定，视觉再选；真实证据与可编辑性始终优先。','body',19,text)
  elif page==6:
   header('03 / HYBRID COMPOSITION','有质感，也要保持核心信息可编辑。');
   for i,(n,t,d) in enumerate([('01','信息层','原生文字、数字、关系图'),('02','主体层','逻辑结构与独立图形'),('03','氛围层','代码、生图或授权摄影')]):
    y=i*.31;tx('text',(0,y,.18,.13),n,'label',14,primary);tx('text',(.22,y,.78,.15),t,'title',22,text);tx('text',(.22,y+.16,.78,.12),d,'label',15,muted)
   # Original editable perspective planes: geometry is symbolic, not quantitative.
   for j,fill in enumerate(['#193D78','#6FA5E5','#D7E8FB']):
    y=.67-j*.24;polygon('visual',[(.07,y),(.61,y-.15),(.93,y+.025),(.39,y+.175)],fill,'#6794C4')
   # Align decorative elements to the top plane. No tilted semantic text.
   polygon('visual',[(.18,.20),(.52,.104),(.60,.147),(.26,.242)],'#172B55');polygon('visual',[(.54,.20),(.68,.16),(.78,.214),(.64,.254)],orange)
   # plane bounds end below 0.845; labels occupy lower part.
   tx('visual',(0,.90,1,.085),'三层混合表达 / 概念示意','label',13,muted,'center')
  elif page==7:
   header('04 / VERIFIED LIBRARY COUNTS','已有的知识库，是构图决策的基础。');tx('metric',(0,.02,1,.44),'25','number',94,primary);tx('metric',(0,.51,1,.15),'可检索视觉样本','title',24,text);tx('metric',(0,.71,1,.20),'自拟业务情境与结构练习','label',16,muted)
   for i,(n,t) in enumerate([('22','可视化关系族'),('18','原创参数化组件')]):
    y=.06+i*.47;rect('support',(0,y,.02,.36),orange if i==0 else blue);tx('support',(.07,y,.93,.20),n,'number',43,primary);tx('support',(.07,y+.23,.93,.13),t,'title',19,text)
  elif page==8:
   header('05 / PRODUCTION RHYTHM','每一份成品都要经过四次决策。');nodes=[]
   for i,(n,t,d) in enumerate([('01','内容策划','锁定受众与结论'),('02','视觉设计','建立品牌和焦点'),('03','工程生成','选择合适的后端'),('04','质量复核','渲染并修正问题')]):
    x=.10+i*.265;node_w=.054;node_h=.17;z=rect('visual',(x-node_w/2,.415,node_w,node_h),blue if i!=3 else orange,shape=MSO_SHAPE.OVAL);nodes.append(z);tx('visual',(x-.025,.43,.05,.14),n,'label',13,colors['primary']['on_fill'] if i!=3 else colors['accent']['on_fill'],'center');
    yy=.05 if i%2==0 else .68;xx=max(0,min(.79,x-.10));tx('visual',(xx,yy,.21,.13),t,'title',20,text,'center');tx('visual',(xx,yy+.15,.21,.10),d,'label',14,muted,'center');connector('visual',(x,.415 if i%2==0 else .585),(x,.32 if i%2==0 else .66),color=border)
   for i in range(3):connector('visual',(.10+i*.265+.032,.50),(.10+(i+1)*.265-.032,.50),nodes[i],nodes[i+1],'交付阶段')
   tx('takeaway',(0,0,1,1),'通过真实渲染结果迭代，而不是以文件生成成功作为终点。','body',19,text)
  elif page==9:
   identity();tx('title',(0,0,1,1),'从能生成，\n到会表达。','hero',56,text);tx('subtitle',(0,.06,1,.80),'PRESENTATION DIRECTOR    /    专业视觉表达体系','subtitle',19,muted);rect('subtitle',(0,.89,.075,.025),orange)
  footer()
 actual=font_plan('enterprise-tech',role_text,inventory());
 for role,rs in actual['roles'].items():
  for script,a in rs['fonts'].items():
   if a['status']=='not_required':continue
   assert a.get('family')==F['roles'][role]['fonts'][script].get('family'),(role,script,a)
 deck=out/'composition-narrative-demo.pptx';P.save(deck);manifest={'objects':objects,'intentional_text_overlaps':[]};ed={'edges':edges};ar=layout_audit(deck,pl,manifest);fr=font_audit(deck,font_entries);sr=structural_audit(deck,ed)
 for name,v in [('composition-plan.json',pl),('composition-manifest.json',manifest),('edges.json',ed),('font-manifest.json',font_entries),('layout-audit.json',ar),('font-audit.json',fr),('structural-audit.json',sr),('design-tokens.json',tokens)]: (out/name).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
 print('layout',ar,'font',fr,'structure',sr);assert ar['status']=='PASS_GEOMETRY_ONLY' and fr['status']=='PASS' and not sr['errors']
if __name__=='__main__':main(sys.argv[1])
