"""Blend a local decorative photograph into a project color field. Requires Pillow."""
import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps
from background_svg import contrast, normalize_zone


def bounds(region, size):
    x, y, width, height = (v / 1000 for v in normalize_zone(region))
    w, h = size
    return round(x*w), round(y*h), round((x+width)*w), round((y+height)*h)


def blend(photo, theme, size, zone, quiet, side, opacity, fade, focus):
    if len(size) != 2 or min(size) < 2 or max(size) > 12000 or math.prod(size) > 32_000_000:
        raise ValueError('Invalid output dimensions.')
    if (not 0 < opacity <= 1 or not 0 < fade <= 1 or side not in ('left', 'right')
            or any(not 0 <= n <= 1 for n in focus)):
        raise ValueError('Check opacity, fade span, visible side and crop anchor.')
    if not quiet or contrast(theme['background'], theme['text']) < 4.5:
        raise ValueError('Specify the actual quiet area and a readable base theme.')
    left, top, right, bottom = bounds(zone, size)
    width, height = right-left, bottom-top
    if min(width, height) < 2:
        raise ValueError('Photo field is smaller than two pixels.')
    canvas = Image.new('RGB', size, theme['background'])
    anchor = tuple(focus)
    visible = ImageOps.fit(ImageOps.exif_transpose(photo).convert('RGBA'), (width,height),
                           method=Image.Resampling.LANCZOS, centering=anchor)
    ramp = []
    for i in range(width):
        t = min(1., (i/(width-1) if side == 'right' else 1-i/(width-1))/fade)
        ramp.append(round(255 * opacity * t*t*(3-2*t)))
    row = Image.new('L', (width, 1))
    row.putdata(ramp)
    mask = Image.new('L', size, 0)
    mask.paste(ImageChops.multiply(row.resize((width,height)), visible.getchannel('A')), (left,top))
    protection = Image.new('L', size, 255)
    for region in quiet:
        x1, y1, x2, y2 = bounds(region, size)
        local = Image.new('L', size, 255)
        draw = ImageDraw.Draw(local)
        feather = max(1, round(min(size)*.09))
        for step in range(min(96, feather), -1, -1):
            distance = step / min(96, feather)
            offset = round(distance*feather)
            alpha = round(255*distance*distance*(3-2*distance))
            draw.rounded_rectangle((x1-offset, y1-offset, x2+offset, y2+offset), radius=offset, fill=alpha)
        protection = ImageChops.darker(protection, local)
    mask = ImageChops.multiply(mask, protection)
    canvas.paste(visible.convert('RGB'), (left,top), mask.crop((left,top,right,bottom)))
    return canvas


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('photo', type=Path)
    p.add_argument('--tokens', type=Path, required=True)
    p.add_argument('--mode', choices=('light','dark'), default='light')
    p.add_argument('--size', nargs=2, type=int, default=(1920,1080))
    p.add_argument('--area', nargs=4, type=float, default=(0,0,1,1))
    p.add_argument('--quiet', nargs=4, action='append', type=float, required=True)
    p.add_argument('--side', choices=('left','right'), default='right', help='Side retaining the photo.')
    p.add_argument('--opacity', type=float, default=.65)
    p.add_argument('--fade', type=float, default=.72, help='Fade distance as fraction of field width.')
    p.add_argument('--focus', type=float, nargs=2, default=(.5,.5), help='Crop anchor in source, x y between 0 and 1.')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    if args.out.suffix.lower() != '.png' or args.out.resolve() == args.photo.resolve():
        p.error('Choose a separate PNG for the decorative layer.')
    try:
        theme = json.loads(args.tokens.read_text(encoding='utf-8-sig'))['themes'][args.mode]
        with Image.open(args.photo) as src:
            result = blend(src, theme, tuple(args.size), args.area, args.quiet, args.side,
                           args.opacity, args.fade, args.focus)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        result.save(args.out)
    except (OSError, KeyError, ValueError) as error:
        p.error(str(error))
