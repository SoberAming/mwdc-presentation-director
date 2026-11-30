"""Select rendered slides to recheck after editing a PPTX, including shared dependencies."""
import argparse
import hashlib
import json
import posixpath
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

P='http://schemas.openxmlformats.org/presentationml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def relationships(z,part):
    directory,name=posixpath.split(part)
    rel=posixpath.join(directory,'_rels',name+'.rels')
    if rel not in z.NameToInfo:
        return {}
    result={}
    for e in ET.fromstring(z.read(rel)):
        typ=e.attrib['Type'].rsplit('/',1)[-1]
        target=e.attrib['Target']
        if e.get('TargetMode')!='External':
            target=posixpath.normpath(posixpath.join(directory,target)).lstrip('/')
        result[e.attrib['Id']]=(typ,target,e.get('TargetMode')=='External')
    return result


def snapshot(path):
    with ZipFile(path) as z:
        main='ppt/presentation.xml'
        root=ET.fromstring(z.read(main))
        rels=relationships(z,main)
        slides=[rels[e.get('{'+R+'}id')][1] for e in root.findall('{'+P+'}sldIdLst/{'+P+'}sldId')]
        cache={}
        def deps(start):
            pending=[start]
            result={}
            while pending:
                part=pending.pop()
                if part in result: continue
                if part not in cache:
                    links=relationships(z,part)
                    visible={}
                    for rid,(typ,target,external) in links.items():
                        if typ in ('notesSlide','comments','commentAuthors'): continue
                        if part.startswith('ppt/slideMasters/') and typ=='slideLayout': continue
                        visible[rid]=(typ,target,external)
                    raw=z.read(part)+repr(sorted(visible.items())).encode()
                    cache[part]=(hashlib.sha256(raw).hexdigest(),visible)
                sig,links=cache[part]
                result[part]=sig
                pending.extend(target for typ,target,ext in links.values() if not ext and typ!='slide')
            return result
        # Slide membership is compared separately. Hash remaining presentation settings and shared fonts once.
        ids=root.find('{'+P+'}sldIdLst')
        if ids is not None: root.remove(ids)
        shared={p:h for typ,target,external in rels.values() if not external and typ not in
                ('slide','slideMaster','notesMaster','handoutMaster','commentAuthors') for p,h in deps(target).items()}
        return slides,(ET.tostring(root),shared),[deps(p) for p in slides]


def compare(old,new):
    a,g,sa=snapshot(old)
    b,h,sb=snapshot(new)
    if a!=b or g!=h:
        return {'scope':'full','affected_pages':list(range(1,len(b)+1)),'neighbor_pages':[],
                'reason':'Page order, membership or shared presentation settings changed.'}
    reasons={}
    for n,(left,right) in enumerate(zip(sa,sb),1):
        changed=[p for p in sorted(left.keys()|right.keys()) if left.get(p)!=right.get(p)]
        if changed: reasons[n]=changed
    adjacent=sorted({p for n in reasons for p in (n-1,n+1) if 1<=p<=len(b) and p not in reasons})
    return {'scope':'affected' if reasons else 'unchanged','affected_pages':list(reasons),
            'neighbor_pages':adjacent,'changed_parts':reasons}


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('original',type=Path)
    ap.add_argument('revised',type=Path)
    args=ap.parse_args()
    print(json.dumps(compare(args.original,args.revised),ensure_ascii=False,indent=2))
