"""Check that optional reading targets resolve to declared top-level PowerPoint objects."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pptx import Presentation
from pptx.util import Inches

from audit import audit


class TestReadingTargets(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'sample.pptx'
        self.deck = Presentation()
        self.slide = self.deck.slides.add_slide(self.deck.slide_layouts[6])
        self.page = {'page': 1, 'slots': {'left': [0, 0, 3, 2], 'right': [4, 0, 3, 2]}, 'focus': 'left'}
        self.plan = {'slide_size': [self.deck.slide_width.inches, self.deck.slide_height.inches], 'slides': [self.page]}
        self.manifest = {'objects': []}
        for i, (name, slot) in enumerate([('form A', 'left'), ('form B', 'right')]):
            shape = self.slide.shapes.add_textbox(Inches(i*4), 0, Inches(2), Inches(1))
            shape.name = name
            shape.text = name
            self.manifest['objects'].append({'slide': 1, 'shape': name, 'slot': slot})
        self.deck.save(self.path)

    def test_cross_column_and_legacy(self):
        old = audit(self.path, self.plan, self.manifest)
        self.assertEqual(old['errors'], [])
        self.assertNotIn('reading_objects_checked', old)
        self.page['reading_focus'] = {'objects': ['form A', 'form B']}
        result = audit(self.path, self.plan, self.manifest)
        self.assertEqual(result['errors'], [])
        self.assertEqual(result['reading_objects_checked'], 2)

    def test_explicit_slots_and_named_objects(self):
        self.page['reading_focus'] = {'objects': ['form B'], 'slots': ['left', 'right']}
        self.assertTrue(audit(self.path, self.plan, self.manifest)['errors'])
        self.page['reading_focus'] = {'objects': ['form A', 'form B'], 'slots': ['left']}
        self.assertTrue(audit(self.path, self.plan, self.manifest)['errors'])
        self.page['reading_focus'] = {'objects': ['unknown']}
        self.assertTrue(audit(self.path, self.plan, self.manifest)['errors'])

    def test_hidden_target(self):
        self.slide.shapes[1]._element.xpath('./*/p:cNvPr')[0].set('hidden', '1')
        self.deck.save(self.path)
        self.page['reading_focus'] = {'objects': ['form B']}
        result = audit(self.path, self.plan, self.manifest)
        self.assertEqual(result['reading_objects_checked'], 0)
        self.assertTrue(any('hidden' in message for message in result['errors']))


if __name__ == '__main__':
    unittest.main()
