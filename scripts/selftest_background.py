#!/usr/bin/env python3
"""Verify standalone background recipes and quiet-zone constraints without dependencies."""
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'renderers'))
from background_svg import RECIPES, background_svg

THEME = {
    'background': '#172539',
    'motif_highlight': '#ADC8EE',
    'border': '#0B1421',
    'text': '#F1F5FA',
}
SVG = '{http://www.w3.org/2000/svg}'
ZONES = [(0.06, 0.1, 0.55, 0.24), (0.06, 0.38, 0.37, 0.45)]


class BackgroundTest(unittest.TestCase):
    def test_solid_remains_an_opaque_plane(self):
        root = ET.fromstring(background_svg(THEME))
        self.assertEqual([node.tag for node in root], [SVG + 'rect'])
        self.assertEqual(root[0].attrib, {
            'width': '1000', 'height': '1000', 'fill': THEME['background']
        })

    def test_textured_recipes_protect_the_provided_rectangles(self):
        for recipe in RECIPES[1:]:
            for side in ('left', 'right'):
                with self.subTest(recipe=recipe, side=side):
                    root = ET.fromstring(background_svg(
                        THEME, recipe, width=1280, height=720,
                        strength='accent', side=side, quiet=ZONES,
                    ))
                    self.assertEqual((root.get('width'), root.get('height')), ('1280', '720'))
                    self.assertFalse(list(root.iter(SVG + 'image')))
                    self.assertFalse(list(root.iter(SVG + 'filter')))
                    for node, zone in zip(list(root)[-len(ZONES):], ZONES):
                        self.assertEqual(node.tag, SVG + 'rect')
                        self.assertEqual(node.get('fill'), THEME['background'])
                        self.assertEqual(node.get('opacity', '1'), '1')
                        self.assertEqual([float(node.get(key)) for key in ('x', 'y', 'width', 'height')],
                                         [round(value * 1000, 6) for value in zone])
                    gradients = {node.get('id') for node in root.iter() if node.get('id')}
                    for node in root.iter():
                        fill = node.get('fill', '')
                        if fill.startswith('url(#'):
                            self.assertIn(fill[5:-1], gradients)

    def test_textured_recipe_requires_explicit_quiet_zone(self):
        for recipe in RECIPES[1:]:
            with self.subTest(recipe=recipe), self.assertRaises(ValueError):
                background_svg(THEME, recipe)

    def test_invalid_zones_and_low_contrast_fail(self):
        for zone in [(0.7, 0.1, 0.4, 0.5), (0.1, 0.1, 0, 0.5), (float('nan'), 0.1, 0.3, 0.5)]:
            with self.subTest(zone=zone), self.assertRaises(ValueError):
                background_svg(THEME, 'plaster', quiet=[zone])
        with self.assertRaises(ValueError):
            background_svg({**THEME, 'text': '#182639'})


if __name__ == '__main__':
    unittest.main()

