"""Generate portable background art and verify editable slide ornaments."""

from hashlib import sha256
from io import BytesIO
from math import ceil, exp, floor, hypot, isfinite, sin, tau
from pathlib import Path, PureWindowsPath
from random import Random

try:
    from PIL import Image, ImageChops, ImageOps
except ImportError:
    Image = ImageChops = ImageOps = None
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.util import Pt


IMAGE_TYPES = {'material', 'image'}
MATERIAL_RECIPES = {'soft-light', 'linen', 'paper', 'precision', 'contour'}
KINDS = {'rect': MSO_AUTO_SHAPE_TYPE.RECTANGLE, 'ellipse': MSO_AUTO_SHAPE_TYPE.OVAL,
         'ring': MSO_AUTO_SHAPE_TYPE.OVAL}
NS = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
      'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
BACKGROUND_NAME = 'visual-background'
ELEMENT_PREFIX = 'visual-art-'
FOCAL = [.82, .32]
QUIET = [.04, .08, .61, .43]


def material_available():
    return Image is not None and hasattr(Image, 'Resampling')


def fraction(value, label):
    if type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f'{label} must be between zero and one')
    return value


def unit_box(values, label):
    if not isinstance(values, list) or len(values) != 4:
        raise ValueError(f'{label} must be [x, y, width, height]')
    x, y, w, h = [fraction(value, label) for value in values]
    if min(w, h) <= 0 or x + w > 1.000001 or y + h > 1.000001:
        raise ValueError(f'{label} must fit within the slide')
    return x, y, w, h


def require_color(name, palette):
    if not isinstance(name, str) or name not in palette:
        raise ValueError(f'unknown art color token: {name!r}')
    return palette[name].upper()


def rgb(name, palette):
    hex_ = require_color(name, palette)
    return tuple(bytes.fromhex(hex_))


def local_path(name, brief_path):
    if not isinstance(name, str) or not name.strip() or '\x00' in name or ':' in name:
        raise ValueError('background src must be a relative filename within the brief directory')
    source = Path(name)
    folder = Path(brief_path).resolve().parent
    path = (folder / source).resolve()
    if source.anchor or PureWindowsPath(name).anchor or not path.is_relative_to(folder):
        raise ValueError('background src must be a relative filename within the brief directory')
    return path


def validate(background, role, palette):
    """Validate optional art. The builder checks existing native fill settings."""
    mode = background['type']
    if mode in IMAGE_TYPES:
        require_color(background.get('color'), palette)
        if background.get('tone') not in {'light', 'dark'}:
            raise ValueError('background image requires a light or dark tone')
        focal = background.get('focal', FOCAL if mode == 'material' else [.5, .5])
        if not isinstance(focal, list) or len(focal) != 2:
            raise ValueError('focal must be [x, y]')
        for value in focal:
            fraction(value, 'focal point')
        if mode == 'material':
            if background.get('recipe') not in MATERIAL_RECIPES:
                raise ValueError('unsupported material recipe')
            require_color(background.get('light'), palette)
            fraction(background.get('strength', .55), 'material strength')
            unit_box(background.get('quiet', QUIET), 'material quiet area')
        else:
            # Do not touch the filesystem during schema validation.
            src = background.get('src')
            if (not isinstance(src, str) or not src.strip() or ':' in src or '\x00' in src
                    or Path(src).anchor or PureWindowsPath(src).anchor):
                raise ValueError('background src must be a relative filename within the brief directory')
            overlay = background.get('overlay')
            if overlay is not None:
                if not isinstance(overlay, dict):
                    raise ValueError('background overlay must declare color and opacity')
                require_color(overlay.get('color'), palette)
                fraction(overlay.get('opacity'), 'overlay opacity')
    elements = role.get('art', [])
    if not isinstance(elements, list) or len(elements) > 12:
        raise ValueError('art must be a list of at most twelve editable elements')
    for element in elements:
        if not isinstance(element, dict) or element.get('kind') not in KINDS:
            raise ValueError('art kind must be rect, ellipse or ring')
        unit_box(element.get('box'), 'art box')
        stroke = element.get('stroke')
        if element['kind'] == 'ring':
            require_color(stroke, palette)
            if 'fill' in element:
                raise ValueError('native rings have transparent fills')
        else:
            require_color(element.get('fill'), palette)
        if stroke is not None:
            require_color(stroke, palette)
        elif 'width' in element:
            raise ValueError('art stroke width requires a stroke color')
        width = element.get('width', .65)
        if type(width) not in (int, float) or not isfinite(width) or not .2 <= width <= 4:
            raise ValueError('art stroke must be .2 to 4 points')


