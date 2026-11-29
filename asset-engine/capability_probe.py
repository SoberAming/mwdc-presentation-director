#!/usr/bin/env python3
"""Discover local tools with bounded smoke tests; host-only tools require explicit attestation.
Never installs, contacts the network, uploads, calls a model, or uses credentials."""
import argparse, importlib.util, json, shutil, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
STATES={'available','unavailable','unknown','permission_required','failed'}
HOST={'image_generation','web_search','visual_review','host_pptx','approved_local_assets','three_render'}

def entry(state,evidence): return {'state':state,'evidence':evidence}
def run_test(cmd,timeout=12):
    try:
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,check=True);return entry('available',(p.stdout.strip() or 'local smoke test passed')[-240:])
    except (OSError,subprocess.SubprocessError) as e:return entry('failed',f'{type(e).__name__}: local test failed')
def probe(host=None,deep=False):
    caps={x:entry('unknown','Requires host disclosure or actual authorized tool result; not inferred from model name.') for x in HOST}
    host=host or {}
    if not isinstance(host,dict):raise ValueError('host capability input must be object')
    for key,v in host.items():
        if key not in HOST:raise ValueError(f'unknown host capability {key}')
        if not isinstance(v,dict) or v.get('state') not in STATES or not str(v.get('evidence','')).strip():raise ValueError(f'host entry {key} needs state and evidence')
        caps[key]={'state':v['state'],'evidence':str(v['evidence']),'origin':'host assertion; not local execution test'}
    caps['python']=entry('available',sys.version.split()[0]);node=shutil.which('node');caps['node']=run_test([node,'--version']) if node else entry('unavailable','node not on PATH')
    caps['python_pptx']=run_test([sys.executable,'-c','from pptx import Presentation; import io; p=Presentation();p.slides.add_slide(p.slide_layouts[6]);b=io.BytesIO();p.save(b);assert b.getvalue()[:2]==b"PK"; print("native PPTX memory write OK")']) if importlib.util.find_spec('pptx') else entry('unavailable','python-pptx not installed')
    caps['pptxgenjs']=run_test([node,'-e','const P=require("pptxgenjs");let p=new P();p.addSlide();p.write({outputType:"nodebuffer"}).then(b=>{if(!b.length)process.exit(1);console.log("native PPTX memory write OK")}).catch(()=>process.exit(1))']) if node else entry('unavailable','node missing')
    caps['svg_source']=entry('available','bundled original SVG renderer, Python stdlib')
    caps['svg_raster']=run_test([sys.executable,'-c','import cairosvg;b=cairosvg.svg2png(bytestring=b\'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8" fill="blue"/></svg>\');assert b[:8]==b"\\x89PNG\\r\\n\\x1a\\n";print("SVG raster OK")']) if importlib.util.find_spec('cairosvg') else entry('unavailable','CairoSVG not installed')
    browser=shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')
    if not importlib.util.find_spec('playwright'):caps['html_render']=entry('unavailable','Python Playwright missing')
    elif deep:
        script='from playwright.sync_api import sync_playwright\nwith sync_playwright() as p:\n b=p.chromium.launch(headless=True'+(',executable_path='+repr(browser) if browser else '')+')\n page=b.new_page(viewport={"width":32,"height":32},java_script_enabled=False);page.route("**/*",lambda r:r.abort());page.set_content("<div>ok</div>");assert page.screenshot()[:8]==b"\\x89PNG\\r\\n\\x1a\\n";b.close();print("offline Chromium screenshot OK")'
        caps['html_render']=run_test([sys.executable,'-c',script],timeout=18)
    else:caps['html_render']=entry('unknown','Playwright present; run --deep to test actual browser launch')
    office=shutil.which('libreoffice') or shutil.which('soffice');pop=shutil.which('pdftoppm')
    caps['pptx_preview']=entry('unknown','Office/Poppler present; validate actual task export') if office and pop else entry('unavailable','LibreOffice/soffice or pdftoppm missing; use host/PowerPoint export')
    if deep and office and pop and caps['python_pptx']['state']=='available':
        with tempfile.TemporaryDirectory() as tmp:
            from pptx import Presentation
            t=Path(tmp);p=Presentation();p.slides.add_slide(p.slide_layouts[6]);p.save(t/'probe.pptx')
            a=run_test([office,'-env:UserInstallation='+(t/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(t),str(t/'probe.pptx')],timeout=18)
            if (t/'probe.pdf').is_file():
                b=run_test([pop,'-f','1','-l','1','-r','18','-png',str(t/'probe.pdf'),str(t/'page')]);caps['pptx_preview']=entry('available','PPTX -> PDF -> PNG local smoke test passed') if b['state']=='available' and list(t.glob('page-*.png')) else entry('failed','Poppler export failed')
            else:caps['pptx_preview']=entry('failed','LibreOffice PDF export not verified')
    return {'schema_version':'1.3','checked_at':datetime.now(timezone.utc).isoformat(),'capabilities':caps,'limits':'Host states are supplied evidence, not a tool-discovery API. Recheck in each session; unknown is not available. Tool availability does not grant data-transfer permission.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--host',type=Path);p.add_argument('--deep',action='store_true');p.add_argument('--out',type=Path,required=True);a=p.parse_args();d=probe(json.loads(a.host.read_text(encoding='utf8')) if a.host else None,a.deep);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8');print(a.out)
