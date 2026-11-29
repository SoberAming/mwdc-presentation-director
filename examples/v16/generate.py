#!/usr/bin/env python3
"""Original synthetic competition: 2 cover and 2 process candidates. No external images/fonts shipped."""
import sys,json,math,subprocess
from pathlib import Path
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE,MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement
R=Path(__file__).resolve().parents[2]
for x in ('review-engine','brand-engine','design-system','scripts'):sys.path.insert(0,str(R/x))
from presentation_seed import blank_layout, new_presentation
from competition import canon,write
from typography import inventory,plan as font_plan,set_run_font
from expressive import build_v14
from tokens import safe_fg
from pptx_audit import audit
W,H=13.333333,7.5
COVER=['PRESENTATION DIRECTOR / 1.6','让专业设计\n成为稳定能力。','多方案竞争 · 视觉评审 · 局部返工','VISUAL DESIGN SYSTEM']
FLOW=['DESIGN REVIEW / 01','重要页面，先比较再交付。','确定简报','生成候选','渲染评审','局部返工','锁定结论与品牌','比较不同构图','先查事实与方向','复审后择优','候选合格不等于成品通过。']
EDGES=[['n1','n2','阶段推进'],['n2','n3','阶段推进'],['n3','n4','阶段推进']]

def build(out,keys):
 out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);P=new_presentation();P.slide_width=Inches(W);P.slide_height=Inches(H);all_edges=[];asset=out.parent/'hero.png';T=build_v14('enterprise-tech','cobalt-orange');font=font_plan('enterprise-tech',{'hero':COVER[1], 'body':' '.join(FLOW+COVER)},inventory());
 # Resolve actual installed faces once; never distribute font files.
 for role in font['roles'].values():
  for value in role['fonts'].values():
   if value['status'] not in ('installed_glyphs_checked','not_required'):raise RuntimeError('font unavailable '+str(value))
 def rgb(v):return RGBColor.from_string(v.lstrip('#'))
 def tx(x,y,w,h,t,pt,color,role='body',center=False,name=None,bold=None):
  z=s.shapes.add_textbox(*map(Inches,(x,y,w,h)));z.name=name or f'text-{len(s.shapes)}';tf=z.text_frame;tf.clear();tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0;tf.word_wrap=True;tf.vertical_anchor=MSO_ANCHOR.MIDDLE;r=font['roles'][role];cf=r['fonts']['cjk'].get('family') or 'Noto Sans CJK SC';lf=r['fonts']['latin'].get('family') or 'Inter';weight=r['weight'] if bold is None else (700 if bold else 400)
  for i,st in enumerate(t.split('\n')):
   p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.alignment=PP_ALIGN.CENTER if center else PP_ALIGN.LEFT;p.space_before=p.space_after=Pt(0);run=p.add_run();run.text=st;set_run_font(run,cf,lf,weight);run.font.size=Pt(pt);run.font.color.rgb=rgb(color)
  return z
 def shape(x,y,w,h,fill=None,stroke=None,name=None,kind=MSO_SHAPE.RECTANGLE):
  z=s.shapes.add_shape(kind,*map(Inches,(x,y,w,h)));z.name=name or f'graphic-{len(s.shapes)}';z.shadow.inherit=False
  if fill:z.fill.solid();z.fill.fore_color.rgb=rgb(fill)
  else:z.fill.background()
  if stroke:z.line.color.rgb=rgb(stroke);z.line.width=Pt(1)
  else:z.line.fill.background()
  return z
 def arrow(a,b,frm,to):
  z=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,*map(Inches,(*a,*b)));z.name=f'edge-{frm}-{to}';z.line.width=Pt(2);z.line.color.rgb=rgb('#4775BA');q=OxmlElement('a:tailEnd');q.set('type','triangle');z._element.spPr.get_or_add_ln().append(q);all_edges.append({'slide':len(P.slides),'edge':z.name,'from':frm,'to':to,'meaning':'阶段推进','tolerance_in':.28})
 for k in keys:
  s=P.slides.add_slide(blank_layout(P));dark=k.startswith('cover');theme=T['themes']['dark' if dark else 'light'];s.background.fill.solid();s.background.fill.fore_color.rgb=rgb(theme['background']);bg=theme['background'];white=theme['text'];muted=theme['muted'];blue='#244DFF';orange='#FF6A1A';
  if k=='cover-A':
   # Original local SVG, deliberately confined to the right image area, with native text overlays elsewhere.
   if not asset.exists():
    svg=R/'examples/v15/verified/hero.svg'
    if not svg.exists():raise RuntimeError('original V1.5 hero source missing')
    import cairosvg;cairosvg.svg2png(url=str(svg),write_to=str(asset))
   s.shapes.add_picture(str(asset),Inches(7.42),Inches(.69),width=Inches(5.45),height=Inches(5.989));shape(.67,.79,.065,.32,orange);tx(.86,.77,6.0,.36,COVER[0],13,muted,'label');tx(.74,2.0,6.65,2.28,COVER[1],47,white,'hero');shape(.76,4.62,.64,.045,orange);tx(.74,4.86,6.45,.53,COVER[2],19,muted,'subtitle');tx(.74,6.95,6.4,.30,COVER[3],10,muted,'footnote')
  elif k=='cover-B':
   # Same brief, typography-led central composition with a native motif.
   for d in (4.25,3.8,3.35):shape(W/2-d/2,.95+(4.25-d)/2,d,d,None,'#334C74',kind=MSO_SHAPE.OVAL)
   shape(W/2-.32,1.21,.64,.05,orange);tx(1.25,.62,10.83,.35,COVER[0],13,muted,'label',True);tx(1.25,2.15,10.83,2.05,COVER[1],54,white,'hero',True);tx(1.55,4.85,10.23,.49,COVER[2],20,muted,'subtitle',True);tx(1.25,6.93,10.83,.30,COVER[3],10,muted,'footnote',True)
  else:
   tx(.70,.42,11.9,.33,FLOW[0],12,'#25528D','label');tx(.70,.88,11.9,.70,FLOW[1],32,white,'title');shape(.70,1.73,.55,.045,orange)
   if k=='flow-A':
    # Four sequential groups on a horizontal reading axis. Node text remains editable.
    for i in range(4):
     x=.77+i*3.08;fill=blue if i==2 else '#E3EBF8';fg=safe_fg("#FFFFFF" if i==2 else "#14264D",fill);shape(x,2.85,2.58,1.0,fill,None,f'n{i+1}',MSO_SHAPE.ROUNDED_RECTANGLE);tx(x+.08,2.98,2.42,.73,FLOW[2+i],23,fg,'title',True);tx(x,4.15,2.58,.45,FLOW[6+i],17,muted,'body',True)
    for i in range(3):arrow((.77+i*3.08+2.60,3.35),(.77+(i+1)*3.08-.03,3.35),f'n{i+1}',f'n{i+2}')
   else:
    # Ascending progression, not a numerical chart. Staggered labels align to each node.
    for i in range(4):
     x=.77+i*3.08;y=4.40-i*.64;fill=blue if i==2 else '#E3EBF8';fg=safe_fg("#FFFFFF" if i==2 else "#14264D",fill);shape(x,y,2.58,.78,fill,None,f'n{i+1}',MSO_SHAPE.ROUNDED_RECTANGLE);tx(x+.08,y+.07,2.42,.64,FLOW[2+i],23,fg,'title',True);tx(x,y+.91,2.58,.41,FLOW[6+i],17,muted,'body',True)
    for i in range(3):
     x=.77+i*3.08;y=4.40-i*.64;arrow((x+2.59,y+.39),(x+3.05,y-.64+.39),f'n{i+1}',f'n{i+2}')
   shape(.70,6.56,11.93,.025,'#C9D7E3');tx(.70,6.72,11.93,.39,FLOW[10],18,white,'body')
 P.save(out);return all_edges

def main(out):
 out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
 for group,keys,txt,edges in [('cover',['cover-A','cover-B'],COVER,[]),('flow',['flow-A','flow-B'],FLOW,EDGES)]:
  d=out/group;d.mkdir(exist_ok=True);b={'canvas_emu':[int(Inches(W)),int(Inches(H))],'locked_texts':txt,'locked_edges':edges,'role':'cover' if group=='cover' else 'diagram','brief':'合成演示，固定文字、品牌及业务关系；候选只改变视觉。'};entries=[]
  for k in keys:
   p=d/(k+'.pptx');e=build(p,[k]);a=audit(p,{'edges':e});assert not a['errors'] and not a['warnings'],a;entries.append({'id':k,'pptx':p.name,'render':k+'/slide-1.png','brief_sha256':canon(b),'edges':e})
  write(d/'bundle.draft.json',{'brief':b,'candidates':entries})
 print('candidate PPTX generated; render and review before selection')
if __name__=='__main__':main(sys.argv[1])
