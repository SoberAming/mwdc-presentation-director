"""Resolve authored backgrounds before constructing any PowerPoint objects."""

from dataclasses import dataclass
from math import isfinite

import visual_spec_art


POLICY_SCHEMA = 1
QUIET_COMPOSITIONS = {'bars', 'ledger'}
INTENTS = {'quiet', 'texture'}
FALLBACK_REASONS = {'material_unavailable', 'material_render_error', 'canvas_outside_material_range'}
THEME_FIELDS = {'recipe', 'color', 'light', 'strength', 'focal', 'quiet', 'angle'}
DIRECTION_RECIPES = {
    'editorial-book': 'paper',
    'industrial': 'precision',
    'fabrication-lab': 'precision',
}


@dataclass(frozen=True)
class BackgroundPlan:
    settings: dict
    palette: dict
    record: dict | None = None
    fallback: dict | None = None


def has_auto_policy(brief, selected):
    return selected or 'background_theme' in brief


def theme_settings(brief, palette):
    theme = brief.get('background_theme', {})
    if not isinstance(theme, dict) or theme.keys() - THEME_FIELDS:
        raise ValueError('background_theme must contain only recipe, color, light, strength, focal, quiet and angle')
    validate_options(theme, palette)
    return theme


def validate_options(fields, palette):
    for key in ('color', 'light'):
        if key in fields:
            visual_spec_art.require_color(fields[key], palette)
    if 'recipe' in fields and fields['recipe'] not in visual_spec_art.MATERIAL_RECIPES:
        raise ValueError('unknown background material recipe')
    if 'strength' in fields and visual_spec_art.fraction(fields['strength'], 'auto material strength') == 0:
        raise ValueError('auto material strength must be above zero; use quiet for a flat background')
    if 'quiet' in fields:
        visual_spec_art.unit_box(fields['quiet'], 'auto material quiet area')
    if 'focal' in fields:
        focal = fields['focal']
        if not isinstance(focal, list) or len(focal) != 2:
            raise ValueError('auto material focal point must be [x, y]')
        for value in focal:
            visual_spec_art.fraction(value, 'auto material focal point')
    if 'angle' in fields and (type(fields['angle']) not in (float, int) or not isfinite(fields['angle'])):
        raise ValueError('auto fallback angle must be a finite number')


def srgb(rgb):
    return tuple(bytes.fromhex(rgb))


def luminance(rgb):
    components = [n / 255 for n in rgb]
    linear = [n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4 for n in components]
    return sum(a * b for a, b in zip(linear, (.2126, .7152, .0722)))


def minimum_contrast(rgb, text):
    l_bg = luminance(rgb)
    return min((max(l_bg, l_text) + .05) / (min(l_bg, l_text) + .05) for l_text in text)


def tinted(base, accent, text, strength):
    for step in (1, .75, .5, .25, .1):
        result = tuple(round(a + (b-a) * strength * step) for a, b in zip(base, accent))
        if result != base and minimum_contrast(result, text) >= 4.5:
            return result
    return None


def palette_token(palette, rgb):
    value = bytes(rgb).hex().upper()
    name = f'__auto_background_{value.lower()}'
    while name in palette and palette[name].upper() != value:
        name += '_'
    palette[name] = value
    return name


def material_colors(palette, base, light, tone, strength):
    base_rgb, accent = [srgb(visual_spec_art.require_color(token, palette)) for token in (base, light)]
    text_tokens = ('white', 'mist') if tone == 'dark' else ('ink', 'muted')
    text = [luminance(srgb(visual_spec_art.require_color(token, palette))) for token in text_tokens]
    if minimum_contrast(base_rgb, text) < 4.5:
        raise ValueError('automatic background base needs 4.5:1 contrast against the title and body color tokens')
    # Favor the theme accent. A near-identical accent still needs a visibly different endpoint.
    contrast_accent = (255, 255, 255) if tone == 'dark' else (0, 0, 0)
    for candidate in (accent, contrast_accent, tuple(255-channel for channel in contrast_accent)):
        chosen = tinted(base_rgb, candidate, text, .53)
        gradient = tinted(base_rgb, candidate, text, min(.25, max(.12, .33*strength)))
        if chosen and gradient:
            effective = dict(palette)
            return effective, palette_token(effective, chosen), palette_token(effective, gradient)
    raise ValueError('unable to choose a distinct readable tint for the automatic background')


def default_quiet(composition, anchors, canvas):
    width, height = canvas
    x = anchors['left'] / width
    last = 1 - anchors['right'] / width
    top = .19 if composition == 'cover' else max(0, (anchors['title'] - 18) / height)
    return [x, top, max(.001, (last-x) * (.61 if composition == 'cover' else 1)),
            anchors['footer'] / height - top if composition != 'cover' else .57]


