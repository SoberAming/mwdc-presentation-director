"""Create the project's editable widescreen starting document from OOXML parts."""

from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from pptx import Presentation


PML = 'http://schemas.openxmlformats.org/presentationml/2006/main'
DML = 'http://schemas.openxmlformats.org/drawingml/2006/main'
OPC = 'http://schemas.openxmlformats.org/package/2006'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PROP = 'http://schemas.openxmlformats.org/officeDocument/2006/extended-properties'
OFFICE_CONTENT = 'application/vnd.openxmlformats-officedocument.'
CREATOR = 'PPT Visual Director'
LAYOUT_NAME = 'PD Blank'
THEME_NAME = 'PD Canvas'
TABLE_STYLE = '{8F3EB007-73F0-4CAE-B03C-D33B56E8BD55}'
PNS = f'xmlns:p="{PML}" xmlns:a="{DML}" xmlns:r="{REL}"'
MASTER = 'ppt/slideMasters/slideMaster1.xml'
LAYOUT = 'ppt/slideLayouts/slideLayout1.xml'
NOTES_MASTER = 'ppt/notesMasters/notesMaster1.xml'
THEME = 'ppt/theme/theme1.xml'
NOTES_THEME = 'ppt/theme/theme2.xml'
TABLE_STYLES = 'ppt/tableStyles.xml'

COLORS = {
    'dk1': '000000', 'lt1': 'FFFFFF', 'dk2': '183146', 'lt2': 'ECF3F5',
    'accent1': '266C75', 'accent2': 'BC6E45', 'accent3': '8064A8',
    'accent4': '3983A0', 'accent5': '9E7636', 'accent6': '6F823A',
    'hlink': '1F657C', 'folHlink': '775783',
}
COLOR_MAP = ('bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" '
             'accent2="accent2" accent3="accent3" accent4="accent4" '
             'accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"')
COLOR = '<a:schemeClr val="phClr"/>'
SOLID = f'<a:solidFill>{COLOR}</a:solidFill>'


def default_text_style(tag, size=1800):
    return (f'<p:{tag}><a:defPPr><a:defRPr lang="zh-CN"/></a:defPPr>'
            f'<a:lvl1pPr marL="0" algn="l" defTabSz="914400">'
            f'<a:defRPr sz="{size}" kern="1200"><a:solidFill><a:schemeClr val="tx1"/>'
            '</a:solidFill><a:latin typeface="+mn-lt"/><a:ea typeface="+mn-ea"/>'
            f'<a:cs typeface="+mn-cs"/></a:defRPr></a:lvl1pPr></p:{tag}>')


def theme_xml(name=THEME_NAME):
    palette = ''.join(f'<a:{role}><a:srgbClr val="{color}"/></a:{role}>'
                      for role, color in COLORS.items())
    fonts = ''.join(
        f'<a:{role}Font><a:latin typeface="Arial"/><a:ea typeface="Microsoft YaHei"/>'
        f'<a:cs typeface="Arial"/><a:font script="Hans" typeface="Microsoft YaHei"/>'
        f'<a:font script="Hant" typeface="Microsoft JhengHei"/></a:{role}Font>'
        for role in ('major', 'minor')
    )
    lines = ''.join(f'<a:ln w="{width}">{SOLID}<a:prstDash val="solid"/></a:ln>'
                    for width in (9525, 19050, 28575))
    effects = '<a:effectStyle><a:effectLst/></a:effectStyle>' * 3
    return (f'<a:theme xmlns:a="{DML}" name="{name}"><a:themeElements>'
            f'<a:clrScheme name="PD Colors">{palette}</a:clrScheme>'
            f'<a:fontScheme name="PD Typeface">{fonts}</a:fontScheme>'
            f'<a:fmtScheme name="PD Flat"><a:fillStyleLst>{SOLID * 3}</a:fillStyleLst>'
            f'<a:lnStyleLst>{lines}</a:lnStyleLst><a:effectStyleLst>{effects}</a:effectStyleLst>'
            f'<a:bgFillStyleLst>{SOLID * 3}</a:bgFillStyleLst></a:fmtScheme>'
            '</a:themeElements></a:theme>')


