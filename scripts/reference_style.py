"""Measure reference slides and apply explicitly selected style observations to a visual spec."""
import argparse
import copy
import json
from pathlib import Path
from zipfile import ZipFile
from inspect_pptx import inventory, NS
from pptx_audit import parse


def tag(element):
    return element.tag.rsplit('}', 1)[-1]


def paint(parent):
    if parent is None:
        return None
    for item in parent:
        if tag(item) in ('solidFill', 'gradFill', 'blipFill', 'pattFill', 'noFill', 'bgRef'):
            return {'type': tag(item), 'values': [
                {'kind': tag(color), 'value': color.get('val'),
                 'transforms': [dict(kind=tag(t), value=t.get('val')) for t in color]}
                for color in item.iter() if tag(color) in ('srgbClr','schemeClr','sysClr','prstClr')]}
    return None


def measurements(source, pages):
    archive = inventory(source)
    if not pages or len(set(pages)) != len(pages) or any(i < 1 or i > len(archive['slides']) for i in pages):
        raise ValueError('Choose unique page numbers in display order')
    report = {'source_sha256': archive['sha256'], 'size_inches': archive['size_inches'],
              'themes': archive['themes'], 'pages': {}, 'scope': 'Explicit object values. Unresolved inherited styles require rendered review.'}
    with ZipFile(source) as package:
        for page in pages:
            slide = archive['slides'][page - 1]
            root = parse(package, slide['part'])
            bg = root.find('p:cSld/p:bg',NS)
            layer = bg.find('p:bgPr',NS) if bg is not None else None
            row = {'background': paint(layer if layer is not None else bg) or {'type':'inherited'},
                   'objects': {}}
            shapes = [el for el in root.find('p:cSld/p:spTree',NS) if tag(el) in ('sp','pic','cxnSp','graphicFrame','grpSp')]
            for shape, obj in zip(shapes, slide['shapes']):
                identity = shape.find('.//p:cNvPr', NS)
                bounds = obj.get('bounds_inches')
                record = {'kind':obj['type'], 'name':obj['name'], 'bounds_pt':[round(x*72,2) for x in bounds] if bounds else None,
                          'fill':paint(shape.find('p:spPr', NS)), 'runs':[]}
                crop = shape.find('p:blipFill/a:srcRect',NS)
                if obj['type']=='pic':
                    record['crop_fraction'] = {k:int(crop.get(k,'0'))/100000 if crop is not None else 0 for k in ('l','t','r','b')}
                for prop in shape.findall('p:txBody/a:p/a:r/a:rPr',NS):
                    value = {'size_pt':int(prop.get('sz'))/100 if prop.get('sz') else None,
                             'bold':prop.get('b'), 'color':paint(prop)}
                    for script in ('ea','latin'):
                        face = prop.find('a:'+script, NS)
                        value[script] = face.get('typeface') if face is not None else None
                    if value not in record['runs']:record['runs'].append(value)
                if identity is not None:row['objects'][identity.get('id')]=record
            report['pages'][str(page)] = row
    return report


def transfer(report, base, mapping):
    result = copy.deepcopy(base)
    def obj(entry):
        return report['pages'][str(entry['page'])]['objects'][str(entry['object'])]
    for anchor, entry in mapping.get('anchors', {}).items():
        if anchor not in result['anchors']:
            raise ValueError(f'Unknown target anchor {anchor}')
        box = obj(entry)['bounds_pt']
        if not box:
            raise ValueError('Shape has no measurable bounds')
        axis = 0 if anchor in ('left','right') else 1
        if anchor == 'right':
            coordinate = report['size_inches'][0] * 72 - box[0] - box[2]
        else:
            coordinate = box[axis]
        scale = result['canvas_pt'][axis] / (report['size_inches'][axis] * 72)
        result['anchors'][anchor] = round(coordinate * scale, 2)
    locks = result['typography'].get('font_selection', {}).get('locks', {})
    for role, entry in mapping.get('typography', {}).items():
        if role not in ('title','lead','node','body','number'):raise ValueError(f'Unknown text role {role}')
        run = obj(entry)['runs'][entry.get('run',0)]
        faces = {k:run[s] for k,s in [('east_asian','ea'),('latin','latin')] if run.get(s) and not run[s].startswith('+')}
        if not faces:raise ValueError(f'Unresolved reference font for {role}')
        for script, face in faces.items():
            lock = locks.get(('cjk' if script == 'east_asian' else 'latin') + '_' + role)
            if lock and lock.casefold() != face.casefold():
                raise ValueError(f'Reference would override the approved face for {role}.{script}')
        result['typography'].setdefault('faces',{}).setdefault(role,{}).update(faces)
        if entry.get('use_size'):
            if not run['size_pt'] or role not in result['typography']:raise ValueError('Missing size or unsupported size role')
            result['typography'][role]=run['size_pt']
    for token, entry in mapping.get('colors',{}).items():
        if token not in result['palette']:raise ValueError(f'Unknown target color {token}')
        record=obj(entry); value=record['fill'] if entry.get('from')=='fill' else record['runs'][entry.get('run',0)]['color']
        if not value or value['type']!='solidFill' or len(value['values'])!=1:
            raise ValueError('Select a resolved solid color')
        c=value['values'][0]
        if c['kind']!='srgbClr' or c['transforms']:raise ValueError('Resolve theme colors and transforms separately')
        result['palette'][token]=c['value']
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    capture=sub.add_parser('inspect');capture.add_argument('source',type=Path);capture.add_argument('--pages',type=int,nargs='+',required=True)
    apply=sub.add_parser('apply')
    for field in ('report','base','mapping'):apply.add_argument('--'+field,required=True,type=Path)
    for cmd in (capture,apply):cmd.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    if a.action=='inspect':data=measurements(a.source,a.pages)
    else:data=transfer(*(json.loads(getattr(a,k).read_text(encoding='utf-8-sig')) for k in ('report','base','mapping')))
    with a.out.open('x',encoding='utf-8') as out:json.dump(data,out,ensure_ascii=False,indent=2)


if __name__=='__main__':main()
