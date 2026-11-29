#!/usr/bin/env python3
"""Verify explicitly authored top-level text runs against role/face manifests (not rendering)."""
import argparse,json,zipfile,re
from pathlib import Path
from xml.etree import ElementTree as ET
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
def audit(pptx,expected):
    errors=[];n=0
    with zipfile.ZipFile(pptx) as z:
        for e in expected:
            slide=int(e['slide']);name=e['shape'];path=f'ppt/slides/slide{slide}.xml'
            if path not in z.namelist():errors.append(f'{slide}: missing slide');continue
            root=ET.fromstring(z.read(path));s=[x for x in root.findall('./p:cSld/p:spTree/p:sp',NS) if (x.find('./p:nvSpPr/p:cNvPr',NS) is not None and x.find('./p:nvSpPr/p:cNvPr',NS).get('name')==name)]
            if len(s)!=1:errors.append(f'{slide}: missing/duplicate {name}');continue
            for r in s[0].findall('./p:txBody/a:p/a:r',NS):
                if not (r.findtext('a:t','',NS) or '').strip():continue
                n+=1;rp=r.find('a:rPr',NS)
                if rp is None:errors.append(f'{slide}/{name}: no explicit run font');continue
                for tag,key in [('a:latin','latin'),('a:ea','cjk')]:
                    v=rp.find(tag,NS)
                    if e.get(key) and (v is None or v.get('typeface')!=e[key]):errors.append(f'{slide}/{name}: {key} mismatch')
                if 'bold' in e and (rp.get('b') in ('1','true'))!=e['bold']:errors.append(f'{slide}/{name}: bold mismatch')
    return {'status':'PASS' if not errors and n else 'FAIL','runs_checked':n,'errors':errors or ([] if n else ['no text runs verified']),'limits':'Manifest-named top-level native text boxes only. Theme/master/table/chart/group text and actual target rendering require additional review.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pptx',type=Path);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--out',type=Path);a=p.parse_args();d=audit(a.pptx,json.loads(a.manifest.read_text(encoding='utf8')));s=json.dumps(d,ensure_ascii=False,indent=2);print(s);a.out.write_text(s,encoding='utf8') if a.out else None;raise SystemExit(d['status']!='PASS')