def image_size(canvas_pt):
    width, height = canvas_pt
    scale = 1440 / max(width, height)
    size = round(width * scale), round(height * scale)
    if min(size) < 180:
        raise ValueError('art expects a slide with aspect ratio between 1:8 and 8:1')
    return size


def paper_image(base, accent, focal, quiet_box, strength, size):
    """Keep the reading field flat and reveal a restrained wash and fiber at its edges."""
    if not strength:
        return Image.new('RGB', size, base)
    qx, qy, qw, qh = quiet_box
    fx, fy = focal
    # A saturated theme accent can guide the light without becoming a second page color.
    delta = [light - ground for ground, light in zip(base, accent)]
    peak = max(map(abs, delta))
    cap = min(1, 20 / peak) if peak else 1
    grid = tuple(max(24, round(extent / 12)) for extent in size)
    colors, fiber_opacity = [], []
    for row in range(grid[1]):
        y = row / (grid[1] - 1)
        dy = max(qy - y, 0, y - qy - qh)
        for col in range(grid[0]):
            x = col / (grid[0] - 1)
            dx = max(qx - x, 0, x - qx - qw)
            edge = min(1, hypot(dx, dy) / .17)
            reveal = edge * edge * (3 - 2 * edge)
            light = exp(-2.6 * ((x - fx) ** 2 + 1.7 * (y - fy) ** 2))
            wash = strength * reveal * (.24 + .76 * light)
            colors.extend(round(ground + change * cap * wash)
                          for ground, change in zip(base, delta))
            fiber_opacity.append(round(255 * strength * reveal * light))

    field = Image.frombytes('RGB', grid, bytes(colors)).resize(size, Image.Resampling.BICUBIC)
    mask = Image.frombytes('L', grid, bytes(fiber_opacity)).resize(size, Image.Resampling.BILINEAR)
    # Sample fibers at the output pixel scale. Enlarged random tiles read as stains.
    fiber = Image.frombytes('L', size, Random(197253).randbytes(size[0] * size[1]))
    fiber = fiber.point([128 + round((value - 127.5) * .025) for value in range(256)])
    flecks = Image.merge('RGB', (fiber, fiber, fiber))
    field = Image.composite(ImageChops.add(field, flecks, offset=-128), field, mask)
    width, height = size[0] - 1, size[1] - 1
    reading_box = (ceil(qx * width), ceil(qy * height),
                   floor((qx + qw) * width) + 1, floor((qy + qh) * height) + 1)
    field.paste(base, reading_box)
    return field


