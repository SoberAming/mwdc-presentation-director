#!/usr/bin/env python3
"""Fail-closed manifest consistency checker. Human/agent rights review is not automated legal clearance."""
import argparse, hashlib, json, re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

def audit(m,root,formal=True):
    errors=[];ids=set();root=Path(root).resolve()
    if m.get('schema_version')!='1.3' or not isinstance(m.get('assets'),list):return ['invalid manifest envelope']
    for x in m['assets']:
        if not isinstance(x,dict):errors.append('asset not object');continue
        i=x.get('id');prefix=str(i)+': '
        def err(s):errors.append(prefix+s)
        if not isinstance(i,str) or not i or i in ids:err('missing/duplicate id')
        else:ids.add(i)
        b=x.get('backend');role=x.get('role');r=x.get('rights')
        if b not in {'existing','stock','imagegen','svg','html','three','native'}:err('invalid backend')
        if role not in {'evidence','logo','data','semantic_diagram','abstract_hero','concept_illustration','generic_photo','decorative','complex_3d'}:err('invalid role')
        if role in {'evidence','logo'} and b!='existing':err('authentic proof/official logo may not be generated or stock substitute')
        if role in {'data','semantic_diagram'} and b!='native':err('core data/semantic relation requires native')
        if not isinstance(x.get('slides'),list) or not x['slides'] or any(type(v)!=int or v<1 for v in x['slides']):err('missing slide references')
        if not isinstance(x.get('path'),str):err('missing relative file path')
        else:
            p=(root/x['path']).resolve()
            if Path(x['path']).is_absolute() or not p.is_relative_to(root):err('path escapes workspace')
            elif not p.is_file():err('asset file missing')
            elif hashlib.sha256(p.read_bytes()).hexdigest()!=x.get('sha256'):err('file hash mismatch')
        if x.get('status') not in {'pending','approved','rejected'}:err('invalid status')
        if formal and x.get('status')!='approved':err('unapproved asset in formal deliverable')
        if not isinstance(r,dict):err('missing rights object');continue
        keys={'license_id','license_url','source_url','author','checked_at','reviewer','commercial_ok','third_party_cleared','redistribution_ok','attribution_required','attribution','modifications','basis'}
        if keys-set(r):err('incomplete rights metadata')
        for k in ('license_id','author','reviewer','basis'):
            if not isinstance(r.get(k),str) or not r[k].strip():err(f'missing {k}')
        try:date.fromisoformat(r.get('checked_at',''))
        except (TypeError,ValueError):err('invalid review date')
        if formal:
            for k in ('commercial_ok','third_party_cleared','redistribution_ok'):
                if r.get(k) is not True:err(k+' not cleared')
            if r.get('attribution_required') is not False and not str(r.get('attribution','')).strip():err('required attribution missing')
        if b in {'stock','imagegen'}:
            for k in (('license_url','source_url') if b=='stock' else ('license_url',)):
                u=r.get(k,'')
                if not isinstance(u,str) or urlparse(u).scheme not in {'https','http'} or not urlparse(u).netloc:err(k+' must point to real reviewable source/terms')
        if b=='imagegen' and not str(r.get('source_url','')).strip():err('generation record or local provenance reference required')
        ident=str(r.get('license_id','')).upper()
        if b=='stock' and (re.search(r'(^|[- /])NC($|[- /])|(^|[- /])ND($|[- /])|EDITORIAL|UNKNOWN|UNVERIFIED',ident)):err('restricted/unknown stock license excluded by default')
    return errors
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('manifest',type=Path);p.add_argument('--root',type=Path,required=True);p.add_argument('--draft',action='store_true');a=p.parse_args();errs=audit(json.loads(a.manifest.read_text(encoding='utf8')),a.root,not a.draft);print(json.dumps({'status':'FAIL' if errs else 'PASS','errors':errs,'limits':'Metadata and file integrity only; actual rights and attribution placement must be reviewed.'},ensure_ascii=False,indent=2));raise SystemExit(bool(errs))
