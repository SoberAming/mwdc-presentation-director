"""Audit selected icon provenance, stroke family, semantic consistency and raster optical bounds."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from PIL import Image
from icon_svg import GLYPHS
from urllib.parse import urlsplit

def verify(ledger, pngs=None):
    ledger=Path(ledger);root=ledger.parent.resolve();rows=json.loads(ledger.read_text('utf8'));seen={};owners={};families={};results=[]
    for key,row in rows.items():
        p=(root/key).resolve(); problems=[]
        if not p.is_relative_to(root) or not p.is_file():raise ValueError('invalid asset path '+key)
        data=p.read_bytes()
        if hashlib.sha256(data).hexdigest()!=row.get('sha256'):problems.append('changed asset')
        if row.get('provenance')=='original-skill-geometry':
            if row['id'] not in GLYPHS or row.get('source')!='renderers/icon_svg.py#'+row['id']:problems.append('unknown original')
        elif (urlsplit(str(row.get('source',''))).scheme not in ('http','https') or
              not all(row.get(k) for k in ('license','version','author','approval'))):
            problems.append('external icon lacks source, version, original author, license or approval')
        if not row.get('slides'):problems.append('no slide assigned')
        svg=ET.fromstring(data)
        properties=tuple(svg.get(x) for x in ('viewBox','stroke-width','stroke-linecap','stroke-linejoin'))
        if not all(properties):problems.append('unverified stroke styling')
        family=row['family']
        if family in families and properties!=families[family]:problems.append('inconsistent stroke or coordinate grid in family')
        families.setdefault(family,properties)
        geometry=tuple(ET.tostring(n,encoding='unicode').strip() for n in svg if n.tag.rsplit('}',1)[-1]!='title')
        if row['id'] in seen and geometry!=seen[row['id']]:problems.append('same meaning has inconsistent geometry')
        owner=owners.get((family,geometry))
        if owner and owner!=row['id'] and row.get('alias_of')!=owner:problems.append('one shape assigned to different meanings')
        owners.setdefault((family,geometry),row['id'])
        seen.setdefault(row['id'],geometry)
        extra={}
        if pngs:
            location=(Path(pngs).resolve()/Path(key).with_suffix('.png')).resolve()
            if not location.is_relative_to(Path(pngs).resolve()):raise ValueError('preview path outside directory')
            if not location.is_file():problems.append('size sample missing')
            else:
                with Image.open(location) as im:
                    alpha=im.convert('RGBA').getchannel('A').point(lambda n:255 if n>=64 else 0)
                    bbox=alpha.getbbox()
                    if not bbox or bbox[0]<=0 or bbox[1]<=0 or bbox[2]>=im.width or bbox[3]>=im.height:problems.append('icon disappears or touches crop')
                    else:extra={'sample_size_px':im.size,'visible_box_px':bbox}
        results.append({'file':key,**extra,'status':'review' if problems else 'pass','findings':problems})
    return results

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('ledger',type=Path);p.add_argument('--size-samples',type=Path);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();res=verify(args.ledger,args.size_samples);args.out.write_text(json.dumps(res,ensure_ascii=False,indent=2),'utf8')
    return int(any(r['status']!='pass' for r in res))
if __name__=='__main__': raise SystemExit(main())
