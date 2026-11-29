#!/usr/bin/env python3
"""Build local palettes using sRGB, Oklab and relative-luminance contrast."""
import argparse, json, math, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent

# Published Oklab conversion coefficients for direct linear sRGB, retained at
# their original precision so existing decks keep the same palette values.
SRGB_TO_CONE = (
    (0.4122214708, 0.5363325363, 0.0514459929),
    (0.2119034982, 0.6806995451, 0.1073969566),
    (0.0883024619, 0.2817188376, 0.6299787005),
)
ROOT_CONE_TO_OKLAB = (
    (0.2104542553, 0.7936177850, -0.0040720468),
    (1.9779984951, -2.4285922050, 0.4505937099),
    (0.0259040371, 0.7827717662, -0.8086757660),
)
OKLAB_TO_ROOT_CONE = (
    (1.0, 0.3963377774, 0.2158037573),
    (1.0, -0.1055613458, -0.0638541728),
    (1.0, -0.0894841775, -1.2914855480),
)
CONE_TO_SRGB = (
    (4.0767416621, -3.3077115913, 0.2309699292),
    (-1.2684380046, 2.6097574011, -0.3413193965),
    (-0.0041960863, -0.7034186147, 1.7076147010),
)


def _transform(matrix, coordinates):
    x, y, z = coordinates
    return tuple(u * x + v * y + w * z for u, v, w in matrix)


def rgb(h):
    if not isinstance(h,str) or not re.fullmatch(r'#[0-9A-Fa-f]{6}',h): raise ValueError('expected #RRGGBB')
    return tuple(int(h[i:i+2],16)/255 for i in (1,3,5))
def linear(v): return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def gamma(v): return 12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055
def hx(v): return '#'+''.join(f'{round(max(0,min(1,x))*255):02X}' for x in v)
def lum(h): return sum(x*y for x,y in zip(map(linear,rgb(h)),(.2126,.7152,.0722)))
def contrast(a,b):
    x,y=sorted((lum(a),lum(b)));return (y+.05)/(x+.05)
def oklch(h):
    cone = _transform(SRGB_TO_CONE, map(linear, rgb(h)))
    lightness, a, b = _transform(ROOT_CONE_TO_OKLAB, (channel ** (1 / 3) for channel in cone))
    return lightness, math.hypot(a, b), math.atan2(b, a)


def raw(L, C, H):
    lab = (L, C * math.cos(H), C * math.sin(H))
    root_cone = _transform(OKLAB_TO_ROOT_CONE, lab)
    return _transform(CONE_TO_SRGB, (channel ** 3 for channel in root_cone))


def tone(L,C,H):
    L=max(.001,min(.999,L));lo=0;hi=max(0,C)
    if all(-1e-8<=x<=1+1e-8 for x in raw(L,hi,H)): lo=hi
    else:
        for _ in range(24):
            mid=(lo+hi)/2
            if all(-1e-8<=x<=1+1e-8 for x in raw(L,mid,H)):lo=mid
            else:hi=mid
    return hx(gamma(x) for x in raw(L,lo,H))
def safe_fg(preferred,bg,target=4.5):
    if contrast(preferred,bg)>=target:return preferred.upper()
    L,C,H=oklch(preferred)
    candidates=[tone(i/100,C,H) for i in range(1,100)] + ['#000000','#FFFFFF']
    ok=[x for x in candidates if contrast(x,bg)>=target]
    if not ok: raise ValueError(f'contrast {target} impossible on {bg}')
    return min(ok,key=lambda x:abs(oklch(x)[0]-L))
