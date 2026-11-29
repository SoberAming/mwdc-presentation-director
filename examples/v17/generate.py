#!/usr/bin/env python3
"""Synthetic stress deck: independently jittered margins, header baselines, panel sizes and spacing.
All visual elements are original native PowerPoint shapes; no client materials used.
"""
import sys,random
from pathlib import Path
from pptx.util import Pt
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.dml.color import RGBColor
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'precision-engine'));sys.path.insert(0,str(R/'scripts'))
from presentation_seed import blank_layout, new_presentation
from precision import build_plan,apply,audit,wr,layout_grid
out=Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=True)
p=new_presentation();p.slide_width=Pt(960);p.slide_height=Pt(540); rng=random.Random(17)
FONT='Noto Sans CJK SC';NAVY='172D45';MUTED='496276';ACCENT='1B60D6';GRAY='EAF0F6';BLUE='D6E5FB';WHITE='FFFFFF';ORANGE='C55C27'

def color(v):return RGBColor.from_string(v)
def text(s,name,rect,txt,size,bold=False,fg=NAVY,fill=None,margin=(0,0,0,0),center=False):
 shape=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,*map(Pt,rect)) if fill else s.shapes.add_textbox(*map(Pt,rect));shape.name=name
 if fill:shape.fill.solid();shape.fill.fore_color.rgb=color(fill);shape.line.fill.background();shape.shadow.inherit=False
 tf=shape.text_frame;tf.clear();tf.word_wrap=True;tf.margin_left,tf.margin_top,tf.margin_right,tf.margin_bottom=[Pt(v) for v in margin];tf.vertical_anchor=MSO_ANCHOR.TOP
 for i,t in enumerate(txt.split('\n')):
  para=tf.paragraphs[0] if i==0 else tf.add_paragraph();para.alignment=PP_ALIGN.CENTER if center else PP_ALIGN.LEFT;para.space_before=Pt(0);para.space_after=Pt(7);run=para.add_run();run.text=t;run.font.name=FONT;run.font.size=Pt(size if i==0 or not fill else 16);run.font.bold=bold if i==0 else False;run.font.color.rgb=color(fg)
 return shape

def rect(s,name,r,fill):
 a=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,*map(Pt,r));a.name=name;a.fill.solid();a.fill.fore_color.rgb=color(fill);a.line.fill.background();a.shadow.inherit=False;return a

def slide(bg='F7F9FC'):
 s=p.slides.add_slide(blank_layout(p));s.background.fill.solid();s.background.fill.fore_color.rgb=color(bg);return s
s=slide(NAVY);text(s,'cover-title',[52,145,850,70],'把复杂信息，排得更有秩序。',40,True,WHITE);text(s,'cover-subtitle',[56,231,840,40],'PRECISION SYSTEM / 可视化精度测试',20,False,'A9C4E8');rect(s,'accent',[56,286,76,5],'EEA06B')
slides=[('三段经营链路，需要共同的视觉基线','同一层级的信息采用同一尺寸、内边距与段落节奏。',[('识别需求','从客户问题中提取\n真正的业务目标'),('建立策略','选择与目标一致的\n内容与渠道组合'),('验证结果','保留来源与反馈\n持续修正执行方案')]),('三类能力，要有同一套空间秩序','能力之间相互独立，不用箭头暗示不存在的因果。',[('内容能力','品牌知识结构化\n形成可信内容资产'),('监测能力','多场景持续采样\n记录真实回答证据'),('交付能力','形成标准化报告\n明确下一步行动')]),('三项设计原则，保持一致而不雷同','固定排版秩序，允许视觉主题和内容随页面职责变化。',[('事实优先','不将概念插画\n作为真实客户证据'),('语义优先','图形表达关系\n不为装饰创造因果'),('质量优先','先检查实际画面\n再完成最终交付')])]
for pg,(headline,sub,items) in enumerate(slides,2):
 s=slide(); xj=[-7,11,-2][pg-2];yj=[-5,9,2][pg-2]
 text(s,'title',[55+xj,38+yj,840,57],headline,30,True,margin=(rng.randint(0,5),rng.randint(0,7),0,0))
 text(s,'subtitle',[55-xj,113+yj/2,830,42],sub,17,False,MUTED,margin=(rng.randint(0,7),rng.randint(0,5),0,0))
 cells=layout_grid([55,194,850,223],1,3,19,0)
 for i,(label,body) in enumerate(items):
  a=cells[i].copy();a[0]+=rng.choice([-8,5,9]);a[1]+=rng.choice([-12,5,11]);a[2]+=rng.choice([-9,4,9]);a[3]+=rng.choice([-9,5,12]);text(s,f'panel-{i+1}',a,label+'\n'+body,24,True,NAVY,[GRAY,BLUE,'E6EDF6'][i],margin=(rng.randint(13,27),rng.randint(13,30),15,12))
 text(s,'footer',[55+xj/2,500+yj/3,300,24],'PRESENTATION DIRECTOR  /  视觉精度示例',10,False,MUTED,margin=(rng.randint(0,4),0,0,0))
source=out/'before.pptx';p.save(source)
ref=lambda page,name:{'page':page,'name':name}
ops=[];rchecks=[]
for name,box in [('title',[55,38,850,58]),('subtitle',[55,108,850,43]),('footer',[55,500,300,24])]:
 refs=[ref(i,name) for i in range(2,5)];ops.append({'kind':'place','label':name+'跨页固定槽位','items':refs,'rect_pt':box});ops.append({'kind':'text_layout','label':name+'统一段落/内边距','items':refs,'style':{'margins_pt':[0,0,0,0],'anchor':'t','align':'l','para_before_pt':0,'para_after_pt':0,'line_spacing_percent':100}});rchecks.append({'label':name+'跨页首行基线','metric':'baseline_y','items':refs,'tolerance_pt':.5})
for i in range(2,5):
 refs=[ref(i,f'panel-{k}') for k in range(1,4)];ops.append({'kind':'grid','label':f'P{i} 等宽等高等距','items':refs,'frame_pt':[55,194,850,223],'rows':1,'cols':3,'gap_x_pt':19});ops.append({'kind':'text_layout','label':f'P{i} 面板内边距与段落','items':refs,'style':{'margins_pt':[20,25,20,18],'anchor':'t','align':'l','para_before_pt':0,'para_after_pt':12,'line_spacing_percent':110}});rchecks.append({'label':f'P{i} 三栏标题基线','metric':'baseline_y','items':refs,'tolerance_pt':.5});rchecks.append({'label':f'P{i} 标题副标题页脚左线','metric':'origin_x','items':[ref(i,n) for n in ('title','subtitle','footer')],'tolerance_pt':.5})
spec={'protected_pages':[1],'tolerance_pt':.5,'operations':ops,'render_alignment':rchecks};wr(out/'spec.json',spec);plan=build_plan(source,spec);wr(out/'plan.json',plan);print(plan['status'],len(plan['changes']),plan['blocked']);wr(out/'geometry-before.json',audit(source,plan));wr(out/'apply.json',apply(source,plan,out/'after.pptx'))
