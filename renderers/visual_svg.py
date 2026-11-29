#!/usr/bin/env python3
"""Original text-free offline visual recipes. Produce SVG and optionally PNG; no network.
These are 2.5D/decorative motifs, not photorealistic images or semantic diagrams."""
import argparse,json,math,random,re
from pathlib import Path

COLORS={'background','surface','primary','accent','motif_highlight','border'}
def svg(tokens,mode='dark',motif=None,seed=21,side='right'):
    c=tokens['themes'][mode];b,s,p,a,h,edge=(c[k] for k in ['background','surface','primary','accent','motif_highlight','border'])
    if any(not re.fullmatch(r'#[0-9a-fA-F]{6}',c[k]) for k in COLORS):raise ValueError('invalid color')
    motif=motif or tokens['motif'];rng=random.Random(seed);w,hg=1920,1080
    # Entire visual subject is on right; left remains a quiet title region.
    items=[];append=items.append
    defs=f'''<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{b}"/><stop offset="1" stop-color="{s}"/></linearGradient>
    <linearGradient id="facet" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{h}" stop-opacity=".9"/><stop offset=".48" stop-color="{p}" stop-opacity=".7"/><stop offset="1" stop-color="{b}" stop-opacity=".85"/></linearGradient>
    <linearGradient id="metal" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{h}"/><stop offset=".13" stop-color="{p}"/><stop offset=".75" stop-color="{s}"/><stop offset="1" stop-color="{b}"/></linearGradient>
    <radialGradient id="glow"><stop stop-color="{p}" stop-opacity=".37"/><stop offset="1" stop-color="{p}" stop-opacity="0"/></radialGradient>
    <linearGradient id="quiet"><stop stop-color="{b}"/><stop offset=".7" stop-color="{b}" stop-opacity=".99"/><stop offset="1" stop-color="{b}" stop-opacity="0"/></linearGradient>
    <radialGradient id="orb" cx=".34" cy=".25" r=".83"><stop stop-color="{h}" stop-opacity=".9"/><stop offset=".34" stop-color="{p}" stop-opacity=".68"/><stop offset=".83" stop-color="{s}" stop-opacity=".92"/><stop offset="1" stop-color="{p}" stop-opacity=".9"/></radialGradient>
    <clipPath id="orbClip"><circle cx="1350" cy="480" r="258"/></clipPath></defs>'''
    append('<rect width="1920" height="1080" fill="url(#bg)"/>')
    if motif=='orbital':
        append('<ellipse cx="1370" cy="580" rx="670" ry="550" fill="url(#glow)"/>')
        for i in range(6):
            append(f'<ellipse cx="1350" cy="829" rx="{110+i*83}" ry="{27+i*22}" fill="none" stroke="{h}" stroke-opacity="{.52-i*.065}" stroke-width="{2 if i<2 else 1}"/>')
        for i in range(12):
            yy=770+i*19;append(f'<path d="M1010 {yy} L1860 {yy}" stroke="{edge}" stroke-opacity=".23"/>')
        append(f'<ellipse cx="1350" cy="802" rx="270" ry="66" fill="{p}" opacity=".15"/>')
        append(f'<circle cx="1350" cy="480" r="258" fill="url(#orb)" stroke="{h}" stroke-width="3"/>')
        append('<g clip-path="url(#orbClip)">')
        for i in range(-4,5):
            append(f'<ellipse cx="1350" cy="480" rx="{55+abs(i)*50}" ry="258" transform="rotate({i*16} 1350 480)" fill="none" stroke="{h}" stroke-opacity=".42" stroke-width="1.4"/>')
        for i in range(-4,5):
            append(f'<ellipse cx="1350" cy="{480+i*56}" rx="{max(20,258*math.sqrt(max(0,1-(i*56/258)**2))):.2f}" ry="{28+abs(i)*5}" fill="none" stroke="{h}" stroke-opacity=".31" stroke-width="1.2"/>')
        for i in range(75):
            x=rng.uniform(1090,1610);y=rng.uniform(220,740)
            if (x-1350)**2+(y-480)**2<245**2:append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rng.uniform(1,3.8):.1f}" fill="{h}" opacity="{rng.uniform(.23,.85):.2f}"/>')
        append(f'<path d="M1108 660 Q1290 500 1430 250 M1185 720 Q1360 520 1580 350 M1260 750 Q1430 570 1620 540" fill="none" stroke="{h}" stroke-opacity=".48" stroke-width="18"/>');append('</g>')
        for ang,rx,ry in [(-27,440,160),(21,410,151),(-7,498,120)]:append(f'<ellipse cx="1350" cy="480" rx="{rx}" ry="{ry}" transform="rotate({ang} 1350 480)" fill="none" stroke="{h}" stroke-opacity=".57" stroke-width="2"/>')
        for x,y in [(965,600),(1707,260),(1673,676),(1290,337),(1750,550)]:append(f'<circle cx="{x}" cy="{y}" r="8" fill="{h}"/><circle cx="{x}" cy="{y}" r="21" fill="none" stroke="{h}" stroke-opacity=".35"/>')
    elif motif=='layered':
        append('<ellipse cx="1360" cy="650" rx="700" ry="520" fill="url(#glow)"/>')
        for i in range(7):
            append(f'<path d="M{950+i*115} 960 L{1250+i*115} 450 M870 {700+i*45} L1910 {700+i*45}" fill="none" stroke="{edge}" stroke-opacity=".27" stroke-width="1"/>')
        for i in range(4):
            y=777-i*155;x=1110+i*48;ww=580-i*90;depth=185-i*22
            top=f'{x},{y} {x+ww},{y-94} {x+ww+145},{y+depth-94} {x+145},{y+depth}'
            append(f'<polygon points="{x+145},{y+depth} {x+ww+145},{y+depth-94} {x+ww+145},{y+depth-62} {x+145},{y+depth+32}" fill="url(#metal)" stroke="{h}" stroke-opacity=".4"/>')
            append(f'<polygon points="{x},{y} {x+145},{y+depth} {x+145},{y+depth+32} {x},{y+32}" fill="{s}" stroke="{h}" stroke-opacity=".45"/>')
            append(f'<polygon points="{top}" fill="url(#facet)" stroke="{h}" stroke-width="2"/>')
            for j in range(1,5):
                t=j/5;append(f'<path d="M{x+ww*t:.2f} {y-94*t:.2f} l145 {depth}" stroke="{h}" stroke-opacity=".24"/>')
            append(f'<circle cx="{x+ww+145}" cy="{y+depth-94}" r="5" fill="{a}"/>')
        append(f'<path d="M1110 777 V207 M1815 864 V294" stroke="{h}" stroke-opacity=".25" stroke-dasharray="6 10"/>')
    elif motif=='monolith':
        append('<ellipse cx="1460" cy="660" rx="500" ry="460" fill="url(#glow)"/>')
        for i in range(16):
            x=1180+i*42;append(f'<path d="M{x} 875 L{x+220} 1010" stroke="{edge}" stroke-opacity=".18"/>')
        append(f'<ellipse cx="1435" cy="867" rx="340" ry="67" fill="{b}" opacity=".55"/>')
        append(f'<path d="M1200 237 L1395 379 L1395 880 L1200 740 Z" fill="url(#facet)" stroke="{h}" stroke-width="2"/>')
        append(f'<path d="M1395 379 L1655 279 L1655 780 L1395 880 Z" fill="{s}" stroke="{h}" stroke-opacity=".65" stroke-width="2"/>')
        append(f'<path d="M1200 237 L1460 137 L1655 279 L1395 379 Z" fill="url(#metal)" stroke="{h}" stroke-width="2"/>')
        append(f'<path d="M1200 740 L1395 880 L1655 780" fill="none" stroke="{edge}"/>')
        for i in range(9):append(f'<path d="M{1215+i*20} {251+i*14.5} V{751+i*14.5}" stroke="{h}" stroke-opacity=".18"/>')
        append(f'<path d="M1395 379 L1395 880 L1655 780" fill="none" stroke="{a}" stroke-width="3"/>')
    elif motif=='editorial':
        # Graphic print-inspired focal field with restrained geometry, no fake data.
        append(f'<rect x="1030" y="130" width="760" height="820" fill="{s}" stroke="{edge}" stroke-width="2"/>')
        append(f'<path d="M1110 900 L1110 180 L1760 180 L1760 900 Z" fill="none" stroke="{edge}"/>')
        append(f'<circle cx="1440" cy="495" r="300" fill="{p}"/>')
        append(f'<path d="M1140 495 A300 300 0 0 0 1740 495 L1440 495 Z" fill="{b}" opacity=".75"/>')
        append(f'<circle cx="1440" cy="495" r="220" fill="{s}" stroke="{edge}"/>')
        append(f'<path d="M1245 735 L1640 260 L1745 347 L1350 822 Z" fill="{a}" opacity=".8"/>')
        for i in range(14):append(f'<path d="M{1122+i*47} 900 L{1122+i*47} 940" stroke="{edge}" stroke-opacity=".7"/>')
        append(f'<rect x="1680" y="810" width="70" height="70" fill="{h}"/>')
    else:raise ValueError('unknown motif')
    # Quiet cover region: opaque left, no semantic objects hidden under it.
    append('<rect width="1050" height="1080" fill="url(#quiet)"/>')
    body=''.join(items)
    if side=='left':body='<g transform="translate(1920 0) scale(-1 1)">'+body+'</g>'
    elif side!='right':raise ValueError('side must be left or right')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">{defs}{body}</svg>'

def write(tokens,out,mode='dark',motif=None,seed=21,side='right',png=None):
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(svg(tokens,mode,motif,seed,side),encoding='utf8')
    if png:
        import cairosvg
        png=Path(png);png.parent.mkdir(parents=True,exist_ok=True);cairosvg.svg2png(url=str(out),write_to=str(png),output_width=1920,output_height=1080,unsafe=False)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--tokens',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--png',type=Path);p.add_argument('--mode',choices=['light','dark'],default='dark');p.add_argument('--motif',choices=['orbital','layered','monolith','editorial']);p.add_argument('--side',choices=['left','right'],default='right');p.add_argument('--seed',type=int,default=21);a=p.parse_args();write(json.loads(a.tokens.read_text(encoding='utf8')),a.out,a.mode,a.motif,a.seed,a.side,a.png);print(a.out)
