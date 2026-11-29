"""Editable hub and two-axis layouts from explicitly declared relationships."""

from math import ceil, isfinite

from pptx.enum.text import MSO_ANCHOR, PP_ALIGN


COMPOSITIONS = {'hub', 'matrix'}


def _label(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{field} must be nonempty text')
    return value


def _axis(relation, field):
    axis = relation.get(field)
    if not isinstance(axis, list) or not 2 <= len(axis) <= 4:
        raise ValueError(f'matrix needs two to four {field}')
    keys = set()
    for entry in axis:
        if not isinstance(entry, dict):
            raise ValueError(f'matrix {field} must declare id and title')
        key = _label(entry.get('id'), f'{field} ID')
        _label(entry.get('title'), f'{field} title')
        if key in keys:
            raise ValueError(f'matrix {field} IDs must be unique')
        keys.add(key)
    return keys


def validate_structure(page, style, relation):
    """Validate references and semantics before placing any native objects."""
    kind = style['composition']
    if kind not in COMPOSITIONS:
        raise ValueError(f'unsupported structure: {kind}')
    if not isinstance(relation, dict):
        raise ValueError(f'{kind} relationships must be a mapping')
    ids = {item['id'] for item in page['items']}
    if kind == 'hub':
        center = _label(relation.get('center'), 'hub center')
        if center not in ids or not 3 <= len(ids) <= 5:
            raise ValueError('hub requires a named center item and two to four branches')
        edges = relation.get('edges')
        if not isinstance(edges, list) or len(edges) != len(ids) - 1:
            raise ValueError('hub requires one declared edge per branch')
        branches = set()
        for edge in edges:
            if not isinstance(edge, dict):
                raise ValueError('hub edges must declare from, to and optional directed')
            origin = _label(edge.get('from'), 'hub edge origin')
            target = _label(edge.get('to'), 'hub edge target')
            branch = target if origin == center else origin if target == center else None
            if branch not in ids - {center} or branch in branches:
                raise ValueError('hub edges must join the center to each branch exactly once')
            if type(edge.get('directed', False)) is not bool:
                raise ValueError('hub edge directed must be boolean')
            if 'meaning' in edge:
                _label(edge['meaning'], 'hub edge meaning')
            branches.add(branch)
        gutter = style.get('gutter', 36)
        if type(gutter) not in (int, float) or not isfinite(gutter) or gutter < 14:
            raise ValueError('hub gutter must be at least 14 pt for its visible connectors')
        return

    rows, columns = _axis(relation, 'rows'), _axis(relation, 'columns')
    cells = relation.get('cells')
    if relation.get('edges') or not isinstance(cells, list) or not cells:
        raise ValueError('matrix requires cell placements and has no directed or connecting edges')
    placed, occupied = set(), set()
    for cell in cells:
        if not isinstance(cell, dict):
            raise ValueError('matrix cells must declare an item, row and column')
        item = _label(cell.get('item'), 'matrix cell item ID')
        row = _label(cell.get('row'), 'matrix cell row ID')
        column = _label(cell.get('column'), 'matrix cell column ID')
        if item not in ids or item in placed or row not in rows or column not in columns:
            raise ValueError('matrix cells must use distinct, declared items and valid axis IDs')
        if (row, column) in occupied:
            raise ValueError('matrix cells cannot share a position')
        placed.add(item)
        occupied.add((row, column))
    if ids != placed:
        raise ValueError('matrix must place every brief item exactly once')


def expected_edges(style, relation):
    """Canonical association semantics for independent package verification."""
    if style['composition'] != 'hub':
        return []
    return [{'from': 'item-' + edge['from'], 'to': 'item-' + edge['to'],
             'directed': edge.get('directed', False)} for edge in relation['edges']]


def expected_axis_copy(style, relation):
    """Text expected in editable matrix header objects, keyed by object name."""
    if style['composition'] != 'matrix':
        return {}
    return {f'matrix-{prefix}-{entry["id"]}': entry['title']
            for axis, prefix in (('rows', 'row'), ('columns', 'column')) for entry in relation[axis]}


def _item(painter, item, bounds, *, highlighted=False, compact=False):
    name = 'item-' + item['id']
    panel = painter.accent if highlighted else painter.style['panel']
    shape = painter.shape(name, *bounds, panel, painter.accent if highlighted else painter.rule)
    ink = ('night' if painter.dark else 'white') if highlighted else painter.ink
    muted = ink if highlighted else painter.muted
    node = painter.type['node'] - (2 if compact else 0)
    body = painter.type['body'] - (2 if compact else 0)
    segments = [(item['title'], node, ink, 'title', True, 4 if compact else 7)]
    if item['body']:
        segments.append((item['body'], body, muted, 'body', False, 0))
    painter.put(shape.text_frame, segments, align=PP_ALIGN.CENTER if highlighted else PP_ALIGN.LEFT,
                vertical=MSO_ANCHOR.MIDDLE, inset=8 if compact else 12)


def _hub(painter, relation):
    center = relation['center']
    items = {item['id']: item for item in painter.page['items']}
    branches = [item for item in items if item != center]
    span, start = painter.span, painter.x
    gutter = painter.style.get('gutter', 36)
    top, bottom = painter.guide['body_top'], painter.guide['body_bottom']
    available = bottom - top
    height = min((available - 18) / 2, 112)
    center_width = min(226, span * .27)
    branch_width = (span - center_width) / 2 - gutter
    if min(center_width, branch_width) < 90 or height < 58:
        raise ValueError('hub does not fit body rails at readable size')
    mid = (top + bottom) / 2
    center_x = start + branch_width + gutter
    _item(painter, items[center], (center_x, mid - height / 2, center_width, height), highlighted=True)
    split = ceil(len(branches) / 2)
    facing = {}
    for group, x, side, port in ((branches[:split], start, 'left', 'right'),
                                 (branches[split:], start + span - branch_width, 'right', 'left')):
        for index, branch in enumerate(group):
            y = mid - height / 2 if len(group) == 1 else mid - height - 9 + index * (height + 18)
            _item(painter, items[branch], (x, y, branch_width, height))
            facing[branch] = (side, port)
    tree = painter.slide.shapes._spTree
    objects = painter.shape_map(tree)
    for declared, expected in zip(relation['edges'], expected_edges(painter.style, relation)):
        outward = declared['from'] == center
        branch = declared['to'] if outward else declared['from']
        ports = facing[branch] if outward else facing[branch][::-1]
        edge = dict(expected, slide=painter.number, edge='link-hub-' + branch, connection='native',
                    meaning=declared.get('meaning', 'hub association'), route='straight',
                    from_port=ports[0], to_port=ports[1], width_pt=1.4, color=painter.spec['palette'][painter.accent])
        painter.draw_link(tree, objects, edge)
        painter.edges.append(edge)
        painter.object_ids.append(edge['edge'])


def _matrix(painter, relation):
    span, x = painter.span, painter.x
    top, bottom = painter.guide['body_top'], painter.guide['body_bottom']
    rows, columns = relation['rows'], relation['columns']
    cells = {(cell['row'], cell['column']): cell['item'] for cell in relation['cells']}
    items = {item['id']: item for item in painter.page['items']}
    gap, header = 5, 40
    row_axis = min(145, span * .18)
    width = (span - row_axis - gap * len(columns)) / len(columns)
    height = (bottom - top - header - gap * len(rows)) / len(rows)
    if min(row_axis, width) < 80 or height < 41:
        raise ValueError('matrix does not fit body rails at readable size')

    def axis_label(name, title, bounds):
        shape = painter.shape(name, *bounds, painter.accent)
        ink = 'night' if painter.dark else 'white'
        segments = [(title, painter.type['node'] - 1, ink, 'title', True, 0)]
        painter.put(shape.text_frame, segments, align=PP_ALIGN.CENTER, vertical=MSO_ANCHOR.MIDDLE, inset=7)

    for j, column in enumerate(columns):
        cell_x = x + row_axis + gap + j * (width + gap)
        axis_label('matrix-column-' + column['id'], column['title'], (cell_x, top, width, header))
    for i, row in enumerate(rows):
        cell_y = top + header + gap + i * (height + gap)
        axis_label('matrix-row-' + row['id'], row['title'], (x, cell_y, row_axis, height))
        for j, column in enumerate(columns):
            cell_x = x + row_axis + gap + j * (width + gap)
            bounds = (cell_x, cell_y, width, height)
            item = cells.get((row['id'], column['id']))
            if item is not None:
                _item(painter, items[item], bounds, compact=True)
            else:
                painter.shape(f'matrix-empty-{i}-{j}', *bounds, painter.style['panel'], painter.rule)


def draw_structure(painter, relation):
    """Paint the selected layout with PagePainter's native editable primitives."""
    {'hub': _hub, 'matrix': _matrix}[painter.style['composition']](painter, relation)
