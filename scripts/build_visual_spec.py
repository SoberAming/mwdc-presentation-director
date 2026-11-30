"""Build editable slides from separate content and visual specifications."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from math import ceil, isfinite
import os
from pathlib import Path, PureWindowsPath
import re
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unicodedata import east_asian_width

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.parts.image import Image
from pptx.util import Pt

from presentation_seed import blank_layout, new_presentation
import viewing_layout
import reference_cases
import evidence_views
import visual_background_policy
import visual_spec_art
import visual_spec_structures
from visual_spec_type import select_faces, validate_faces


COMPOSITIONS = {'cover', 'pairs', 'loop', 'sequence', 'bars', 'ledger'} | visual_spec_structures.COMPOSITIONS
IMAGE_BACKGROUNDS = {'material', 'image'}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    data = path.read_bytes()
    value = json.loads(data.decode('utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError(f'{path.name} must contain a JSON object')
    return value, sha256(data).hexdigest()


def native_links(root):
    roots = (root,) if root else Path(__file__).resolve().parents
    for candidate in roots:
        if (candidate / 'scripts' / 'native_links.py').is_file():
            sys.path.insert(0, str(candidate / 'scripts'))
            from native_links import draw_link, shape_map
            return draw_link, shape_map
    raise ValueError('provide --skill-root for the native connector helper')


def number(value, name, minimum=0, *, allow_equal=False):
    if (type(value) not in (int, float) or not isfinite(value) or value < minimum
            or (not allow_equal and value == minimum)):
        bound = 'at least' if allow_equal else 'greater than'
        raise ValueError(f'{name} must be a finite number {bound} {minimum}')
    return value


def string(value, name, *, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ValueError(f'{name} must be text')
    return value


def palette_ref(palette, value):
    if value not in palette:
        raise ValueError(f'unknown palette token: {value!r}')


def validate_background(background, palette):
    tone = background.get('tone')
    if tone not in {'light', 'dark'} or background.get('motif') not in {None, 'grid'}:
        raise ValueError('background requires a light or dark tone and an optional grid motif')
    if background.get('type') == 'solid':
        palette_ref(palette, background['color'])
    elif background.get('type') == 'gradient':
        stops = background['stops']
        if not isinstance(stops, list) or len(stops) != 2:
            raise ValueError('gradient expects two named palette stops')
        for stop in stops:
            palette_ref(palette, stop)
        number(background['angle'], 'gradient angle', allow_equal=True)
    else:
        raise ValueError('background type must be solid or gradient')


def validate_role(style, page, palette):
    composition = style['composition']
    items = page['items']
    if style.get('title_weight') not in {None, 'regular', 'bold'}:
        raise ValueError('title_weight must be regular or bold')
    if 'highlight' in style:
        palette_ref(palette, style['highlight'])
    presentation = style.get('presentation')
    if presentation is not None and (presentation != 'timeline' or composition != 'sequence'):
        raise ValueError('only sequences support presentation: timeline')
    if composition == 'cover':
        if items:
            raise ValueError('cover cannot render items')
        number(style['title_width'], 'cover title width')
        if 'title_break_after' in style:
            prefix = string(style['title_break_after'], 'title_break_after')
            if not page['title'].startswith(prefix) or len(prefix) == len(page['title']):
                raise ValueError('title_break_after must be a nonfinal title prefix')
        return
    if not items:
        raise ValueError(f'{composition} requires at least one item')
    palette_ref(palette, style['panel'])
    if composition == 'pairs':
        if type(style['columns']) is not int or not 1 <= style['columns'] <= len(items):
            raise ValueError('columns must be a positive integer no greater than the item count')
    if composition in {'pairs', 'loop', 'sequence'} and presentation != 'timeline':
        number(style['gutter'], 'gutter', allow_equal=True)
    if composition in {'loop', 'sequence'} and 'accent_node' in style:
        index = style['accent_node']
        if type(index) is not int or not 1 <= index <= len(items):
            raise ValueError('accent_node must be a one-based item index')
    if composition == 'loop':
        number(style['return_clearance'], 'return_clearance')
    if composition == 'ledger' and not number(style['label_fraction'], 'label_fraction') < 1:
        raise ValueError('label_fraction must be below one')
    if composition == 'bars':
        palette_ref(palette, style['track'])
        palette_ref(palette, style.get('comparison_color', 'muted'))
        focus = page.get('emphasize_items', [])
        if not isinstance(focus, list) or any(not isinstance(key, str) or key not in {i['id'] for i in items} for key in focus):
            raise ValueError('emphasize_items must list item IDs on this page')
        scale = number(style['scale'], 'shared scale')
        for item in items:
            if number(item['value'], f'value for {item["id"]}') > scale:
                raise ValueError(f'data value exceeds shared scale: {item["id"]}')


def validate(brief, spec, auto_background=False):
    if type(spec.get('schema')) is not int or spec['schema'] != 1 or len(spec['canvas_pt']) != 2:
        raise ValueError('expected visual specification schema 1 and a two-value canvas')
    width, height = spec['canvas_pt']
    number(width, 'canvas width')
    number(height, 'canvas height')
    anchors = spec['anchors']
    for key in ('left', 'right', 'title', 'lead', 'body_top', 'body_bottom', 'note', 'footer'):
        number(anchors[key], f'{key} anchor', allow_equal=key in {'left', 'right'})
    if not (anchors['left'] + anchors['right'] < width and
            anchors['title'] < anchors['lead'] < anchors['body_top'] < anchors['body_bottom'] <
            anchors['note'] < anchors['footer'] < height):
        raise ValueError('invalid canvas rails')
    palette = spec['palette']
    for name, value in palette.items():
        if not isinstance(value, str) or not re.fullmatch('[0-9A-Fa-f]{6}', value):
            raise ValueError(f'invalid RGB: {name}')
    typography = spec['typography']
    for key in ('title_family', 'body_family', 'lead_family'):
        string(typography[key], key)
    validate_faces(typography)
    for key in ('cover', 'title', 'lead', 'node', 'body', 'note', 'footer'):
        number(typography[key], f'{key} font size', 2 if key in {'node', 'body'} else 0)
    string(brief['project'], 'project')
    string(brief['footer'], 'footer', allow_empty=True)
    pages = brief['pages']
    if not isinstance(pages, list) or not pages:
        raise ValueError('brief must contain at least one page')
    relations = brief.get('relationships', {})
    if not isinstance(relations, dict) or set(relations).difference(str(n) for n in range(1, len(pages) + 1)):
        raise ValueError('relationships keys must be one-based page numbers')
    plans = []
    for index, page in enumerate(pages, 1):
        style = spec['roles'][page['role']]
        viewing_layout.plan(brief, page, spec)
        string(page.get('footer', brief['footer']), 'footer', allow_empty=True)
        if type(page['number']) is not int or index != page['number'] or style['composition'] not in COMPOSITIONS:
            raise ValueError(f'invalid role or page order: {index}')
        string(page['title'], 'page title')
        for key in ('lead', 'note'):
            string(page[key], key, allow_empty=True)
        items = page['items']
        if not isinstance(items, list):
            raise ValueError('items must be a list')
        ids = [string(item['id'], 'item ID') for item in items]
        for item in items:
            string(item['title'], 'item title')
            string(item['body'], 'item body', allow_empty=True)
        if len(ids) != len(set(ids)):
            raise ValueError(f'duplicate item IDs on page {index}')
        relation = relations.get(str(index), {})
        edges = relation.get('edges', [])
        if style['composition'] in {'sequence', 'loop'}:
            consecutive = [list(edge) for edge in zip(ids, ids[1:])]
            expected = consecutive + ([[ids[-1], ids[0]]] if style['composition'] == 'loop' and ids else [])
            if len(ids) < 2 or edges != expected:
                raise ValueError(f'page {index} visual routing does not match the declared edges')
        elif style['composition'] in visual_spec_structures.COMPOSITIONS:
            visual_spec_structures.validate_structure(page, style, relation)
        elif edges:
            raise ValueError(f'page {index} has declared edges without a connected composition')
        validate_role(style, page, palette)
        plan = visual_background_policy.resolve(brief, spec, page, auto_background)
        visual_spec_art.validate(plan.settings, style, plan.palette)
        if plan.settings['type'] not in IMAGE_BACKGROUNDS:
            validate_background(plan.settings, plan.palette)
        if plan.fallback:
            validate_background(plan.fallback, plan.palette)
        plans.append(plan)
    return plans


def read_assets(brief, brief_path):
    project = brief_path.resolve().parent
    result = {}
    names = [name for page in brief['pages'] for name in (page.get('asset'), (page.get('figure') or {}).get('src'))]
    for name in names:
        if name is None:
            continue
        name = string(name, 'page asset')
        path = Path(name)
        if path.anchor or PureWindowsPath(name).anchor or ':' in name:
            raise ValueError('page assets must use relative local filenames')
        path = (project / path).resolve()
        if not path.is_relative_to(project) or not path.is_file():
            raise ValueError(f'page asset must be a file within the brief directory: {name}')
        if name not in result:
            data = path.read_bytes()
            image = Image.from_file(BytesIO(data))
            image.ext  # Confirm the image format is supported before building.
            result[name] = data, path, image.size
    return result


def publish(staged_outputs):
    created = []
    try:
        for _, target in staged_outputs:
            with target.open('xb'):
                created.append(target)
        for source, target in staged_outputs:
            os.replace(source, target)
    except OSError:
        for target in created:
            target.unlink(missing_ok=True)
        raise


class PagePainter:
    def __init__(self, slide, brief, content, spec, bind_helpers, background_plan, authoring_defaults=False):
        self.slide = slide
        self.page = content
        self.number = content['number']
        self.view = viewing_layout.plan(brief, content, spec)
        self.footer = content.get('footer', brief['footer'])
        self.spec = spec
        self.authoring_defaults = authoring_defaults
        self.guide = spec['anchors']
        self.type = spec['typography']
        self.style = spec['roles'][content['role']]
        self.background = background_plan.settings
        self.palette = background_plan.palette
        self.w, self.h = spec['canvas_pt']
        self.x = self.guide['left']
        self.right = self.w - self.guide['right']
        self.span = self.right - self.x
        self.dark = self.background['tone'] == 'dark'
        self.ink = 'white' if self.dark else 'ink'
        self.muted = 'mist' if self.dark else 'muted'
        self.rule = 'rule_dark' if self.dark else 'rule'
        self.accent = self.style.get('highlight', 'blue_light' if self.dark else 'blue')
        self.draw_link, self.shape_map = bind_helpers
        self.object_ids = []
        self.edges = []
        self.logo = None
        self.art_receipt = None

    def color(self, name):
        return RGBColor.from_string(self.palette[name].upper())

    def check_bounds(self, name, x, y, width, height):
        if (min(x, y) < 0 or min(width, height) <= 0
                or x + width > self.w + .01 or y + height > self.h + .01):
            raise ValueError(f'page {self.number}: {name} does not fit its canvas or rails')

    def shape(self, name, x, y, width, height, fill, outline=None, kind=MSO_AUTO_SHAPE_TYPE.RECTANGLE):
        self.check_bounds(name, x, y, width, height)
        shape = self.slide.shapes.add_shape(kind, Pt(x), Pt(y), Pt(width), Pt(height))
        shape.name = name
        shape.fill.solid()
        shape.fill.fore_color.rgb = self.color(fill)
        if outline:
            shape.line.color.rgb = self.color(outline)
            shape.line.width = Pt(0.65)
        else:
            shape.line.fill.background()
        for effect in shape._element.xpath('./p:style/a:effectRef'):
            effect.set('idx', '0')
        self.object_ids.append(name)
        return shape

    def run(self, paragraph, value, size, color, family, bold, *, face_role=None):
        run = paragraph.add_run()
        run.text = value
        if self.view and face_role == 'title':
            run._r.get_or_add_rPr().set('spc', str(round(100*self.view['tracking_pt'])))
        font = run.font
        faces = select_faces(self.type, family, face_role)
        font.name = faces['latin']
        font.size = Pt(size)
        font.bold = bold
        font.color.rgb = self.color(color)
        east_asian = OxmlElement('a:ea')
        east_asian.set('typeface', faces['ea'])
        run._r.get_or_add_rPr().append(east_asian)

    def put(self, frame, segments, *, align=PP_ALIGN.LEFT, vertical=MSO_ANCHOR.TOP, inset=0,
            face_role=None, top_inset=None):
        frame.clear()
        frame.word_wrap = True
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.vertical_anchor = vertical
        frame.margin_left = frame.margin_right = Pt(inset)
        frame.margin_top = frame.margin_bottom = Pt(inset)
        if top_inset is not None:
            frame.margin_top = Pt(top_inset)
        for index, (value, size, color, family, bold, gap) in enumerate(segments):
            paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            paragraph.alignment = align
            paragraph.line_spacing = self.view['leading'] if self.view and face_role == 'title' else 1.15
            paragraph.space_before = Pt(0)
            paragraph.space_after = Pt(gap)
            if self.authoring_defaults:
                properties = paragraph._p.get_or_add_pPr()
                properties.set('eaLnBrk', '1')
                properties.set('hangingPunct', '1')
            # Title runs inside a multi-part diagram node are node labels.
            self.run(paragraph, value, size, color, family, bold,
                     face_role=face_role if face_role is not None else ('node' if family == 'title' else family))

    def text(self, name, value, x, y, width, height, size, color, *, family='body', bold=False,
             align=PP_ALIGN.LEFT, break_after=None, face_role=None):
        if not value:
            return
        self.check_bounds(name, x, y, width, height)
        shape = self.slide.shapes.add_textbox(Pt(x), Pt(y), Pt(width), Pt(height))
        shape.name = name
        self.object_ids.append(name)
        face_role = face_role or family
        if break_after is None:
            self.put(shape.text_frame, [(line, size, color, family, bold, 0) for line in value.split('\n')],
                     align=align, face_role=face_role)
            return
        if not value.startswith(break_after) or len(value) <= len(break_after):
            raise ValueError('discretionary break must identify an exact nonfinal title prefix')
        self.put(shape.text_frame, [(break_after, size, color, family, bold, 0)], align=align, face_role=face_role)
        paragraph = shape.text_frame.paragraphs[0]
        paragraph.add_line_break()
        self.run(paragraph, value[len(break_after):], size, color, family, bold, face_role=face_role)

    def draw_background(self, prepared):
        paint = self.slide.background.fill
        if self.background['type'] == 'gradient':
            paint.gradient()
            stops = self.background['stops']
            if len(stops) != 2:
                raise ValueError('gradient expects two named palette stops')
            for stop, color in zip(paint.gradient_stops, stops):
                stop.color.rgb = self.color(color)
            paint.gradient_angle = self.background['angle'] % 360
        else:
            paint.solid()
            paint.fore_color.rgb = self.color(self.background['color'])
        self.art_receipt = visual_spec_art.paint_background(self, prepared)
        if self.background.get('motif') == 'grid':
            cols, rows = 7, 7
            start_x, start_y = self.w * 0.69, self.h * 0.055
            step_x, step_y = self.w * 0.04, self.h * 0.057
            color = 'night_inset' if self.dark else 'ghost'
            for index in range(cols):
                self.shape(f'backdrop-grid-column-{index}', start_x + index * step_x, start_y, .50, step_y * (rows-1), color)
            for index in range(rows):
                self.shape(f'backdrop-grid-row-{index}', start_x, start_y + index * step_y, step_x * (cols-1), .50, color)

    def shell(self):
        a, t = self.guide, self.type
        self.shape('header-marker', self.x, a['title'] - 16, 30, 3, self.accent)
        self.text('page-title', self.page['title'], self.x, a['title'], self.span, 54, t['title'], self.ink,
                  family='title', bold=self.style.get('title_weight', 'bold') == 'bold')
        self.text('page-lead', self.page['lead'], self.x, a['lead'], self.span, 44, t['lead'], self.muted,
                  family='lead')
        self.shape('footer-rule', self.x, a['footer'] - 9, self.span, .6, self.rule)
        self.text('footer', self.footer, self.x, a['footer'], self.span, 20, t['footer'], self.muted)

    def note(self):
        if not self.page['note']:
            return
        y = self.guide['note']
        self.shape('note-accent', self.x, y + 3, 2.8, 17, self.accent)
        self.text('page-note', self.page['note'], self.x + 14, y, self.span - 14, 27, self.type['note'], self.muted)

    def asset(self, asset, width, x, y):
        if asset is None:
            return
        data, source, (pixels_w, pixels_h) = asset
        self.check_bounds('official-logo', x, y, width, width * pixels_h / pixels_w)
        self.logo = self.slide.shapes.add_picture(BytesIO(data), Pt(x), Pt(y), width=Pt(width))
        self.logo.name = 'official-logo'
        self.logo._element.nvPicPr.cNvPr.set('descr', source.name)
        self.object_ids.append(self.logo.name)

    def cover(self, asset):
        t = self.type
        self.shape('cover-marker', self.x, self.h * .148, 44, 3.3, self.accent)
        self.text('page-title', self.page['title'], self.x, self.h * .220,
                  min(self.span, self.style['title_width']), self.h * .37, t['cover'], self.ink,
                  family='title', bold=self.style.get('title_weight') == 'bold',
                  break_after=self.style.get('title_break_after'))
        self.text('page-lead', self.page['lead'], self.x, self.h * .653, self.span, 39, t['lead'] + 6,
                  self.accent, family='lead')
        self.shape('cover-rule', self.x, self.h * .813, self.span * .64, .75, self.rule)
        self.text('page-note', self.page['note'], self.x, self.h * .847, self.span * .75, 35, t['note'] + 1, self.muted)
        self.text('footer', self.footer, self.x, self.guide['footer'], self.span, 18, t['footer'], self.muted)
        self.asset(asset, 56, self.right - 56, self.h * .072)

    def pairs(self):
        items, style = self.page['items'], self.style
        columns, gutter = style['columns'], style['gutter']
        rows = ceil(len(items) / columns)
        width = (self.span - (columns - 1) * gutter) / columns
        top, bottom = self.guide['body_top'], self.guide['body_bottom']
        row_gap = 11
        height = (bottom - top - row_gap * (rows - 1)) / rows
        if self.authoring_defaults and rows == 1 and width > 52:
            title_pt, body_pt = self.type['node'], self.type['body'] - 1
            if all(self.line_count(item['title'], title_pt, width - 32) == 1 for item in items):
                body_rows = max(self.line_count(item['body'], body_pt, width - 32) for item in items)
                compact = max(106, 54 + body_rows * body_pt * 1.24)
                if compact < height:
                    top += (height - compact) * .36
                    height = compact
        for index, item in enumerate(items):
            x = self.x + (index % columns) * (width + gutter)
            y = top + (index // columns) * (height + row_gap)
            key = 'item-' + item['id']
            self.shape(key + '-panel', x, y, width, height, style['panel'], self.rule)
            self.shape(key + '-rail', x, y, 3.5, height, self.accent)
            self.text(key + '-title', item['title'], x + 16, y + 10, width - 32, 23, self.type['node'], self.ink,
                      bold=True, face_role='node')
            self.text(key + '-body', item['body'], x + 16, y + 38, width - 32, height - 38, self.type['body'] - 1,
                      self.muted)

    @staticmethod
    def line_count(text, size, width):
        # Conservative estimate for reserving space. Check final breaks in the actual PowerPoint render.
        total = 0
        for line in text.split('\n'):
            units = sum(1 if east_asian_width(char) in {'F', 'W', 'A'} else .64 for char in line)
            total += max(1, ceil(units * size / width))
        return total

    def connected(self, relation, is_loop=False):
        items, style = self.page['items'], self.style
        top, bottom = self.guide['body_top'], self.guide['body_bottom']
        count, gutter = len(items), style['gutter']
        width = (self.span - (count - 1) * gutter) / count
        height = min((bottom - top) * .62, 125 if count > 4 else 144)
        y = top + (16 if is_loop else (bottom - top - height) * .42)
        if is_loop and y + height + style['return_clearance'] > bottom:
            raise ValueError(f'page {self.number}: return line does not fit body rails')
        inset = 10 if count > 4 else 15
        title_pt = self.type['node'] - (2 if count > 4 else 0)
        body_pt = self.type['body'] - (2 if count > 4 else 0)
        top_inset = None
        if self.authoring_defaults and width > 2 * inset:
            inner = width - 2 * inset
            longest = max(title_pt * self.line_count(item['title'], title_pt, inner)
                          + body_pt * self.line_count(item['body'], body_pt, inner) for item in items)
            top_inset = max(inset, (height - 9 - 1.15 * longest) / 2)
        for index, item in enumerate(items, 1):
            emphasized = index == style.get('accent_node')
            key = 'item-' + item['id']
            x = self.x + (index - 1) * (width + gutter)
            shape = self.shape(key, x, y, width, height,
                               self.accent if emphasized else style['panel'], self.accent if emphasized else self.rule)
            ink = ('night' if self.dark else 'white') if emphasized else self.ink
            muted = ink if emphasized else self.muted
            self.put(shape.text_frame, [
                (item['title'], title_pt, ink, 'title', True, 9),
                (item['body'], body_pt, muted, 'body', False, 0),
            ], vertical=MSO_ANCHOR.TOP if top_inset is not None else MSO_ANCHOR.MIDDLE,
                     inset=inset, top_inset=top_inset)
        self.link_objects(relation, is_loop)

    def timeline(self, relation):
        items, style, a = self.page['items'], self.style, self.guide
        count = len(items)
        label_width = min(178, self.span / (count - 1) * 1.22)
        offset = label_width / 2
        spine_y = a['body_top'] + (a['body_bottom'] - a['body_top']) * .49
        spacing = (self.span - 2 * offset) / (count - 1)
        for index, item in enumerate(items):
            x = self.x + offset + index * spacing
            key = 'item-' + item['id']
            upper = index % 2 == 0
            emphasized = index + 1 == style.get('accent_node')
            radius = 5 if emphasized else 3.8
            label_y = spine_y - 91 if upper else spine_y + 36
            leader_y = spine_y - 31 if upper else spine_y
            self.shape(key + '-leader', x - .35, leader_y, .7, 31, self.rule)
            self.shape(key, x - radius, spine_y - radius, radius * 2, radius * 2,
                       self.accent if emphasized else style['panel'], self.accent, kind=MSO_AUTO_SHAPE_TYPE.OVAL)
            self.check_bounds(key + '-label', x - offset, label_y, label_width, 70)
            label = self.slide.shapes.add_textbox(Pt(x - offset), Pt(label_y), Pt(label_width), Pt(70))
            label.name = key + '-label'
            self.object_ids.append(label.name)
            self.put(label.text_frame, [
                (item['title'], self.type['node'], self.accent if emphasized else self.ink, 'title', True, 5),
                (item['body'], self.type['body'] - 1, self.muted, 'body', False, 0),
            ], align=PP_ALIGN.CENTER, vertical=MSO_ANCHOR.BOTTOM if upper else MSO_ANCHOR.TOP)
        self.link_objects(relation)

    def link_objects(self, relation, is_loop=False):
        tree = self.slide.shapes._spTree
        objects = self.shape_map(tree)
        edges = relation['edges']
        for index, (origin, target) in enumerate(edges):
            feedback = is_loop and index == len(edges) - 1
            edge = {'slide': self.number, 'edge': f'link-{origin}-{target}', 'from': 'item-' + origin,
                    'to': 'item-' + target, 'connection': 'native', 'meaning': 'feedback' if feedback else 'sequence',
                    'directed': True, 'route': 'elbow' if feedback else 'straight',
                    'from_port': 'bottom' if feedback else 'right', 'to_port': 'bottom' if feedback else 'left',
                    'width_pt': 1.4 if feedback else 1.5, 'color': self.spec['palette'][self.accent]}
            if feedback:
                edge.update(clearance_pt=self.style['return_clearance'], dash='dash')
            self.draw_link(tree, objects, edge)
            self.edges.append(edge)
            self.object_ids.append(edge['edge'])

    def bars(self):
        style, items = self.style, self.page['items']
        top = self.guide['body_top'] - 8
        row_h = (self.guide['body_bottom'] - top - 5) / len(items)
        start_x = self.x + .27 * self.span
        track_w = self.span * .57
        self.shape('data-panel', self.x, top - 5, self.span, row_h * len(items) + 10, style['panel'])
        for index, item in enumerate(items):
            value = item['value']
            if not 0 < value <= style['scale']:
                raise ValueError(f'data value outside shared scale: {item["id"]}')
            y = top + row_h * index
            key = 'item-' + item['id']
            self.text(key + '-title', item['title'], self.x + 18, y + 5, start_x - self.x - 28, row_h,
                      self.type['body'], self.ink, face_role='node')
            self.shape(key + '-track', start_x, y + (row_h - 9) / 2, track_w, 9, style['track'])
            focus = self.page.get('emphasize_items', [])
            bar_color = self.accent if not focus or item['id'] in focus else style.get('comparison_color', self.muted)
            self.shape(key + '-bar', start_x, y + (row_h - 9) / 2, track_w * value / style['scale'], 9, bar_color)
            self.text(key + '-value', item['body'], start_x + track_w + 18, y + 4, 72, row_h,
                      self.type['body'] + 1, self.accent if not focus or item['id'] in focus else self.ink, bold=True, face_role='number')

    def ledger(self):
        a, items = self.guide, self.page['items']
        x, width = self.x, self.span
        label_w = width * self.style['label_fraction']
        from ledger_layout import fitted_rows, readable_ink
        title_pt, body_pt = self.type['node'], self.type['body']
        inset = min(15, label_w * .08, (width - label_w) * .08)
        heights = fitted_rows(items, label_w - 2 * inset, width - label_w - 2 * inset,
                              title_pt, body_pt, select_faces(self.type, 'title', 'node'),
                              select_faces(self.type, 'body', 'body'))
        gap = 7
        y = a['body_top']
        if sum(heights) + gap * (len(items) - 1) > a['body_bottom'] - y:
            raise ValueError(f'page {self.number}: ledger copy needs wider columns or another page')
        label_ink = readable_ink(self.palette, self.style['panel'])
        body_ink = readable_ink(self.palette, 'paper')
        focus = reference_cases.emphasis(self.page,self.style)
        for item, height in zip(items, heights):
            selected = item['id'] in focus
            key = 'item-' + item['id']
            self.shape(key + '-label-band', x, y, label_w, height, self.accent if selected else self.style['panel'])
            self.shape(key + '-body-band', x + label_w, y, width - label_w, height, 'paper', self.rule)
            self.text(key + '-title', item['title'], x + inset, y + 7, label_w - 2*inset,
                      height - 10, title_pt, readable_ink(self.palette,self.accent) if selected else label_ink, family='title', bold=True, face_role='node')
            self.text(key + '-body', item['body'], x + label_w + inset, y + 7,
                      width - label_w - 2*inset, height - 10, body_pt, body_ink)
            y += height + gap

    def render(self, asset, relation, prepared, figure=None):
        self.draw_background(prepared)
        composition = self.style['composition']
        if self.view:
            if figure and evidence_views.regions(self.page):
                evidence_views.draw(self, figure)
            elif figure:
                viewing_layout.draw_figure(self, self.view, figure)
            viewing_layout.draw_frame(self, self.view)
            if figure or composition == 'cover':
                if asset:
                    x,y,width,_ = self.view['title_box']
                    logo_w=min(45, max(1,y-8)*asset[2][0]/asset[2][1])
                    self.asset(asset, logo_w, x+width-logo_w, 3)

                return
        elif composition == 'cover':
            self.cover(asset)
            return
        else:
            self.shell()
        if self.style.get('presentation') == 'timeline':
            self.timeline(relation)
        elif (composition == 'sequence' and self.view and self.view['mode'] == 'stage'
              and 2 <= len(self.page['items']) <= 4 and self.style.get('gutter',0)>=12):
            viewing_layout.draw_stage_sequence(self, relation)
        elif composition in {'loop', 'sequence'}:
            self.connected(relation, is_loop=composition == 'loop')
        elif composition in visual_spec_structures.COMPOSITIONS:
            visual_spec_structures.draw_structure(self, relation)
        elif self.view and self.view['mode'] == 'stage' and composition == 'ledger' and not reference_cases.emphasis(self.page,self.style):
            viewing_layout.draw_stage_records(self)
        elif self.view and composition == 'bars':
            viewing_layout.draw_comparison(self, self.view)
        else:
            {'pairs': self.pairs, 'bars': self.bars, 'ledger': self.ledger}[composition]()
        if not self.view:
            self.note()
        self.asset(asset, 45, self.right - 45, self.h * .048)


def build(args):
    started = perf_counter()
    brief, brief_hash = load(args.brief)
    spec, contract_hash = load(args.contract)
    auto_background = getattr(args, 'auto_background', False)
    case_choices = reference_cases.prepare(brief, spec, auto_background)
    plans = validate(brief, spec, auto_background)
    font_selection = None
    if getattr(args, 'auto_fonts', False):
        from plan_visual_fonts import resolve_default_fonts

        font_selection = resolve_default_fonts(brief, spec)
        validate_faces(spec['typography'])
    inputs = read_assets(brief, args.brief)
    # Equal settings and colors use the same picture bytes throughout the deck.
    prepared_by_key = {}
    prepared = []
    for plan in plans:
        key = json.dumps([plan.settings, plan.palette, plan.record, plan.fallback], sort_keys=True)
        if key not in prepared_by_key:
            prepared_by_key[key] = visual_background_policy.prepare(plan, spec['canvas_pt'], args.brief)
        prepared.append(prepared_by_key[key])
    if not args.check:
        protected = {args.brief.resolve(), args.contract.resolve(), *(value[1] for value in inputs.values())}
        protected.update(visual_spec_art.local_path(plan.settings['src'], args.brief)
                         for plan in plans if plan.settings['type'] == 'image')
        outputs = {args.out.resolve(), args.receipt.resolve()}
        if len(outputs) != 2 or protected & outputs:
            raise ValueError('output and receipt must be distinct from each other and from project inputs')
        if any(path.exists() or path.is_symlink() for path in (args.out, args.receipt)):
            raise ValueError('provide new output and receipt paths to retain existing files')
    helpers = native_links(args.skill_root)
    ready = perf_counter()
    deck = new_presentation()
    layout = blank_layout(deck)
    deck.slide_width, deck.slide_height = [Pt(value) for value in spec['canvas_pt']]
    deck.core_properties.title = brief['project']
    deck.core_properties.subject = 'Editable presentation'
    result = []
    for page, (plan, art) in zip(brief['pages'], prepared):
        asset = inputs.get(page.get('asset'))
        artist = PagePainter(deck.slides.add_slide(layout), brief, page, spec, helpers, plan,
                             authoring_defaults=auto_background)
        figure = inputs.get((page.get('figure') or {}).get('src'))
        artist.render(asset, brief.get('relationships', {}).get(str(page['number']), {}), art, figure)
        row = {'page': page['number'], 'role': page['role'], 'applied_role': artist.style,
               'applied_background': artist.background, 'artwork': artist.art_receipt,
               'native_objects': artist.object_ids, 'edges': artist.edges}
        if str(page['number']) in case_choices:
            row['reference_case'] = case_choices[str(page['number'])]
        if artist.view:
            row['viewing_layout'] = artist.view
        if plan.record:
            row['background_policy'] = plan.record
        result.append(row)
    built = perf_counter()
    summary = {'page_count': len(result), 'native_edges': sum(len(row['edges']) for row in result)}
    if font_selection:
        summary['automatic_fonts'] = {'profile': font_selection['profile'],
                                      'result': font_selection['result'],
                                      'faces': spec['typography'].get('faces', {})}
    if any(row.get('background_policy') for row in result):
        summary['automatic_backgrounds'] = [
            {'page': row['page'], **row['background_policy']} for row in result if 'background_policy' in row
        ]
    if args.check:
        print(json.dumps({'status': 'ready', 'brief_sha256': brief_hash, 'contract_sha256': contract_hash,
                          **summary}, ensure_ascii=False))
        return
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.out.parent) as building, TemporaryDirectory(dir=args.receipt.parent) as recording:
        staged_deck = Path(building) / 'deck.pptx'
        staged_receipt = Path(recording) / 'receipt.json'
        deck.save(staged_deck)
        written = perf_counter()
        manifest = {'status': 'built', 'brief_sha256': brief_hash, 'contract_sha256': contract_hash,
                    'pptx_sha256': digest(staged_deck), 'used_canvas_pt': spec['canvas_pt'],
                    'used_anchors': spec['anchors'], 'used_palette': spec['palette'], 'used_typography': spec['typography'],
                    'assets': {name: sha256(asset[0]).hexdigest() for name, asset in inputs.items()},
                    'pages': result, 'timing_seconds': {'load_and_validate': round(ready-started, 4),
                                                       'build_native_objects': round(built-ready, 4),
                                                       'write_pptx': round(written-built, 4),
                                                       'elapsed': round(written-started, 4)}}
        if visual_background_policy.has_auto_policy(brief, auto_background):
            manifest['background_policy_schema'] = visual_background_policy.POLICY_SCHEMA
        if font_selection:
            manifest['font_selection'] = font_selection
        staged_receipt.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        publish(((staged_deck, args.out), (staged_receipt, args.receipt)))
    print(json.dumps({'out': str(args.out), 'receipt': str(args.receipt), 'elapsed_seconds': manifest['timing_seconds']['elapsed'],
                      **summary}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--brief', required=True, type=Path)
    parser.add_argument('--contract', required=True, type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--skill-root', type=Path)
    parser.add_argument('--auto-background', action='store_true',
                        help='resolve missing or unlocked plain fills by theme and composition')
    parser.add_argument('--auto-fonts', action='store_true',
                        help='plan unlocked fonts by the deck direction and each text role')
    parser.add_argument('--check', action='store_true', help='build in memory without writing a deck or receipt')
    args = parser.parse_args()
    if not args.check and not (args.out and args.receipt):
        parser.error('a build needs both --out and --receipt')
    try:
        build(args)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f'Build failed: {error}\n')


if __name__ == '__main__':
    main()
