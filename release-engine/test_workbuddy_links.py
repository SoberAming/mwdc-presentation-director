import json
import unittest

from workbuddy_links import project_links


class ShallowDocs(unittest.TestCase):
    def test_original_paths_restore_but_portable_views_use_shallow_paths(self):
        source = b'[spec](deep/spec.md#relations) [plate](../examples/plate.png) [entry](../SKILL.md)'
        entry = b'---\nname: original\n---\n[detail](references/deep/spec.md)'
        upload = entry.replace(b'name: original', b'name: stable-id\ndisplay_name_en: PPT Visual Director')
        spec = b'~~~/tmp\n[keep](../brief.md)\n~~~\n[brief](../brief.md)'
        mapping = {'omitted_examples': ['examples/plate.png'], 'files': {
            'SKILL.md': {'file':'release-engine/canonical-entry.md'},
            'references/brief.md': {'file':'references/brief.md'},
            'references/deep/spec.md': {'file':'references/deep~spec.md'}}}
        result = project_links({'profile-map.json': json.dumps(mapping).encode(), 'SKILL.md':upload,
            'release-engine/canonical-entry.md':entry, 'references/brief.md': source, 'references/deep~spec.md':spec})
        mapped = json.loads(result['profile-map.json'])['files']
        self.assertEqual(result[mapped['references/brief.md']['file']],source)
        self.assertEqual(result[mapped['SKILL.md']['file']],entry)
        self.assertIn(b'display_name_en: PPT Visual Director',result['SKILL.md'])
        self.assertIn(b'references/deep~spec.md', result['SKILL.md'])
        brief = result[mapped['references/brief.md']['view']].decode()
        self.assertIn('[spec](deep~spec.md#relations)',brief)
        self.assertIn('plate（完整版附带）',brief)
        self.assertIn('[entry](../SKILL.md)',brief)
        self.assertEqual(result[mapped['references/deep/spec.md']['view']],spec.replace(b'~~~\n[brief](../brief.md)',b'~~~\n[brief](brief.md)'))


if __name__ == '__main__':
    unittest.main()
