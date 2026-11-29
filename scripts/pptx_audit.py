#!/usr/bin/env python3
"""Native geometry and straight-edge semantics; optional render-based optical checks."""
import argparse, hashlib, json, math, re, sys, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
EMU=914400
TRUE={'1','true','True'}
def parse(z,n): return ET.fromstring(z.read(n))
def pos(el):
    t=el.find('p:spPr/a:xfrm',NS)
    if t is None: t=el.find('p:xfrm',NS)
    if t is None: return None
    a,b=t.find('a:off',NS),t.find('a:ext',NS)
    if a is None or b is None: return None
    return tuple(int(v)/EMU for v in (a.get('x','0'),a.get('y','0'),b.get('cx','0'),b.get('cy','0'))),t

def name(el):
    n=el.find('.//p:cNvPr',NS)
    return n.get('name','') if n is not None else ''
def rectdist(p,b):
    x,y,w,h=b;return math.hypot(max(x-p[0],0,p[0]-x-w),max(y-p[1],0,p[1]-y-h))
def center(b):return (b[0]+b[2]/2,b[1]+b[3]/2)
def line_endpoints(el,box,t):
    geom=el.find('p:spPr/a:prstGeom',NS)
    if geom is None or geom.get('prst') not in ('line', 'straightConnector1') or int(t.get('rot','0'))%21600000: return None
    x,y,w,h=box;fh=t.get('flipH') in TRUE;fv=t.get('flipV') in TRUE
    return ((x+w if fh else x,y+h if fv else y),(x if fh else x+w,y if fv else y+h))
def arrows(el):
    a=el.find('p:spPr/a:ln/a:headEnd',NS);b=el.find('p:spPr/a:ln/a:tailEnd',NS)
    return (a is not None and a.get('type','none')!='none',b is not None and b.get('type','none')!='none')

def check_report_path(report, *protected):
    if report is None:
        return
    report = Path(report)
    for path in protected:
        if path is None:
            continue
        original = Path(path)
        if report.resolve() == original.resolve() or (report.exists() and original.exists() and report.samefile(original)):
            raise ValueError('Report must be separate from the presentation, manifest and build output.')

def write_report(path, value):
    import os, tempfile
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.tmp', delete=False) as stub:
        temp = Path(stub.name)
    try:
        temp.write_text(value+'\n', encoding='utf-8')
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)

