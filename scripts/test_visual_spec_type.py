"""Verify font-role writing and readback on editable PowerPoint objects."""

from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from build_visual_spec import build
from native_links import shape_map
from pptx_audit import NS
from test_visual_spec_background import fixture
from verify_visual_spec import asset_paths, digest, verify


class VisualSpecTypeTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.args = Namespace(brief=root / 'brief.json', contract=root / 'spec.json',
                              out=root / 'sample.pptx', deck=root / 'sample.pptx',
                              receipt=root / 'receipt.json', skill_root=None, check=False)
        self.brief, self.spec = fixture()
        for style in self.spec['roles'].values():
            style['background'] = 'quiet'
        self.spec['roles']['metrics'] = dict(composition='bars', panel='paper', track='ghost',
                                             scale=20, background='quiet')
        self.brief['pages'][0].update(title='旧书 intake', lead='先确认书况', note='点收后记录')
        self.brief['pages'][0]['items'][0].update(title='检查 item', body='查看外观 condition')
        self.brief['pages'].append(dict(number=3, role='metrics', title='练习 counts', lead='', note='',
                                        items=[dict(id='count', title='入库 books', body='18 本', value=18)]))
        self.spec['typography']['faces'] = {
            'title': {'latin': 'Georgia', 'east_asian': 'Noto Serif SC'},
            'body': {'latin': 'Aptos', 'east_asian': 'Noto Sans SC'},
            'node': {'east_asian': 'Microsoft YaHei'},
            'number': {'latin': 'Consolas'},
        }

    def write(self):
        self.args.brief.write_text(json.dumps(self.brief, ensure_ascii=False), 'utf-8')
        self.args.contract.write_text(json.dumps(self.spec, ensure_ascii=False), 'utf-8')
        with redirect_stdout(StringIO()):
            build(self.args)

    def report(self):
        return verify(self.args, self.brief, asset_paths(self.args.brief.parent, self.brief['pages']))

    def nodes(self, page):
        with ZipFile(self.args.deck) as archive:
            root = ET.fromstring(archive.read(f'ppt/slides/slide{page}.xml'))
        return shape_map(root.find('p:cSld/p:spTree', NS))

    @staticmethod
    def scripts(node):
        fonts = node.findall('p:txBody/a:p/a:r/a:rPr', NS)
        return {tuple(font.find('a:' + name, NS).get('typeface') for name in ('latin', 'ea')) for font in fonts}

    def test_writes_role_and_script_faces_and_legacy_fallback(self):
        self.write()
        first, third = self.nodes(1), self.nodes(3)
        for nodes, name, wanted in (
            (first, 'page-title', ('Georgia', 'Noto Serif SC')),
            (first, 'page-lead', ('Arial', 'Arial')),
            (first, 'item-cover-title', ('Aptos', 'Microsoft YaHei')),
            (first, 'item-cover-body', ('Aptos', 'Noto Sans SC')),
            (third, 'item-count-value', ('Consolas', 'Noto Sans SC')),
        ):
            self.assertEqual(self.scripts(nodes[name][0]), {wanted})
        self.assertEqual(self.report()['status'], 'PASS_STRUCTURAL_ONLY')

    def test_fails_if_body_face_is_substituted_in_package(self):
        self.write()
        result = self.args.deck.with_suffix('.changed')
        target = 'ppt/slides/slide1.xml'
        with ZipFile(self.args.deck) as source, ZipFile(result, 'w') as dest:
            for part in source.namelist():
                data = source.read(part)
                if part == target:
                    root = ET.fromstring(data)
                    nodes = shape_map(root.find('p:cSld/p:spTree', NS))
                    east_asian = nodes['item-cover-body'][0].find('p:txBody/a:p/a:r/a:rPr/a:ea', NS)
                    east_asian.set('typeface', 'Arial')
                    data = ET.tostring(root, encoding='utf-8')
                dest.writestr(part, data)
        result.replace(self.args.deck)
        receipt = json.loads(self.args.receipt.read_text('utf-8'))
        receipt['pptx_sha256'] = digest(self.args.deck)
        self.args.receipt.write_text(json.dumps(receipt), 'utf-8')
        report = self.report()
        self.assertEqual(report['status'], 'FAIL')
        self.assertIn('item-cover-body body face differs from contract', report['pages'][0]['errors'])


if __name__ == '__main__':
    unittest.main()
