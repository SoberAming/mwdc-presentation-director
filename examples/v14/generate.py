#!/usr/bin/env python3
"""Original V1.4 preview deck, editable typography and swatches; synthetic test logo only."""
import argparse, json, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
R=Path(__file__).resolve().parents[2]
for d in ('design-system','brand-engine','quality','scripts'):sys.path.insert(0,str(R/d))
from presentation_seed import blank_layout, new_presentation
from expressive import RECIPES,build_v14
from tokens import contrast,safe_fg
from typography import inventory,plan,set_run_font,apply_to_tokens
from typography_audit import audit as font_audit
from logo_layout import plan as logo_plan,add_logo,audit_pptx

def main(out):
    out.mkdir(parents=True,exist_ok=True);rows=inventory();fp=plan('enterprise-tech',{},rows)
    for role,r in fp['roles'].items():
        if any(f['status']!='installed_glyphs_checked' for f in r['fonts'].values()):raise RuntimeError('Install verified static CJK/Latin candidate fonts before running this demo: '+role)
    p=new_presentation();p.slide_width=Inches(13.333333);p.slide_height=Inches(7.5);manifest=[];texts={};decisions=[];blank=blank_layout(p)
    def col(v):return RGBColor.from_string(v.lstrip('#'))
    def slide(bg):
        s=p.slides.add_slide(blank);s.background.fill.solid();s.background.fill.fore_color.rgb=col(bg);return s
    def rect(s,x,y,w,h,c,line=None,shape=MSO_SHAPE.RECTANGLE):
        a=s.shapes.add_shape(shape,Inches(x),Inches(y),Inches(w),Inches(h));a.fill.solid();a.fill.fore_color.rgb=col(c);a.line.fill.background() if line is None else setattr(a.line.color,'rgb',col(line));return a
    def txt(s,x,y,w,h,t,role='body',size=None,fg='#17242F',align=PP_ALIGN.LEFT):
        rr=fp['roles'][role];C=rr['fonts']['cjk']['family'];L=rr['fonts']['latin']['family'];z=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));z.name=f'PDText-{len(manifest)+1}';tf=z.text_frame;tf.clear();tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0;tf.word_wrap=True;tf.vertical_anchor=MSO_ANCHOR.MIDDLE;para=tf.paragraphs[0];para.alignment=align;para.space_before=Pt(0);para.space_after=Pt(0);r=para.add_run();r.text=t;set_run_font(r,C,L,rr['weight']);r.font.size=Pt(size or rr['size_pt']);r.font.color.rgb=col(fg);manifest.append({'slide':len(p.slides),'shape':z.name,'cjk':C,'latin':L,'bold':rr['weight']>=600});texts[role]=texts.get(role,'')+' '+t;return z
    def header(s,title,kicker,fg='#17242F'):
        txt(s,.65,.36,11.9,.28,kicker,'label',12,fg);txt(s,.65,.78,12,0.65,title,'title',31,fg)
    def footer(s,page,bg='#FFFFFF'):
        fg=safe_fg('#758696',bg);txt(s,.65,7.03,10,.25,'PRESENTATION DIRECTOR  /  V1.4   ·   原创能力演示','footnote',10,fg);txt(s,12.1,7.03,.6,.25,f'{page:02d}','footnote',10,fg,PP_ALIGN.RIGHT)
    # Synthetic logotype: draw from simple native-like polygons, not a third-party logo. No font binary output.
    for name,ink in [('dark','#17314A'),('light','#F5F8FC')]:
        im=Image.new('RGBA',(1080,240),(0,0,0,0));d=ImageDraw.Draw(im);d.polygon([(50,170),(132,47),(208,47),(126,170)],fill=ink);d.polygon([(138,170),(219,47),(269,47),(188,170)],fill='#FF7A26');
        # Use known existing font from fc-list without embedding it into the deck.
        fpath=next((r['file'] for r in rows if 'Inter' in r['names'] and 'Bold'==r['style']),None)
        if fpath is None:raise RuntimeError('Demo requires installed static Inter Bold')
        f=ImageFont.truetype(fpath,105);d.text((300,50),'PD / LAB',font=f,fill=ink);im.crop(im.getchannel('A').getbbox()).save(out/f'logo-{name}.png')
    def logo(s,role,bg,anchor,occ,locked=True):
        req={'slide':len(p.slides),'logo_id':'demo','role':role,'background':bg,'anchor':anchor,'anchor_locked':locked,'occupied':[{'id':str(i),'box':b} for i,b in enumerate(occ)],'variants':[{'id':n,'path':str(out/f'logo-{n}.png'),'approved':True} for n in ('dark','light')]};q=logo_plan(req);assert q['selected'],q;add_logo(s,q);decisions.append(q);return q
    # 1. High contrast cover, composition anchored by one bold abstract form.
    dark='#101522';s=slide(dark);q=logo(s,'cover',dark,'top-left',[[.65,1.75,6.0,4.6],[7.35,.3,5.3,6.6]])
    for i,(x,y,w,h,c) in enumerate([(8.0,.8,3.1,5.6,'#244DFF'),(10.35,1.62,2.05,3.95,'#FF6A1A'),(7.45,2.8,1.3,1.3,'#C9F541')]):rect(s,x,y,w,h,c,shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    txt(s,.65,1.87,6.3,.34,'VISUAL SYSTEM  /  2026','label',15,'#B6C7FE');txt(s,.65,2.39,6.8,1.8,'品牌表达，\n不止一种颜色','hero',42,'#FFFFFF');txt(s,.68,4.58,6.15,.65,'字体角色 × 表现力配色 × Logo 光学排版','subtitle',18,'#D0D9EC');footer(s,1,dark)
    # 2/3. Each recipe is a distinct palette, not a recommendation to mix all of them.
    items=list(RECIPES.items())
    for j in range(2):
        s=slide('#F8FAFC');header(s,'从品牌稳健到鲜艳对比' if j==0 else '为不同页面任务分配色彩','COLOR EXPRESSIONS  /  '+str(j+1)+' OF 2')
        for i,(k,v) in enumerate(items[6*j:6*j+6]):
            x=.65+(i%2)*6.1;y=1.75+(i//2)*1.62;txt(s,x,y,5.75,.36,v['name'],'title',19);txt(s,x,y+.38,5.75,.25,v['mode'],'label',11,'#617281');
            d=build_v14('enterprise-tech',k);roles=d['expression']['roles']['light'];
            for a,(r,vv) in enumerate(roles.items()):
                c=vv['fill'];rect(s,x+a*1.92,y+.70,1.84,.58,c);txt(s,x+a*1.92+.05,y+.78,1.74,.36,c,'label',13,vv['on_fill'],PP_ALIGN.CENTER)
        footer(s,len(p.slides),'#F8FAFC')
    # 4. Editorial typography with a clear role scale. Native text; font family and weights in manifest.
    s=slide('#FFFFFF');header(s,'用字体建立信息层级，而不是只换字体','TYPE SYSTEM  /  07 ROLES');rect(s,.65,1.78,.08,4.5,'#244DFF');txt(s,.9,1.78,7.0,1.02,'让复杂信息，一眼看懂','hero',39);txt(s,.92,2.98,7,.65,'清晰的标题，稳定的正文','title',29);txt(s,.92,3.83,7,.60,'中文与 English 共享统一的视觉基线。','subtitle',20);txt(s,.92,4.58,7,.78,'正文 Body 通过字重、行距和留白传递专业度；核心文字始终保持可编辑。','body',18);txt(s,.92,5.63,6.8,.32,'LABEL / 图表标注  ·  14 PT','label',14,'#64748B');txt(s,8.55,2.05,3.85,.35,'数字表现 / NUMBERS','label',15,'#5D6C83');txt(s,8.48,2.62,4,1.5,'98.6%','number',62,'#244DFF');txt(s,8.55,4.35,3.8,.6,'示意数据 · 非实际业绩','body',15,'#56677D');footer(s,4)
    # 5/6. Same mark different role and background; native geometry demonstrates clearance.
    for dark_mode in (False,True):
        bg='#101522' if dark_mode else '#FFFFFF';fg='#FFFFFF' if dark_mode else '#17242F';secondary='#AABBD0' if dark_mode else '#5B6E82';s=slide(bg)
        # title and mark reserved in separate zones; plan the image based on original visible pixels.
        txt(s,.65,.42,8.4,.31,'LOGO SYSTEM / '+('DARK' if dark_mode else 'LIGHT'),'label',13,secondary);txt(s,.65,.94,8.6,.73,'反白标识与深色留白' if dark_mode else '正文 Logo 与标题的安全边界','title',30,fg)
        q=logo(s,'section' if dark_mode else 'body',bg,'top-right',[[.65,.3,8.6,1.42],[.65,2.15,12.1,4.4]])
        ss=q['selected'];x,y,w,h=ss['clear_box_in'];outline=rect(s,x,y,w,h,bg,'#FF7A26');outline.fill.background();outline.line.width=Pt(1.3)
        rect(s,.65,2.22,12.03,.035,'#758FA5');txt(s,.65,2.56,10.7,.72,'品牌标识使用原始比例，依据页面角色与背景选择。','subtitle',22,fg)
        for i,(a,b) in enumerate([('01','按可见边界定位'),('02','预留 Logo 保护区'),('03','锁定同类页面锚点')]):
            xx=.65+i*4.07;txt(s,xx,3.83,3.75,.78,a,'number',32,'#FF7A26' if dark_mode else '#244DFF');txt(s,xx,4.69,3.75,.8,b,'title',19,fg)
        txt(s,.65,6.20,11.6,.32,'橙色边框为安全区演示，正式 PPT 不显示辅助线。','label',13,secondary);footer(s,len(p.slides),bg)
    # Re-run selection using actual deck text, not just a generic sample. Retain chosen family or fail.
    actual=plan('enterprise-tech',texts,rows)
    for k,v in actual['roles'].items():
        for script,f in v['fonts'].items():
            if f['status']=='not_required':continue
            assert f.get('family')==fp['roles'][k]['fonts'][script].get('family'),(k,script,f)
    deck=out/'brand-expression-demo.pptx';p.save(deck);fa=font_audit(deck,manifest);la=audit_pptx(deck,decisions);assert fa['status']==la['status']=='PASS',(fa,la)
    for f,d in [('font-manifest.json',manifest),('font-plan.json',actual),('logo-plan.json',decisions),('audit.json',{'font':fa,'logo':la,'note':'Synthetic sample only. Exact installed font provenance and target host compatibility require user/operator confirmation.'})]: (out/f).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
    print(deck,fa,la)
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
