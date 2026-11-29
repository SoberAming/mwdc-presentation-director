import unittest

from expressive import build_v14, audit


class ReferenceSupportTest(unittest.TestCase):
    def test_reference_colors_and_contrast(self):
        result = build_v14('enterprise-tech','cobalt-orange','#FF6B42','#5BA3EB',support='#8e7ef0')
        self.assertEqual(result['expression']['reference_support'],'#8E7EF0')
        for roles in result['expression']['roles'].values():
            self.assertEqual([roles[r]['fill'] for r in ('primary','accent','support')],['#FF6B42','#5BA3EB','#8E7EF0'])
        self.assertTrue(all(item['pass'] for item in audit(result)))

    def test_locked_color_set(self):
        args=('enterprise-tech','cobalt-orange','#087CBC','#EEA744',True)
        existing=build_v14(*args)
        self.assertEqual(existing['expression']['roles']['light']['support']['fill'],'#087CBC')
        self.assertNotIn('reference_support',existing['expression'])
        self.assertEqual(build_v14(*args,support='#eea744')['expression']['roles']['dark']['support']['fill'],'#EEA744')
        with self.assertRaisesRegex(ValueError,'locked palette'):
            build_v14(*args,support='#556644')

    def test_invalid_reference_color(self):
        with self.assertRaisesRegex(ValueError,'RRGGBB'):
            build_v14('enterprise-tech','cobalt-orange',support='red')

if __name__=='__main__':
    unittest.main()