def table_styles_xml():
    return (f'<a:tblStyleLst xmlns:a="{DML}" def="{TABLE_STYLE}">'
            f'<a:tblStyle styleId="{TABLE_STYLE}" styleName="PD Plain">'
            '<a:wholeTbl><a:tcTxStyle><a:schemeClr val="tx1"/></a:tcTxStyle>'
            '<a:tcStyle><a:fill><a:solidFill><a:schemeClr val="bg1"/>'
            '</a:solidFill></a:fill></a:tcStyle></a:wholeTbl>'
            '<a:firstRow><a:tcTxStyle b="on"><a:schemeClr val="lt1"/></a:tcTxStyle>'
            '<a:tcStyle><a:fill><a:solidFill><a:schemeClr val="accent1"/>'
            '</a:solidFill></a:fill></a:tcStyle></a:firstRow>'
            '</a:tblStyle></a:tblStyleLst>')


def common_slide(name, shapes=''):
    return (f'<p:cSld name="{name}"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
            f'<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>{shapes}</p:spTree></p:cSld>')


def notes_placeholder(identifier, name, role, rect, index='', text=False):
    x, y, w, h = (round(value * 914400) for value in rect)
    ph_index = f' idx="{index}"' if index else ''
    body = '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody>' if text else ''
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{identifier}" name="{name}"/><p:cNvSpPr/>'
            f'<p:nvPr><p:ph type="{role}"{ph_index}/></p:nvPr></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>{body}</p:sp>')


def master_parts():
    slide_master = (
        f'<p:sldMaster {PNS}>{common_slide("PD Slide Master")}<p:clrMap {COLOR_MAP}/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
        '</p:sldMaster>'
    )
    blank_layout = (f'<p:sldLayout {PNS} type="blank" preserve="1">'
                    f'{common_slide(LAYOUT_NAME)}<p:clrMapOvr>'
                    '<a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')
    notes_shapes = (
        notes_placeholder(2, 'Slide preview', 'sldImg', (.75, .65, 6, 3.375)) +
        notes_placeholder(3, 'Speaker notes', 'body', (.75, 4.35, 6, 4.8), index='1', text=True) +
        notes_placeholder(4, 'Slide number', 'sldNum', (6.15, 9.35, .6, .3), index='10', text=True)
    )
    notes_master = (f'<p:notesMaster {PNS}>{common_slide("PD Notes", notes_shapes)}'
                    f'<p:clrMap {COLOR_MAP}/>{default_text_style("notesStyle", 1200)}</p:notesMaster>')
    return {
        MASTER: slide_master,
        LAYOUT: blank_layout,
        NOTES_MASTER: notes_master,
        THEME: theme_xml(),
        NOTES_THEME: theme_xml('PD Notes Theme'),
        TABLE_STYLES: table_styles_xml(),
        'ppt/slideMasters/_rels/slideMaster1.xml.rels': relationships(
            ('rId1', 'slideLayout', '../slideLayouts/slideLayout1.xml'),
            ('rId2', 'theme', '../theme/theme1.xml')),
        'ppt/slideLayouts/_rels/slideLayout1.xml.rels': relationships(
            ('rId1', 'slideMaster', '../slideMasters/slideMaster1.xml')),
        'ppt/notesMasters/_rels/notesMaster1.xml.rels': relationships(
            ('rId1', 'theme', '../theme/theme2.xml')),
    }


def content_types(overrides):
    entries = ''.join(f'<Override PartName="/{part}" ContentType="{kind}"/>'
                      for part, kind in overrides.items())
    return (f'<Types xmlns="{OPC}/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Default Extension="xml" ContentType="application/xml"/>{entries}</Types>')


def relationship_type(kind):
    return f'{OPC}/relationships/metadata/core-properties' if kind == 'core-properties' else f'{REL}/{kind}'


