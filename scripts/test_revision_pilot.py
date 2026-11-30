import copy
import json
import unittest
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'review-engine'))
from competition import schedule
from ledger_layout import fitted_rows, readable_ink
from reference_style import transfer


class PilotTests(unittest.TestCase):
    def test_budget_follows_viewer_task(self):
        pages=[('cover','是否启动试点'),('evidence','资金从哪来'),('editorial','缺证据时先暂停')]
        for index,reason in [(1,'审批前必须确认预算和计费边界。'),(2,'操作时要先识别需暂停的例外。')]:
            story={'slides':[dict(id=str(i),role=role,takeaway=title,copy=title,relation='statement',
                                  review_need=dict(decision=0,misread=0,evidence=0,reason='背景介绍'))
                             for i,(role,title) in enumerate(pages)]}
            story['slides'][index]['review_need'].update(decision=2,reason=reason)
            tasks=schedule(story,'standard',1)['tasks']
            chosen=[t for t in tasks if len(t['candidates'])>1]
            self.assertEqual([(c['page'],c['reason']) for c in chosen],[(index+1,reason)])
            story['slides'][index]['design_priority']='locked'
            self.assertEqual(len(schedule(story,'standard',1)['tasks'][index]['candidates']),1)

    def test_record_height_and_contrast(self):
        faces={'ea':'DengXian','latin':'Arial'}
        heights=fitted_rows([{'title':'状态','body':'完成'},{'title':'状态','body':'需要更多说明。'*24}],
                            92,275,18,15,faces,faces)
        self.assertLess(heights[0],heights[1])
        palette={'ink':'16252A','white':'FFFFFF','panel':'EEF0F0'}
        self.assertEqual(readable_ink(palette,'panel'),'ink')

    def test_reference_measures_target_size_and_honors_lock(self):
        source={'size_inches':[10,6],'pages':{'2':{'objects':{'4':{'bounds_pt':[36,24,648,50],
                'runs':[{'ea':'Source Title','latin':'Arial','size_pt':32}]}}}}}
        base={'canvas_pt':[960,540],'anchors':{'right':0},'typography':{'title':40},'palette':{}}
        mapping={'anchors':{'right':{'page':2,'object':4}},'typography':{'title':{'page':2,'object':4}}}
        result=transfer(source,base,mapping)
        self.assertEqual(result['anchors']['right'],48)
        self.assertEqual(base['anchors']['right'],0)
        base['typography']['font_selection']={'locks':{'cjk_title':'Approved'}}
        with self.assertRaises(ValueError):transfer(source,base,mapping)


if __name__=='__main__':unittest.main()
