#!/usr/bin/env python3
"""Render a small set of original, token-matched icons as static SVG."""
import argparse
import hashlib
import unicodedata
import json
from pathlib import Path
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "design-system"))
from tokens import contrast

# One 24-unit grid, shared stroke system, original illustrative geometry.
GLYPHS = {
    "image": ("object", "图像或参考照片", (
        '<rect x="3.1" y="4.8" width="17.8" height="14.4" rx="2.1"/>',
        '<circle cx="8.2" cy="9.2" r="1.1"/><path d="m4.2 17 4.4-4.3 2.3 2.2 4.2-5 4.7 6.4"/>',
    )),
    "edit": ("action", "撰写或编辑内容", (
        '<path d="M12.4 5.1H5.5a1.4 1.4 0 0 0-1.4 1.4v12a1.4 1.4 0 0 0 1.4 1.4h12a1.4 1.4 0 0 0 1.4-1.4v-6.8"/>',
        '<path d="m10.2 14.2.6-3.2 7.1-7.1 2.5 2.5-7.1 7.1-3.1.7Zm5.9-8.5 2.5 2.5"/>',
    )),
    "booking": ("action", "预约", (
        '<path d="M13.4 19.3H4.4V5.8h14.2v4.7M4.8 9.2h13.4M7.9 3.5v4.1m7.1-4.1v4.1"/>',
        '<circle cx="16.6" cy="16.4" r="4.2"/><path d="M16.6 13.9v2.9l1.9.9"/>',
    )),
    "inspect": ("action", "质检", (
        '<circle cx="10.8" cy="10.2" r="6.1"/><path d="m15.1 14.9 5.1 5.1M7.4 10.9l2.1 1.8 4.1-4.6"/>',
    )),
    "dispatch": ("action", "发货", (
        '<path d="M4.2 4.8h13.4v7.1M4.2 4.8v12.4h6.5M8.6 5v4.2h4.2V5"/>',
        '<path d="M10.4 16.4h10.2m-3.6-3.8 3.8 3.8-3.8 3.8"/>',
    )),
    "package": ("object", "商品或包裹", (
        '<path d="M3.6 7.5 12 3.4l8.4 4.1v9.1L12 20.8l-8.4-4.2z"/>',
        '<path d="m3.6 7.5 8.4 4.2 8.4-4.2M12 11.7v9.1m-4-15.4 8.1 4.2V13"/>',
    )),
    "people": ("object", "人群或团队", (
        '<circle cx="9.1" cy="8.2" r="3"/>',
        '<path d="M2.9 19.6v-1.2c0-2.5 2.5-4.6 5.5-4.6h1.4c3 0 5.5 2.1 5.5 4.6v1.2"/>',
        '<path d="M15.4 5.8c2.3-.3 4 1.5 4 3.4 0 1.7-1.1 2.9-2.5 3.2m.7 2.1c2 .5 3.5 2.1 3.5 3.9v1.2"/>',
    )),
    "calendar": ("object", "日期或日程", (
        '<path d="M4.5 5.6h15a1.6 1.6 0 0 1 1.6 1.6v11.7a1.6 1.6 0 0 1-1.6 1.6h-15a1.6 1.6 0 0 1-1.6-1.6V7.2a1.6 1.6 0 0 1 1.6-1.6Z"/>',
        '<path d="M3.3 10.5h17.4M7.7 3.5v4.2m8.6-4.2v4.2M7.3 14.1h2m5.4 0h2m-9.4 3.1h2"/>',
    )),
    "location": ("object", "位置或到访", (
        '<path d="M12 20.6c-2.9-3.3-6.3-6.9-6.3-10.1a6.3 6.3 0 0 1 12.6 0c0 3.2-3.4 6.8-6.3 10.1Z"/>',
        '<path d="M12 8.2v4.6m-2.3-2.3h4.6"/>',
    )),
    "document": ("object", "材料或文件", (
        '<path d="M6.3 3.6h7.3l4.6 4.6v10.6a1.6 1.6 0 0 1-1.6 1.6H6.3a1.6 1.6 0 0 1-1.6-1.6V5.2a1.6 1.6 0 0 1 1.6-1.6Z"/>',
        '<path d="M13.2 3.9v4.8H18M8.2 12.2h6.6m-6.6 3.5h4.4"/>',
    )),
    "cart": ("object", "购物车或选购", (
        '<path d="M3.1 5.2h2.5l2.6 9.1h10.4l2.3-7.2H6.2m2 7.2-1 2.2h11.4"/>',
        '<circle cx="9.1" cy="19.5" r="1.25"/>',
        '<circle cx="17.5" cy="19.5" r="1.25"/>',
    )),
    "play": ("action", "播放或观看", (
        '<rect x="3.2" y="5.4" width="17.6" height="13.2" rx="2.6"/>',
        '<path d="m9.7 8.7 5.7 3.3-5.7 3.3z"/>',
    )),
    "next": ("action", "下一步或前往", (
        '<path d="M4.1 12h15.8m-6.5-6.5 6.5 6.5-6.5 6.5"/>',
    )),
    "check": ("status", "完成或满足条件", (
        '<path d="m5 12.8 4.3 4.5L19 7.3"/>',
    )),
    "warning": ("status", "提醒或风险", (
        '<path d="M10.5 4.8a1.7 1.7 0 0 1 3 0l7 12.4a1.7 1.7 0 0 1-1.5 2.5H5a1.7 1.7 0 0 1-1.5-2.5z"/>',
        '<path d="M12 9.3v4.6m0 2.8v.1"/>',
    )),
    "info": ("status", "说明或补充信息", (
        '<circle cx="12" cy="12" r="8.3"/>',
        '<path d="M12 11.2v5.1m0-8.6v.1"/>',
    )),
}
BACKGROUND_KEYS = ("background", "surface", "primary", "accent")
ROLE_KEYS = {"object": "text", "action": "primary_text", "status": "accent_text"}
BASE_KEYS = {
    "background": "text", "surface": "text_on_surface",
    "primary": "on_primary", "accent": "on_accent",
}


