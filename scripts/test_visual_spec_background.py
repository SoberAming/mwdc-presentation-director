"""Exercise automatic, protected, and fallback backgrounds through editable PPTX files."""

from argparse import Namespace
from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image

from build_visual_spec import build
from pptx_audit import NS
from verify_visual_spec import asset_paths, verify
import visual_spec_art


RUNNER = Path(__file__).with_name('run_visual_spec.py')


def fixture():
    brief = {
        'project': 'Volunteer shift',
        'footer': 'Training exercise',
        'pages': [
            {
                'number': 1,
                'role': 'explain',
                'title': 'Sort incoming books',
                'lead': 'Check condition before recording each copy.',
                'note': 'Move accepted copies to the sorting basket.',
                'items': [
                    {'id': 'cover', 'title': 'Check the cover', 'body': 'Look for moisture or heavy staining.'},
                    {'id': 'pages', 'title': 'Check the pages', 'body': 'Set incomplete copies aside.'},
                ],
            },
            {
                'number': 2,
                'role': 'records',
                'title': 'Record the closing count',
                'lead': 'Leave enough detail for the next shift.',
                'note': '',
                'items': [{'id': 'count', 'title': 'Count', 'body': 'Accepted, shelved and held.'}],
            },
        ],
    }
    spec = {
        'schema': 1,
        'canvas_pt': [640, 360],
        'anchors': {
            'left': 40, 'right': 40, 'title': 38, 'lead': 80,
            'body_top': 132, 'body_bottom': 264, 'note': 284, 'footer': 326,
        },
        'palette': {
            'ink': '243039', 'muted': '425966', 'white': 'FFFFFF', 'mist': 'E9ECED',
            'paper': 'FBF6E8', 'night': '1A2B34', 'night_inset': '2B3F4D',
            'rule': 'C9D4D4', 'rule_dark': '465F6A', 'ghost': 'EEF0E2',
            'blue': '235872', 'blue_light': 'C0DFE8',
            'honey': 'CC9D68', 'teal': '5EA7AA',
        },
        'typography': {
            'title_family': 'Arial', 'body_family': 'Arial', 'lead_family': 'Arial',
            'cover': 33, 'title': 27, 'lead': 15, 'node': 15,
            'body': 13, 'note': 11, 'footer': 9,
        },
        'backgrounds': {'quiet': {'type': 'solid', 'tone': 'light', 'color': 'paper'}},
        'roles': {
            'explain': {
                'composition': 'pairs', 'panel': 'paper', 'columns': 2, 'gutter': 16,
            },
            'records': {
                'composition': 'ledger', 'panel': 'blue', 'label_fraction': .3,
            },
        },
    }
    return brief, spec


class VisualSpecBackgroundTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.brief, self.spec = fixture()

    def build_deck(self, name, *, auto=False):
        brief, contract = (self.folder / f'{name}.{field}.json' for field in ('brief', 'contract'))
        self.write_json(brief, self.brief)
        self.write_json(contract, self.spec)
        out = self.folder / f'{name}.pptx'
        receipt = self.folder / f'{name}.receipt.json'
        args = Namespace(brief=brief, contract=contract, out=out, deck=out, receipt=receipt,
                         skill_root=None, check=False, auto_background=auto)
        with redirect_stdout(StringIO()):
            build(args)
        return args, json.loads(receipt.read_text(encoding='utf-8'))

    @staticmethod
    def write_json(path, value):
        path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')

    def verify_deck(self, args):
        source = json.loads(args.brief.read_text(encoding='utf-8'))
        return verify(args, source, asset_paths(args.brief.parent, source['pages']))

    def expect_verified(self, args):
        report = self.verify_deck(args)
        self.assertEqual('PASS_STRUCTURAL_ONLY', report['status'], report['errors'])
        return report

    def test_existing_explicit_solid_material_and_approved_image_remain_verified(self):
        self.spec['roles']['records']['background'] = 'quiet'
        self.spec['roles']['explain']['background'] = 'original'
        variants = {
            'solid': {'type': 'solid', 'tone': 'light', 'color': 'paper'},
            'material': {'type': 'material', 'tone': 'light', 'color': 'paper',
                         'light': 'honey', 'recipe': 'linen', 'strength': .55},
            'image': {'type': 'image', 'tone': 'light', 'color': 'paper', 'src': 'approved.png'},
        }
        image = self.folder / 'approved.png'
        Image.new('RGB', (640, 360), '#DDCAA4').save(image)
        for kind, settings in variants.items():
            with self.subTest(kind=kind):
                self.spec['backgrounds']['original'] = settings
                args, receipt = self.build_deck(kind)
                self.assertEqual(settings, receipt['pages'][0]['applied_background'])
                self.assertNotIn('background_policy', receipt['pages'][0])
                report = self.expect_verified(args)
                self.assertEqual(kind != 'solid', bool(report['pages'][0]['background_picture_sha256']))
                if kind == 'image':
                    actual = receipt['pages'][0]['artwork']['background']
                    self.assertEqual(sha256(image.read_bytes()).hexdigest(), actual['source_sha256'])

    def test_authoring_runner_promotes_ordinary_solid_but_keeps_explicit_quiet_page(self):
        self.spec['roles']['explain']['background'] = 'quiet'
        self.spec['roles']['records']['background'] = 'quiet'
        brief = self.folder / 'brief.json'
        contract = self.folder / 'visual.json'
        out = self.folder / 'normal.pptx'
        receipt = self.folder / 'normal.receipt.json'
        self.write_json(brief, self.brief)
        self.write_json(contract, self.spec)
        shared = ['--brief', str(brief), '--contract', str(contract), '--receipt', str(receipt)]
        build_run = subprocess.run(
            [sys.executable, '-B', str(RUNNER), 'build', *shared, '--out', str(out)],
            capture_output=True, text=True, encoding='utf-8',
        )
        self.assertEqual(0, build_run.returncode, build_run.stderr or build_run.stdout)
        rows = json.loads(receipt.read_text(encoding='utf-8'))['pages']
        self.assertEqual('material', rows[0]['applied_background']['type'])
        self.assertEqual('promoted_solid', rows[0]['background_policy']['source'])
        self.assertEqual('solid', rows[1]['applied_background']['type'])
        verify_run = subprocess.run(
            [sys.executable, '-B', str(RUNNER), 'verify', *shared, '--deck', str(out)],
            capture_output=True, text=True, encoding='utf-8',
        )
        self.assertEqual(0, verify_run.returncode, verify_run.stderr or verify_run.stdout)
        self.assertEqual('PASS_STRUCTURAL_ONLY', json.loads(verify_run.stdout)['status'])

    def test_authoring_preserves_locked_plain_background(self):
        self.spec['roles']['explain']['background'] = 'quiet'
        self.spec['roles']['records']['background'] = 'quiet'
        self.spec['backgrounds']['quiet']['locked'] = True
        args, receipt = self.build_deck('locked', auto=True)
        self.assertEqual('solid', receipt['pages'][0]['applied_background']['type'])
        self.assertIsNone(self.expect_verified(args)['pages'][0]['background_picture_sha256'])

    def test_ordinary_infers_local_texture_and_dense_reference_stays_quiet(self):
        args, receipt = self.build_deck('auto', auto=True)
        ordinary, dense = receipt['pages']
        self.assertEqual('material', ordinary['applied_background']['type'])
        self.assertIn('background_policy', ordinary)
        self.assertEqual('solid', dense['applied_background']['type'])
        report = self.expect_verified(args)
        self.assertTrue(report['pages'][0]['background_picture_sha256'])
        self.assertIsNone(report['pages'][1]['background_picture_sha256'])

    def test_theme_defaults_change_actual_embedded_art(self):
        fingerprints = []
        for name, light in (('paper', 'honey'), ('precision', 'teal')):
            self.brief['background_theme'] = {'recipe': name, 'light': light, 'strength': .6,
                                              'quiet': [.05, .12, .67, .66]}
            args, receipt = self.build_deck(name)
            self.assertEqual(name, receipt['pages'][0]['applied_background']['recipe'])
            report = self.expect_verified(args)
            fingerprint = report['pages'][0]['background_picture_sha256']
            fingerprints.append(fingerprint)
            with ZipFile(args.deck) as archive:
                media = (archive.read(path) for path in archive.namelist() if path.startswith('ppt/media/'))
                art = next(data for data in media if sha256(data).hexdigest() == fingerprint)
            with Image.open(BytesIO(art)) as picture:
                quiet = picture.getpixel((picture.width * 16 // 100, picture.height * 30 // 100))
                edge = picture.getpixel((picture.width * 90 // 100, picture.height * 27 // 100))
            self.assertGreater(sum(abs(a - b) for a, b in zip(quiet, edge)), 4)
        self.assertEqual(len(set(fingerprints)), 2)
        self.assertTrue(all(fingerprints))

    def test_fallback_uses_native_gradient_and_keeps_approved_visual(self):
        self.brief['pages'][0]['asset'] = 'evidence.png'
        Image.new('RGB', (50, 50), '#9AA488').save(self.folder / 'evidence.png')
        render = visual_spec_art.background_art

        def fail_local_texture(settings, *args, **kwargs):
            if settings['type'] == 'material':
                raise OSError('background renderer temporarily unavailable')
            return render(settings, *args, **kwargs)

        with patch.object(visual_spec_art, 'background_art', side_effect=fail_local_texture):
            args, receipt = self.build_deck('fallback', auto=True)
        actual = receipt['pages'][0]
        self.assertEqual('gradient', actual['applied_background']['type'])
        self.assertEqual('material_render_error', actual['background_policy']['reason'])
        self.assertIn('evidence.png', receipt['assets'])
        report = self.expect_verified(args)
        self.assertEqual('gradient', report['pages'][0]['background']['type'])
        self.assertIsNone(report['pages'][0]['background_picture_sha256'])

    def test_unavailable_material_capability_is_reported_without_false_pass(self):
        with patch.object(visual_spec_art, 'material_available', return_value=False):
            args, receipt = self.build_deck('older-image-runtime', auto=True)
        auto = receipt['pages'][0]
        self.assertEqual('gradient', auto['applied_background']['type'])
        self.assertEqual('material_unavailable', auto['background_policy']['reason'])
        self.expect_verified(args)
        auto['background_policy']['reason'] = 'unreported'
        self.write_json(args.receipt, receipt)
        tampered = self.verify_deck(args)
        self.assertEqual('FAIL', tampered['status'])
        self.assertTrue(any('background policy' in error for error in tampered['errors']), tampered['errors'])

    def test_theme_with_unreadable_body_color_fails_before_writing(self):
        self.spec['palette']['muted'] = self.spec['palette']['paper']
        with self.assertRaisesRegex(ValueError, 'contrast'):
            self.build_deck('unreadable', auto=True)
        self.assertFalse((self.folder / 'unreadable.pptx').exists())

    def test_missing_approved_background_is_not_silently_replaced(self):
        self.spec['roles']['explain']['background'] = 'original'
        self.spec['backgrounds']['original'] = {
            'type': 'image', 'tone': 'light', 'color': 'paper', 'src': 'missing.png',
        }
        with self.assertRaises((OSError, ValueError)):
            self.build_deck('missing-input', auto=True)
        self.assertFalse((self.folder / 'missing-input.pptx').exists())

    def test_removed_texture_fails_even_if_deck_receipt_hash_is_updated(self):
        args, receipt = self.build_deck('original', auto=True)
        corrupt = self.folder / 'tampered.pptx'
        with ZipFile(args.deck) as source, ZipFile(corrupt, 'w') as output:
            for entry in source.infolist():
                data = source.read(entry)
                if entry.filename == 'ppt/slides/slide1.xml':
                    root = ET.fromstring(data)
                    tree = root.find('p:cSld/p:spTree', NS)
                    pictures = tree.findall('p:pic', NS)
                    self.assertEqual(1, len(pictures))
                    tree.remove(pictures[0])
                    data = ET.tostring(root, encoding='utf-8')
                output.writestr(entry, data)
        args.deck = corrupt
        receipt['pptx_sha256'] = sha256(corrupt.read_bytes()).hexdigest()
        self.write_json(args.receipt, receipt)
        report = self.verify_deck(args)
        self.assertEqual('FAIL', report['status'])
        self.assertTrue(any('background' in error for error in report['errors']), report['errors'])


if __name__ == '__main__':
    unittest.main()