def audit(file,edges=None,allow_bleed=False,optics=None):
    file=Path(file); out={'file':str(file),'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'errors':[],'warnings':[],'slides':0,'edges_checked':0}
    E,W=out['errors'],out['warnings']; deck={}; directed=[]; slideorder=[]
    try:
        with zipfile.ZipFile(file) as z:
            for bad in [z.testzip()]:
                if bad:E.append(f'CRC failure: {bad}')
            for n in z.namelist():
                if n.endswith(('.xml','.rels')):
                    try:parse(z,n)
                    except Exception as e:E.append(f'Malformed XML {n}: {e}')
            p=parse(z,'ppt/presentation.xml');sz=p.find('p:sldSz',NS)
            sw,sh=int(sz.get('cx'))/EMU,int(sz.get('cy'))/EMU
            rels=parse(z,'ppt/_rels/presentation.xml.rels'); rmap={r.get('Id'):r.get('Target') for r in rels}
            import posixpath
            for item in p.findall('p:sldIdLst/p:sldId',NS):
                target=rmap.get(item.get('{'+NS['r']+'}id'))
                if target: slideorder.append(target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('ppt',target)))
                else:E.append('Missing slide relationship')
            out['slides']=len(slideorder)
            if not slideorder:E.append('No slides found')
            for i,path in enumerate(slideorder,1):
                root=parse(z,path);tree=root.find('p:cSld/p:spTree',NS);shapes={};dups=set(); deck[i]=(shapes,dups)
                for el in tree:
                    nm=name(el); kind=el.tag.split('}')[-1]
                    if kind=='grpSp':W.append(f'slide {i}: group {nm!r}; nested transforms not audited');continue
                    q=pos(el)
                    if q is None:continue
                    box,t=q;x,y,w,h=box
                    if nm in shapes:dups.add(nm)
                    shapes[nm]=(el,box,t)
                    if w<0 or h<0:E.append(f'slide {i}: {nm} negative extent')
                    if not allow_bleed and (x<-.035 or y<-.035 or x+w>sw+.035 or y+h>sh+.035):
                        if int(t.get('rot','0'))%21600000:W.append(f'slide {i}: rotated {nm} bounds require manual review')
                        else:E.append(f'slide {i}: {nm} out of canvas ({x:.2f},{y:.2f},{w:.2f},{h:.2f})')
                    if any(arrows(el)):directed.append((i,nm))
            listed=set()
            if edges is not None:
                for e in edges.get('edges',[]):
                    i,nm,frm,to=(e['slide'],e['edge'],e['from'],e['to']);key=(i,nm)
                    if key in listed:E.append(f'duplicate manifest edge {key}');continue
                    listed.add(key); shapes,dups=deck.get(i,({},set()))
                    if frm==to or any(n not in shapes or n in dups for n in (nm,frm,to)):
                        E.append(f'slide {i}: {nm} missing/ambiguous edge or endpoint node');continue
                    if e.get('connection') == 'native':
                        from native_links import check_link
                        try:
                            detail = check_link(e, shapes[nm][0], shapes[frm][0], shapes[to][0])
                            out.setdefault('native_links', []).append(detail)
                            out['edges_checked'] += 1
                        except (ValueError, KeyError) as exc:
                            E.append(f'slide {i}: {nm}: {exc}')
                        continue
                    el,box,t=shapes[nm];a,b=arrows(el);ends=line_endpoints(el,box,t)
                    if ends is None:E.append(f'slide {i}: {nm} not a supported straight unrotated line; use manual checklist');continue
                    if a==b:E.append(f'slide {i}: {nm} must have exactly one arrowhead');continue
                    start,end=ends if b else ends[::-1]; fbox,tbox=shapes[frm][1],shapes[to][1]
                    fc,tc=center(fbox),center(tbox)
                    dot=(end[0]-start[0])*(tc[0]-fc[0])+(end[1]-start[1])*(tc[1]-fc[1]);out['edges_checked']+=1
                    tol=float(e.get('tolerance_in',.28))
                    if dot<=1e-8 or rectdist(start,fbox)>tol or rectdist(end,tbox)>tol:
                        E.append(f'slide {i}: {nm} direction/endpoints disagree with {frm} -> {to}; actual start={start}, end={end}')
                for i,nm in directed:
                    if (i,nm) not in listed:W.append(f'slide {i}: unmanifested directed shape {nm}; review manually')
            elif directed: W.append(f'{len(directed)} directed shapes, no semantic manifest provided; direction not verified')
            if optics is not None:
                from optical_audit import check_optics
                optical = check_optics(optics, out['sha256'], deck, (sw, sh), NS)
                out['optical'] = optical
                E.extend(optical['errors'])
    except Exception as e:E.append(f'Audit aborted: {e}')
    out['status']='FAIL' if E else ('PASS_DECLARED_CHECKS_ONLY' if optics is not None else 'PASS_STRUCTURAL_ONLY');return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pptx');p.add_argument('--edges',type=Path);p.add_argument('--out',type=Path);p.add_argument('--allow-bleed',action='store_true',help='disable canvas bounds gate; manually review intentional bleeds')
    p.add_argument('--optics',type=Path,help='project render receipt, ink regions and role-based stroke checks; see scripts/optical_checks.md')
    a=p.parse_args()
    try:check_report_path(a.out,a.pptx,a.edges,a.optics)
    except ValueError as exc:p.error(str(exc))
    r=audit(a.pptx,json.loads(a.edges.read_text(encoding='utf-8')) if a.edges else None,a.allow_bleed,optics=a.optics);s=json.dumps(r,ensure_ascii=False,indent=2)
    if a.out:write_report(a.out,s)
    print(s);return 1 if r['errors'] else 0
if __name__=='__main__':sys.exit(main())