def material_image(background, palette, size):
    base = rgb(background['color'], palette)
    accent = rgb(background['light'], palette)
    focal_x, focal_y = background.get('focal', FOCAL)
    quiet_x, quiet_y, quiet_w, quiet_h = background.get('quiet', QUIET)
    strength = background.get('strength', .55)
    recipe = background['recipe']
    if recipe == 'paper':
        return paper_image(base, accent, (focal_x, focal_y),
                           (quiet_x, quiet_y, quiet_w, quiet_h), strength, size)
    grid = tuple(max(24, round(extent / 8)) for extent in size)
    colors, noise_opacity = [], []
    for row in range(grid[1]):
        y = row / (grid[1] - 1)
        for col in range(grid[0]):
            x = col / (grid[0] - 1)
            dx = max(quiet_x - x, 0, x - quiet_x - quiet_w)
            dy = max(quiet_y - y, 0, y - quiet_y - quiet_h)
            quiet = exp(-36 * (dx * dx + dy * dy))
            glow = exp(-3.1 * ((x - focal_x) ** 2 + 1.75 * (y - focal_y) ** 2))
            mix = strength * (.17 + .83 * glow) * (1 - .66 * quiet)
            if recipe == 'contour':
                distance = hypot((x - focal_x) * 1.16, (y - focal_y) * .81)
                trace = ((1 + sin(tau * distance * 17)) / 2) ** 7
                mix += trace * .27 * strength * (1 - quiet) * glow
            elif recipe == 'precision':
                trace = ((1 + sin(tau * (x - .55 * y) * 25)) / 2) ** 9
                mix += trace * .18 * strength * (1 - quiet) * glow
            colors.append(tuple(round(a + (b - a) * mix) for a, b in zip(base, accent)))
            noise_opacity.append(round(255 * strength * (1 - .84 * quiet)))
    samples = bytes(channel for color in colors for channel in color)
    field = Image.frombytes('RGB', grid, samples).resize(size, Image.Resampling.BICUBIC)
    if recipe in {'soft-light', 'precision', 'contour'} or not strength:
        return field
    mask = Image.frombytes('L', grid, bytes(noise_opacity)).resize(size, Image.Resampling.BILINEAR)
    grain = Image.frombytes('L', size, Random(915721).randbytes(size[0] * size[1]))
    grain = grain.point([round(128 + (value - 128) * .065) for value in range(256)])
    warp = Image.frombytes('L', (size[0], 1), bytes(130 if x % 3 == 0 else 127 for x in range(size[0])))
    weft = Image.frombytes('L', (1, size[1]), bytes(126 if y % 3 == 0 else 129 for y in range(size[1])))
    warp = warp.resize(size, Image.Resampling.NEAREST)
    weft = weft.resize(size, Image.Resampling.NEAREST)
    weave = ImageChops.add(warp, weft, offset=-128)
    pattern = ImageChops.add(grain, weave, offset=-128)
    flecks = Image.merge('RGB', (pattern, pattern, pattern))
    return Image.composite(ImageChops.add(field, flecks, offset=-128), field, mask)


def approved_image(background, palette, size, brief_path):
    src = background['src']
    path = local_path(src, brief_path)
    if path.stat().st_size > 80_000_000:
        raise ValueError('background image file must be at most 80 MB')
    source = path.read_bytes()
    with Image.open(BytesIO(source)) as raw:
        if raw.width * raw.height > 32_000_000:
            raise ValueError('background image must contain at most 32 million pixels')
        image = ImageOps.exif_transpose(raw).convert('RGBA')
        # Clamp a centered focal crop to the source edges instead of stretching.
        scale = min(image.width / size[0], image.height / size[1])
        width, height = size[0] * scale, size[1] * scale
        focus_x, focus_y = background.get('focal', [.5, .5])
        x = max(0, min(image.width - width, focus_x * image.width - width / 2))
        y = max(0, min(image.height - height, focus_y * image.height - height / 2))
        crop = (x, y, min(image.width, x + width), min(image.height, y + height))
        fitted = image.resize(size, Image.Resampling.LANCZOS, box=crop)
    field = Image.new('RGB', size, rgb(background['color'], palette))
    field.paste(fitted, mask=fitted.getchannel('A'))
    if overlay := background.get('overlay'):
        wash = Image.new('RGB', size, rgb(overlay['color'], palette))
        field = Image.blend(field, wash, overlay['opacity'])
    return field, {'source': src, 'source_sha256': sha256(source).hexdigest()}


def background_art(background, palette, canvas_pt, brief_path):
    """Return deterministic PNG bytes and provenance for an art background."""
    mode = background['type']
    if mode not in IMAGE_TYPES:
        return None, None
    if not material_available():
        raise ValueError(f'{mode} background requires an available local raster renderer')
    size = image_size(canvas_pt)
    if mode == 'material':
        image = material_image(background, palette, size)
        metadata = {'recipe': background['recipe']}
    else:
        image, metadata = approved_image(background, palette, size, brief_path)
    stream = BytesIO()
    image.save(stream, format='PNG', compress_level=5)
    data = stream.getvalue()
    return data, {'type': mode, 'name': BACKGROUND_NAME, 'size_px': list(size),
                  'sha256': sha256(data).hexdigest(), **metadata}


def art_elements(role, canvas_pt):
    width, height = canvas_pt
    for index, element in enumerate(role.get('art', []), 1):
        x, y, w, h = element['box']
        yield f'{ELEMENT_PREFIX}{index:02d}', element, (width * x, height * y, width * w, height * h)


