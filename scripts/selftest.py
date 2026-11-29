#!/usr/bin/env python3
"""Regression tests using installed PptxGenJS; no network. Exercises real OOXML."""
import json, subprocess, tempfile, unittest, zipfile, sys
from pathlib import Path
from xml.etree import ElementTree as ET
from pptx_audit import audit, NS
ROOT=Path(__file__).resolve().parents[1]
class TestDirections(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp);subprocess.run(['node',str(ROOT/'examples/demo.cjs'),str(t)],check=True);p=t/'demo.pptx';m=json.loads((t/'edges.json').read_text());r=audit(p,m);self.assertEqual(r['slides'],3);self.assertEqual(r['edges_checked'],4);self.assertFalse(r['errors'],r)
            wrong=json.loads(json.dumps(m));e=wrong['edges'][2];e['from'],e['to']=e['to'],e['from'];self.assertTrue(audit(p,wrong)['errors'])
            missing=json.loads(json.dumps(m));missing['edges'][0]['edge']='not-there';self.assertTrue(audit(p,missing)['errors'])
            self.assertTrue(audit(p)['warnings'])
            # Corrupt the real saved native arrow, keeping the approved manifest unchanged.
            broken=t/'broken.pptx'; target='ppt/slides/slide2.xml'
            with zipfile.ZipFile(p) as zin, zipfile.ZipFile(broken,'w',zipfile.ZIP_DEFLATED) as zout:
                for f in zin.infolist():
                    data=zin.read(f.filename)
                    if f.filename==target:
                        root=ET.fromstring(data)
                        for el in root.findall('.//p:sp',NS):
                            nv=el.find('p:nvSpPr/p:cNvPr',NS)
                            if nv is not None and nv.get('name')=='edge__observe__plan':
                                x=el.find('p:spPr/a:xfrm',NS);x.set('flipH','1');break
                        data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
                    zout.writestr(f,data)
            self.assertTrue(audit(broken,m)['errors'])
    def test_four_diagonals(self):
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp);script=t/'diag.cjs';out=t/'diag.pptx';manifest=t/'edges.json'
            module=subprocess.check_output(['node','-p',"require.resolve('pptxgenjs')"],cwd=ROOT,text=True).strip()
            # Same center -> different target quadrant; checks exact geometry of each arrow.
            script.write_text('''const P=require(%s),fs=require('fs'),kit=require(%s);const p=new P();p.layout='LAYOUT_WIDE';const es=[];for(const [i,b] of [[0,{x:1,y:1,w:1,h:1}],[1,{x:10,y:1,w:1,h:1}],[2,{x:1,y:5,w:1,h:1}],[3,{x:10,y:5,w:1,h:1}]]){let s=p.addSlide();let a={x:5,y:3,w:1,h:1};kit.node(s,a,{name:'a',text:'A'});kit.node(s,b,{name:'b',text:'B'});kit.connect(s,a,b,{name:'edge'});es.push({slide:i+1,edge:'edge',from:'a',to:'b'});}fs.writeFileSync(%s,JSON.stringify({edges:es}));p.writeFile({fileName:%s});'''%(json.dumps(module),json.dumps(str(ROOT/'scripts/design-kit.cjs')),json.dumps(str(manifest)),json.dumps(str(out))),encoding='utf8')
            subprocess.run(['node',str(script)],check=True);r=audit(out,json.loads(manifest.read_text()));self.assertFalse(r['errors'],r);self.assertEqual(r['edges_checked'],4)
if __name__=='__main__':unittest.main(verbosity=2)
