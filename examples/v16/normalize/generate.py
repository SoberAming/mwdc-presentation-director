#!/usr/bin/env python3
"""Original synthetic messy deck, then normalize it without rewriting original slide parts other than target text frames."""
import sys,json
from pathlib import Path
from pptx.util import Inches,Pt
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.dml.color import RGBColor
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R/'normalize-engine'));sys.path.insert(0,str(R/'scripts'));from normalize import make_plan,apply,wr
from presentation_seed import blank_layout, new_presentation
out=Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=True)
p=new_presentation();p.slide_width=Inches(13.333333);p.slide_height=Inches(7.5)
def tx(s,x,y,w,h,t,n,size,font,bold=False,color='18364F',alignment=PP_ALIGN.LEFT):
 z=s.shapes.add_textbox(*map(Inches,(x,y,w,h)));z.name=n;tf=z.text_frame;tf.clear();tf.word_wrap=True;tf.margin_left=tf.margin_right=Inches(.06);tf.margin_top=tf.margin_bottom=Inches(.04)
 for i,line in enumerate(t.split('\n')):
  pp=tf.paragraphs[0] if i==0 else tf.add_paragraph();pp.alignment=alignment;pp.space_after=Pt(7);r=pp.add_run();r.text=line;r.font.size=Pt(size);r.font.name=font;r.font.bold=bold;r.font.color.rgb=RGBColor.from_string(color)
 return z
def box(s,x,y,w,h,col):
 z=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,*map(Inches,(x,y,w,h)));z.fill.solid();z.fill.fore_color.rgb=RGBColor.from_string(col);z.line.fill.background();z.shadow.inherit=False;return z
s=p.slides.add_slide(blank_layout(p));s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string('10283D');tx(s,.85,2.3,11.5,1.2,'统一，而不雷同。','title',48,'Noto Sans CJK SC',True,'FFFFFF');tx(s,.88,3.7,10,1,'旧稿规范化 · 原内容与视觉关系保留','subtitle',23,'Noto Sans CJK SC',False,'ACD4E8')
for i,(title,body) in enumerate([('品牌表达，先建立一致性。','固定同类页面的标题基线。\n统一正文文字的字号与字体。\n保留原始图表及核心信息。'),('复杂信息，先理清层级。','不同职责使用不同版式。\n核心结论优先，辅助内容次之。\n检查与图形区域的安全距离。'),('工程交付，先核对真实结果。','保持原始文字和对象身份。\n保留特殊页面与既有图形。\n在真实渲染后检查是否溢出。')]):
 s=p.slides.add_slide(blank_layout(p));s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string('F2F6FA');
 a=[(.40,.32,9.0,.85,27,'Noto Serif CJK SC'),(1.20,.72,10,.95,36,'Noto Sans CJK SC'),(.95,.45,10,.78,24,'Noto Serif CJK SC')][i];tx(s,*a[:4],title,'title',a[4],a[5],True)
 b=[(.48,2.15,5.25,3.35,18,'Noto Serif CJK SC'),(1.12,2.55,4.85,3.45,25,'Noto Sans CJK SC'),(.85,1.75,5.50,3.55,16,'Noto Serif CJK SC')][i];tx(s,*b[:4],body,'body',b[4],b[5],False)
 for j,(label,col) in enumerate(zip(['内容','结构','交付'],['D6E5F1','A5C9E7','266BAD'])):
  box(s,7.28,2.00+j*1.05,4.95,.85,col);tx(s,7.48,2.10+j*1.05,4.55,.55,label,'diagram-label-'+str(j),20,'Noto Sans CJK SC',True,'FFFFFF' if j==2 else '18364F',PP_ALIGN.CENTER)
 tx(s,.70,7.04,3,.25,'ILLUSTRATIVE EXAMPLE','footer',10,'Inter',False,'55718B')
source=out/'before.pptx';p.save(source)
spec={'protect_first':True,'font_policy_acknowledged':True,'groups':{'2':'standard','3':'standard','4':'standard'},'roles':{'standard':{'title':{'rect_in':[.70,.53,11.9,.90],'size_pt':32,'cjk':'Noto Sans CJK SC','latin':'Inter','align':'l','anchor':'ctr','bold':True},'body':{'rect_in':[.72,2.05,5.85,3.50],'size_pt':21,'cjk':'Noto Sans CJK SC','latin':'Inter','align':'l','anchor':'t'}}}}
wr(out/'spec.json',spec);plan=make_plan(source,spec);wr(out/'plan.json',plan);r=apply(source,plan,out/'after.pptx');wr(out/'audit.json',r);assert r['changes']==6,r;print(r)
