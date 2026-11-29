#!/usr/bin/env python3
"""Validate completeness and hash binding of subjective review, not aesthetics itself."""
import argparse,hashlib,json
from pathlib import Path
from zipfile import ZipFile
import re
WEIGHTS={'composition':20,'brand':15,'color':15,'semantics':15,'typography':10,'finish':10,'rhythm':10,'distinctiveness':5}
def check(report,pptx,root=None):
    errors=[]
    if report.get('sha256')!=hashlib.sha256(Path(pptx).read_bytes()).hexdigest():errors.append('review hash mismatch')
    with ZipFile(pptx) as z:n=sum(bool(re.fullmatch(r'ppt/slides/slide\d+\.xml',p)) for p in z.namelist())
    inspected=report.get('inspected_slides',[])
    if not isinstance(inspected,list) or sorted(set(inspected))!=list(range(1,n+1)):errors.append('not all slides inspected')
    if report.get('reviewer_type') not in ('independent_agent','fresh_eye_same_agent','human'):errors.append('reviewer type missing')
    if not str(report.get('renderer','')).strip():errors.append('renderer missing')
    vetoes=report.get('hard_vetoes')
    if not isinstance(vetoes,list):errors.append('hard veto assessment missing')
    elif vetoes:errors.append('unresolved hard vetoes')
    dimensions=report.get('dimensions',{});total=0
    for k,w in WEIGHTS.items():
        item=dimensions.get(k,{});s=item.get('score');reason=item.get('reason')
        if type(s) not in (int,float) or not 0<=s<=5 or not isinstance(reason,str) or not reason.strip():errors.append(k+' unscored/unsupported');continue
        total+=w*s/5
        if s<4:errors.append(k+' below review floor')
    if total<85:errors.append('score below 85')
    from render_evidence import check_evidence
    errors.extend(check_evidence(report,pptx,Path(root) if root else Path(pptx).parent,n))
    return {'score':round(total,2) if not errors else None,'status':'PASS' if not errors else 'FAIL','errors':errors,'note':'Checks declared judgments, deck/render integrity and pixel regions. Visual interpretation remains the reviewer’s responsibility.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pptx',type=Path);p.add_argument('report',type=Path);a=p.parse_args();r=check(json.loads(a.report.read_text(encoding='utf8')),a.pptx,a.report.parent);print(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(bool(r['errors']))
