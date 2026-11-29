import copy
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as ET
import wave

from stage import compose, audit, rehearse
from stage_io import NS, box, layers, presentation, tag, file_sha, dump, replace_parts, notes_text, note_part, child

def calibration(target):
    fixture=Path(__file__).resolve().parents[1]/'examples/p0-native/fixture.pptx'
    with ZipFile(fixture) as z:
        slides,canvas=presentation(z)
        i=2
        root=ET.fromstring(z.read(slides[i]));panel=root.find('p:cSld',NS)
        bg=panel.find('p:bg',NS)
        if bg is not None:panel.remove(bg)
        bg=ET.Element(tag('p','bg'));panel.insert(0,bg)
        bp=child(bg,'p','bgPr');gradient=child(bp,'a','gradFill',rotWithShape=1)
        stops=child(gradient,'a','gsLst')
        for pos,color in [(0,'F8FBFD'),(100000,'D8E7EF')]:
            stop=child(stops,'a','gs',pos=pos);child(stop,'a','srgbClr',val=color)
        child(gradient,'a','lin',ang=0,scaled=1)
        replacement={slides[i]:dump(root)}
    source=target/'calibration-input.pptx'
    replace_parts(fixture,source,replacement)
    pgs=[];layout=[]
    with ZipFile(source) as z:
        for idx,sp in enumerate(slides,1):
            objects=layers(ET.fromstring(z.read(sp)))
            coords={str(sid):box(shp) for sid,shp in objects.items()}
            page={'cues':[{'action':'查看样稿','spoken':'原生图表与工作簿随交付。','trigger':'当页开始','pause_s':1}], 'flip':'复核后翻页。'}
            if idx==3:page['cues'][0]['reveal']=4
            pgs.append(page);layout.append({'objects':coords})
    plan={'source_sha256':file_sha(source),'pages':pgs}
    common={'name':'校准','canvas':[round(x/9525) for x in canvas],'approval':'simulated','pages':layout,'zones':[]}
    live=target/'calibration-live.pptx';read=target/'calibration-readback.pptx'
    report1=compose(source,live,plan,{**common,'mode':'show'})
    reader=copy.deepcopy(common)
    reader['pages'][2]['caption']={'text':'图表和表格保留，可直接修改原始数字。','box':[90,600,700,40],'pt':14,'color':'223344'}
    report2=compose(source,read,plan,{**reader,'mode':'readback'})
    return source,live,read,plan,common,report1,report2

class StageTest(unittest.TestCase):
    def test_two_editions_preserve_chart_notes_gradient(self):
        with tempfile.TemporaryDirectory() as td:
            src,live,reader,plan,profile,show,read=calibration(Path(td))
            for report in (show,read):
                self.assertFalse(report['issues']);page=report['pages'][2]
                self.assertEqual(page['objects']['4']['type'],'native-chart')
                self.assertEqual(page['gradient_fills'],1);self.assertTrue(page['notes_present'])
            self.assertEqual(show['pages'][2]['reveal'],[4])
            self.assertFalse(read['pages'][2]['reveal'])
            with ZipFile(src) as left,ZipFile(reader) as right,ZipFile(live) as stage:
                attachments=[n for n in left.namelist() if n.endswith('.xlsx') or n.startswith('ppt/charts/') and n.endswith('.xml')]
                self.assertTrue(any(n.endswith('.xlsx') for n in attachments))
                for n in attachments:self.assertEqual(left.read(n),right.read(n));self.assertEqual(left.read(n),stage.read(n))
            cfg={**profile,'mode':'show','zones':[{'name':'讲者模拟框','bounds':[0,0,1280,720]}]}
            collisions=audit(live,plan,cfg,src)['issues']
            self.assertTrue(any(i['page']==3 and i['object']==4 and i['zone']=='讲者模拟框' for i in collisions))
            stale={**plan,'source_sha256':'0'*64}
            with self.assertRaisesRegex(ValueError,'different source'):compose(src,reader,stale,{**profile,'mode':'show'})
    def test_measured_time_overrun(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            with wave.open(str(root/'1-1.wav'),'wb') as wav:
                wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(8000);wav.writeframes(b'\x00\x00'*8000)
            plan={'source_sha256':'fixture','pages':[{'cues':[{'pause_s':2,'trigger':'开场','trim_option':'缩短导语'}],'flip':'进下一页'}]}
            r=rehearse(plan,root,2)
            self.assertEqual(r['duration_s'],3.0);self.assertEqual(r['overrun_s'],1.0)
            self.assertEqual(r['compression_candidates'][0]['page'],1)

if __name__=='__main__':unittest.main()