def ink_for_role(theme, role, background_key):
    """Use approved theme colors and require 4.5:1 against the named solid background."""
    base = theme[background_key]
    # A dark/light brand block needs its dedicated on-color. On neutral surfaces,
    # prefer the role color before falling back to the theme's approved foreground.
    keys = (BASE_KEYS[background_key],)
    if background_key in ("background", "surface") and role != "object":
        keys = (ROLE_KEYS[role], *keys)
    for key in (*dict.fromkeys(keys), "text"):
        if key not in theme:
            continue
        foreground = theme[key]
        if contrast(foreground, base) >= 4.5:
            return foreground.upper()
    raise ValueError("No approved icon foreground reaches 4.5:1 on the selected token background")


def render_icon(tokens, glyph, *, mode="light", background_key="background"):
    if not isinstance(tokens, dict):
        raise ValueError("tokens must be an object")
    role, label, geometry = GLYPHS[glyph]
    options = tokens.get("iconography", {})
    if not isinstance(options, dict):
        raise ValueError("iconography must be an object")
    width = options.get("stroke_width", 1.8)
    cap = options.get("linecap", "round")
    if type(width) not in (int, float) or not 1.25 <= width <= 2.75:
        raise ValueError("iconography.stroke_width must be a number from 1.25 to 2.75")
    if cap not in ("round", "square"):
        raise ValueError("iconography.linecap must be round or square")
    join = "round" if cap == "round" else "bevel"
    ink = ink_for_role(tokens["themes"][mode], role, background_key)
    shapes = "\n    ".join(geometry)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 24 24"'
        f' fill="none" stroke="{ink}" stroke-width="{width:g}"'
        f' stroke-linecap="{cap}" stroke-linejoin="{join}" role="img">\n'
        f'  <title>{escape(label)}</title>\n    {shapes}\n</svg>\n'
    )