def build(style,seed=None,accent=None,fonts=None):
    library=json.loads((ROOT/'style-library.json').read_text(encoding='utf8'))['styles'];s=next((v for v in library if v['id']==style),None)
    if not s:raise ValueError('unknown style '+style)
    explicit_seed=seed is not None;seed=(seed or s['seed']).upper();accent=(accent or s['accent']).upper();L,C,H=oklch(seed);rgb(accent)
    # Preserve exact seed separately, not a promise that it is an accessible foreground.
    ramp=[tone(x,C*min(1,.4+2*min(x,1-x)),H) for x in (.98,.94,.88,.80,.70,.60,.50,.42,.34,.26,.18,.11)]
    themes={};pairs=[]
    for mode,bg in [('light',s['light']),('dark',s['dark'])]:
        is_dark=mode=='dark';surface=tone(.28 if is_dark else .95,min(C,.045),H); text=safe_fg('#EAF3F8' if is_dark else '#17242F',bg); muted=safe_fg('#A1B4C3' if is_dark else '#596C79',bg)
        d={'background':bg,'surface':surface,'text':text,'muted':muted,'text_on_surface':safe_fg(text,surface),'primary':seed,'primary_text':safe_fg(seed,bg),'on_primary':safe_fg('#FFFFFF',seed),'accent':accent,'accent_text':safe_fg(accent,bg),'on_accent':safe_fg('#FFFFFF',accent),'border':tone(.40 if is_dark else .82,min(C,.045),H),'motif_highlight':tone(.84 if is_dark else .62,min(C,.16),H)}
        themes[mode]=d
        for fg,b in [('text','background'),('muted','background'),('text_on_surface','surface'),('primary_text','background'),('on_primary','primary'),('accent_text','background'),('on_accent','accent')]: pairs.append({'mode':mode,'fg':fg,'bg':b,'minimum':4.5,'ratio':round(contrast(d[fg],d[b]),4)})
    tokens = {'schema_version':'1.3','style_id':style,'style_name':s['name'],'brand_seed':seed,'accent_seed':accent,'palette_origin':'user seed' if explicit_seed else 'preset seed; not a verified brand color','ramp':ramp,'themes':themes,'typography':{'font_candidates':fonts or ['Microsoft YaHei','Noto Sans CJK SC','Arial'],'hero_pt':46,'title_pt':32,'body_pt':20,'label_pt':15,'footnote_pt':11,'status':'verify installed fonts'},'layout':{'ratio':'16:9',**json.loads((ROOT/'content-margins.json').read_text(encoding='utf8')),'columns':12,'safe_left_fraction':.46},'motif':s['motif'],'contrast_pairs':pairs,'limits':['Solid sRGB pair checks only; inspect actual text on images, transparency and projection.','The generated ramp uses an OKLCH tone heuristic.','Preserve approved brand background/typography/masters manually; regenerate checks after overrides.']}
    if 'direction' in s:
        tokens['visual_direction'] = s['direction']
    return tokens

def legacy_kit_theme(d,font='Noto Sans CJK SC'):
    """Adapt the light diagram kit's fixed white labels to approved seed safely.
    Use on a light analytical page; the old kit is not a dark-mode renderer."""
    t=d['themes']['light'];r=d['ramp'];base={'ink':safe_fg(t['text'], '#FFFFFF'),'blue':safe_fg(t['primary'],'#FFFFFF'),'deep':safe_fg(r[8],'#FFFFFF'),'mid':r[4],'pale':r[1],'mist':r[0],'line':t['border'],'white':'#FFFFFF','muted':safe_fg(t['muted'],'#FFFFFF'),'font':font}
    # Existing Kit uses white both as a fill and as foreground. Make blue and deep dark enough for it.
    for k in ('ink','muted'):
        for bg in (base['pale'],base['mist']):base[k]=safe_fg(base[k],bg)
    return {k:v if k=='font' else v.lstrip('#') for k,v in base.items()}
def logo_swatches(path):
    from PIL import Image
    im=Image.open(path).convert('RGBA');im.thumbnail((300,300));colors={}
    for r,g,b,a in im.getdata():
        if a<230 or max(r,g,b)-min(r,g,b)<25:continue
        c=tuple(round(x/16)*16 if x<248 else 255 for x in (r,g,b));colors[c]=colors.get(c,0)+1
    return [{'hex':hx(v/255 for v in c),'pixels':n} for c,n in sorted(colors.items(),key=lambda p:-p[1])[:8]]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--style',default='enterprise-tech');p.add_argument('--brand');p.add_argument('--accent');p.add_argument('--logo',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();d=build(a.style,a.brand,a.accent)
    if a.logo:d['logo_color_candidates']=logo_swatches(a.logo);d['logo_note']='Candidates only. Agent/user must confirm the brand seed explicitly.'
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8');print(a.out)
