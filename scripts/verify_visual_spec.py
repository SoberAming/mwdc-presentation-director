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
import viewing_layout
import reference_cases
import visual_background_policy
import visual_spec_art
import visual_spec_structures
from visual_spec_type import select_faces, validate_faces


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def normalize(value):
    return ''.join(value.split())


def asset_paths(folder, pages):
    result = {}
    for asset in (name for page in pages for name in (page.get('asset'), (page.get('figure') or {}).get('src'))):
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


def matches_faces(runs, faces, size=None):
    return bool(runs) and all(
        (size is None or abs(int(run.get('sz', '0')) - size) <= 1) and
        all(run.find('a:' + script, NS) is not None and
            run.find('a:' + script, NS).get('typeface') == face for script, face in faces.items())
        for run in runs)


def verify_title(objects, style, spec, faults, view=None):
    title = objects.get('page-title', [])
    if len(title) != 1:
        faults.append('page-title is missing or ambiguous')
        return
    node = title[0]
    coordinates = pos(node)
    cover = style['composition'] == 'cover'
    y = spec['canvas_pt'][1] * .220 if cover else spec['anchors']['title']
    desired = view['title_box'] if view else (spec['anchors']['left'], y)
    if coordinates is None or any(abs(actual * 72 - expected) > .05
                                  for actual, expected in zip(coordinates[0], desired)):
        faults.append('title anchor differs from contract')
    style_name = 'cover' if cover else 'title'
    expected_size = round((view['title_size'] if view else spec['typography'][style_name]) * 100)
    fonts = node.findall('p:txBody/a:p/a:r/a:rPr', NS)
    if not matches_faces(fonts, select_faces(spec['typography'], 'title'), expected_size):
        faults.append('title type or point size differs from contract')


def verify_body_faces(nodes, source, style, typography, relationships, faults):
    """Check the actual native runs where the contract enables role-based faces."""
    if not typography.get('faces'):
        return

    def check(name, value, family, role=None, paragraph=None):
        if not normalize(value):
            return
        found = nodes.get(name, [])
        texts = found[0].findall('p:txBody/a:p', NS) if len(found) == 1 else []
        if paragraph is not None:
            texts = texts[paragraph:paragraph + 1]
        fonts = [font for container in texts for font in container.findall('a:r/a:rPr', NS)]
        if not matches_faces(fonts, select_faces(typography, family, role)):
            faults.append(f'{name} {role or family} face differs from contract')

    for name, value, family in (('page-lead', source['lead'], 'lead'),
                                ('page-note', source['note'], 'body'),
                                ('footer', source['footer'], 'body')):
        check(name, value, family)
    composition = style['composition']
    for item in source['items']:
        key = 'item-' + item['id']
        if composition in {'pairs', 'bars', 'ledger'}:
            check(key + '-title', item['title'], 'title' if composition == 'ledger' else 'body', 'node')
            if composition == 'bars':
                check(key + '-value', item['body'], 'body', 'number')
            else:
                check(key + '-body', item['body'], 'body')
        else:
            if style.get('presentation') == 'timeline':
                key += '-label'
            check(key, item['title'], 'title', 'node', paragraph=0)
            check(key, item['body'], 'body', paragraph=1)
    for name, value in visual_spec_structures.expected_axis_copy(style, relationships).items():
        check(name, value, 'title', 'node')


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


