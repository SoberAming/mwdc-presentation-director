#!/usr/bin/env python3
"""Offline illustration gallery: independent visual directions, not a single-brand customer deck.
Four programmatic hero assets, a native diagram with token adapter. All content synthetic."""
import sys,json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2]
for d in ('design-system','renderers','scripts','asset-engine','quality'):sys.path.insert(0,str(R/d))
from presentation_seed import blank_layout, new_presentation
from tokens import build,legacy_kit_theme
from visual_svg import write
from business_kit import draw
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR
from manifest_audit import audit
from pptx_audit import audit as pptx_audit
OUT=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parent/'output');OUT.mkdir(parents=True,exist_ok=True)
P=new_presentation();P.slide_width=Inches(13.3333);P.slide_height=Inches(7.5);font='Noto Sans CJK SC';manifest=[];edges=[]
def text(s,txt,x,y,w,h,sz,col,bold=False):
 a=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));tf=a.text_frame;tf.clear();tf.word_wrap=True;tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0;tf.vertical_anchor=MSO_ANCHOR.MIDDLE
 for i,l in enumerate(txt.split('\n')):
  p=tf.paragraphs[0] if not i else tf.add_paragraph();p.space_after=Pt(0);r=p.add_run();r.text=l;r.font.name=font;r.font.size=Pt(sz);r.font.bold=bold;r.font.color.rgb=RGBColor.from_string(col.lstrip('#'))
 return a
specs=[('enterprise-tech','dark','orbital','生成式搜索\n重塑品牌发现','以知识网络为视觉隐喻','高端科技 / 代码渲染'),('industrial','dark','layered','让复杂系统\n拥有清晰层次','以模块化结构表达技术底座','工业工程 / 代码渲染'),('premium-brand','dark','monolith','专业，源于\n长期的价值积累','以材质和尺度强化品牌主张','高端品牌 / 代码渲染'),('editorial','light','editorial','洞察之后\n才有真正的设计','以几何印刷语言构建视觉焦点','编辑杂志 / 代码渲染')]
for i,(style,mode,motif,title,sub,label) in enumerate(specs,1):
 d=build(style);theme=d['themes'][mode];(OUT/f'{style}.tokens.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8');svg=OUT/f'{style}.svg';png=OUT/f'{style}.png';write(d,svg,mode,motif,21,'right',png)
 s=P.slides.add_slide(blank_layout(P));s.shapes.add_picture(str(png),0,0,width=P.slide_width,height=P.slide_height)
 text(s,'PRESENTATION DIRECTOR   /   V1.3',.73,.62,5.8,.30,13,theme['muted'],True);text(s,title,.70,2.08,5.9,1.73,39,theme['text'],True);text(s,sub,.73,4.13,5.48,.49,19,theme['muted']);text(s,label,.73,6.67,5.8,.31,12,theme['accent_text'],True)
 manifest.append({'id':style,'path':png.name,'sha256':hashlib.sha256(png.read_bytes()).hexdigest(),'backend':'svg','role':'abstract_hero','slides':[i],'status':'approved','rights':{'license_id':'original-local-artwork','license_url':'','source_url':svg.name,'author':'Presentation Director original recipe','checked_at':'2026-11-25','reviewer':'PD local generation inspection','commercial_ok':True,'third_party_cleared':True,'redistribution_ok':True,'attribution_required':False,'attribution':'','modifications':['SVG to PNG, no external images'],'basis':'Original generated geometry; no third-party photography, logo or font embedded in asset'}})
# Same tech seed, light analytical slide with native editable shapes/labels and audited edges.
d=build('enterprise-tech');t=d['themes']['light'];s=P.slides.add_slide(blank_layout(P));s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string(t['background'][1:]);text(s,'同一设计变量，驱动可编辑业务图',.73,.59,11.8,.65,32,t['text'],True);text(s,'内容语义先行 · 品牌色用于区分层级 · 方向与端点可验证',.75,1.4,11.8,.42,17,t['muted']);
for e in draw(s,'mapping',(.70,2.0,11.95,4.8),{'headers':['诊断问题','策略选择','交付验证'],'rows':[['品牌事实不一致','统一可信资料','品牌事实表'],['采购意图未覆盖','补充选型知识','选型指南'],['来源证据不足','改善信源布局','引用核验清单']]},theme=legacy_kit_theme(d,font),prefix='v13-mapping'):e['slide']=5;edges.append(e)
text(s,'原创概念示例  /  非实际客户业绩',.75,7.07,11.5,.20,10,t['muted'])
file=OUT/'adaptive-visual-demo.pptx';P.save(file);m={'schema_version':'1.3','assets':manifest};(OUT/'asset-manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf8');(OUT/'edges.json').write_text(json.dumps({'edges':edges},ensure_ascii=False,indent=2),encoding='utf8');errors=audit(m,OUT);assert not errors,errors;report=pptx_audit(file,{'edges':edges});assert not report['errors'],report;(OUT/'structural.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(file,len(edges),'native directed lines')
