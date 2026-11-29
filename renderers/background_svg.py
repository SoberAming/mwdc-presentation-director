#!/usr/bin/env python3
"""Generate a standalone decorative slide background, with protected text regions."""
import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'design-system'))
from tokens import contrast, hx, rgb

RECIPES = ('solid', 'paper', 'precision', 'ambient', 'satin', 'rim-light', 'plaster', 'book-gutter', 'stage-pool', 'tint', 'repeat')
STRENGTH = {'subtle': .40, 'moderate': .66, 'accent': 1.0}
SPAN = 1000
QUIET_FEATHER = 80


def normalize_zone(zone):
    x, y, w, h = zone
    if not all(math.isfinite(v) for v in zone) or min(x, y) < 0 or min(w, h) <= 0 or x+w > 1.000001 or y+h > 1.000001:
        raise ValueError('Each quiet zone must be x,y,width,height fractions inside the slide.')
    return tuple(v * SPAN for v in zone)


def stops(points, strength=1):
    return ''.join(
        f'<stop offset="{offset:.4f}" stop-color="{color}" stop-opacity="{alpha*strength:.5f}"/>'
        for offset, color, alpha in points
    )


def linear(identifier, x1, y1, x2, y2, colors):
    return (
        f'<linearGradient id="{identifier}" x1="{x1}%" y1="{y1}%" '
        f'x2="{x2}%" y2="{y2}%">{colors}</linearGradient>'
    )


def radial(identifier, cx, cy, radius, colors):
    return (
        f'<radialGradient id="{identifier}" cx="{cx}%" cy="{cy}%" '
        f'r="{radius}%">{colors}</radialGradient>'
    )


def rectangle(x, y, w, h, fill):
    return f'<rect x="{x:.6f}" y="{y:.6f}" width="{w:.6f}" height="{h:.6f}" fill="{fill}"/>'


def quiet_overlay(zones, base, identifier='quiet'):
    # Ease both ends of the feather. Match edge and corner alpha at shared boundaries.
    fractions = [i / 8 for i in range(9)]
    falloff = stops((t, base, 1 - (3*t*t - 2*t*t*t)) for t in fractions)
    feather = QUIET_FEATHER
    definitions = [
        linear('quiet-west', 100, 0, 0, 0, falloff),
        linear('quiet-east', 0, 0, 100, 0, falloff),
        linear('quiet-north', 0, 100, 0, 0, falloff),
        linear('quiet-south', 0, 0, 0, 100, falloff),
        radial('quiet-nw', 100, 100, 100, falloff),
        radial('quiet-ne', 0, 100, 100, falloff),
        radial('quiet-sw', 100, 0, 100, falloff),
        radial('quiet-se', 0, 0, 100, falloff),
    ]
    overlays = []
    for x, y, w, h in zones:
        edges = (
            ('west', x-feather, y, feather, h),
            ('east', x+w, y, feather, h),
            ('north', x, y-feather, w, feather),
            ('south', x, y+h, w, feather),
            ('nw', x-feather, y-feather, feather, feather),
            ('ne', x+w, y-feather, feather, feather),
            ('sw', x-feather, y+h, feather, feather),
            ('se', x+w, y+h, feather, feather),
        )
        overlays.extend(rectangle(a, b, c, d, f'url(#quiet-{edge})') for edge, a, b, c, d in edges)
    # Paint all interiors after all feathers. A nearby feather cannot visibly alter another quiet zone.
    overlays.extend(rectangle(x, y, w, h, base) for x, y, w, h in zones)
    return ('<defs>' + ''.join(definitions) + '</defs>' + ''.join(overlays)).replace('quiet-', f'{identifier}-')


