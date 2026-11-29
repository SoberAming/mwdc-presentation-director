"""Offline acceptance checks using a newly generated three-point chart and an original test figure."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from io import BytesIO
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from relation_contract import validate
from chart_table import sync, audit, rows
from evidence_review import audit as review
from package_audit import nv

def graph(kind):
    return {'kind':kind,'nodes':[{'id':key,'label':key,'owner':key} for key in 'abc'],'order':list('abc'),
            'edges':[{'from':'a','to':'b','meaning':'first'},{'from':'b','to':'c','meaning':'second'}]}
class Evidence(unittest.TestCase):
    def test_semantic_contracts(self):
        for kind,family in [('hierarchy','F14'),('sequence','F13'),('handoff','F16')]:
            self.assertEqual(validate(graph(kind)),family)
        data=graph('feedback');data['edges'].append({'from':'c','to':'a','type':'feedback','meaning':'revise'})
        self.assertEqual(validate(data),'F07')
        data['edges'][-1].update({'from':'a','to':'c'})
        with self.assertRaisesRegex(ValueError,'反馈方向'):validate(data)
        data=graph('hierarchy');data['edges'].append({'from':'c','to':'a','meaning':'cycle'})
        with self.assertRaisesRegex(ValueError,'成环'):validate(data)
        data=graph('comparison');data['dimensions']=['cost']
        with self.assertRaisesRegex(ValueError,'二元比较'):validate(data)
        data['nodes']=data['nodes'][:2]
        for node in data['nodes']:node['values']={'cost':None}
        self.assertEqual(validate(data),'F15')
        del data['nodes'][1]['values']
        with self.assertRaisesRegex(ValueError,'维度'):validate(data)

    def test_native_chart_and_evidence(self):
        with TemporaryDirectory() as td:
            td=Path(td);deck=Presentation();s=deck.slides.add_slide(deck.slide_layouts[5]);s.shapes.title.name='title';s.shapes.title.text='Research'
            data={'page':1,'chart':'plot','table':'ledger','source_shape':'source','source':'local original','period':'2026Q1',
                  'unit':'items','precision':1,'additive':True,'categories':['A','B'],'series':[{'name':'count','values':[0,1.4]}]}
            chart=CategoryChartData();chart.categories=data['categories'];chart.add_series('count',[0,1.4])
            ch=s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,Inches(0),Inches(1),Inches(4),Inches(2),chart);ch.name='plot'
            tb=s.shapes.add_table(4,2,Inches(5),Inches(1),Inches(3),Inches(2));tb.name='ledger'
            def words(name,words,y):
                sh=s.shapes.add_textbox(Inches(0),Inches(y),Inches(4),Inches(.3));sh.name=name;sh.text=words;return sh
            words('claim','Counts recorded',3.2)
            pix=BytesIO();Image.new('RGB',(100,100),'white').save(pix,format='PNG');raw=pix.getvalue();pix.seek(0)
            pic=s.shapes.add_picture(pix,Inches(0),Inches(4),Inches(2),Inches(2));pic.name='figure';nv(pic._element).set('descr','source figure')
            words('status','complete',6);words('source','local original / 2026Q1 / items',6.5)
            src=td/'source.pptx';deck.save(src)
            a11y={'pages':[{'page':1,'title':'title','order':['title','claim','figure','status','source'],
                            'claims':[{'object':'claim','text':'Counts','source_object':'source','source':'local original','date':'2026Q1','unit':'items','figure':'figure'}],
                            'statuses':[{'object':'status','text':'complete'}],
                            'pictures':[{'object':'figure','sha256':sha256(raw).hexdigest(),'alt_contains':'source',
                                         'protected_regions':[{'label':'axis','box':[0,.75,1,.2]}]}]}]}
            self.assertEqual(review(src,a11y)['status'],'verified')
            dest=td/'edited.pptx';data['series'][0]['values'][1]=1.6
            self.assertEqual(sync(src,dest,data)['status'],'verified')
            self.assertEqual(audit(dest,data)['table'][-1],['合计','1.6'])
            self.assertEqual(review(dest,a11y)['status'],'verified')
            broken=deepcopy(data);broken['series'][0]['values'][0]=None
            self.assertEqual(sync(src,td/'incomplete.pptx',broken)['status'],'needs_source')
            self.assertFalse((td/'incomplete.pptx').exists())
            data['additive']=False;self.assertEqual(len(rows(data)),3)
            pic.crop_bottom=.4
            s.shapes[-1].text='2026Q1 / items'
            bad=td/'bad.pptx';deck.save(bad)
            faults=review(bad,a11y)['issues'];self.assertTrue(any('被裁掉' in f['issue'] for f in faults))
            self.assertTrue(any(f['object']=='source' for f in faults))
            with self.assertRaisesRegex(ValueError,'版本'):review(src,a11y,{'sha256':'00'})
if __name__=='__main__':unittest.main()
