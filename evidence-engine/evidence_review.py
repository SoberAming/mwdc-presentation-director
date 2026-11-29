"""Trace selected evidence regions, provenance and declared reading order to actual PowerPoint objects."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from lxml import etree as ET
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'package-audit'))
from package_audit import nv,ns

def bounds(shape):
    return (shape.left,shape.top,shape.left+shape.width,shape.top+shape.height)

def paint(shape):
    el=shape._element
    if shape.shape_type in (MSO_SHAPE_TYPE.PICTURE,MSO_SHAPE_TYPE.GROUP,MSO_SHAPE_TYPE.CHART,MSO_SHAPE_TYPE.TABLE):
        return True
    if getattr(shape,'has_text_frame',False) and shape.text.strip():
        return True
    fills=el.xpath('./p:spPr/a:solidFill | ./p:spPr/a:gradFill | ./p:spPr/a:pattFill | ./p:spPr/a:blipFill')
    if fills:
        return bool(any(not fill.xpath('.//a:alpha') or any(int(alpha.get('val','100000'))>0 for alpha in fill.xpath('.//a:alpha')) for fill in fills))
    return False

def audit(deck,spec,client=None):
    ppt=Presentation(deck); result=[]; reviewed=[]
    deck_hash=sha256(Path(deck).read_bytes()).hexdigest()
    if client and client.get('sha256','').lower()!=deck_hash:
        raise ValueError('客户端读序记录的文件版本不同。')
    def add(p,obj,why):result.append({'page':p,'object':obj,'issue':why})
    for q in spec['pages']:
        num=q['page']; slide=ppt.slides[num-1]
        shapes=list(slide.shapes); by={}
        for shape in shapes:by.setdefault(shape.name,[]).append(shape)
        def get(name):
            if len(by.get(name,[]))!=1:
                add(num,name,'对象消失或名称重复');return None
            return by[name][0]
        def words(shape):
            return shape.text if shape is not None and shape.has_text_frame else ''
        title=get(q['title'])
        if title is None or not title.is_placeholder or title.placeholder_format.type not in (PP_PLACEHOLDER.TITLE,PP_PLACEHOLDER.CENTER_TITLE) or len(words(title).strip())==0:
            add(num,q['title'],'缺少可由演示软件识别的原生标题')
        order=q['order']
        if len(set(order))!=len(order):add(num,q['title'],'阅读顺序清单含重复项')
        for name in order:get(name)
        observed=[s.name for s in shapes if s.name in order]
        if observed!=order:add(num,q['title'],'文档对象顺序与阅读顺序不一致：'+' → '.join(observed))
        for claim in q.get('claims',[]):
            text=words(get(claim['object']))
            if not claim.get('text') or claim['text'] not in text:add(num,claim['object'],'结论文字与来源登记不一致')
            basis=words(get(claim['source_object']))
            for key in ('source','unit','date'):
                if not claim.get(key) or claim[key] not in basis:add(num,claim['source_object'],'缺少或不匹配 '+key)
            get(claim['figure'])
        for status in q.get('statuses',[]):
            if not status.get('text') or status['text'] not in words(get(status['object'])):
                add(num,status['object'],'状态没有可读的文字标记')
        for fig in q.get('pictures',[]):
            obj=get(fig['object'])
            if obj is None:continue
            if obj.shape_type!=MSO_SHAPE_TYPE.PICTURE:
                add(num,obj.name,'证据对象已不是图片');continue
            desc=nv(obj._element).get('descr','').strip()
            if not desc or desc==obj.name or (fig.get('alt_contains') and fig['alt_contains'] not in desc):
                add(num,obj.name,'缺少描述图片证据含义的替代文字')
            if sha256(obj.image.blob).hexdigest()!=fig.get('sha256'):
                add(num,obj.name,'原始证据图指纹不同，需重新确认坐标轴和出处')
            l,t,r,b=obj.crop_left,obj.crop_top,1-obj.crop_right,1-obj.crop_bottom
            transform=obj._element.xpath('./p:spPr/a:xfrm')[0]
            if (obj.rotation or transform.get('flipH','0') not in ('0','false') or transform.get('flipV','0') not in ('0','false') or r<=l or b<=t):
                add(num,obj.name,'变换后的证据图需要人工核对坐标轴');continue
            for zone in fig.get('protected_regions',[]):
                x,y,w,h=zone['box']
                if w<=0 or h<=0 or min(x,y)<0 or max(x+w,y+h)>1:
                    raise ValueError('受保护区域必须是原图上的归一化矩形。')
                label=zone['label']
                if x<l-.00001 or y<t-.00001 or x+w>r+.00001 or y+h>b+.00001:
                    add(num,obj.name,label+' 被裁掉');continue
                area=(obj.left+(x-l)*obj.width/(r-l),obj.top+(y-t)*obj.height/(b-t),
                      obj.left+(x+w-l)*obj.width/(r-l),obj.top+(y+h-t)*obj.height/(b-t))
                idx=next(i for i,s in enumerate(shapes) if s.shape_id==obj.shape_id)
                for overlay in shapes[idx+1:]:
                    a,b1,c,d=bounds(overlay)
                    if min(c,area[2])>max(a,area[0]) and min(d,area[3])>max(b1,area[1]) and paint(overlay):
                        add(num,overlay.name,f'位于 {obj.name} 的 {label} 前方，需核对遮挡')
        if client:
            observed=client.get('slides',{}).get(str(num),[])
            ordered=[x['name'] for x in sorted(observed,key=lambda x:x['z']) if x['name'] in order]
            if ordered!=order:add(num,q['title'],'目标软件实际对象叠放顺序不同')
        reviewed.append({'page':num,'expected_order':order,'document_order':[s.name for s in shapes if s.name in order]})
    return {'status':'review' if result else 'verified','client':client.get('client') if client else None,
            'basis':'native XML, declared picture regions and source text; target z-order when supplied; screen reader speech not tested',
            'issues':result,'pages':reviewed}

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('deck',type=Path);cli.add_argument('spec',type=Path);cli.add_argument('--client',type=Path)
    a=cli.parse_args()
    load=lambda p:json.loads(p.read_text('utf-8-sig'))
    out=audit(a.deck,load(a.spec),load(a.client) if a.client else None);print(json.dumps(out,ensure_ascii=False,indent=2))
    raise SystemExit(out['status']!='verified')