def material_light(base, highlight, edge, recipe, strength):
    """Paint broad light fields with vector gradients and no noise/filter dependency."""
    if recipe == 'satin':
        definitions = [
            linear('fabric-slope', 10, 82, 96, 20, stops((
                (0, base, 0), (.36, base, 0), (.64, edge, .30),
                (.83, highlight, .52), (1, highlight, .15),
            ), strength)),
            radial('fabric-sheen', 83, 38, 47, stops((
                (0, highlight, .47), (.37, highlight, .31), (1, highlight, 0),
            ), strength)),
            linear('fabric-fold', 13, 100, 88, 0, stops((
                (0, edge, .40), (.31, edge, .19), (.70, edge, 0), (1, edge, 0),
            ), strength)),
        ]
        shapes = [rectangle(0, 0, SPAN, SPAN, 'url(#fabric-slope)'),
                  rectangle(0, 0, SPAN, SPAN, 'url(#fabric-sheen)'),
                  '<path d="M 590 1000 C 777 784 752 607 1000 382 L 1000 1000 Z" fill="url(#fabric-fold)"/>']
    elif recipe == 'rim-light':
        definitions = [
            radial('rim-falloff', 95, 26, 59, stops((
                (0, highlight, .31), (.25, highlight, .22), (.64, highlight, .055), (1, highlight, 0),
            ), strength)),
            linear('rim-edge', 0, 0, 100, 0, stops((
                (0, edge, 0), (.74, edge, 0), (.87, edge, .14),
                (.945, highlight, .10), (.985, highlight, .59), (1, highlight, .27),
            ), strength)),
            radial('rim-shadow', 100, 103, 65, stops((
                (0, edge, .50), (.35, edge, .24), (1, edge, 0),
            ), strength)),
        ]
        shapes = [rectangle(0, 0, SPAN, SPAN, f'url(#{name})')
                  for name in ('rim-falloff', 'rim-shadow', 'rim-edge')]
    else:  # plaster
        definitions = [
            linear('wall-wash', 12, 100, 92, 0, stops((
                (0, edge, .25), (.34, edge, .09), (.52, base, 0),
                (.82, highlight, .21), (1, highlight, .39),
            ), strength)),
            linear('wall-shadow', 28, 0, 94, 95, stops((
                (0, edge, 0), (.16, edge, 0), (.62, edge, .21), (1, edge, .44),
            ), strength)),
        ]
        shapes = [rectangle(0, 0, SPAN, SPAN, 'url(#wall-wash)'),
                  '<path d="M 645 0 L 1000 0 L 1000 875 Z" fill="url(#wall-shadow)"/>']
    return '<defs>' + ''.join(definitions) + '</defs>' + ''.join(shapes)


def editorial_light(base, highlight, edge, recipe, strength):
    if recipe == 'book-gutter':
        definitions = [
            linear('book-spread', 0, 0, 100, 0, stops((
                (0, edge, .11), (.12, base, 0), (.43, base, 0),
                (.515, highlight, .21), (.531, edge, .30), (.548, edge, .18),
                (.578, base, 0), (.92, base, 0), (1, edge, .19),
            ), strength)),
            linear('page-turn', 8, 88, 90, 20, stops((
                (0, base, 0), (.40, base, 0), (.81, highlight, .42), (1, edge, .32),
            ), strength)),
        ]
        field = rectangle(0, 0, SPAN, SPAN, 'url(#book-spread)') + (
            '<path d="M 675 0 L 1000 0 L 1000 234 C 894 142 799 66 675 0 Z" fill="url(#page-turn)"/>'
        )
    else:
        definitions = [
            radial('stage-window', 76, 38, 68, stops((
                (0, highlight, .72), (.23, highlight, .47), (.57, highlight, .14), (1, highlight, 0),
            ), strength)),
            radial('stage-floor', 75, 100, 87, stops((
                (0, highlight, .27), (.46, highlight, .06), (1, edge, 0),
            ), strength)),
            linear('stage-outside', 0, 0, 100, 0, stops((
                (0, edge, .45), (.47, edge, .29), (.74, base, 0), (1, edge, .33),
            ), strength)),
        ]
        field = rectangle(0, 0, SPAN, SPAN, 'url(#stage-window)')
        field += '<path d="M 0 891 C 295 850 822 826 1000 813 V 1000 H 0 Z" fill="url(#stage-floor)"/>'
        field += rectangle(0, 0, SPAN, SPAN, 'url(#stage-outside)')
    return '<defs>' + ''.join(definitions) + '</defs>' + field


def illumination(base, highlight, edge, recipe, strength, side):
    if recipe in ('book-gutter', 'stage-pool'):
        output = editorial_light(base, highlight, edge, recipe, strength)
    elif recipe in ('satin', 'rim-light', 'plaster'):
        output = material_light(base, highlight, edge, recipe, strength)
    else:
        output = legacy_illumination(base, highlight, edge, recipe, strength)
    if side == 'left':
        output = '<g transform="translate(1000 0) scale(-1 1)">' + output + '</g>'
    return output


