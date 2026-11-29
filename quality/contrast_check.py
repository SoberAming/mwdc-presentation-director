#!/usr/bin/env python3
"""Recalculate actual token contrast after manual edits, not cached results."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'design-system'))
from tokens import contrast
PAIRS=[('text','background'),('muted','background'),('text_on_surface','surface'),('primary_text','background'),('on_primary','primary'),('accent_text','background'),('on_accent','accent')]
def check(d):
    rows=[]
    for mode in ('light','dark'):
        t=d['themes'][mode]
        for f,b in PAIRS:
            r=contrast(t[f],t[b]);rows.append({'theme':mode,'fg':f,'bg':b,'ratio':round(r,4),'minimum':4.5,'pass':r>=4.5})
    if "expression" in d:
        from expressive import audit
        rows.extend(audit(d))
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('tokens',type=Path);p.add_argument('--out',type=Path);a=p.parse_args();rows=check(json.loads(a.tokens.read_text(encoding='utf8')));res={'status':'PASS' if all(x['pass'] for x in rows) else 'FAIL','pairs':rows,'limits':'Solid token pairs only. Actual overlay/background and projected slide inspection required.'};s=json.dumps(res,ensure_ascii=False,indent=2);print(s);a.out.write_text(s,encoding='utf8') if a.out else None;raise SystemExit(res['status']=='FAIL')