def verify_page(archive, slide, source, recorded, spec, relationships, hashes, brief_path, plan):
    number = source['number']
    faults = []
    root = parse(archive, slide['part'])
    nodes = shape_map(root.find('p:cSld/p:spTree', NS))
    style = spec['roles'][source['role']]
    reported_policy = recorded.get('background_policy')
    if plan.fallback and isinstance(reported_policy, dict) and reported_policy.get('decision') == 'native_gradient':
        reason = reported_policy.get('reason')
        if reason in visual_background_policy.FALLBACK_REASONS:
            plan = visual_background_policy.use_fallback(plan, reason)
    wanted = plan.settings
    if reported_policy != plan.record:
        faults.append('recorded background policy differs from the resolved brief and contract')
    background = read_background(root)
    underlying = {'type': 'solid', 'color': wanted['color']} if wanted['type'] in {'material', 'image'} else wanted
    if not matches_background(background, underlying, plan.palette):
        faults.append('native fill or gradient differs from contract')
    artwork_sha, art_errors = visual_spec_art.verify_page_art(nodes, slide['shapes'], archive, wanted, style,
                                                              plan.palette, spec['canvas_pt'], brief_path)
    faults.extend(art_errors)
    if plan.record:
        receipt_background = recorded.get('artwork', {}).get('background') or {}
        if receipt_background.get('sha256') != artwork_sha:
            faults.append('background artwork fingerprint in receipt differs from the final slide')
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
    view = viewing_layout.plan(source, source, spec)
    if source.get('_case') != recorded.get('reference_case'):
        faults.append('reference case differs from the reading task and evidence')
    if recorded.get('viewing_layout') != view:
        faults.append('viewing layout receipt differs from the intended reading task')
    verify_title(nodes, style, spec, faults, view)
    if view:
        from viewing_readback import check
        faults.extend(check(view, source, style, nodes, spec, brief_path))
    verify_body_faces(nodes, source, style, spec['typography'], relationships, faults)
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
    expected_assets = [value for value in (artwork_sha, hashes.get((source.get('figure') or {}).get('src')), hashes.get(source.get('asset'))) if value]
    if (source.get('figure') or {}).get('regions'):
        expected_assets.insert(1 if artwork_sha else 0,hashes[source['figure']['src']])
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
    report = {'page': number, 'background': background, 'background_picture_sha256': artwork_sha, 'errors': faults}
    if plan.record:
        report['background_policy'] = plan.record
    return report, edges


def verify(args, brief, paths):
    spec, receipt = load(args.contract), load(args.receipt)
    reference_cases.prepare(brief, spec, getattr(args, 'auto_background',False))
    validate_faces(spec['typography'])
    if receipt.get('font_selection') is not None:
        from plan_visual_fonts import fonts_from_receipt

        fonts_from_receipt(brief, spec, receipt, exact=getattr(args, 'exact_fonts', False))
        validate_faces(spec['typography'])
    auto_background = getattr(args, 'auto_background', False)
    errors, pages, edges = [], [], []
    if receipt.get('status') != 'built':
        errors.append('receipt does not identify a completed build')
    schema = (visual_background_policy.POLICY_SCHEMA
              if visual_background_policy.has_auto_policy(brief, auto_background) else None)
    if receipt.get('background_policy_schema') != schema:
        errors.append('automatic background policy selection differs from the build mode')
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
            source = dict(source, footer=source.get('footer',brief['footer']), viewing_task=viewing_layout.intent(brief))
            plan = visual_background_policy.resolve(brief, spec, source, auto_background)
            row, page_edges = verify_page(archive, slide, source, recorded, spec,
                                          relation.get(str(source['number']), {}), hashes, args.brief, plan)
            pages.append(row)
            errors.extend(f"page {row['page']}: {fault}" for fault in row['errors'])
            edges.extend(page_edges)
    structure = audit(args.deck, {'edges': edges})
    errors.extend(structure['errors'])
    report = {**fingerprints, 'status': 'FAIL' if errors else 'PASS_STRUCTURAL_ONLY', 'errors': errors,
              'warnings': structure['warnings'], 'edges_checked': structure['edges_checked'], 'pages': pages}
    if receipt.get('font_selection') is not None:
        report['font_selection'] = receipt['font_selection']
        report['used_typography'] = spec['typography']
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('brief', 'contract', 'deck', 'receipt'):
        parser.add_argument('--' + field, required=True, type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--auto-background', action='store_true',
                        help='verify the same automatic policy used to build the deck')
    parser.add_argument('--exact-fonts', action='store_true',
                        help='require the authored font contract without automatic planning')
    args = parser.parse_args()
    try:
        check_report_path(args.out, args.brief, args.contract, args.deck, args.receipt)
        brief = load(args.brief)
        paths = asset_paths(args.brief.resolve().parent, brief['pages'])
        check_report_path(args.out, *paths.values())
        if args.out:
            contract = load(args.contract)
            backgrounds = (visual_background_policy.resolve(brief, contract, page, args.auto_background).settings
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