def legacy_illumination(base, highlight, edge, recipe, strength):
    glow_peak = {'paper': .32, 'precision': .35, 'ambient': .42}[recipe] * strength
    shade_peak = {'paper': .25, 'precision': .41, 'ambient': .28}[recipe] * strength
    base_rgb = rgb(base)
    light_rgb, edge_rgb = rgb(highlight), rgb(edge)
    scene = []
    # Use opaque, closely spaced color steps for compatibility with desktop SVG importers.
    for ring in range(128, 0, -1):
        fraction = ring / 128
        if fraction < .62:
            weight, toward = glow_peak * (1 - fraction/.62)**2, light_rgb
        else:
            weight, toward = shade_peak * ((fraction-.62)/.38)**2, edge_rgb
        color = hx(a + (b-a)*weight for a,b in zip(base_rgb, toward))
        scene.append(f'<ellipse cx="780" cy="190" rx="{fraction*1350:.2f}" ry="{fraction*1210:.2f}" fill="{color}"/>')
    if recipe == 'paper':
        alpha = .15 * strength
        scene.extend([
            f'<path d="M 540,-24 C 700,174 779,353 1090,416 L 1090,-24 Z" fill="{highlight}" opacity="{alpha:.4f}"/>',
            f'<path d="M 755,-30 C 849,134 895,227 1080,253 L 1080,-30 Z" fill="{base}" opacity="{min(.75,alpha*3):.4f}"/>',
            f'<path d="M 620,1070 C 759,849 906,726 1060,702 L 1060,1070 Z" fill="{edge}" opacity="{alpha:.4f}"/>',
            f'<path d="M 698,1040 C 789,887 952,751 1060,756" fill="none" stroke="{highlight}" stroke-opacity="{alpha:.4f}" stroke-width="3"/>',
        ])
    elif recipe == 'precision':
        for i in range(4):
            x = 715 + i*52
            scene.append(f'<path d="M {x},-20 L {x+215},415 L {x+215},1000" fill="none" stroke="{highlight}" stroke-opacity="{.22*strength:.4f}" stroke-width="1.4"/>')
        scene.append(f'<path d="M 784,1000 L 1000,567 L 1000,1000 Z" fill="{edge}" opacity="{.25*strength:.4f}"/>')
    else:
        for i in range(2):
            scene.append(f'<path d="M {640+i*110},-45 C {821+i*90},156 920,339 1080,{613+i*113}" fill="none" stroke="{highlight}" stroke-width="{118-i*46}" stroke-opacity="{.08*strength:.4f}"/>')
    return ''.join(scene)


def patterned_field(base, ink, motif, pitch, width, height, strength, side):
    # Render motif geometry in an isotropic grid despite the normalized outer SVG.
    if motif not in ('dots', 'diagonal', 'grid', 'crop') or not 0.01 <= pitch <= 0.25:
        raise ValueError('Choose dots, diagonal, grid or crop and a pitch of .01 to .25 of canvas height.')
    unit = pitch * SPAN
    geometry = {
        'dots': '<circle cx=".5" cy=".5" r=".055"/>',
        'diagonal': '<path d="M-.02 .02L.02-.02M-.02 1.02L1.02-.02M.98 1.02L1.02 .98" fill="none" stroke-width=".035"/>',
        'grid': '<path d="M0 0V1M0 0H1" fill="none" stroke-width=".055"/>',
        'crop': '<path d="M.17 .39V.17H.39M.83 .61V.83H.61" fill="none" stroke-width=".035"/>',
    }
    definition = (f'<pattern id="motif" patternUnits="userSpaceOnUse" width="{unit*height/width:.3f}" height="{unit:.3f}" '
                  f'viewBox="0 0 1 1" preserveAspectRatio="none"><g fill="{ink}" stroke="{ink}" stroke-width="0">'
                  f'{geometry[motif]}</g></pattern>')
    fade = stops(((0, base, 1), (.35, base, .98), (1, base, .15)))
    return ('<defs>' + definition + linear('motif-fade', 0 if side == 'right' else 100, 0,
                                           100 if side == 'right' else 0, 0, fade) + '</defs>' +
            f'<g opacity="{strength*.62:.3f}">' + rectangle(0, 0, SPAN, SPAN, 'url(#motif)') + '</g>' +
            rectangle(0, 0, SPAN, SPAN, 'url(#motif-fade)'))


