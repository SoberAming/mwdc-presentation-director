"""Resolve editable text faces per reading role and script."""

ROLE_NAMES = {'title', 'lead', 'body', 'node', 'number'}
SCRIPT_NAMES = {'latin', 'east_asian'}


def validate_faces(typography):
    faces = typography.get('faces', {})
    if not isinstance(faces, dict) or faces.keys() - ROLE_NAMES:
        raise ValueError('typography.faces must contain only title, lead, body, node or number roles')
    for role, names in faces.items():
        if not isinstance(names, dict) or not names or names.keys() - SCRIPT_NAMES:
            raise ValueError(f'typography.faces.{role} requires latin or east_asian font names')
        if any(not isinstance(name, str) or not name.strip() for name in names.values()):
            raise ValueError(f'typography.faces.{role} font names must be nonempty text')


def select_faces(typography, family, role=None):
    """Specialized or partial roles inherit the face for that script from the base family."""
    roles = typography.get('faces', {})
    base = typography[family + '_family']
    resolved = {'latin': base, 'east_asian': base}
    resolved.update(roles.get(family, {}))
    if role is not None and role != family:
        resolved.update(roles.get(role, {}))
    return {'latin': resolved['latin'], 'ea': resolved['east_asian']}
