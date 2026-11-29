#!/usr/bin/env python3
"""Compare equal-size images rendered with same renderer/fonts/DPI; no aesthetic inference."""
import argparse,json
from pathlib import Path
from PIL import Image,ImageChops

def compare(a,b,out,threshold=16):
    x=Image.open(a).convert('RGB');y=Image.open(b).convert('RGB')
    if x.size!=y.size:raise ValueError('image size differs; do not silently rescale')
    diff=ImageChops.difference(x,y);r,g,b=diff.split();mx=ImageChops.lighter(ImageChops.lighter(r,g),b);mask=mx.point(lambda z:255 if z>threshold else 0);n=mask.histogram()[255];overlay=Image.composite(Image.new('RGB',x.size,'#FA245C'),y,mask);out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);overlay.save(out);return {'pixels':x.width*x.height,'changed_pixels':n,'fraction':n/(x.width*x.height),'threshold':threshold,'note':'Visual change indicator only; inspect manually.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline',type=Path);p.add_argument('candidate',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();print(json.dumps(compare(a.baseline,a.candidate,a.out),indent=2))