def lookup(query, kind=None, industry=None):
    catalog=json.loads(Path(__file__).with_name('icon_meanings.json').read_text('utf8'))
    query=unicodedata.normalize('NFKC',query).casefold().strip()
    if not query: return []
    matches=[]
    for glyph,entry in catalog.items():
        if kind and entry['kind']!=kind:continue
        words=[glyph,*entry['words']]
        score=max((3 if query==w.casefold() else 1 if w.casefold() in query else 0 for w in words),default=0)
        if score:matches.append((score, bool(industry and industry in entry['industries']),glyph,entry['label']))
    return [{'glyph':glyph,'label':label,'industry_match':bool(in_sector)} for _,in_sector,glyph,label in sorted(matches,reverse=True)]

def note_use(ledger, output, glyph, mode, pages):
    if not pages or any(i<1 for i in pages):raise ValueError('pages start at one')
    root=ledger.parent.resolve(); path=output.resolve()
    if not path.is_relative_to(root):raise ValueError('keep generated icons inside the project ledger directory')
    rows=json.loads(ledger.read_text('utf8')) if ledger.is_file() else {}
    key=path.relative_to(root).as_posix(); h=hashlib.sha256(path.read_bytes()).hexdigest()
    if key in rows and rows[key]['sha256']!=h:raise ValueError('file differs from recorded variant; use a new output name')
    version = '2.1.0' if glyph in ('image', 'edit') else '1.9.0-preview.3'
    rows[key]={'id':glyph,'family':'pd-outline-24','version':version,'mode':mode,
               'source':'renderers/icon_svg.py#'+glyph,'provenance':'original-skill-geometry',
               'sha256':h,'slides':sorted(set(pages+rows.get(key,{}).get('slides',[])))}
    ledger.write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf8')

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--list", action="store_true", help="list the built-in glyphs and meanings")
    cli.add_argument("--tokens", type=Path)
    cli.add_argument("--mode", choices=("light", "dark"), default="light")
    cli.add_argument("--background-key", choices=BACKGROUND_KEYS, default="background")
    cli.add_argument("--glyph", choices=tuple(GLYPHS))
    cli.add_argument("--out", type=Path)
    cli.add_argument("--find",help="look up a Chinese or English meaning")
    cli.add_argument("--industry")
    cli.add_argument("--kind",choices=['object','action','status'])
    cli.add_argument("--record",type=Path,help="project provenance file")
    cli.add_argument("--page",type=int,action="append",default=[])
    args = cli.parse_args()
    if args.find:
        results=lookup(args.find,args.kind,args.industry)
        print(json.dumps(results,ensure_ascii=False,indent=2))
        if not args.out: return
        if not results: cli.error('no matched meaning; retain a short label or use approved project art')
        if len(results)>1 and not args.glyph: cli.error('more than one meaning; select a glyph from the candidates')
        if args.glyph and args.glyph not in {v['glyph'] for v in results}:cli.error('selected glyph is unrelated to the query')
        args.glyph=args.glyph or results[0]['glyph']
    if args.list:
        for glyph, (role, label, _) in GLYPHS.items():
            print(f"{glyph}\t{role}\t{label}")
        return
    if args.tokens is None or args.glyph is None or args.out is None:
        cli.error("--tokens, --glyph and --out are required to render an icon")
    if args.out.suffix.lower() != ".svg":
        cli.error("--out must end in .svg")
    try:
        tokens = json.loads(args.tokens.read_text(encoding="utf-8"))
        svg = render_icon(tokens, args.glyph, mode=args.mode, background_key=args.background_key)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        if args.record:
            if not args.page or any(i<1 for i in args.page):raise ValueError('--record requires positive --page values')
            project=args.record.parent.resolve(); target=args.out.resolve()
            if not target.is_relative_to(project):raise ValueError('icon outside ledger project')
            if args.record.is_file():
                previous=json.loads(args.record.read_text('utf8')).get(target.relative_to(project).as_posix())
                if previous and (not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest()!=previous.get('sha256')
                                 or target.read_text('utf8')!=svg):
                    raise ValueError('recorded icon changed; use a new variant filename')
        args.out.write_text(svg, encoding="utf-8")
        if args.record: note_use(args.record,args.out,args.glyph,args.mode,args.page)
    except (TypeError, ValueError, KeyError, OSError) as error:
        cli.error(str(error))
    print(args.out)


if __name__ == "__main__":
    main()


