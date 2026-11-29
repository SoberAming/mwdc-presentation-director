#!/usr/bin/env python3
"""Extract reference slide order, text, top-level geometry, theme color/fonts and media inventory. No external dependencies."""
import argparse, collections, hashlib, json, posixpath, re, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from pptx_audit import NS, EMU, parse, pos, name

def inventory(file,extract=None):
    result={'file':str(file),'sha256':hashlib.sha256(Path(file).read_bytes()).hexdigest(),'slides':[],'themes':[],'media':[]}
    with zipfile.ZipFile(file) as z:
        names=z.namelist();p=parse(z,'ppt/presentation.xml');sz=p.find('p:sldSz',NS);result['size_inches']=[int(sz.get(k))/EMU for k in ('cx','cy')]
        result['master_count']=len([n for n in names if re.fullmatch(r'ppt/slideMasters/slideMaster\d+\.xml',n)])
        result['layout_count']=len([n for n in names if re.fullmatch(r'ppt/slideLayouts/slideLayout\d+\.xml',n)])
        rmap={r.get('Id'):r.get('Target') for r in parse(z,'ppt/_rels/presentation.xml.rels')}
        for i,item in enumerate(p.findall('p:sldIdLst/p:sldId',NS),1):
            target=rmap[item.get('{'+NS['r']+'}id')];part=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('ppt',target));root=parse(z,part)
            tree=root.find('p:cSld/p:spTree',NS);row={'index':i,'part':part,'shapes':[]}
            for el in tree:
                n=name(el);kind=el.tag.split('}')[-1]
                if kind not in ('sp','pic','cxnSp','graphicFrame','grpSp'):continue
                q=pos(el);text='\n'.join(''.join(t.text or '' for t in para.findall('.//a:t',NS)) for para in el.findall('.//a:p',NS)).strip()
                shape={'name':n,'type':kind,'text':text}
                if q:shape['bounds_inches']=[round(v,4) for v in q[0]]
                if kind=='pic':
                    blip=el.find('.//a:blip',NS);rid=blip.get('{'+NS['r']+'}embed') if blip is not None else None
                    relpart=posixpath.join(posixpath.dirname(part),'_rels',posixpath.basename(part)+'.rels')
                    if rid and relpart in names:
                        links={r.get('Id'):r.get('Target') for r in parse(z,relpart)};link=links.get(rid)
                        if link:shape['media_part']=link.lstrip('/') if link.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(part),link))
                row['shapes'].append(shape)
            result['slides'].append(row)
        for n in names:
            if re.fullmatch(r'ppt/theme/theme\d+\.xml',n):
                root=parse(z,n);colors={};fonts={}
                cs=root.find('.//a:clrScheme',NS)
                if cs is not None:
                    for c in cs:
                        if len(c):colors[c.tag.split('}')[-1]]=c[0].get('lastClr') or c[0].get('val')
                fs=root.find('.//a:fontScheme',NS)
                if fs is not None:
                    for tag in ['majorFont','minorFont']:
                        f=fs.find('a:'+tag,NS)
                        if f is not None:fonts[tag]={x.tag.split('}')[-1]:x.get('typeface') for x in f if x.tag.split('}')[-1] in ('latin','ea','cs')}
                result['themes'].append({'part':n,'colors':colors,'fonts':fonts})
            if n.startswith('ppt/media/') and not n.endswith('/'):
                data=z.read(n);row={'part':n,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
                if extract:
                    extract.mkdir(parents=True,exist_ok=True);dest=extract/Path(n).name;dest.write_bytes(data);row['extracted_to']=str(dest)
                result['media'].append(row)
    result['slide_count']=len(result['slides']);return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pptx');p.add_argument('--out',required=True,type=Path);p.add_argument('--extract-media',type=Path,help='Explicitly extract original media to a private local folder; review rights before reuse');a=p.parse_args()
    r=inventory(a.pptx,a.extract_media);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(f"{r['slide_count']} slides, {r['master_count']} masters, {r['layout_count']} layouts, {len(r['media'])} media items. Theme data is not a substitute for rendered inspection.")
if __name__=='__main__':main()
