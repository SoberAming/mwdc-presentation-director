"""Read actual PDF glyph families, baselines and wraps inside named native PPTX boxes."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import sys
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'quality'))
from deck_parts import NS, presentation

def normalized(text):
    return ''.join(unicodedata.normalize('NFKC', text).split())

def source_boxes(deck, page, roles):
    with ZipFile(deck) as z:
        slides,(cx,cy)=presentation(z)
        if not 1<=page<=len(slides):raise ValueError('page outside deck')
        root=ET.fromstring(z.read(slides[page-1]))
    by_name={}
    for shape in root.findall('p:cSld/p:spTree/p:sp',NS):
        prop=shape.find('p:nvSpPr/p:cNvPr',NS)
        name=prop.get('name')
        if name not in roles:continue
        if name in by_name:raise ValueError('duplicate shape name: '+name)
        xfrm=shape.find('p:spPr/a:xfrm',NS)
        if xfrm is None or xfrm.get('rot') not in (None,'0'):
            raise ValueError('direct unrotated text boxes are required: '+name)
        o=xfrm.find('a:off',NS); size=xfrm.find('a:ext',NS)
        x=int(o.get('x'))/cx;y=int(o.get('y'))/cy
        w=int(size.get('cx'))/cx;h=int(size.get('cy'))/cy

        paras=shape.findall('p:txBody/a:p',NS)
        txt='\n'.join(''.join(t.text or '' for t in p.findall('.//a:t',NS)) for p in paras)
        by_name[name]={'text':txt,'role':roles[name],'rect':[x,y,x+w,y+h]}
    if set(by_name)!=set(roles):raise ValueError('missing text boxes: '+str(set(roles)-set(by_name)))
    return by_name

def observe(pdf_page, source):
    chars=[c for c in pdf_page.chars if normalized(c['text'])]
    text=normalized(source['text'])
    x,y,r,b=source['rect']; W,H=pdf_page.width,pdf_page.height
    # Match in extraction order, then disambiguate repeated strings by their known layout.
    occurrences=[]
    for index,c in enumerate(chars):
        if not text.startswith(normalized(c['text'])): continue
        seq=''; end=index
        while end<len(chars) and len(seq)<len(text):
            seq+=normalized(chars[end]['text']);end+=1
        if seq==text and text:
            start=(c['x0']/W,c['top']/H)
            if x-.025<=start[0]<=r and y-.03<=start[1]<=b:
                occurrences.append(chars[index:end])
    if len(occurrences)!=1:
        return {'status':'unverified','reason':'rendered text absent, has missing glyphs, or matches more than once',
                'expected':source['text'],'matches':len(occurrences)}
    selected=occurrences[0];fontnames={};lines=[]
    for c in selected:
        name=re.sub(r'^[A-Z]{6}\+','',c.get('fontname','unknown'))
        fontnames[name]=fontnames.get(name,0)+1
        matrix=c.get('matrix')
        baseline=(H-matrix[5])/H if matrix else c['bottom']/H
        if not lines or abs(baseline-lines[-1]['v'])>.006:
            lines.append({'v':baseline,'text':''})
        lines[-1]['text']+=c['text']
    bounds=[min(c['x0'] for c in selected)/W,min(c['top'] for c in selected)/H,
            max(c['x1'] for c in selected)/W,max(c['bottom'] for c in selected)/H]
    over=[max(0,x-bounds[0])*W,max(0,y-bounds[1])*H,max(0,bounds[2]-r)*W,max(0,bounds[3]-b)*H]
    return {'status':'fits' if max(over)<=1.5 else 'outside','actual_fonts':fontnames,
            'lines':[row['text'] for row in lines],'baselines_fraction':[round(row['v'],5) for row in lines],
            'bounds_fraction':[round(n,5) for n in bounds],'overflow_pdf_pt':[round(n,2) for n in over]}

def audit(deck, plan, records):
    import pdfplumber
    boxes=source_boxes(deck,plan['page'],plan['roles']);out={}
    for name,pdf,num in records:
        with pdfplumber.open(pdf) as doc:
            pg=doc.pages[num-1]
            rows={key:observe(pg,box) for key,box in boxes.items()}
        out[name]={'pdf_sha256':hashlib.sha256(Path(pdf).read_bytes()).hexdigest(),'boxes':rows}
    envs=list(out)
    comp=[]
    for other in envs[1:]:
        for k in boxes:
            a=out[envs[0]]['boxes'][k];b=out[other]['boxes'][k]
            if 'lines' not in a or 'lines' not in b:continue
            comp.append({'vs':other,'box':k,'line_count_change':len(b['lines'])-len(a['lines']),
                         'baseline_shift_fraction':round(b['baselines_fraction'][0]-a['baselines_fraction'][0],5),
                         'font_changed':set(a['actual_fonts'])!=set(b['actual_fonts'])})
    return {'deck_sha256':hashlib.sha256(Path(deck).read_bytes()).hexdigest(),'page':plan['page'],'environments':out,'comparison':comp}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('deck',type=Path);p.add_argument('plan',type=Path)
    p.add_argument('--pdf',action='append',nargs=3,required=True,metavar=('ENV','FILE','PAGE'));p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();data=audit(a.deck,json.loads(a.plan.read_text('utf-8-sig')),[(n,path,int(i)) for n,path,i in a.pdf])
    a.out.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
    return int(any(x['status']!='fits' for e in data['environments'].values() for x in e['boxes'].values()))
if __name__=='__main__':raise SystemExit(main())