def relationships(*entries):
    items = ''.join(f'<Relationship Id="{key}" Type="{relationship_type(kind)}" Target="{target}"/>'
                    for key, kind, target in entries)
    return f'<Relationships xmlns="{OPC}/relationships">{items}</Relationships>'


def core_properties(title='', subject=''):
    return (
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"'
        ' xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:title>{escape(title)}</dc:title><dc:subject>{escape(subject)}</dc:subject>'
        f'<dc:creator>{CREATOR}</dc:creator><cp:lastModifiedBy>{CREATOR}</cp:lastModifiedBy>'
        '</cp:coreProperties>'
    )


def package_types():
    return {
        'docProps/core.xml': 'application/vnd.openxmlformats-package.core-properties+xml',
        'docProps/app.xml': f'{OFFICE_CONTENT}extended-properties+xml',
        'ppt/presentation.xml': f'{OFFICE_CONTENT}presentationml.presentation.main+xml',
        MASTER: f'{OFFICE_CONTENT}presentationml.slideMaster+xml',
        LAYOUT: f'{OFFICE_CONTENT}presentationml.slideLayout+xml',
        NOTES_MASTER: f'{OFFICE_CONTENT}presentationml.notesMaster+xml',
        THEME: f'{OFFICE_CONTENT}theme+xml',
        NOTES_THEME: f'{OFFICE_CONTENT}theme+xml',
        TABLE_STYLES: f'{OFFICE_CONTENT}presentationml.tableStyles+xml',
    }


def zip_parts(parts):
    stream = BytesIO()
    with ZipFile(stream, 'w', compression=ZIP_DEFLATED) as archive:
        for name, value in sorted(parts.items()):
            entry = ZipInfo(name)
            archive.writestr(entry, value, compress_type=ZIP_DEFLATED)
    stream.seek(0)
    return stream


def presentation_seed(*, notes=False):
    """Return a neutral, in-memory, original PPTX seed."""
    app = f'<Properties xmlns="{PROP}"><Application>{CREATOR}</Application></Properties>'
    notes_master_id = '<p:notesMasterIdLst><p:notesMasterId r:id="rId2"/></p:notesMasterIdLst>' if notes else ''
    presentation = (
        f'<p:presentation {PNS} autoCompressPictures="0">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'{notes_master_id}<p:sldIdLst/><p:sldSz cx="12192000" cy="6858000" type="custom"/>'
        '<p:notesSz cx="6858000" cy="9144000"/>'
        f'{default_text_style("defaultTextStyle")}</p:presentation>'
    )
    design = master_parts()
    types = package_types()
    native_rels = [('rId1', 'slideMaster', 'slideMasters/slideMaster1.xml'),
                   ('rId3', 'tableStyles', 'tableStyles.xml'), ('rId4', 'theme', 'theme/theme1.xml')]
    if notes:
        native_rels.append(('rId2', 'notesMaster', 'notesMasters/notesMaster1.xml'))
    else:
        design.pop(NOTES_MASTER)
        design.pop(NOTES_THEME)
        design.pop('ppt/notesMasters/_rels/notesMaster1.xml.rels')
        types.pop(NOTES_MASTER)
        types.pop(NOTES_THEME)
    return zip_parts({
        **design,
        '[Content_Types].xml': content_types(types),
        '_rels/.rels': relationships(
            ('rId1', 'officeDocument', 'ppt/presentation.xml'),
            ('rId2', 'core-properties', 'docProps/core.xml'),
            ('rId3', 'extended-properties', 'docProps/app.xml')),
        'docProps/core.xml': core_properties(),
        'docProps/app.xml': app,
        'ppt/presentation.xml': presentation,
        'ppt/_rels/presentation.xml.rels': relationships(*native_rels),
    })


def new_presentation(*, notes=False):
    return Presentation(presentation_seed(notes=notes))


def blank_layout(deck):
    layout = deck.slide_layouts.get_by_name(LAYOUT_NAME)
    if layout is None:
        raise ValueError(f'Project presentation is missing layout {LAYOUT_NAME}')
    return layout