def paint_background(artist, prepared):
    """Apply a prepared picture and place native art below the editable copy."""
    data, record = prepared
    if data is not None:
        picture = artist.slide.shapes.add_picture(BytesIO(data), Pt(0), Pt(0), Pt(artist.w), Pt(artist.h))
        picture.name = BACKGROUND_NAME
        artist.object_ids.append(BACKGROUND_NAME)
    names = []
    for name, art, size in art_elements(artist.style, (artist.w, artist.h)):
        stroke = art.get('stroke')
        shape = artist.shape(name, *size, art.get('fill', stroke), stroke, kind=KINDS[art['kind']])
        if art['kind'] == 'ring':
            shape.fill.background()
        if stroke:
            shape.line.width = Pt(art.get('width', .65))
        names.append(name)
    return {'background': record, 'elements': names}


def same_bounds(properties, box):
    if properties is None:
        return False
    offset = properties.find('a:xfrm/a:off', NS)
    extent = properties.find('a:xfrm/a:ext', NS)
    if offset is None or extent is None:
        return False
    if properties.find('a:xfrm', NS).get('rot', '0') != '0':
        return False
    actual = (offset.get('x'), offset.get('y'), extent.get('cx'), extent.get('cy'))
    return None not in actual and all(abs(int(emu) - int(Pt(pt))) <= 2 for emu, pt in zip(actual, box))


def color_value(properties, path):
    match = properties.find(path, NS)
    return match.get('val', '').upper() if match is not None else None


def verify_page_art(nodes, shapes, archive, background, role, palette, canvas_pt, brief_path):
    """Read back native geometry and match the actual embedded background bytes."""
    faults = []
    _, expected = background_art(background, palette, canvas_pt, brief_path)
    actual = [shape for shape in shapes if shape['name'] == BACKGROUND_NAME]
    if expected is not None:
        if len(actual) != 1 or not shapes or shapes[0]['name'] != BACKGROUND_NAME:
            faults.append('expected unique full-slide background picture behind the native content')
        else:
            media = actual[0].get('media_part')
            if actual[0]['type'] != 'pic' or not media or sha256(archive.read(media)).hexdigest() != expected['sha256']:
                faults.append('embedded background media differs from the requested image or material')
            pictures = nodes.get(BACKGROUND_NAME, [])
            if len(pictures) != 1 or not same_bounds(pictures[0].find('p:spPr', NS), (0, 0, *canvas_pt)):
                faults.append('background picture does not cover the complete slide')
            elif pictures[0].find('p:blipFill/a:srcRect', NS) is not None:
                crop = pictures[0].find('p:blipFill/a:srcRect', NS)
                if any(int(value) for value in crop.attrib.values()):
                    faults.append('background picture has an undeclared extra crop')
    elif actual:
        faults.append('native background was replaced by an undeclared picture')
    expected_names = []
    for name, art, size in art_elements(role, canvas_pt):
        expected_names.append(name)
        actual_nodes = nodes.get(name, [])
        if len(actual_nodes) != 1:
            faults.append(f'{name} missing or ambiguous')
            continue
        properties = actual_nodes[0].find('p:spPr', NS)
        if not same_bounds(properties, size):
            faults.append(f'{name} geometry differs from contract')
            continue
        preset = properties.find('a:prstGeom', NS)
        wanted = 'rect' if art['kind'] == 'rect' else 'ellipse'
        if preset is None or preset.get('prst') != wanted:
            faults.append(f'{name} is not the declared native shape')
        if art['kind'] == 'ring':
            if properties.find('a:noFill', NS) is None:
                faults.append(f'{name} ring is not transparent')
        elif color_value(properties, 'a:solidFill/a:srgbClr') != require_color(art['fill'], palette):
            faults.append(f'{name} fill differs from contract')
        line = properties.find('a:ln', NS)
        if art.get('stroke'):
            if (line is None or color_value(line, 'a:solidFill/a:srgbClr') != require_color(art['stroke'], palette)
                    or abs(int(line.get('w', '0')) - int(Pt(art.get('width', .65)))) > 2):
                faults.append(f'{name} stroke differs from contract')
        elif line is None or line.find('a:noFill', NS) is None:
            faults.append(f'{name} has an undeclared stroke')
    if [shape['name'] for shape in shapes if shape['name'].startswith(ELEMENT_PREFIX)] != expected_names:
        faults.append('native art inventory or layering differs from contract')
    base_count = int(expected is not None)
    if [shape['name'] for shape in shapes[base_count:base_count + len(expected_names)]] != expected_names:
        faults.append('native art must remain below the content objects')
    return expected['sha256'] if expected else None, faults
