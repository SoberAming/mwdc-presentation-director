"""Compare planned backgrounds and icons with objects embedded on final PPTX pages."""
import argparse
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'quality'))
from deck_parts import NS, file_sha, node_name, presentation, relations, sha


def text_of(node):
    return ''.join(t.text or '' for t in node.findall('.//a:t', NS))


def named_shapes(root):
    found = {}
    tree = root.find('p:cSld/p:spTree', NS)
    for node in tree.iter():
        if node_name(node.tag) not in ('sp', 'pic', 'cxnSp', 'grpSp', 'graphicFrame'):
            continue
        prop = node.find('*/p:cNvPr', NS)
        if prop is not None:
            found.setdefault(prop.get('name'), []).append((prop, node))
    return found


def unique(names, name):
    hits = names.get(name, [])
    if len(hits) != 1:
        raise ValueError(f'{name!r} resolves to {len(hits)} objects')
    prop, node = hits[0]
    if prop.get('hidden') in ('1','true'):
        raise ValueError(f'{name!r} is hidden')
    return node


def embedded(z, node, rels):
    assets = {}
    for child in node.iter():
        rid = child.get('{%s}embed' % NS['r'])
        if rid:
            part = rels.get(rid, '')
            if part not in z.namelist():
                raise ValueError('embedded asset is missing: ' + rid)
            assets[part] = sha(z.read(part))
    return assets


def check_hash(spec, assets):
    expected = spec.get('sha256')
    if expected is not None and str(expected).lower() not in assets.values():
        raise ValueError('embedded asset differs from planned SHA-256')


def effective_background(z, slide, root):
    part = slide
    for parent in ('slideLayouts', 'slideMasters', None):
        bg = root.find('p:cSld/p:bg', NS)
        if bg is not None:
            return part, bg
        if not parent:
            break
        targets = [p for p in relations(z, part).values() if p.startswith('ppt/' + parent + '/')]
        if len(targets) != 1:
            break
        part = targets[0]
        root = ET.fromstring(z.read(part))
    return part, None


def slide_cover(root, size):
    tree = root.find('p:cSld/p:spTree', NS)
    for shape in tree:
        prop = shape.find('*/p:cNvPr', NS)
        xfrm = shape.find('p:spPr/a:xfrm', NS)
        if prop is None or xfrm is None or prop.get('hidden') in ('1','true'):
            continue
        origin, extent = xfrm.find('a:off', NS), xfrm.find('a:ext', NS)
        if origin is None or extent is None:
            continue
        x, y = int(origin.get('x')), int(origin.get('y'))
        w, h = int(extent.get('cx')), int(extent.get('cy'))
        if x > size[0]*.005 or y > size[1]*.005 or x+w < size[0]*.995 or y+h < size[1]*.995:
            continue
        if node_name(shape.tag) == 'pic':
            return prop.get('name')
        geom = shape.find('p:spPr/a:prstGeom', NS)
        if geom is not None and geom.get('prst') == 'rect':
            for fill in shape.find('p:spPr', NS):
                if node_name(fill.tag) in ('solidFill','gradFill','pattFill','blipFill'):
                    alpha = [int(v.get('val')) for v in fill.findall('.//a:alpha', NS)]
                    if not alpha or max(alpha) > 0:
                        return prop.get('name')
    return None


