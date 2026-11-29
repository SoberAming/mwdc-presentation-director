import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import typography as tp


class FontPreferencesTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.rows = []
        for name, weight in [('Reference', 700), ('Brand', 700), ('Inter', 700), ('Light', 300)]:
            file = Path(directory.name) / name
            file.write_bytes(name.encode())
            self.rows.append(dict(names=[name], file=str(file), index=0, style='Regular', weight=weight))
        def metadata(row, points):
            return dict(coverage='checked',missing=[],weight=row['weight'],variable_axes={})
        mock = patch.object(tp,'inspect_face',side_effect=metadata)
        mock.start()
        self.addCleanup(mock.stop)
        self.texts = {role: '' for role in tp.ROLES}
        self.texts['title'] = 'Form'
        self.prefs = {'title': {'latin': ['Absent', 'Light', 'Reference']}}

    def title(self, prefs=None, locks=None):
        result = tp.plan('enterprise-tech',self.texts,self.rows,locks=locks,preferences=prefs)
        return result['roles']['title']['fonts']['latin']

    def test_role_and_fallback(self):
        selected = self.title(self.prefs)
        self.assertEqual((selected['family'],selected['preference']['selection']), ('Reference','reference'))
        fallback = self.title({'title': {'latin':['Ref','Absent','Light']}})
        self.assertEqual((fallback['family'],fallback['preference']['selection']),('Inter','profile_fallback'))
        self.assertEqual(self.title()['family'],'Inter')

    def test_locked_family_is_exclusive(self):
        selected = self.title(self.prefs,{'latin_title':'Brand'})
        self.assertEqual((selected['family'],selected['preference']['selection']),('Brand','brand_lock'))
        blocked = self.title(self.prefs,{'latin_title':'Unavailable Brand'})
        self.assertEqual(blocked['status'],'blocked_locked_font')
        self.assertNotIn('family',blocked)

    def test_invalid_input(self):
        for bad in [{'titel':{}},{'title':{'latin':'Reference'}},{'title':{'latin':[' ']}},{'title':{'en':[]}}]:
            with self.subTest(prefs=bad), self.assertRaises(ValueError):
                self.title(bad)

class InstalledReaderTest(unittest.TestCase):
    def test_bundled_static_font_without_fonttools(self):
        try:
            import reportlab
        except ImportError:
            self.skipTest('ReportLab is optional')
        path = Path(reportlab.__file__).parent/'fonts'/'Vera.ttf'
        if not path.is_file():
            self.skipTest('ReportLab distribution omits the test font')
        row = next(tp.reportlab_faces(path))
        self.assertIn('Bitstream Vera Sans',row['names'])
        with patch.object(tp,'load_font',side_effect=ImportError):
            meta = tp.inspect_face(row,{ord('A'),0x10ffff})
        self.assertEqual(meta['reader'],'ReportLab')
        self.assertEqual(meta['weight'],400)
        self.assertEqual(meta['missing'],['U+10FFFF'])

if __name__=='__main__':
    unittest.main()

