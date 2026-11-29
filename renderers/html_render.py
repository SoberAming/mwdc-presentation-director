#!/usr/bin/env python3
"""Render only agent-authored trusted local static HTML to PNG with Playwright.
JavaScript disabled, all subresource network requests blocked. No remote inputs, no package installs.
Not a general sandbox for untrusted HTML; never execute downloaded pages or scripts."""
import argparse, shutil
from pathlib import Path

def render(source,out,w=1920,h=1080):
    from playwright.sync_api import sync_playwright
    src=Path(source).read_text(encoding='utf8');out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    if not (1<=w<=4096 and 1<=h<=4096):raise ValueError('unsafe dimensions')
    browser=shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True,**({'executable_path':browser} if browser else {}))
        try:
            ctx=b.new_context(viewport={'width':w,'height':h},device_scale_factor=1,java_script_enabled=False,service_workers='block');page=ctx.new_page();page.route('**/*',lambda r:r.abort());page.set_content(src,wait_until='load',timeout=12000);page.screenshot(path=str(out),animations='disabled',timeout=15000)
        finally:b.close()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--width',type=int,default=1920);p.add_argument('--height',type=int,default=1080);a=p.parse_args();render(a.source,a.out,a.width,a.height)
