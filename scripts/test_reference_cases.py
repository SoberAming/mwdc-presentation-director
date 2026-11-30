import unittest
from reference_cases import cases,select,emphasis
from evidence_views import fitted,regions,marker_geometry


class ReferenceCaseTests(unittest.TestCase):
    def test_local_reading_task(self):
        self.assertEqual(len(cases()),13)
        p={'title':'渠道毛利异常','lead':'找出例外','items':[]}
        self.assertEqual(select(p,{'request':'方案'}, {'composition':'ledger'})['operation'],'exception')
        self.assertIsNone(select(p,{}, {'composition':'ledger','frame_locked':True}))
        self.assertIsNone(select(dict(p,title='概述',lead=''),{'request':'渠道毛利异常'}, {'composition':'ledger'}))

    def test_selection_does_not_decide_the_business_outcome(self):
        p={'items':[{'id':'one'}],'_case':{'operation':'exception'}}
        self.assertFalse(emphasis(p,{'composition':'ledger'}))
        with self.assertRaises(ValueError):emphasis(dict(p,emphasize_items=['two']),{'composition':'ledger'})

    def test_evidence_bounds(self):
        p={'figure':{'regions':[[.2,.1,.1,.4]]},'items':[{},{}]}
        self.assertEqual(len(regions(p)),1)
        with self.assertRaises(ValueError):regions(dict(p,items=[]))
        a,c=fitted([.2,.1,.1,.4],(1000,500),[0,0,100,100])
        self.assertEqual(a,[25,0,50,100])
        with self.assertRaises(ValueError):marker_geometry({'point':[0,0],'label':'A'},a,c)
        (x,y),_=marker_geometry({'point':[.25,.3],'label':'A'},a,c)
        self.assertAlmostEqual(x,50);self.assertAlmostEqual(y,50)

