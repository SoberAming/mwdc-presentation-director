#!/usr/bin/env python3
"""V1.9 visual recipes and typography regressions, with no optional dependencies."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
for directory in ('design-system', 'renderers', 'brand-engine'):
    sys.path.insert(0, str(ROOT/directory))

import background_svg
import elements
import tokens
import typography


class DirectionsTest(unittest.TestCase):
    def test_direction_configs_resolve_to_compatible_recipes(self):
        styles = ('editorial-book', 'cinematic-stage', 'fabrication-lab', 'beauty-studio')
        for style in styles:
            with self.subTest(style=style):
                token_set = tokens.build(style)
                guidance = token_set['visual_direction']
                for key in ('cover_background', 'content_background', 'evidence_background'):
                    self.assertIn(guidance[key], background_svg.RECIPES)
                self.assertIn(guidance['lead_element'], elements.RECIPES)
                for mode in ('light', 'dark'):
                    theme = token_set['themes'][mode]
                    svg = background_svg.background_svg(theme, guidance['cover_background'],
                                                        quiet=((.08, .1, .4, .72),))
                    node = ET.fromstring(svg)
                    self.assertEqual((node.attrib['width'], node.attrib['height']), ('1920', '1080'))
                    self.assertNotIn('feTurbulence', svg)
                    self.assertNotIn('<script', svg)
                self.assertEqual(set(typography.plan(style, {}, [])['roles']), set(typography.ROLES))
        self.assertNotIn('visual_direction',tokens.build('consulting'))

    def test_shaded_area_has_paired_theme_and_protected_interiors(self):
        themes = tokens.build('cinematic-stage')['themes']
        quiet, shade = ((.57, .3, .33, .4),), ((.10, .15, .30, .52),)
        markup = background_svg.background_svg(themes['light'], 'stage-pool',
                                                quiet=quiet, shade=shade, shade_theme=themes['dark'])
        for region, start, color in ((quiet,'quiet',themes['light']['background']),
                                     (shade,'shade',themes['dark']['background'])):
            x, y, w, h = (v*1000 for v in region[0])
            self.assertIn(background_svg.rectangle(x,y,w,h,color), markup)
            self.assertIn(f'id="{start}-west"', markup)
        with self.assertRaises(ValueError):
            background_svg.background_svg(themes['light'], 'stage-pool', quiet=shade,
                                          shade=shade, shade_theme=themes['dark'])
        with self.assertRaises(ValueError):
            background_svg.background_svg(themes['light'], 'solid', shade=shade)
        with self.assertRaises(ValueError):
            background_svg.background_svg(themes['light'], 'solid', shade=shade, shade_theme=themes['light'])

    def test_timeline_keeps_relative_intervals_and_label_slots(self):
        theme = tokens.build('fabrication-lab')['themes']['light']
        result = elements.build(theme, 'timeline', 500, 90, (0, .25, .9, 1))
        anchors = result['label_anchors']
        x0, x1 = (anchors[i]['anchor_pt'][0] for i in (0, -1))
        self.assertAlmostEqual(x1-x0, 500-2*90*.11)
        for ratio, slot in zip((0, .25, .9, 1), anchors):
            self.assertAlmostEqual((slot['anchor_pt'][0]-x0)/(x1-x0), ratio)
        for invalid in ((1,0), (0,.3,.3), (0,1.1), ()):
            with self.assertRaises(ValueError):
                elements.build(theme, 'timeline', 500, 90, invalid)
        self.assertIn('source_and_date',elements.build(theme,'archive-label',260,64)['slots_pt'])
        self.assertIn('caption_below',elements.build(theme,'image-frame',450,300)['slots_pt'])
        self.assertEqual(len(ET.fromstring(elements.svg(result))), len(result['objects']))

    def test_font_roles_and_locks_have_differentiated_choices(self):
        # Capture forwarded choices while still exercising the real plan and grouping.
        with patch.object(typography, 'choose', side_effect=lambda a,*args: {'candidates':a,'locked':args[-1]}):
            suite=typography.plan('fabrication-lab', {'number':'LOT 2503'}, [],
                                  {'latin_title':'Approved sans','latin_number':'Approved mono'})
        roles=suite['roles']
        self.assertEqual(roles['number']['size_pt'],44)
        self.assertEqual(roles['number']['fonts']['latin']['candidates'][0],'plex-mono')
        self.assertEqual(roles['number']['fonts']['latin']['locked'],'Approved mono')
        self.assertEqual(roles['hero']['fonts']['latin']['locked'],'Approved sans')
        self.assertEqual(roles['number']['fonts']['cjk']['status'],'not_required')


if __name__ == '__main__':
    unittest.main(verbosity=2)

