"""Project local Markdown links into the shallow upload layout, preserving restore bytes."""
import json
import posixpath
import re
from urllib.parse import unquote, urlsplit


LINK = re.compile(r'(!?\[[^\]\n]+\]\()([^\s)]+)([^)\n]*\))')
FENCE = re.compile(r'^\s*(`{3,}|~{3,})')


def document_view(text, original, display, slots, omitted):
    def project(match):
        uri = urlsplit(match[2])
        if uri.scheme or uri.netloc or not uri.path or uri.path.startswith('/'):
            return match[0]
        target = posixpath.normpath(posixpath.join(posixpath.dirname(original), unquote(uri.path)))
        if target in omitted:
            label = match[1].removesuffix('](').lstrip('![')
            return label + '（完整版附带）'
        if target not in slots:
            return match[0]
        path = posixpath.relpath(slots[target], posixpath.dirname(display) or '.')
        return match[1] + path + ('?' + uri.query if uri.query else '') + ('#' + uri.fragment if uri.fragment else '') + match[3]

    lines = []
    fence = None
    for line in text.splitlines(keepends=True):
        marker = FENCE.match(line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
        elif fence is None:
            line = LINK.sub(project, line)
        lines.append(line)
    return ''.join(lines)


def project_links(entries):
    entries = dict(entries)
    mapping = json.loads(entries['profile-map.json'])
    files = mapping['files']
    omitted = set(mapping['omitted_examples'])
    slots = {key: row['file'] for key, row in files.items()}
    slots['SKILL.md'] = 'SKILL.md'
    for original, display in slots.items():
        if not original.endswith('.md'):
            continue
        data = entries[display]
        view = document_view(data.decode('utf-8'), original, display, slots, omitted).encode('utf-8')
        if original == 'SKILL.md':
            files[original]['view'] = display
        elif data != view:
            canonical = 'release-engine/canonical~' + original.replace('/', '~')
            if canonical in entries:
                raise ValueError('name collision in WorkBuddy documentation: ' + canonical)
            entries[canonical] = data
            files[original].update(file=canonical, view=display)
        entries[display] = view
    entries['profile-map.json'] = json.dumps(mapping, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return entries
