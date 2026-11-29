"""Freeze project-local examples and compare selected shapes, dependent data and protected pages."""
import argparse
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from deck_parts import NS, file_sha, node_name, presentation, project_file, relations, sha
from render_evidence import read_receipt

def object_id(shape):
    for child in shape:
        if node_name(child.tag).startswith('nv'):
            prop=child.find('p:cNvPr',NS)
            if prop is not None: return prop.get('id')
    return None

def nested(z, part, walked=None):
    if walked is None: walked=set()
    if part in walked: return {}
    walked.add(part)
    parts={part:sha(z.read(part))}
    directory, _, filename=part.rpartition('/')
    relfile=(directory+'/' if directory else '')+'_rels/'+filename+'.rels'
    if relfile in z.namelist():
        parts[relfile]=sha(z.read(relfile))
    for target in relations(z,part).values():
        parts.update(nested(z,target,walked))
    return parts

def measurements(deck, spec, render=None):
    values={}
    with ZipFile(deck) as z:
        slides,_=presentation(z)
        values['slide_count']=len(slides)
        for rule in spec.get('shapes',[]):
            page=rule['page']; ident=str(rule['id']); prefix=f'page {page} / object {ident}'
            if not 0<page<=len(slides): raise ValueError(prefix+' outside presentation')
            part=slides[page-1]; root=ET.fromstring(z.read(part)); tree=root.find('p:cSld/p:spTree',NS)
            objects=[o for o in tree.iter() if node_name(o.tag) in ('sp','pic','graphicFrame','grpSp','cxnSp') and object_id(o)==ident]
            if len(objects)!=1:
                values[prefix]='missing or ambiguous'
                continue
            shape=objects[0]
            values[prefix]=sha(ET.canonicalize(ET.tostring(shape,encoding='unicode')).encode())
            relation=relations(z,part)
            for node in shape.iter():
                for key,value in node.attrib.items():
                    if key.startswith('{'+NS['r']+'}') and value in relation:
                        for name,digest in nested(z,relation[value]).items():
                            values[f'{prefix} / {name}']=digest
        for page in spec.get('protected_pages',[]):
            if not 0<page<=len(slides):raise ValueError(f'invalid protected page {page}')
            part=slides[page-1]
            # A layout, theme, shared photo or notes can change a protected page without touching its own XML.
            for name,digest in nested(z,part).items():
                values[f'protected page {page} / {name}']=digest
        if spec.get('render_pages'):
            if not render: raise ValueError('this fixture requires a fresh render receipt')
            pages=read_receipt(render,file_sha(deck),len(slides))
            for number in spec['render_pages']:
                values[f'page {number} / rendered image']=file_sha(pages[number])
    return values

def freeze(deck,spec,render=None):
    values=measurements(deck,spec,render)
    for key,value in values.items():
        if value=='missing or ambiguous':raise ValueError(key+' must resolve on the reference deck')
    if len(values)<2:raise ValueError('no protected shapes, pages or rendered images specified')
    return {'name':spec['name'],'source_sha256':file_sha(deck),'spec':spec,'expected':values}

def compare(deck,baseline,render=None):
    actual=measurements(deck,baseline['spec'],render); expected=baseline['expected']
    bugs=[]
    for name in sorted(actual.keys()|expected.keys()):
        if actual.get(name)!=expected.get(name):bugs.append({'location':name,'expected':expected.get(name),'actual':actual.get(name)})
    return {'status':'DIFFERENT' if bugs else 'MATCH','input_sha256':file_sha(deck),'reference_sha256':baseline['source_sha256'],'differences':bugs}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['freeze','compare'])
    p.add_argument('deck',type=Path);p.add_argument('definition',type=Path);p.add_argument('--render',type=Path);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); source=json.loads(a.definition.read_text(encoding='utf-8-sig'))
    result=(freeze if a.mode=='freeze' else compare)(a.deck,source,a.render)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    if result.get('status')=='DIFFERENT':raise SystemExit(1)

if __name__=='__main__':main()
