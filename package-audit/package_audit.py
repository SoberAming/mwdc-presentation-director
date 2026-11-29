"""Inspect native PowerPoint objects and verify the exact scope of a saved edit."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import posixpath as path
import tempfile
from urllib.parse import unquote
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from lxml import etree as ET

P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
C = 'http://schemas.openxmlformats.org/drawingml/2006/chart'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
ASVG = 'http://schemas.microsoft.com/office/drawing/2016/SVG/main'
ns = {'p': P, 'a': A, 'c': C, 'r': R, 'asvg': ASVG}
SHAPES = {'sp', 'pic', 'graphicFrame', 'grpSp', 'cxnSp', 'contentPart'}


def digest(data):
    return sha256(data).hexdigest()


def file_hash(file):
    with open(file, 'rb') as stream:
        h = sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
        return h.hexdigest()


def xml(data):
    return ET.fromstring(data, ET.XMLParser(resolve_entities=False, no_network=True))


def encode(node):
    return ET.tostring(node, xml_declaration=True, encoding='UTF-8', standalone=True)


def local(node):
    return ET.QName(node).localname


def relpart(owner):
    return path.join(path.dirname(owner), '_rels', path.basename(owner) + '.rels')


def relowner(part):
    if part == '_rels/.rels':
        return ''
    return path.join(path.dirname(path.dirname(part)), path.basename(part)[:-5])


def target(owner, href):
    value = unquote(href.split('#', 1)[0])
    if not value:
        return owner
    return path.normpath(value.lstrip('/') if value.startswith('/') else path.join(path.dirname(owner), value))


def nv(shape):
    return shape.find('./*/p:cNvPr', ns)


def shape_id(shape):
    info = nv(shape)
    return info.get('id', '') if info is not None else ''


def objects(root):
    tree = root.find('p:cSld/p:spTree', ns)
    if tree is not None:
        for element in tree.iterdescendants():
            if isinstance(element.tag, str) and ET.QName(element).namespace == P and local(element) in SHAPES:
                yield element


def by_id(root, object_id):
    rows = [s for s in objects(root) if shape_id(s) == str(object_id)]
    if len(rows) != 1:
        raise ValueError(f'Object ID {object_id} has {len(rows)} matches')
    return rows[0]


def workbook_ok(data):
    try:
        with ZipFile(BytesIO(data)) as z:
            book = xml(z.read('xl/workbook.xml'))
            rels = {e.get('Id'): e for e in xml(z.read('xl/_rels/workbook.xml.rels'))}
            sheets = book.xpath('/*[local-name()="workbook"]/*[local-name()="sheets"]/*[local-name()="sheet"]')
            return bool(sheets) and all(
                (rel := rels.get(s.get(f'{{{R}}}id'))) is not None
                and rel.get('TargetMode') != 'External'
                and target('xl/workbook.xml', rel.get('Target', '')) in z.namelist()
                for s in sheets)
    except (BadZipFile, KeyError, ET.XMLSyntaxError):
        return False


class Package:
    def __init__(self, archive):
        self.z = archive
        self.names = {n for n in archive.namelist() if not n.endswith('/')}
        self.rels = defaultdict(dict)
        self.roots = {}
        self.issues = []
        self.unverified = []
        self.pages = []
        self.owners = defaultdict(set)
        self.workbooks = {}
        for part in sorted(self.names):
            if part.endswith(('.xml', '.rels')):
                try:
                    self.roots[part] = xml(archive.read(part))
                except ET.XMLSyntaxError:
                    self.issue(part, 'malformed-xml', '')
        for name, count in Counter(archive.namelist()).items():
            if count > 1 and not name.endswith('/'):
                self.issue(name, 'duplicate-member', str(count))
        for part, doc in self.roots.items():
            if not part.endswith('.rels'):
                continue
            owner = relowner(part)
            if owner and owner not in self.names:
                self.issue(part, 'missing-relationship-owner', owner)
            for row in doc:
                rid = row.get('Id', '')
                if not rid or rid in self.rels[owner]:
                    self.issue(owner, 'duplicate-or-empty-rId', rid)
                href = row.get('Target', '')
                external = row.get('TargetMode') == 'External'
                self.rels[owner][rid] = {
                    'target': href if external else target(owner, href),
                    'role': row.get('Type', '').rsplit('/', 1)[-1],
                    'external': external}
        self.main = next((r['target'] for r in self.rels[''].values()
                          if r['role'] == 'officeDocument' and not r['external']), '')
        pres = self.roots.get(self.main)
        if pres is None:
            self.issue('_rels/.rels', 'missing-presentation', self.main)
        else:
            self.size = pres.find('p:sldSz', ns)
            for item in pres.findall('p:sldIdLst/p:sldId', ns):
                rel = self.rels[self.main].get(item.get(f'{{{R}}}id'), {})
                self.pages.append(rel.get('target', ''))
            if not self.pages:
                self.issue(self.main, 'missing-slide-list', '')
        self._map_owners()
        self._check()

    def issue(self, part, code, detail, obj=''):
        self.issues.append({'part': part, 'code': code, 'detail': detail, 'object': obj})

    def _map_owners(self):
        for page, part in enumerate(self.pages, 1):
            self.owners[part].add((page, ''))
            root = self.roots.get(part)
            if root is None:
                continue
            starts = [(part, '', set())]
            while starts:
                owner, obj, visited = starts.pop()
                if owner in visited:
                    continue
                for rid, rel in self.rels[owner].items():
                    if rel['external'] or rel['role'] in ('slide', 'slideLayout') and owner != part:
                        continue
                    dst = rel['target']
                    if dst in self.pages or dst in visited:
                        continue
                    labels = self.rid_objects(part, rid) if owner == part else []
                    for label in labels or [obj]:
                        self.owners[dst].add((page, label))
                        if rel['role'] in ('chart', 'notesSlide', 'slideLayout', 'slideMaster', 'notesMaster'):
                            starts.append((dst, label, visited | {owner}))

    def rid_objects(self, part, rid):
        doc = self.roots.get(part)
        if doc is None:
            return []
        labels = set()
        for hit in doc.xpath('//*[@r:id=$rid or @r:embed=$rid or @r:link=$rid]', namespaces=ns, rid=rid):
            for parent in [hit, *hit.iterancestors()]:
                if local(parent) in SHAPES and shape_id(parent):
                    labels.add(shape_id(parent))
                    break
        return sorted(labels)

    def _check(self):
        content = self.roots.get('[Content_Types].xml')
        if content is None:
            self.issue('[Content_Types].xml', 'missing-types', '')
        else:
            overrides = {unquote(r.get('PartName','').lstrip('/')) for r in content.findall(f'{{{CT}}}Override')}
            defaults = {r.get('Extension', '').lower() for r in content.findall(f'{{{CT}}}Default')}
            for part in sorted(self.names - overrides - {'[Content_Types].xml'}):
                if part.rsplit('.', 1)[-1].lower() not in defaults:
                    self.issue(part, 'undeclared-type', '')
            for part in sorted(overrides - self.names):
                self.issue('[Content_Types].xml', 'override-target-missing', part)
        for owner, rels in list(self.rels.items()):
            for rid, rel in rels.items():
                if rel['external']:
                    self.unverified.append({'part': owner, 'rId': rid, 'reason': 'external-relationship'})
                elif rel['target'] not in self.names:
                    for obj in self.rid_objects(owner, rid) or ['']:
                        self.issue(owner, 'target-missing', rid + ' → ' + rel['target'], obj)
                else:
                    roots_by_role={'slide':'sld','slideLayout':'sldLayout','slideMaster':'sldMaster',
                                   'notesSlide':'notes','notesMaster':'notesMaster','chart':'chartSpace'}
                    expected=roots_by_role.get(rel['role'])
                    actual=self.roots.get(rel['target'])
                    if expected and (actual is None or local(actual)!=expected):
                        for obj in self.rid_objects(owner,rid) or ['']:
                            self.issue(owner,'wrong-relationship-target-type',f'{rid} requires {expected}: '+rel['target'],obj)
        for part, root in self.roots.items():
            if not part.endswith('.xml') or not part.startswith('ppt/'):
                continue
            for el in root.iter():
                if not isinstance(el.tag, str):
                    continue
                for attr, rid in el.attrib.items():
                    if attr in {f'{{{R}}}id', f'{{{R}}}embed', f'{{{R}}}link'} and rid and rid not in self.rels[part]:
                        for obj in self.rid_objects(part, rid) or ['']:
                            self.issue(part, 'unbound-rId', rid, obj)
            for plot in root.findall('.//c:plotArea', ns):
                declarations = [row.find('c:axId', ns) for row in plot if local(row) in ('catAx','valAx','dateAx','serAx')]
                ids = [e.get('val') for e in declarations if e is not None]
                if len(ids) != len(set(ids)) or len(ids) != len(declarations):
                    self.issue(part, 'axis-declarations-invalid', ','.join(str(i) for i in ids))
                for row in plot:
                    nodes = row.findall('c:axId', ns) if local(row).endswith('Chart') else row.findall('c:crossAx', ns)
                    for node in nodes:
                        if node.get('val') not in ids:
                            self.issue(part, 'axis-reference-missing', f'{local(row)}/{local(node)}={node.get("val")}')
            for ref in root.findall('.//c:externalData', ns):
                rel = self.rels[part].get(ref.get(f'{{{R}}}id'), {})
                dest = rel.get('target')
                if rel and not rel.get('external') and dest in self.names:
                    usable = rel['role'] == 'package' and workbook_ok(self.z.read(dest))
                    self.workbooks[part] = dest if usable else None
                    if not usable:
                        self.issue(part, 'unreadable-embedded-workbook', dest)
        for issue in self.issues:
            issue['where'] = [{'page': page, 'object': issue['object'] or obj}
                              for page,obj in sorted(self.owners.get(issue['part'], []))]

    def page(self, number):
        if number < 1 or number > len(self.pages):
            raise ValueError(f'Unknown page {number}')
        return self.pages[number - 1]

    def native(self, part, obj):
        typ = local(obj)
        chart = obj.find('.//c:chart', ns) if typ == 'graphicFrame' else None
        extras = {}
        if chart is not None:
            chart_part = self.rels[part].get(chart.get(f'{{{R}}}id'), {}).get('target')
            extras.update(chart_part=chart_part, workbook=self.workbooks.get(chart_part))
            kind = 'chart-with-workbook' if extras['workbook'] else 'chart-data-unverified'
        elif typ == 'graphicFrame' and obj.find('.//a:tbl', ns) is not None:
            kind = 'native-table'
        elif typ == 'pic':
            svg = obj.find('.//asvg:svgBlip', ns)
            blip = svg if svg is not None else obj.find('p:blipFill/a:blip', ns)
            rid = blip.get(f'{{{R}}}embed', '') if blip is not None else ''
            media = self.rels[part].get(rid, {}).get('target', '')
            ext = path.splitext(media)[1].lower()
            if media not in self.names:
                kind = 'picture-unverified'
            else:
                kind = 'vector-picture' if ext in ('.svg','.emf','.wmf') else 'bitmap-picture' if ext in ('.png','.jpeg','.jpg','.gif','.bmp','.tif','.tiff','.webp','.heif','.heic') else 'picture-unverified'
            extras['media_part'] = media
            xfrm = obj.find('p:spPr/a:xfrm', ns)
            if xfrm is not None and self.size is not None:
                off, extent = xfrm.find('a:off', ns), xfrm.find('a:ext', ns)
                if off is not None and extent is not None:
                    dims = [int(self.size.get(k)) for k in ('cx','cy')]
                    extras['full_canvas'] = all(abs(int(off.get(k))) < 12700 for k in ('x','y')) and all(abs(int(extent.get(k))-dim) < 12700 for k,dim in zip(('cx','cy'),dims))
        elif typ == 'sp' and obj.find('p:txBody', ns) is not None and any((t.text or '').strip() for t in obj.findall('p:txBody/a:p//a:t', ns)):
            kind = 'native-text'
        elif typ in ('sp','cxnSp'):
            kind = 'native-shape'
        elif typ == 'grpSp':
            kind = 'group'
            extras['member_ids'] = [shape_id(k) for k in obj if local(k) in SHAPES]
        else:
            kind = 'unverified'
        return {'object': shape_id(obj), 'name': nv(obj).get('name','') if nv(obj) is not None else '',
                'kind': kind, **extras}


def receipt(file, intent=None):
    with ZipFile(file) as z:
        pkg = Package(z)
        rows = [{'page': i, **pkg.native(part, obj)} for i, part in enumerate(pkg.pages, 1)
                if part in pkg.roots for obj in objects(pkg.roots[part])]
        matched = []
        for item in (intent or {}).get('objects', []):
            hits = [r for r in rows if r['page'] == item['page'] and r['object'] == str(item['object'])]
            actual = hits[0]['kind'] if len(hits) == 1 else 'unverified'
            verdict = 'verified' if actual == item['expected'] and 'unverified' not in actual else 'review'
            matched.append({**item, 'actual': actual, 'status': verdict})
        return {'deck_sha256':file_hash(file), 'pages':len(pkg.pages), 'objects':rows, 'intents':matched,
                'status':'review' if pkg.issues or any(r['status']=='review' for r in matched) else 'inspected',
                'structural_issues':pkg.issues,
                'unknown_objects':[r for r in rows if 'unverified' in r['kind']]}


def component(node, mask):
    if not isinstance(node.tag, str):
        return ()
    if ET.QName(node).namespace == P and local(node) in SHAPES and shape_id(node) in mask:
        return ('approved-object', shape_id(node))
    # XML formatting between DrawingML elements is immaterial; the text of a:t is exact.
    value = node.text if local(node)=='t' or (node.text or '').strip() else None
    return (node.tag, tuple(sorted(node.attrib.items())), value, tuple(component(child, mask) for child in node))


def delta(before, after, allowed_parts=(), allow_objects=()):
    with ZipFile(before) as za, ZipFile(after) as zb:
        a, b = Package(za), Package(zb)
        allowed = set(allowed_parts)
        masks = defaultdict(set)
        scope_errors = []
        for page, obj in allow_objects:
            a_part, b_part = a.page(page), b.page(page)
            if a_part != b_part:
                scope_errors.append(f'Page {page} no longer points to the same part')
                continue
            for p in (a,b):
                try:
                    by_id(p.roots[a_part], obj)
                except (KeyError,ValueError) as exc:
                    scope_errors.append(str(exc))
            masks[a_part].add(str(obj))
        changed, forbidden = [], []
        for part in sorted(a.names | b.names):
            if part not in a.names:
                status = 'added'
            elif part not in b.names:
                status = 'removed'
            elif za.read(part) != zb.read(part):
                status = 'changed'
            else:
                continue
            row = {'part':part, 'change':status}
            changed.append(row)
            if part in masks and status=='changed' and part in a.roots and part in b.roots:
                if component(a.roots[part], masks[part]) == component(b.roots[part], masks[part]):
                    continue
                forbidden.append({**row,'reason':'changes-outside-selected-objects'})
            elif part not in allowed:
                forbidden.append({**row,'reason':'outside-declared-parts'})
        def index(p):
            return {(i['part'],i['code'],i['detail'],i['object']): i for i in p.issues}
        left, right = index(a), index(b)
        introduced = [right[k] for k in sorted(right.keys()-left.keys())]
        return {'before_sha256':file_hash(before), 'after_sha256':file_hash(after),
                'status':'failed' if introduced or forbidden or scope_errors else 'passed-delta',
                'changed_parts':changed, 'forbidden_changes':forbidden, 'scope_errors':scope_errors,
                'introduced':introduced, 'pre_existing':[right[k] for k in sorted(right.keys() & left.keys())],
                'resolved':[left[k] for k in sorted(left.keys()-right.keys())], 'unverified':b.unverified}


def image_payload(image):
    from PIL import Image
    data = Path(image).read_bytes()
    with Image.open(BytesIO(data)) as decoded:
        decoded.verify()
        supported = {'PNG':('png','image/png'), 'JPEG':('jpg','image/jpeg')}
        if decoded.format not in supported:
            raise ValueError('Choose PNG or JPEG for native raster replacement')
        ext, mime = supported[decoded.format]
    return data,ext,mime


def image_destination(pkg, data, ext):
    stem = 'ppt/media/scope-' + digest(data)[:16]
    dest = f'{stem}.{ext}'
    counter = 2
    while dest in pkg.names and pkg.z.read(dest) != data:
        dest = f'{stem}-{counter}.{ext}'
        counter += 1
    return dest


def scope(source, page, object_id, image=None):
    with ZipFile(source) as z:
        pkg = Package(z)
        part = pkg.page(page)
        obj = by_id(pkg.roots[part],object_id)
        plan = {'source_sha256':file_hash(source),'page':page,'object':str(object_id),
                'operation':'local-object-edit', 'allow_parts':[],
                'affected_pages':[page], 'expected_changed_parts':[part]}
        if image is not None:
            if local(obj)!='pic':
                raise ValueError('Image scope requires a native picture')
            data,ext,_ = image_payload(image)
            dest = image_destination(pkg,data,ext)
            rel = relpart(part)
            plan.update(operation='independent-picture-replacement',image_sha256=digest(data),
                        previous_media=pkg.native(part,obj)['media_part'])
            plan['allow_parts'].append(rel)
            if dest not in pkg.names:
                plan['allow_parts'].append(dest)
            if not any(el.get('Extension','').lower()==ext for el in pkg.roots['[Content_Types].xml']):
                plan['allow_parts'].append('[Content_Types].xml')
            plan['expected_changed_parts'].extend(plan['allow_parts'])
            plan['previous_media_users']=[
                {'page':p,'object':o} for p,o in sorted(pkg.owners[plan['previous_media']])]
        return plan


def inspect_scope(before, after, plan):
    if file_hash(before)!=plan.get('source_sha256'):
        raise ValueError('Scope fingerprint does not match the source')
    outcome=delta(before,after,plan['allow_parts'],[(plan['page'],plan['object'])])
    expected=set(plan['expected_changed_parts'])
    changed={row['part'] for row in outcome['changed_parts']}
    outcome['expected_change_missing']=sorted(expected-changed)
    if outcome['expected_change_missing']:
        outcome['status']='failed'
    if plan.get('operation')=='independent-picture-replacement':
        with ZipFile(after) as z:
            pkg=Package(z)
            slide=pkg.page(plan['page'])
            obj=by_id(pkg.roots[slide],plan['object'])
            name=pkg.native(slide,obj).get('media_part','')
            if name not in pkg.names or digest(z.read(name))!=plan['image_sha256']:
                outcome['scope_errors'].append('Output does not embed the selected image in the designated picture')
                outcome['status']='failed'
    return outcome


def replace_image(src, out, page, object_id, image, expected_hash=None):
    src, out = Path(src), Path(out)
    if src.resolve() == out.resolve() or out.exists():
        raise ValueError('Choose a new destination; source and existing destinations are protected')
    fingerprint = file_hash(src)
    if expected_hash and fingerprint != expected_hash:
        raise ValueError('Source fingerprint changed; renew the scope')
    data, ext, mime = image_payload(image)
    plan = scope(src,page,object_id,image)
    with ZipFile(src) as z:
        pkg = Package(z)
        part = pkg.page(page)
        root = pkg.roots[part]
        obj = by_id(root, object_id)
        blip = obj.find('p:blipFill/a:blip', ns)
        if local(obj) != 'pic' or blip is None or list(blip) or obj.find('.//asvg:svgBlip', ns) is not None or blip.get(f'{{{R}}}link'):
            raise ValueError('Only an embedded plain picture can be independently replaced; remove or review effects and vector alternatives first')
        rid = blip.get(f'{{{R}}}embed', '')
        src_rel = pkg.rels[part].get(rid, {})
        if src_rel.get('role') != 'image' or src_rel.get('external') or src_rel.get('target') not in pkg.names:
            raise ValueError('Original image reference is unresolved')
        dest = image_destination(pkg,data,ext)
        rp = relpart(part)
        rel_doc = pkg.roots[rp]
        n = 1
        while f'rId{n}' in pkg.rels[part]:
            n += 1
        ref = f'rId{n}'
        ET.SubElement(rel_doc, f'{{{REL}}}Relationship', Id=ref, Type=f'{R}/image', Target=path.relpath(dest,path.dirname(part)))
        blip.set(f'{{{R}}}embed',ref)
        overrides = {part:encode(root), rp:encode(rel_doc)}
        if dest not in pkg.names:
            overrides[dest] = data
        types = pkg.roots['[Content_Types].xml']
        default = next((e for e in types if e.get('Extension','').lower()==ext),None)
        if default is None:
            ET.SubElement(types,f'{{{CT}}}Default', Extension=ext, ContentType=mime)
            overrides['[Content_Types].xml'] = encode(types)
        elif default.get('ContentType') != mime:
            raise ValueError('Image extension already has a conflicting content type')
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=out.parent, suffix='.pptx',delete=False) as tmp:
            temp = Path(tmp.name)
        try:
            with ZipFile(temp,'w',compression=ZIP_DEFLATED) as write:
                for row in z.infolist():
                    write.writestr(row, overrides.get(row.filename) if row.filename in overrides else z.read(row.filename))
                for name in sorted(set(overrides)-pkg.names):
                    write.writestr(name,overrides[name])
            result = inspect_scope(src,temp,plan)
            if result['status'] != 'passed-delta' or file_hash(src) != fingerprint:
                raise ValueError('Replacement failed scope or source revalidation: '+str(result['introduced']+result['forbidden_changes']))
            os.link(temp,out)
        finally:
            temp.unlink(missing_ok=True)
    result['image'] = {'page':page,'object':str(object_id),'previous_media':src_rel['target'],
                       'new_media':dest,'sha256':digest(data),'change_scope':'single-picture'}
    result['plan'] = plan
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest='cmd',required=True)
    inv = cmds.add_parser('receipt')
    inv.add_argument('pptx'); inv.add_argument('--intent',type=Path)
    sc = cmds.add_parser('scope')
    sc.add_argument('pptx'); sc.add_argument('--page',type=int,required=True)
    sc.add_argument('--object',required=True); sc.add_argument('--image',type=Path)
    diff = cmds.add_parser('delta')
    diff.add_argument('before'); diff.add_argument('after')
    diff.add_argument('--allow-part',action='append',default=[])
    diff.add_argument('--allow-object',action='append',default=[],metavar='PAGE:ID')
    diff.add_argument('--scope',type=Path)
    rep = cmds.add_parser('replace-image')
    rep.add_argument('source'); rep.add_argument('destination'); rep.add_argument('--page',type=int,required=True)
    rep.add_argument('--object',required=True); rep.add_argument('--image',type=Path,required=True)
    rep.add_argument('--expect-sha256')
    for cmd in (inv,sc,diff,rep):
        cmd.add_argument('--out',type=Path)
    args = parser.parse_args()
    if args.out:
        protected = (getattr(args, k, None) for k in
                     ('pptx','source','destination','before','after','image','scope','intent'))
        if any(Path(p).resolve()==args.out.resolve() for p in protected if p):
            parser.error('Save the JSON report to a distinct path')
    if args.cmd == 'receipt':
        report = receipt(args.pptx,json.loads(args.intent.read_text(encoding='utf-8-sig')) if args.intent else None)
    elif args.cmd == 'scope':
        report = scope(args.pptx,args.page,args.object,args.image)
    elif args.cmd == 'delta':
        if args.scope:
            if args.allow_part or args.allow_object:
                parser.error('Use one saved scope or the explicit part/object options')
            report = inspect_scope(args.before,args.after,json.loads(args.scope.read_text(encoding='utf-8-sig')))
        else:
            scope_rows = [s.split(':',1) for s in args.allow_object]
            report = delta(args.before,args.after,args.allow_part,[(int(page),obj) for page,obj in scope_rows])
    else:
        report = replace_image(args.source,args.destination,args.page,args.object,args.image,args.expect_sha256)
    content = json.dumps(report,ensure_ascii=False,indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(content+'\n',encoding='utf-8')
    else:
        print(content)
    return 1 if report.get('status') in ('failed','review') else 0


if __name__ == '__main__':
    raise SystemExit(main())
