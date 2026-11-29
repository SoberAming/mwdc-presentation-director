"""Check focal decisions, locked geometry and adjoining-page review windows."""
import copy
import unittest
from planner import plan


def focus(target, **bindings):
    return dict(target=target, task='Locate the changed joint',
                typography='Use a short caption matching the drawing label',
                allocation='Show both joints at the same scale',
                background='Keep the joint profile clear',
                color='Use the approved inspection mark', **bindings)


def slide(page, **fields):
    return dict(id=page, role='cover', takeaway='Inspection points', visual_available=True, **fields)


class ReadingFocusTests(unittest.TestCase):
    def test_first_slot_changes_candidate_and_effective_focus(self):
        pair = ['cover']
        data = {'slides': [slide('p1', reading_focus=focus('The inspection drawing', slots=['hero'], objects=pair))]}
        original = copy.deepcopy(data)
        drawing = plan(data)['slides'][0]
        self.assertEqual(data, original)
        self.assertEqual((drawing['layout'], drawing['focus']), ('hero-asymmetric', 'hero'))
        self.assertEqual(drawing['reading_focus'], data['slides'][0]['reading_focus'])
        data['slides'][0]['reading_focus'] = focus('The inspection question', slots=['title'])
        question = plan(data)['slides'][0]
        self.assertEqual((question['layout'], question['focus']), ('hero-centered', 'title'))
        self.assertNotIn('hero', question['slots'])

    def test_preserve_compatible_locks_and_fail_on_conflicts(self):
        data = {'allowed_themes': ['light'], 'slides': [
            slide('p1', layout='hero-asymmetric', reading_focus=focus('The question plus diagram', slots=['title','hero']))]}
        item = plan(data)['slides'][0]
        self.assertEqual((item['layout'],item['focus'],item['theme']), ('hero-asymmetric','title','light'))
        self.assertEqual(item['reading_focus']['slots'], ['title','hero'])
        data['slides'][0]['layout'] = 'hero-centered'
        with self.assertRaisesRegex(ValueError, 'hero-centered'):
            plan(data)
        task = {'id':'records','role':'evidence','takeaway':'Inspect the approval record',
                'composition_task':'data-led','reading_focus':focus('The original drawing', slots=['visual'])}
        with self.assertRaisesRegex(ValueError, 'data-led'):
            plan({'slides':[task]})

    def test_partial_storyboards_unrestricted_objects_and_real_neighbors(self):
        original = [slide('a'),slide('b'),slide('c'),slide('d')]
        legacy = plan({'slides':original})
        marked = copy.deepcopy(original)
        for index in (0,2,3):
            marked[index]['reading_focus'] = focus('The two inspection marks', objects=['Original detail', 'Measured detail'])
        current = plan({'slides':marked})
        self.assertEqual(current['slides'][1],legacy['slides'][1])
        self.assertNotIn('focus_reviews',legacy)
        self.assertNotIn('slots', current['slides'][2]['reading_focus'])
        self.assertEqual(current['slides'][2]['focus'], legacy['slides'][2]['focus'])
        self.assertEqual(current['focus_reviews'],[
            {'page':1,'window':[1,2]}, {'page':3,'window':[2,3,4]}, {'page':4,'window':[3,4]}])
        self.assertEqual(plan({'slides':marked[:1]})['focus_reviews'], [{'page':1,'window':[1]}])

    def test_reject_incomplete_or_unusable_bindings(self):
        for patch in ({'target':' '},{'color':None},{'objects':'caption'},{'objects':[]},
                      {'slots':['title','title']},{'slots':['unknown']}):
            details=focus('The visible detail')
            details.update(patch)
            with self.subTest(patch=patch), self.assertRaisesRegex(ValueError,'reading_focus'):
                plan({'slides':[slide('p1',reading_focus=details)]})


if __name__=='__main__':
    unittest.main()
