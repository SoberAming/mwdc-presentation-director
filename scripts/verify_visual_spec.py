#!/usr/bin/env python3
"""Read back a visual-spec build. A structural pass still needs rendered review."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from inspect_pptx import inventory
from native_links import shape_map
from pptx_audit import NS, audit, check_report_path, parse, pos, write_report
import visual_spec_art
import visual_spec_structures


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def normalize(value):
    return ''.join(value.split())


def asset_paths(folder, pages):
    result = {}
    for page in pages:
        asset = page.get('asset')
        if not asset:
            continue
        resolved = (folder / asset).resolve()
        if Path(asset).is_absolute() or not resolved.is_relative_to(folder):
            raise ValueError('Asset must resolve inside the brief folder.')
        result[asset] = resolved
    return result


def read_background(root):
    properties = root.find('p:cSld/p:bg/p:bgPr', NS)
    if properties is None:
        return None
    gradient = properties.find('a:gradFill', NS)
    if gradient is not None:
        direction = gradient.find('a:lin', NS)
        stops = gradient.findall('a:gsLst/a:gs', NS)
        return {
            'type': 'gradient',
            'colors': [color.get('val').upper() for color in gradient.findall('a:gsLst/a:gs/a:srgbClr', NS)],
            'positions': [int(item.get('pos')) for item in stops],
            'angle': (-int(direction.get('ang', '0')) / 60000) % 360 if direction is not None else None,
        }
    solid = properties.find('a:solidFill/a:srgbClr', NS)
    return {'type': 'solid', 'colors': [solid.get('val').upper()]} if solid is not None else None


def verify_title(objects, style, spec, faults):
    title = objects.get('page-title', [])
    if len(title) != 1:
        faults.append('page-title is missing or ambiguous')
        return
    node = title[0]
    coordinates = pos(node)
    cover = style['composition'] == 'cover'
    y = spec['canvas_pt'][1] * .220 if cover else spec['anchors']['title']
    desired = (spec['anchors']['left'], y)
    if coordinates is None or any(abs(actual * 72 - expected) > .05
                                  for actual, expected in zip(coordinates[0][:2], desired)):
        faults.append('title anchor differs from contract')
    style_name = 'cover' if cover else 'title'
    expected_size = round(spec['typography'][style_name] * 100)
    fonts = node.findall('p:txBody/a:p/a:r/a:rPr', NS)
    expected_family = spec['typography']['title_family']
    if not fonts or any(abs(int(run.get('sz', '0')) - expected_size) > 1 or
                        any(run.find('a:' + family, NS) is None or
                            run.find('a:' + family, NS).get('typeface') != expected_family
                            for family in ('latin', 'ea')) for run in fonts):
        faults.append('title type or point size differs from contract')


def matches_background(actual, wanted, palette):
    if actual is None or actual['type'] != wanted['type']:
        return False
    if wanted['type'] == 'solid':
        return actual['colors'] == [palette[wanted['color']].upper()]
    if wanted['type'] != 'gradient' or actual['angle'] is None:
        return False
    # PowerPoint records the angle in integer 1/60000-degree units.
    difference = (actual['angle'] - wanted['angle'] + 180) % 360 - 180
    return (actual['colors'] == [palette[key].upper() for key in wanted['stops']] and
            actual['positions'] == [0, 100000] and abs(difference) <= 0.00002)


def matrix_placement(nodes, relations):
    errors = []
    for cell in relations['cells']:
        names = ('item-' + cell['item'], 'matrix-row-' + cell['row'], 'matrix-column-' + cell['column'])
        shapes = [nodes.get(name, []) for name in names]
        if any(len(items) != 1 for items in shapes):
            errors.append('matrix cell or axis label missing: ' + cell['item'])
            continue
        coordinates = [pos(items[0]) for items in shapes]
        if any(value is None for value in coordinates):
            errors.append('matrix cell or axis has unreadable position: ' + cell['item'])
            continue
        actual = coordinates[0][0]
        row, column = (value[0] for value in coordinates[1:])
        center_x, center_y = actual[0] + actual[2] / 2, actual[1] + actual[3] / 2
        if not (row[1] <= center_y <= row[1] + row[3] and column[0] <= center_x <= column[0] + column[2]):
            errors.append('matrix cell is outside its declared row or column: ' + cell['item'])
    return errors


def verify_page(archive, slide, source, recorded, spec, relationships, hashes, brief_path):
    number = source['number']
    faults = []
    root = parse(archive, slide['part'])
    nodes = shape_map(root.find('p:cSld/p:spTree', NS))
    style = spec['roles'][source['role']]
    wanted = spec['backgrounds'][style['background']]
    background = read_background(root)
    underlying = {'type': 'solid', 'color': wanted['color']} if wanted['type'] in {'material', 'image'} else wanted
    if not matches_background(background, underlying, spec['palette']):
        faults.append('native fill or gradient differs from contract')
    artwork_sha, art_errors = visual_spec_art.verify_page_art(nodes, slide['shapes'], archive, wanted, style,
                                                              spec['palette'], spec['canvas_pt'], brief_path)
    faults.extend(art_errors)
    if recorded['page'] != number or recorded['role'] != source['role'] or recorded['applied_role'] != style \
            or recorded['applied_background'] != wanted:
        faults.append('page selection in receipt differs from brief or contract')
    if Counter(shape['name'] for shape in slide['shapes']) != Counter(recorded['native_objects']) \
            or any(len(items) != 1 for items in nodes.values()):
        faults.append('native object inventory differs from receipt or has duplicate names')
    if any(item.find('*/p:cNvPr', NS).get('hidden') in {'true', '1'} for objects in nodes.values() for item in objects):
        faults.append('deck contains hidden objects')
    if root.get('show') in {'false', '0'}:
        faults.append('slide is hidden')
    verify_title(nodes, style, spec, faults)
    copy = {shape['name']: normalize(shape['text']) for shape in slide['shapes']}
    for field in ('title', 'lead', 'note', 'footer'):
        source_key = 'footer' if field == 'footer' else 'page-' + field
        if copy.get(source_key, '') != normalize(source[field]):
            faults.append(f'{field} differs from brief')
    for item in source['items']:
        key = 'item-' + item['id']
        keys = (key, *(key + ending for ending in ('-title', '-body', '-label', '-value')))
        actual = ''.join(copy.get(name, '') for name in keys)
        if normalize(item['title'] + item['body']) != actual:
            faults.append(f'item {item["id"]!r} differs from brief')
    if style['composition'] == 'matrix':
        for name, expected in visual_spec_structures.expected_axis_copy(style, relationships).items():
            if copy.get(name) != normalize(expected):
                faults.append('matrix axis copy differs from the brief: ' + name)
        faults.extend(matrix_placement(nodes, relationships))
    pictures = [shape.get('media_part') for shape in slide['shapes'] if shape['type'] == 'pic']
    realized_assets = [sha256(archive.read(part)).hexdigest() if part else None for part in pictures]
    expected_assets = ([artwork_sha] if artwork_sha else []) + ([hashes[source['asset']]] if source.get('asset') else [])
    if realized_assets != expected_assets:
        faults.append('embedded original differs from the asset specified for this page')
    edges = recorded['edges']
    if style['composition'] in visual_spec_structures.COMPOSITIONS:
        declarations = visual_spec_structures.expected_edges(style, relationships)
        expected_edges = [(edge['from'], edge['to'], edge['directed']) for edge in declarations]
    else:
        expected_edges = [('item-' + origin, 'item-' + target, True) for origin, target in relationships.get('edges', [])]
    if [(edge['from'], edge['to'], edge['directed']) for edge in edges] != expected_edges or \
            any(edge['slide'] != number or edge['connection'] != 'native' for edge in edges):
        faults.append('native edge declaration differs from the brief relationships')
    actual_edges = {shape['name'] for shape in slide['shapes'] if shape['type'] == 'cxnSp'}
    if actual_edges != {edge['edge'] for edge in edges}:
        faults.append('native connector inventory differs from the receipt')
    return {'page': number, 'background': background, 'background_picture_sha256': artwork_sha, 'errors': faults}, edges


def verify(args, brief, paths):
    spec, receipt = load(args.contract), load(args.receipt)
    errors, pages, edges = [], [], []
    if receipt.get('status') != 'built':
        errors.append('receipt does not identify a completed build')
    fingerprints = {key: digest(getattr(args, filename)) for key, filename in
                    (('brief_sha256', 'brief'), ('contract_sha256', 'contract'), ('pptx_sha256', 'deck'))}
    for key, value in fingerprints.items():
        if receipt.get(key) != value:
            errors.append(f'{key} differs from the build receipt')
    for field in ('canvas_pt', 'anchors', 'palette', 'typography'):
        if spec[field] != receipt.get('used_' + field):
            errors.append(f'{field} differs from the contract recorded at build time')
    hashes = {key: digest(path) for key, path in paths.items()}
    if hashes != receipt.get('assets'):
        errors.append('approved original asset fingerprints differ from the receipt')
    deck = inventory(args.deck)
    if any(abs(actual * 72 - expected) > .05
           for actual, expected in zip(deck['size_inches'], spec['canvas_pt'])):
        errors.append('actual canvas dimensions differ from contract')
    relation = brief.get('relationships', {})
    if not len(brief['pages']) == len(deck['slides']) == len(receipt['pages']):
        errors.append('page counts differ between document, brief and receipt')
    with ZipFile(args.deck) as archive:
        for source, slide, recorded in zip(brief['pages'], deck['slides'], receipt['pages']):
            source = dict(source, footer=brief['footer'])
            row, page_edges = verify_page(archive, slide, source, recorded, spec,
                                          relation.get(str(source['number']), {}), hashes, args.brief)
            pages.append(row)
            errors.extend(f"page {row['page']}: {fault}" for fault in row['errors'])
            edges.extend(page_edges)
    structure = audit(args.deck, {'edges': edges})
    errors.extend(structure['errors'])
    return {**fingerprints, 'status': 'FAIL' if errors else 'PASS_STRUCTURAL_ONLY', 'errors': errors,
            'warnings': structure['warnings'], 'edges_checked': structure['edges_checked'], 'pages': pages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('brief', 'contract', 'deck', 'receipt'):
        parser.add_argument('--' + field, required=True, type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    try:
        check_report_path(args.out, args.brief, args.contract, args.deck, args.receipt)
        brief = load(args.brief)
        paths = asset_paths(args.brief.resolve().parent, brief['pages'])
        check_report_path(args.out, *paths.values())
        if args.out:
            contract = load(args.contract)
            backgrounds = (contract['backgrounds'][contract['roles'][page['role']]['background']]
                           for page in brief['pages'])
            check_report_path(args.out, *(visual_spec_art.local_path(background['src'], args.brief)
                                         for background in backgrounds if background['type'] == 'image'))
        report = verify(args, brief, paths)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, ParseError, BadZipFile) as exc:
        print(json.dumps({'status': 'FAIL', 'errors': [str(exc)]}, ensure_ascii=False))
        return 1
    value = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        write_report(args.out, value)
    print(value)
    return 1 if report['errors'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
