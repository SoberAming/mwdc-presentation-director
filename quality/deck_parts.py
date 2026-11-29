"""Small read-only helpers for ordinary Open XML slides in presentation order."""
from hashlib import sha256
from pathlib import Path
import posixpath
from xml.etree import ElementTree as ET

NS = {
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
}
def node_name(tag):
    return tag.rsplit('}', 1)[-1]

def sha(data):
    return sha256(data).hexdigest()

def file_sha(path):
    return sha(Path(path).read_bytes())

def relations(z, part):
    directory, filename = posixpath.split(part)
    name = posixpath.join(directory, '_rels', filename + '.rels')
    if name not in z.namelist():
        return {}
    found = {}
    for entry in ET.fromstring(z.read(name)):
        if entry.get('TargetMode') == 'External':
            continue
        target = entry.get('Target', '')
        if target.startswith('/'):
            resolved = target.lstrip('/')
        else:
            resolved = posixpath.normpath(posixpath.join(directory, target))
        found[entry.get('Id')] = resolved
    return found

def presentation(z):
    part = 'ppt/presentation.xml'
    root = ET.fromstring(z.read(part))
    rels = relations(z, part)
    order = [rels[node.get('{%s}id' % NS['r'])] for node in root.findall('p:sldIdLst/p:sldId', NS)]
    size = root.find('p:sldSz', NS)
    return order, (int(size.get('cx')), int(size.get('cy')))

def project_file(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError('expected a project-relative path')
    root = Path(root).resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError('file outside the project')
    return path