def choose_recipe(brief, fields, original, tone):
    if 'recipe' in fields:
        return fields['recipe'], 'background' if 'recipe' in original else 'project_theme'
    direction = brief.get('visual_direction')
    if tone == 'light' and isinstance(direction, str) and direction in DIRECTION_RECIPES:
        return DIRECTION_RECIPES[direction], 'visual_direction'
    return 'soft-light', 'reading_default'


def resolve(brief, spec, page, auto_background=False):
    """Produce a reproducible desired material and native fallback for one page."""
    style, palette = spec['roles'][page['role']], spec['palette']
    theme = theme_settings(brief, palette)
    enabled = has_auto_policy(brief, auto_background)
    key = style.get('background')
    if key is None and not enabled:
        raise ValueError('role background is required unless the automatic background policy is enabled')
    original = spec['backgrounds'][key] if key is not None else {'type': 'auto'}
    mode = original['type']
    if mode == 'auto':
        options = {'type', 'intent', 'tone', *THEME_FIELDS}
        if original.keys() - options:
            raise ValueError('unexpected setting on an automatic background')
        validate_options(original, palette)
    if 'locked' in original and type(original['locked']) is not bool:
        raise ValueError('background locked must be true or false')
    role_intent = style.get('background_intent')
    declared_intent = original.get('intent')
    if any(value is not None and value not in INTENTS for value in (role_intent, declared_intent)):
        raise ValueError('background intent must be quiet or texture')
    # Quiet is protective whether it was assigned to the role or to the shared background.
    wants_quiet = 'quiet' in (role_intent, declared_intent)
    composition = style['composition']
    dense_matrix = composition == 'matrix' and len(page.get('items', ())) >= 6
    evidence = (composition in QUIET_COMPOSITIONS or dense_matrix) and 'texture' not in (role_intent, declared_intent)
    allow_promotion = enabled and mode == 'solid' and not (wants_quiet or evidence or original.get('locked'))
    if mode != 'auto' and not allow_promotion:
        return BackgroundPlan(original, palette)

    source = 'implicit' if key is None else 'declared_auto' if mode == 'auto' else 'promoted_solid'
    fields = {**theme, **{name: original[name] for name in THEME_FIELDS if name in original}}
    tone = original.get('tone', 'dark' if style['composition'] == 'cover' and 'night' in palette else 'light')
    if tone not in {'light', 'dark'}:
        raise ValueError('auto background tone must be light or dark')
    base = fields.get('color', 'night' if tone == 'dark' else 'paper')
    visual_spec_art.require_color(base, palette)
    if wants_quiet or evidence:
        record = {'source': source, 'decision': 'native_solid',
                  'reason': 'quiet_requested' if wants_quiet else 'quiet_by_role'}
        return BackgroundPlan({'type': 'solid', 'tone': tone, 'color': base}, palette, record)
    focal = fields.get('focal', [.86, .29] if tone == 'dark' else [.92, .26])
    chosen, recipe_source = choose_recipe(brief, fields, original, tone)
    strength = fields.get('strength', .58 if composition == 'cover' else .42)
    light = fields.get('light', style.get('highlight', 'blue_light' if tone == 'dark' else 'blue'))
    effective, rich_tint, gradient_tint = material_colors(palette, base, light, tone, strength)
    material = {'type': 'material', 'tone': tone, 'color': base, 'light': rich_tint,
                'recipe': chosen, 'focal': focal, 'strength': strength,
                'quiet': fields.get('quiet', default_quiet(composition, spec['anchors'], spec['canvas_pt']))}
    fallback = {'type': 'gradient', 'tone': tone, 'stops': [base, gradient_tint],
                'angle': fields.get('angle', 16 if focal[0] >= .5 else 164) % 360}
    if original.get('motif') == 'grid':
        material['motif'] = fallback['motif'] = 'grid'
    record = {'source': source, 'decision': 'material', 'reason': 'theme_selected',
              'recipe': chosen, 'recipe_source': recipe_source, 'theme_light': light}
    return BackgroundPlan(material, effective, record, fallback)


def use_fallback(plan, reason):
    if plan.fallback is None or reason not in FALLBACK_REASONS:
        raise ValueError('no eligible native-gradient fallback for this background')
    return BackgroundPlan(plan.fallback, plan.palette,
                          {**plan.record, 'decision': 'native_gradient', 'reason': reason})


def prepare(plan, canvas, brief_path):
    if plan.fallback is None:
        return plan, visual_spec_art.background_art(plan.settings, plan.palette, canvas, brief_path)
    if not visual_spec_art.material_available():
        return use_fallback(plan, 'material_unavailable'), (None, None)
    try:
        visual_spec_art.image_size(canvas)
    except ValueError:
        return use_fallback(plan, 'canvas_outside_material_range'), (None, None)
    try:
        result = visual_spec_art.background_art(plan.settings, plan.palette, canvas, brief_path)
    except (OSError, RuntimeError):
        return use_fallback(plan, 'material_render_error'), (None, None)
    if not all(result):
        return use_fallback(plan, 'material_render_error'), (None, None)
    return plan, result