def background_svg(theme, recipe='solid', *, width=1920, height=1080, strength='subtle', side='right', quiet=(), shade=(), shade_theme=None,
                   motif='dots', pitch=.045):
    if recipe not in RECIPES or strength not in STRENGTH or side not in ('left', 'right') or not all(type(v) is int and 0 < v <= 12000 for v in (width, height)):
        raise ValueError('Invalid recipe, intensity, light direction or canvas dimensions.')
    base = theme['background']
    highlight = theme.get('motif_highlight') or theme['primary']
    edge = theme.get('border') or theme['surface']
    for color in (base, highlight, edge, theme['text']):
        rgb(color)
    zones = [normalize_zone(z) for z in quiet]
    recesses = [normalize_zone(z) for z in shade]
    if recesses:
        if not shade_theme:
            raise ValueError('A dark theme is required for local shade.')
        dark_base, light_ink = shade_theme['background'], shade_theme['text']
        if dark_base.upper() == base.upper() or contrast(light_ink, dark_base) < 4.5:
            raise ValueError('Local shade requires a distinct dark theme with readable light text.')
        for x, y, w, h in zones:
            if any(x < sx+sw and sx < x+w and y < sy+sh and sy < y+h for sx, sy, sw, sh in recesses):
                raise ValueError('Light quiet and local dark interiors must not overlap.')
    if contrast(theme['text'], base) < 4.5:
        raise ValueError('Body text and base background fall below 4.5:1. Correct the approved colors before building.')
    if recipe != 'solid' and not zones and not recesses:
        raise ValueError('Designed backgrounds require explicit quiet zones behind text, logos or other critical regions.')
    art = f'<rect width="1000" height="1000" fill="{base}" />'
    if recipe != 'solid':
        if recipe == 'repeat':
            art += patterned_field(base, highlight, motif, pitch, width, height, STRENGTH[strength], side)
        elif recipe == 'tint':
            start, end = (0, 100) if side == 'right' else (100, 0)
            ramp = stops(((0, base, 0), (.34, base, 0), (1, highlight, .76)), STRENGTH[strength])
            art += '<defs>' + linear('tonal', start, 0, end, 0, ramp) + '</defs>'
            art += rectangle(0, 0, SPAN, SPAN, 'url(#tonal)')
        else:
            art += illumination(base, highlight, edge, recipe, STRENGTH[strength], side)
        art += quiet_overlay(zones, base)
    if recesses:
        art += quiet_overlay(recesses, dark_base, identifier='shade')
        # Restore the protected light interiors after painting neighboring dark feathers.
        art += ''.join(rectangle(x, y, w, h, base) for x, y, w, h in zones)
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 1000 1000" preserveAspectRatio="none">{art}</svg>\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tokens', required=True, type=Path)
    parser.add_argument('--mode', choices=('light', 'dark'), default='light')
    parser.add_argument('--recipe', choices=RECIPES, default='solid')
    parser.add_argument('--strength', choices=STRENGTH, default='subtle')
    parser.add_argument('--side', choices=('left', 'right'), default='right')
    parser.add_argument('--motif', choices=('dots', 'diagonal', 'grid', 'crop'), default='dots')
    parser.add_argument('--pitch', type=float, default=.045, help='Pattern repeat distance, fraction of canvas height.')
    parser.add_argument('--width', default=1920, type=int)
    parser.add_argument('--height', default=1080, type=int)
    parser.add_argument('--quiet', nargs=4, action='append', default=[], type=float,
                        metavar=('X', 'Y', 'W', 'H'), help='Normalized quiet rectangle. Repeat for each protected area.')
    parser.add_argument('--shade', nargs=4, action='append', default=[], type=float,
                        metavar=('X', 'Y', 'W', 'H'), help='Contrast-safe dark quiet rectangle on a light theme.')
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    try:
        themes = json.loads(args.tokens.read_text(encoding='utf8'))['themes']
        result = background_svg(
            themes[args.mode], args.recipe, width=args.width, height=args.height,
            strength=args.strength, side=args.side, quiet=args.quiet,
            shade=args.shade, shade_theme=themes.get('dark') if args.shade else None, motif=args.motif, pitch=args.pitch,
        )
    except (ValueError, KeyError) as error:
        parser.error(str(error))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(result, encoding='utf8')
    print(args.out)


if __name__ == '__main__':
    main()
