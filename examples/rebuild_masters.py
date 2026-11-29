"""Replace template parts in project examples while keeping their editable content."""

import argparse
from io import BytesIO
from pathlib import Path, PurePosixPath
import re
import sys
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import presentation_seed as seed


STANDARD_PART_TREE = ('ppt/slideMasters/', 'ppt/slideLayouts/', 'ppt/notesMasters/',
                      'ppt/theme/', 'ppt/printerSettings/')
DISCARD = {'docProps/thumbnail.jpeg', 'docProps/thumbnail.png', 'docProps/thumbnail.emf',
           'ppt/presProps.xml', 'ppt/viewProps.xml', seed.TABLE_STYLES}
PRESENTATION_RELS = 'ppt/_rels/presentation.xml.rels'
APP_PART = 'docProps/app.xml'
CORE_PART = 'docProps/core.xml'
TYPES_PART = '[Content_Types].xml'
DEFAULT_STYLE_PART = 'ppt/presentation.xml'
SLIDE = re.compile(r'ppt/slides/slide\d+\.xml\Z')
CHART = 'http://schemas.openxmlformats.org/drawingml/2006/chart'


def xml(data):
    return etree.fromstring(data.encode('utf-8') if isinstance(data, str) else data)


def serialize(node):
    return etree.tostring(node, encoding='UTF-8', xml_declaration=True, standalone=True)


def qname(namespace, local_name):
    return f'{{{namespace}}}{local_name}'


def archive_files(source):
    with ZipFile(source) as archive:
        return {entry.filename: archive.read(entry) for entry in archive.infolist() if not entry.is_dir()}


def discard(name):
    return name in DISCARD or name.startswith(STANDARD_PART_TREE)


def anchored_target(relation):
    return relation.get('Target', '').replace('\\', '/').split('/')[-1]


def migrate_rels(parts):
    owned_relationships = seed.master_parts()
    for name, data in parts.items():
        if not name.endswith('.rels') or name in owned_relationships:
            continue
        root = xml(data)
        touched = False
        for relation in list(root):
            kind = relation.attrib['Type'].rsplit('/', 1)[-1]
            if kind in {'thumbnail', 'printerSettings', 'presProps', 'viewProps'}:
                root.remove(relation)
                touched = True
            elif kind in {'slideLayout', 'slideMaster', 'notesMaster', 'tableStyles', 'theme'}:
                filename = dict(slideLayout='slideLayout1.xml', slideMaster='slideMaster1.xml',
                                notesMaster='notesMaster1.xml', tableStyles='tableStyles.xml',
                                theme='theme1.xml')[kind]
                previous = anchored_target(relation)
                if previous != filename:
                    title = PurePosixPath(relation.get('Target'))
                    relation.set('Target', str(title.with_name(filename)))
                    touched = True
        if touched:
            parts[name] = serialize(root)


def migrate_types(parts, design):
    root = xml(parts[TYPES_PART])
    for node in list(root):
        if node.get('PartName', '').lstrip('/') not in parts and etree.QName(node).localname == 'Override':
            root.remove(node)
    known = {node.get('PartName') for node in root}
    for name, kind in seed.package_types().items():
        if name in design and f'/{name}' not in known:
            root.append(etree.Element(qname(seed.OPC + '/content-types', 'Override'),
                                      PartName=f'/{name}', ContentType=kind))
    parts[TYPES_PART] = serialize(root)


def document_metadata(parts, title, subject):
    if CORE_PART in parts:
        parts[CORE_PART] = seed.core_properties(title, subject)
    if APP_PART in parts:
        properties = etree.Element(qname(seed.PROP, 'Properties'), nsmap={None: seed.PROP})
        etree.SubElement(properties, qname(seed.PROP, 'Application')).text = seed.CREATOR
        parts[APP_PART] = serialize(properties)


def migrate_workbook(data):
    parts = archive_files(BytesIO(data))
    for name in parts:
        if name.startswith('xl/theme/') and name.endswith('.xml'):
            parts[name] = seed.theme_xml()
    document_metadata(parts, 'Editable chart data', 'Synthetic data for a project example')
    return seed.zip_parts(parts).getvalue()


def normalize_chart_axes(data):
    chart = xml(data)
    ns = {'c': CHART}
    defined = {item.get('val') for item in chart.xpath(
        '//c:catAx/c:axId | //c:dateAx/c:axId | //c:serAx/c:axId | //c:valAx/c:axId', namespaces=ns)}
    unbound = [item for item in chart.xpath('//c:plotArea/*/c:axId', namespaces=ns)
               if etree.QName(item.getparent()).localname.endswith('Chart') and item.get('val') not in defined]
    for item in unbound:
        item.getparent().remove(item)
    axes = chart.xpath('//c:axId | //c:crossAx', namespaces=ns)
    used = {int(item.attrib['val']) for item in axes}
    replace_ids = sorted(value for value in used if not 0 < value < 1 << 31)
    free = (value for value in range(200000, 1 << 31) if value not in used)
    replacements = {value: next(free) for value in replace_ids}
    for item in axes:
        previous = int(item.attrib['val'])
        if previous in replacements:
            item.set('val', str(replacements[previous]))
    return serialize(chart) if unbound or replacements else data


def migrate_presentation(source):
    parts = archive_files(source)
    if sum(name.startswith('ppt/slideMasters/') and '/_rels/' not in name for name in parts) != 1:
        raise ValueError('Expected one slide master in the original example')
    retained = {name: data for name, data in parts.items() if not discard(name)}
    design = seed.master_parts()
    if seed.NOTES_MASTER not in parts:
        design = {name: data for name, data in design.items()
                  if not name.startswith('ppt/notesMasters/') and name != seed.NOTES_THEME}
    retained.update(design)
    migrate_rels(retained)
    migrate_types(retained, design)
    document_metadata(retained, Path(source).stem, 'Editable capability sample')

    presentation = xml(retained[DEFAULT_STYLE_PART])
    slide_list = presentation.find(qname(seed.PML, 'sldIdLst'))
    notes_list = presentation.find(qname(seed.PML, 'notesMasterIdLst'))
    if slide_list is not None and notes_list is not None:
        slide_list.addprevious(notes_list)
    style = presentation.find(qname(seed.PML, 'defaultTextStyle'))
    authored_style = xml(f'<root xmlns:p="{seed.PML}" xmlns:a="{seed.DML}">'
                         f'{seed.default_text_style("defaultTextStyle")}</root>')[0]
    if style is None:
        presentation.append(authored_style)
    else:
        presentation.replace(style, authored_style)
    retained[DEFAULT_STYLE_PART] = serialize(presentation)

    for name, data in parts.items():
        if name.startswith('ppt/embeddings/') and name.endswith('.xlsx'):
            retained[name] = migrate_workbook(data)
        elif name.startswith('ppt/charts/chart') and name.endswith('.xml'):
            retained[name] = normalize_chart_axes(data)
        elif SLIDE.fullmatch(name):
            slide = xml(data)
            if slide.findall(f'.//{{{seed.PML}}}ph'):
                raise ValueError(f'{name} uses layout placeholders and needs its own authored layout')
            tables = slide.findall(f'.//{{{seed.DML}}}tableStyleId')
            if tables:
                for table in tables:
                    table.text = seed.TABLE_STYLE
                retained[name] = serialize(slide)

    return seed.zip_parts(retained).getvalue()


def replace(path):
    data = migrate_presentation(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        staging = Path(temporary.name)
        temporary.write(data)
    try:
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('presentations', type=Path, nargs='+')
    for path in parser.parse_args().presentations:
        replace(path)
