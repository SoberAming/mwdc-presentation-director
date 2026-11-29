#!/usr/bin/env python3
"""V1.4 palette extension on the same V1.3 canonical token object; no competing color algorithm."""
import argparse,json,math
from pathlib import Path
from tokens import build,oklch,tone,safe_fg,contrast,rgb
ROOT=Path(__file__).resolve().parent
RECIPES={r['id']:r for r in json.loads((ROOT/'expressive-palettes.json').read_text(encoding='utf8'))['recipes']}
MODES={'brand_calm':'稳健正文，单一重点','vivid_contrast':'对比强调，正文保持中性；避免等面积高饱和','premium_dark':'深底氛围，文字以高对比中性色为主','editorial_light':'纸面感，主次与留白驱动','data_high_contrast':'类别颜色只编码类别，数字比例必须准确；加直接标签或线型','launch_keynote':'大尺度视觉焦点，少字，不将每一页做成封面'}
def distance(a,b):
    def lab(h):L,C,H=oklch(h);return (L,C*math.cos(H),C*math.sin(H))
    return math.dist(lab(a),lab(b))
def build_v14(style,recipe,brand=None,accent=None,locked=False,support=None):
    r=RECIPES[recipe];seed=(brand or r['primary']).upper();L,C,H=oklch(seed)
    if locked and not brand:raise ValueError('locked requires explicit approved brand seed')
    if accent:acc=accent.upper()
    elif locked:acc=seed
    elif brand and C>=.025:
        # custom seed stays intact; derive a contrasting hue based on preset mode, not recolor the logo
        offset=math.pi if r['mode'] in ('vivid_contrast','launch_keynote','data_high_contrast') else math.pi*2/3
        acc=tone(.76 if r['mode'] in ('premium_dark','launch_keynote','vivid_contrast') else .65,.22 if r['mode'] in ('vivid_contrast','launch_keynote') else .13,H+offset)
    else:acc=r['accent']
    sup=(seed if locked else tone(.70,.14,H-math.pi*2/3) if brand and C>=.025 else r['support'])
    if support is not None:
        rgb(support)
        sup = support.upper()
        if locked and sup not in (seed, acc):
            raise ValueError('locked palette: reference support must match the approved brand or accent')
    d=build(style,seed,acc);d['palette_origin']='explicit supplied seed; confirm approval' if brand else 'proposed expressive recipe; not verified brand';colors={'primary':seed,'accent':acc,'support':sup};extended={}
    if locked:
        # No unrelated preset hue in background, text or surface. Exact brand accents remain unchanged.
        for mode,t in d['themes'].items():
            dark=mode=='dark';t['background']='#141414' if dark else '#FFFFFF';t['surface']='#292929' if dark else '#F1F1F1';t['text']='#F5F5F5' if dark else '#171717';t['muted']=safe_fg('#AAAAAA' if dark else '#666666',t['background']);t['text_on_surface']=safe_fg(t['text'],t['surface']);t['border']='#555555' if dark else '#D0D0D0';t['primary_text']=safe_fg(seed,t['background']);t['accent_text']=safe_fg(acc,t['background']);t['motif_highlight']=tone(.84 if dark else .62,min(C,.16),H)
        for pair in d['contrast_pairs']:
            t=d['themes'][pair['mode']];pair['ratio']=round(contrast(t[pair['fg']],t[pair['bg']]),4)
    for mode,t in d['themes'].items():
        # Separate graphic fills from readable type on both solid backgrounds and fills.
        ext={}
        for role,fill in colors.items():
            ext[role]={'fill':fill,'on_fill':safe_fg('#FFFFFF',fill),'text_on_background':safe_fg(fill,t['background'])}
        extended[mode]=ext
    warnings=[]
    for i,(a,x) in enumerate(colors.items()):
        for b,y in list(colors.items())[i+1:]:
            if distance(x,y)<.12:warnings.append(f'{a}/{b}: close OKLab colors; do not use color alone to distinguish categories')
    if locked:
        repeated = 'accent' if sup == acc and sup != seed else 'primary'
        warnings.append(f'Locked: only explicitly supplied brand and accent hues; support repeats {repeated}. Use labels, shapes and tone for distinction.')
    d['expression']={'version':'1.4','recipe_id':recipe,'mode':r['mode'],'name':r['name'],'brand_locked':locked,'roles':extended,'guidance':MODES[r['mode']],'warnings':warnings,'usage':'Background/neutral area usually dominates; saturated accents local by default. Cover exceptions require deliberate visual review. Categorical series must have direct labels/legend/markers. No colorblind-safety guarantee.'}
    if support is not None:
        d['expression']['reference_support'] = sup
    return d

def audit(d):
    rows=[]
    for mode,t in d['themes'].items():
        for role,s in d['expression']['roles'][mode].items():
            for a,b in [('on_fill','fill'),('text_on_background',None)]:
                bg=s[b] if b else t['background'];v=contrast(s[a],bg);rows.append({'theme':mode,'role':role,'pair':a,'ratio':round(v,4),'pass':v>=4.5})
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--style',default='enterprise-tech');p.add_argument('--recipe',choices=list(RECIPES),default='cobalt-orange');p.add_argument('--brand');p.add_argument('--accent');p.add_argument('--locked',action='store_true');p.add_argument('--out',type=Path,required=True)
    p.add_argument('--support',help='Exact reference support color (#RRGGBB); locked palettes only reuse approved brand/accent.')
    a=p.parse_args()
    try:
        d=build_v14(a.style,a.recipe,a.brand,a.accent,a.locked,a.support)
    except ValueError as error:
        p.error(str(error))
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8');print(a.out)
