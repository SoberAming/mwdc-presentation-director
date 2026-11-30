"""Regression coverage for the sample gate's evidence and approval boundaries."""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from review_visual_sample import file_sha, validate


class ReviewVisualSampleTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.deck = self.root / 'test.pptx'
        presentation = Presentation()
        for label in ('Cover', 'Decide what to check next'):
            slide = presentation.slides.add_slide(presentation.slide_layouts[6])
            title = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(5), Inches(1))
            title.name = 'page-title'
            title.text = label
        presentation.save(self.deck)
        self.digest = file_sha(self.deck)
        frame = self.root / 'p02.png'
        Image.new('RGB', (400, 300), '#fbfaf7').save(frame)
        self.frame = frame
        self.build = {'status': 'built', 'pptx_sha256': self.digest, 'pages': [
            {'page': 1, 'applied_role': {'composition': 'cover'}},
            {'page': 2, 'applied_role': {'composition': 'pairs'}},
        ]}
        self.render = {'renderer': 'Microsoft PowerPoint', 'sha256': self.digest, 'frames': [
            {'filename': frame.name, 'page': 2, 'sha256': file_sha(frame)},
        ]}
        self.review = {'deck_sha256': self.digest, 'reviewer_type': 'fresh_eye_same_agent', 'pages': [{
            'page': 2, 'frame_sha256': file_sha(frame),
            'focus': {'status': 'pass', 'object': 'page-title', 'observation': 'The short heading reads first.'},
            'material': {'status': 'pass', 'decision': 'quiet solid', 'observation': 'The quiet field separates the two labels.'},
            'typography': {'status': 'pass', 'observation': 'Heading and labels use visibly distinct size and weight.'},
        }]}

    def run_gate(self, require_powerpoint=False):
        inputs = []
        for name in ('build', 'render', 'review'):
            path = self.root / (name + '.json')
            path.write_text(json.dumps(getattr(self, name)), encoding='utf-8')
            inputs.append(path)
        return validate(self.deck, *inputs, require_powerpoint=require_powerpoint)

    def test_powerpoint_hash_and_reviewed_quiet_body_page_pass(self):
        result = self.run_gate(require_powerpoint=True)
        self.assertEqual('PASS_VISUAL_SAMPLE', result['status'])
        self.assertEqual('quiet solid', result['pages'][0]['observations']['material']['decision'])

    def test_standard_capture_schema_is_supported(self):
        self.render = {'renderer': {'application': 'LibreOffice + Poppler'}, 'deck_sha256': self.digest,
                       'pages': {'2': {'path': self.frame.name, 'sha256': file_sha(self.frame)}}}
        self.assertEqual('PASS_VISUAL_SAMPLE', self.run_gate()['status'])
        with self.assertRaisesRegex(ValueError, 'PowerPoint render required'):
            self.run_gate(require_powerpoint=True)

    def test_reviewer_requests_revision(self):
        self.review['pages'][0]['material'].update(status='revise', observation='The paper flecks draw the eye first.')
        result = self.run_gate()
        self.assertEqual('REVISION_NEEDED', result['status'])
        self.assertEqual(['page 2, material: The paper flecks draw the eye first.'], result['revisions'])

    def test_cover_cannot_replace_body_slide(self):
        self.review['pages'][0]['page'] = 1
        with self.assertRaisesRegex(ValueError, 'not an ordinary body slide'):
            self.run_gate()

    def test_no_hash_matched_render_means_no_visual_approval(self):
        prior = self.render
        self.render = {'status': 'PASS_STRUCTURAL_ONLY', 'sha256': self.digest}
        with self.assertRaisesRegex(ValueError, 'name the application'):
            self.run_gate()
        self.render = prior
        self.render['sha256'] = 'old-deck'
        with self.assertRaisesRegex(ValueError, 'another PPTX'):
            self.run_gate()
        self.render['sha256'] = self.digest
        Image.new('RGB', (400, 300), '#c6b3a2').save(self.frame)
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.run_gate()

    def test_actual_focus_object_and_nonempty_observations_are_required_when_declared(self):
        self.review['pages'][0]['focus']['object'] = 'missing'
        with self.assertRaisesRegex(ValueError, 'not an editable object'):
            self.run_gate()
        self.review['pages'][0]['focus']['object'] = 'page-title'
        self.review['pages'][0]['typography']['observation'] = ''
        with self.assertRaisesRegex(ValueError, 'visible observation'):
            self.run_gate()


if __name__ == '__main__':
    unittest.main()