def check_background(z, slide, root, names, spec, size):
    kind = spec['kind']
    fills = {'solid':'solidFill', 'gradient':'gradFill', 'pattern':'pattFill', 'photo':'blipFill', 'material':'blipFill'}
    if kind not in {*fills, 'inherited'}:
        raise ValueError('unknown background kind: '+str(kind))
    part = slide
    if spec.get('object'):
        node = unique(names, spec['object'])
        if kind == 'inherited':
            raise ValueError('inherited refers to layout/master, not a slide object')
        properties = node.find('p:spPr', NS)
        tag = node_name(node.tag)
    else:
        part, node = effective_background(z, slide, root)
        if kind == 'inherited':
            if part == slide and node is not None:
                raise ValueError('page has an explicit local background')
            if part == slide and node is None:
                raise ValueError('no layout/master part resolved')
            cover = slide_cover(root, size)
            if cover:
                raise ValueError('local full-page graphic requires explicit layer review: '+cover)
            return {'kind': kind, 'source': part, 'requires_render': True}
        if node is None:
            raise ValueError('explicit fill not found; use inherited and check rendered layout')
        properties = node.find('p:bgPr', NS)
        tag = 'native-background'
    assets = embedded(z, node, relations(z, part))
    check_hash(spec, assets)
    direct_fill = properties.find('a:'+fills[kind], NS) if properties is not None else None
    # Named transferred artwork may be a picture, a picture fill or native decorative group.
    media_layer = bool(assets) and kind in ('gradient','pattern','photo','material')
    drawn_group = tag == 'grpSp' and kind in ('pattern','material') and any(
        node.find('.//a:'+geometry, NS) is not None for geometry in ('prstGeom','custGeom'))
    if direct_fill is None and not (media_layer or drawn_group):
        raise ValueError(f'{kind} is missing its planned fill or graphic')
    if kind == 'gradient' and direct_fill is not None:
        stops = direct_fill.findall('a:gsLst/a:gs', NS)
        colors = {tuple((element.tag, tuple(sorted(element.attrib.items()))) for element in stop[0].iter())
                  for stop in stops if len(stop)}
        if len(colors) < 2 or len({stop.get('pos') for stop in stops}) < 2:
            raise ValueError('gradient needs at least two distinct stops with different colors or opacity')
    if kind == 'photo' and not assets:
        raise ValueError('photo background has no embedded media')
    if kind == 'material' and direct_fill is not None and not assets:
        raise ValueError('material picture fill has no embedded media')
    if spec.get('color'):
        color = direct_fill.find('a:srgbClr', NS) if direct_fill is not None else None
        if color is None or color.get('val','').upper() != spec['color'].lstrip('#').upper():
            raise ValueError('explicit background RGB differs or is theme-referenced')
    return {'kind':kind, 'source':part, 'object':spec.get('object'), 'embedded':assets}


def check_icon(z, rels, names, spec, page_text):
    name = spec['object']
    if not str(spec['meaning']).strip() or not str(spec['label']).strip():
        raise ValueError('provide icon meaning and a visible label')
    node = unique(names, name)
    tag = node_name(node.tag)
    assets = embedded(z, node, rels)
    check_hash(spec, assets)
    if tag == 'pic' and not assets:
        raise ValueError('icon picture has no embedded media')
    if tag not in ('sp','grpSp','pic') or (tag == 'sp' and node.find('p:nvSpPr/p:cNvSpPr[@txBox="1"]', NS) is not None):
        raise ValueError('expected a picture, drawn shape or native icon group')
    if spec.get('label_object'):
        page_text = [text_of(unique(names, spec['label_object']))]
    if not any(spec['label'] in line for line in page_text):
        raise ValueError('visible label is missing: '+spec['label'])
    return {'object':name, 'meaning':spec['meaning'], 'label':spec['label'], 'type':tag, 'embedded':assets}


def audit(deck, plan):
    rows = plan if isinstance(plan, list) else plan['pages']
    checks, issues, seen = [], [], set()
    with ZipFile(deck) as z:
        slides, size = presentation(z)
        for row in rows:
            if 'background' not in row and 'icons' not in row:
                continue
            page = row['page'] if 'page' in row else row['slide']
            if type(page) != int or not 1 <= page <= len(slides) or page in seen:
                raise ValueError(f'invalid or repeated page {page}')
            seen.add(page)
            slide = slides[page-1]
            root = ET.fromstring(z.read(slide))
            names = named_shapes(root)
            text = [text_of(p) for p in root.findall('.//a:p', NS)]
            row_check = {'page':page}
            if 'background' in row:
                try:
                    row_check['background'] = check_background(z, slide, root, names, row['background'], size)
                except (ValueError, KeyError) as error:
                    issues.append(f'page {page} background: {error}')
            if 'icons' in row:
                row_check['icons'] = []
                used = set()
                for icon in row['icons']:
                    try:
                        if icon['object'] in used:
                            raise ValueError('repeated icon object')
                        used.add(icon['object'])
                        row_check['icons'].append(check_icon(z, relations(z, slide), names, icon, text))
                    except (ValueError, KeyError) as error:
                        issues.append(f'page {page} icon {icon.get("object","?")}: {error}')
            checks.append(row_check)
    if not checks:
        issues.append('no planned pages checked')
    return {'deck_sha256':file_sha(deck), 'status':'failed' if issues else 'planned_objects_verified',
            'pages':checks, 'issues':issues}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('deck', type=Path)
    p.add_argument('plan', type=Path)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    if args.out.resolve() in (args.deck.resolve(), args.plan.resolve()):
        p.error('Write the report to a file separate from the presentation and plan.')
    try:
        result = audit(args.deck, json.loads(args.plan.read_text(encoding='utf-8-sig')))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
    except (OSError, KeyError, TypeError, ValueError, AttributeError, BadZipFile, ET.ParseError) as error:
        p.error(str(error))
    print(result['status'], '-', len(result['pages']), 'pages;', len(result['issues']), 'issues')
    sys.exit(int(bool(result['issues'])))
