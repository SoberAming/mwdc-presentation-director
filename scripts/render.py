#!/usr/bin/env python3
"""Render PPTX to PDF and per-slide PNG; optional contact sheets via Pillow."""
import argparse, shutil, subprocess, tempfile
from pathlib import Path

def run(cmd): subprocess.run(cmd,check=True,timeout=180)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pptx',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--dpi',type=int,default=120);a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    office=shutil.which('libreoffice') or shutil.which('soffice');pop=shutil.which('pdftoppm')
    if not office or not pop: raise SystemExit('Missing LibreOffice/soffice or pdftoppm. Use target PowerPoint export instead; do not mark review passed.')
    with tempfile.TemporaryDirectory() as t:
        td=Path(t);profile=(td/'profile').as_uri();run([office,'-env:UserInstallation='+profile,'--headless','--convert-to','pdf','--outdir',str(td),str(a.pptx.resolve())]);pdf=td/(a.pptx.stem+'.pdf')
        if not pdf.is_file():raise SystemExit('PDF export not created')
        final=out/'deck.pdf';shutil.copy2(pdf,final)
    for f in list(out.glob('slide-*.png'))+list(out.glob('contact-*.jpg')):f.unlink()
    run([pop,'-r',str(a.dpi),'-png',str(final),str(out/'slide')]);slides=sorted(out.glob('slide-*.png'),key=lambda p:int(p.stem.split('-')[-1]));
    if not slides:raise SystemExit('No slide images rendered')
    try:
        from PIL import Image,ImageDraw
        for i in range(0,len(slides),12):
            fs=slides[i:i+12];board=Image.new('RGB',(1200,((len(fs)+2)//3)*240),'#e5e7eb');draw=ImageDraw.Draw(board)
            for j,f in enumerate(fs):
                im=Image.open(f).convert('RGB');im.thumbnail((390,215));x=(j%3)*400+5;y=(j//3)*240+5;board.paste(im,(x,y));draw.text((x,y+218),f.stem,fill='#222222')
            board.save(out/f'contact-{i//12+1}.jpg',quality=90)
    except ImportError:print('Pillow unavailable; inspect PNGs individually')
    print(f'Rendered {len(slides)} slides to {out}; manual visual review still required.')
if __name__=='__main__':main()
