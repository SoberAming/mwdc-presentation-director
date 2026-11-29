#!/usr/bin/env python3
"""Build a small presentation element as native-shape geometry or a text-free SVG."""
import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'design-system'))
from tokens import rgb

RECIPES = ('timeline', 'archive-label', 'image-frame')


def rule(x1, y1, x2, y2, stroke, weight):
    return {'shape': 'line', 'start_pt': [x1, y1], 'end_pt': [x2, y2],
            'stroke': stroke, 'stroke_pt': weight}


def rectangle(x, y, w, h, fill, shape='rect'):
    return {'shape': shape, 'rect_pt': [x, y, w, h], 'fill': fill}


def circle(x, y, radius, fill):
    return rectangle(x-radius, y-radius, 2*radius, 2*radius, fill, shape='ellipse')


def build(theme, recipe, width, height, positions=()):
    """Native geometry in PowerPoint points. Text slots are metadata for editable labels."""
    if recipe not in RECIPES:
        raise ValueError('Unknown element recipe')
    if not all(math.isfinite(v) and 48 <= v <= 1800 for v in (width, height)):
        raise ValueError('Element dimensions must be 48 to 1800 points')
    ink, edge, accent, paper = (theme[k] for k in ('text', 'border', 'accent_text', 'surface'))
    for value in (ink, edge, accent, paper):
        rgb(value)
    pad = min(width, height)*.11
    weight = max(.65, min(2, pad*.15))
    objects = []
    slots = {}
    anchors = []
    if recipe == 'timeline':
        points = list(positions)
        if (len(points) < 2 or len(points) > 24
                or any(not math.isfinite(x) or not 0 <= x <= 1 for x in points)
                or any(x >= y for x, y in zip(points, points[1:]))):
            raise ValueError('Timeline needs 2 to 24 explicitly increasing fractions from 0 to 1')
        y = height*.46
        objects.append(rule(pad, y, width-pad, y, edge, weight))
        dot = min(2.8, pad*.29)
        for i, point in enumerate(points, 1):
            x = pad+(width-2*pad)*point
            objects.append(rule(x, y-pad*.48, x, y+pad*.63, ink, weight))
            objects.append(circle(x, y, dot, accent))
            anchors.append({'id': i, 'fraction': point, 'anchor_pt': [x, y+pad*.80]})
    elif recipe == 'archive-label':
        if positions:
            raise ValueError('Explicit timeline positions only apply to timeline')
        objects.extend([
            rectangle(pad/2, pad/2, width-pad, height-pad, paper),
            rectangle(pad/2, pad/2, weight*2, height-pad, accent),
            rule(pad*2, height*.53, width-pad, height*.53, edge, weight),
        ])
        slots = {
            'label': [pad*2, pad, width-3*pad, height*.51-pad],
            'source_and_date': [pad*2, height*.58, width-3*pad, height*.42-pad],
        }
    else:
        if positions:
            raise ValueError('Explicit timeline positions only apply to timeline')
        length = pad*1.8
        for x, sx in ((pad, 1), (width-pad, -1)):
            for y, sy in ((pad, 1), (height-pad, -1)):
                objects.append(rule(x, y, x+length*sx, y, edge, weight))
                objects.append(rule(x, y, x, y+length*sy, edge, weight))
        slots = {
            'image': [2*pad, 2*pad, width-4*pad, height-4*pad],
            'caption_below': [0, height+pad, width, pad*2],
        }
    return {'recipe': recipe, 'size_pt': [width, height], 'objects': objects,
            'slots_pt': slots, 'label_anchors': anchors}


def svg(specification):
    width, height = specification['size_pt']
    content = []
    for item in specification['objects']:
        if item['shape'] == 'line':
            x1, y1 = item['start_pt']
            x2, y2 = item['end_pt']
            content.append(f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}"'
                           f' stroke="{item["stroke"]}" stroke-width="{item["stroke_pt"]:g}"/>')
        else:
            x, y, w, h = item['rect_pt']
            if item['shape'] == 'ellipse':
                shape = f'<ellipse cx="{x+w/2:g}" cy="{y+h/2:g}" rx="{w/2:g}" ry="{h/2:g}"'
            else:
                shape = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"'
            content.append(f'{shape} fill="{item["fill"]}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}pt" height="{height:g}pt" '
            f'viewBox="0 0 {width:g} {height:g}">' + ''.join(content) + '</svg>\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tokens', required=True, type=Path)
    parser.add_argument('--mode', choices=('light', 'dark'), default='light')
    parser.add_argument('--recipe', choices=RECIPES, required=True)
    parser.add_argument('--width', type=float, default=500)
    parser.add_argument('--height', type=float, default=90)
    parser.add_argument('--positions', nargs='+', type=float, default=[])
    parser.add_argument('--format', choices=('native', 'svg'), default='native')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    extension = '.json' if args.format == 'native' else '.svg'
    if args.out.suffix.lower() != extension:
        parser.error(f'--out must end in {extension}')
    try:
        theme = json.loads(args.tokens.read_text(encoding='utf8'))['themes'][args.mode]
        item = build(theme, args.recipe, args.width, args.height, args.positions)
        output = svg(item) if args.format == 'svg' else json.dumps(item, ensure_ascii=False, indent=2)+'\n'
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding='utf8')
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.error(str(error))
    print(args.out)


if __name__=='__main__':
    main()

