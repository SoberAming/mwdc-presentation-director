"""Check visible text clearance in selected cells of a PNG exported by PowerPoint."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import re

from PIL import Image, ImageChops


def number(value, key, *, maximum=None, integer=False):
    valid_type = type(value) is int if integer else type(value) in (int, float)
    if not valid_type or not math.isfinite(value) or value < 0 or (maximum is not None and value > maximum):
        raise ValueError(f'{key} must be a nonnegative {"integer" if integer else "number"} in range')
    return value


def box(value, label, *, integer=False):
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f'{label} must contain left, top, right and bottom')
    left, top, right, bottom = [number(v, label, integer=integer) for v in value]
    if left >= right or top >= bottom:
        raise ValueError(f'{label} must have positive width and height')
    return left, top, right, bottom


def contains(outer, inner):
    return (outer[0] <= inner[0] < inner[2] <= outer[2] and
            outer[1] <= inner[1] < inner[3] <= outer[3])


def measure(image, spec):
    cell = box(spec.get('cell'), 'cell')
    roi = box(spec.get('roi'), 'roi', integer=True)
    if not contains((0, 0, *image.size), cell) or not contains(cell, roi):
        raise ValueError('the region must be inside the cell and the cell inside the image')
    ink = spec.get('ink')
    if not isinstance(ink, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', ink):
        raise ValueError('ink must be a six-digit RGB color')
    mode = spec.get('mode')
    if mode not in ('center', 'top', 'bottom', 'explicit'):
        raise ValueError('mode must be center, top, bottom or explicit')
    tolerance = number(spec.get('tolerance_px'), 'tolerance_px')
    expected = {}
    for edge in ('top', 'bottom'):
        if mode in (edge, 'explicit'):
            key = f'expected_{edge}_px'
            expected[edge] = number(spec.get(key), key, maximum=cell[3]-cell[1])
    if sum(expected.values()) >= cell[3]-cell[1]:
        raise ValueError('expected clearance leaves no room for text')
    min_bottom = number(spec.get('min_bottom_px', 0), 'min_bottom_px', maximum=cell[3]-cell[1])
    color_tolerance = number(spec.get('ink_tolerance', 35), 'ink_tolerance', maximum=150, integer=True)
    min_pixels = number(spec.get('min_ink_pixels', 6), 'min_ink_pixels', integer=True)
    min_row = number(spec.get('min_row_pixels', 2), 'min_row_pixels', integer=True)
    if not min_pixels or not min_row:
        raise ValueError('min_ink_pixels and min_row_pixels must be positive')

    region = image.crop(roi)
    red, green, blue = ImageChops.difference(region, Image.new('RGB', region.size, ink)).split()
    delta = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    mask = delta.point([int(level <= color_tolerance) for level in range(256)])
    bounds = mask.getbbox()
    width, height = mask.size
    if bounds and (min(bounds[0], bounds[1], width-bounds[2], height-bounds[3]) < 2):
        raise ValueError('selected ink is within two pixels of a region edge; inspect for clipping or borders')
    strips = ((0, 0, width, 1), (0, height-1, width, height),
              (0, 0, 1, height), (width-1, 0, width, height))
    if min(delta.crop(strip).getextrema()[0] for strip in strips) <= color_tolerance+8:
        raise ValueError('insufficient color separation at the region boundary; inspect the render manually')
    rows = [index for index in range(height)
            if mask.crop((0, index, width, index+1)).histogram()[1] >= min_row]
    if not rows or mask.histogram()[1] < min_pixels:
        raise ValueError('insufficient matching text ink')
    ink_top, ink_bottom = roi[1]+rows[0], roi[1]+rows[-1]+1
    margins = {'top': ink_top-cell[1], 'bottom': cell[3]-ink_bottom}
    differences = ({'balance': abs(margins['top']-margins['bottom'])} if mode == 'center'
                   else {edge: abs(margins[edge]-padded) for edge, padded in expected.items()})
    failures = [f'{key} deviation exceeds its tolerance'
                for key, delta_px in differences.items() if delta_px > tolerance+1e-9]
    if margins['bottom'] < min_bottom:
        failures.append('bottom clearance is below its minimum')
    return {
        'mode': mode, 'cell_px': cell, 'region_px': roi,
        'ink_y_px': [ink_top, ink_bottom],
        'clearance_px': {key: round(value, 4) for key, value in margins.items()},
        'expected_clearance_px': expected,
        'deviation_px': {key: round(value, 4) for key, value in differences.items()},
        'tolerance_px': tolerance,
        'minimum_bottom_px': min_bottom,
        'failures': failures, 'pass': not failures,
    }


def check(image_file, plan_file):
    png = image_file.read_bytes()
    plan_bytes = plan_file.read_bytes()
    plan = json.loads(plan_bytes.decode('utf-8-sig'))
    if not isinstance(plan, dict) or not isinstance(plan.get('cells'), list) or not plan['cells']:
        raise ValueError('the plan must list at least one cell')
    with Image.open(BytesIO(png)) as original:
        if original.format != 'PNG' or tuple(plan.get('image_size') or ()) != original.size:
            raise ValueError('the PNG and declared image_size must match')
        if ('A' in original.getbands() or 'transparency' in original.info) and original.convert('RGBA').getchannel('A').getextrema() != (255, 255):
            raise ValueError('the PNG must use an opaque slide background')
        image = original.convert('RGB')
    results = []
    seen = set()
    for item in plan['cells']:
        name = item.get('name') if isinstance(item, dict) else None
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError('each checked cell needs a unique nonempty name')
        seen.add(name)
        try:
            result = measure(image, item)
        except ValueError as error:
            result = {'error': str(error), 'pass': False}
        results.append({'name': name, **result})
    return {
        'status': 'PASS_SELECTED_CELLS_ONLY' if all(row['pass'] for row in results) else 'FAIL',
        'image_sha256': sha256(png).hexdigest(),
        'plan_sha256': sha256(plan_bytes).hexdigest(),
        'image_size': list(image.size), 'cells': results,
        'limits': 'Measures visible pixels of the selected text color in declared regions. Confirm the PNG came from the final PowerPoint file and inspect all text for clipping, wrapping and interference.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('plan', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    try:
        if args.out:
            output_path = args.out.resolve()
            for source in (args.image, args.plan):
                if (output_path == source.resolve() or
                        (output_path.exists() and source.exists() and output_path.samefile(source))):
                    raise ValueError('report must not overwrite the PNG or plan')
        result = check(args.image, args.plan)
        output = json.dumps(result, ensure_ascii=False, indent=2)
        if args.out:
            args.out.write_text(output, encoding='utf8')
    except (ValueError, TypeError, OSError) as error:
        parser.exit(2, f'{error}\n')
    print(output)
    return int(result['status'] == 'FAIL')


if __name__ == '__main__':
    raise SystemExit(main())
