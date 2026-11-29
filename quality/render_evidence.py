"""Render a deck into a fresh directory, bind review regions to the rendered pixels."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile
from PIL import Image
from deck_parts import file_sha, presentation, project_file, sha

def save(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf8')

def capture(deck, output, engine='native', width=1440, pages=None):
    deck, output = Path(deck).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError('capture requires a new output directory')
    if not 640 <= width <= 3840:
        raise ValueError('width must be between 640 and 3840')
    output.parent.mkdir(parents=True, exist_ok=True)
    digest = file_sha(deck)
    with ZipFile(deck) as package:
        slides, dimensions = presentation(package)
    selected = list(range(1,len(slides)+1)) if pages is None else sorted(set(pages))
    if not selected or any(type(i)!=int or not 1<=i<=len(slides) for i in selected):
        raise ValueError('requested page outside slide order')
    suffix = [','.join(map(str,selected))] if pages is not None else []
    if pages is not None and engine=='libreoffice':
        raise ValueError('use native/artifact for a page-only preview or make a full LibreOffice capture')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp) / 'frames'
        folder.mkdir()
        here = Path(__file__).resolve().parent
        if engine == 'native':
            if os.name != 'nt':
                raise ValueError('native requires Windows presentation automation; use --engine libreoffice')
            cmd = ['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',
                   str(here/'native_export.ps1'),str(deck),str(folder),str(width)]+suffix
            for attempt in range(3):
                proc = subprocess.run(cmd, capture_output=True, timeout=max(120,len(slides)*15))
                if not proc.returncode: break
                message = proc.stderr.decode(errors='replace')
                if '80010001' not in message or attempt==2:
                    raise RuntimeError('presentation export failed: '+message[-1500:])
                time.sleep(1+attempt)
            native = json.loads(proc.stdout.decode('utf8', errors='replace').strip())
            location = native.pop('directory','').lower()
            if 'wps' in location or 'office6' in location:
                native['application'] = 'WPS Presentation'
            renderer = native
        elif engine == 'artifact':
            subprocess.run(['node', str(here/'artifact_export.cjs'),str(deck),str(folder),str(width)]+suffix,check=True,timeout=max(180,len(slides)*25))
            renderer = {'application':'artifact-tool'}
        elif engine == 'libreoffice':
            subprocess.run([sys.executable, str(here.parent/'scripts/render.py'), str(deck),
                            '--out', str(folder)],check=True,timeout=max(300,len(slides)*15))
            for f in folder.glob('slide-*.png'):
                f.rename(folder/(str(int(f.stem.split('-')[-1]))+'.png'))
            renderer = {'application':'LibreOffice + Poppler'}
        else:
            raise ValueError('unknown renderer')
        frames = {}
        for i in selected:
            image = folder / f'{i}.png'
            with Image.open(image) as im:
                if abs(im.width/im.height-dimensions[0]/dimensions[1]) > .01:
                    raise ValueError(f'slide {i}: image aspect ratio differs from deck')
                im.verify()
            frames[str(i)] = {'path':image.name,'sha256':file_sha(image)}
        if file_sha(deck) != digest:
            raise ValueError('deck changed during rendering')
        save(folder/'frames.json',{'deck_sha256':digest,'renderer':renderer,'pages':frames})
        folder.rename(output)
    return output/'frames.json'

def read_receipt(path, deck_digest, expected_pages=None):
    path = Path(path)
    obj = json.loads(path.read_text(encoding='utf8'))
    if obj.get('deck_sha256') != deck_digest:
        raise ValueError('render set belongs to another PPTX')
    pages = obj['pages']
    if expected_pages is not None and set(pages) != {str(i) for i in range(1,expected_pages+1)}:
        raise ValueError('render set does not cover the delivered presentation')
    validated = {}
    for page, ref in pages.items():
        image = project_file(path.parent, ref['path'])
        if file_sha(image) != ref['sha256']:
            raise ValueError(f'page {page}: screenshot replaced after capture')
        validated[int(page)] = image
    if len(set(validated.values())) != len(pages):
        raise ValueError('two pages point to the same file')
    return validated

def crop_evidence(path, box, out=None):
    if not isinstance(box,list) or len(box)!=4 or any(type(v) not in (float,int) for v in box):
        raise ValueError('region must be normalized [left,top,right,bottom]')
    x,y,r,b = box
    if not 0<=x<r<=1 or not 0<=y<b<=1:
        raise ValueError('region is outside the page')
    with Image.open(path) as source:
        im = source.convert('RGB')
        bounds = (round(x*im.width),round(y*im.height),round(r*im.width),round(b*im.height))
        if min(bounds[2]-bounds[0],bounds[3]-bounds[1]) < 3:
            raise ValueError('region too small')
        crop = im.crop(bounds)
        if out:
            crop.save(out)
        return sha(f'{crop.width}x{crop.height}:'.encode()+crop.tobytes())

def check_evidence(report, deck, root, pages):
    if not report.get('render_receipt') or not report.get('observations'):
        return ['缺少渲染凭据或带位置的观察记录']
    try:
        frames = read_receipt(project_file(root,report['render_receipt']),file_sha(deck),pages)
        before = {}
        if 'before_receipt' in report:
            baseline = project_file(root, report['before_deck'])
            before = read_receipt(project_file(root,report['before_receipt']),file_sha(baseline))
        ids = set()
        for entry in report['observations']:
            ident, page = entry['id'],entry['slide']
            if type(page) != int or page not in frames or not ident or ident in ids:
                raise ValueError('duplicate observation or unknown slide')
            ids.add(ident)
            if not str(entry.get('observed','')).strip():
                raise ValueError(f'{ident}: describe the visible evidence')
            if crop_evidence(frames[page],entry['region']) != entry['region_sha256']:
                raise ValueError(f'page {page}, {ident}: observed region is stale')
            if entry.get('kind') == 'repair':
                if not str(entry.get('change','')).strip():
                    raise ValueError(f'{ident}: describe the correction')
                prior = crop_evidence(before[entry['before_slide']],entry['before_region'])
                if prior != entry['before_region_sha256'] or prior == entry['region_sha256']:
                    raise ValueError(f'{ident}: missing or identical before/after evidence')
        for key,item in report['dimensions'].items():
            refs = item.get('observations')
            if not isinstance(refs,list) or not refs or not all(ref in ids for ref in refs):
                raise ValueError(f'{key}: no matching visual observation')
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError) as error:
        return [f'evidence: {error}']
    return []

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    c=sub.add_parser('capture'); c.add_argument('deck'); c.add_argument('output'); c.add_argument('--engine',choices=['native','artifact','libreoffice'],default='native'); c.add_argument('--width',type=int,default=1440); c.add_argument('--pages',nargs='+',type=int)
    r=sub.add_parser('region'); r.add_argument('image'); r.add_argument('--box',nargs=4,type=float,required=True); r.add_argument('--out',type=Path)
    v=sub.add_parser('verify-regions'); v.add_argument('deck',type=Path); v.add_argument('report',type=Path)
    a=p.parse_args()
    if a.action=='capture':
        print(capture(a.deck,a.output,a.engine,a.width,a.pages))
    elif a.action=='region':
        print(crop_evidence(a.image,a.box,a.out))
    else:
        report=json.loads(a.report.read_text(encoding='utf-8-sig'))
        with ZipFile(a.deck) as z: count=len(presentation(z)[0])
        errors=check_evidence({**report,'dimensions':{}},a.deck,a.report.parent,count)
        print(json.dumps({'scope':'observed regions only','status':'FAIL' if errors else 'PASS','errors':errors},ensure_ascii=False))
        if errors: raise SystemExit(1)

if __name__=='__main__':
    main()
