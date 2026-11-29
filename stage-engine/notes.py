"""Provide a missing notes page using the deck's own notes master."""
from pathlib import PurePosixPath
import posixpath
from lxml import etree as ET
from stage_io import NS,tag,child,dump

PK='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
OFF=NS['r']

def allocate_notes(z,parts,slide):
    present=set(z.namelist())|set(parts)
    master=next((p for p in sorted(present) if p.startswith('ppt/notesMasters/notesMaster') and p.endswith('.xml')),None)
    if master is None:
        raise ValueError('Source contains no notes master. Save it once with a speaker note in the presentation editor.')
    index=1
    while f'ppt/notesSlides/notesSlide{index}.xml' in present:index+=1
    new=f'ppt/notesSlides/notesSlide{index}.xml'
    def relname(part):
        folder,name=posixpath.split(part);return posixpath.join(folder,'_rels',name+'.rels')
    sp_rels=relname(slide)
    if sp_rels in parts or sp_rels in present:
        root=ET.fromstring(parts[sp_rels] if sp_rels in parts else z.read(sp_rels))
    else:root=ET.Element('{'+PK+'}Relationships',nsmap={None:PK})
    used={r.get('Id') for r in root};rid=1
    while f'rId{rid}' in used:rid+=1
    def rel(tree,rid,kind,target,origin):
        ET.SubElement(tree,'{'+PK+'}Relationship',Id=rid,Type=OFF+'/'+kind,Target=posixpath.relpath(target,posixpath.dirname(origin)))
    rel(root,f'rId{rid}','notesSlide',new,slide);parts[sp_rels]=dump(root)
    links=ET.Element('{'+PK+'}Relationships',nsmap={None:PK})
    rel(links,'rId1','slide',slide,new);rel(links,'rId2','notesMaster',master,new)
    parts[relname(new)]=dump(links)
    types=ET.fromstring(parts['[Content_Types].xml'] if '[Content_Types].xml' in parts else z.read('[Content_Types].xml'))
    ET.SubElement(types,'{'+CT+'}Override',PartName='/'+new,ContentType='application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml')
    parts['[Content_Types].xml']=dump(types)
    notes=ET.Element(tag('p','notes'),nsmap={'p':NS['p'],'a':NS['a']})
    tree=child(child(notes,'p','cSld'),'p','spTree');nv=child(tree,'p','nvGrpSpPr')
    child(nv,'p','cNvPr',id=1,name='');child(nv,'p','cNvGrpSpPr');child(nv,'p','nvPr')
    child(tree,'p','grpSpPr')
    for idx,kind in enumerate(('sldImg','body','sldNum'),2):
        sp=child(tree,'p','sp');nv=child(sp,'p','nvSpPr');child(nv,'p','cNvPr',id=idx,name=kind)
        child(nv,'p','cNvSpPr');props=child(nv,'p','nvPr');ph=child(props,'p','ph',type=kind)
        if kind!='sldImg':ph.set('idx',str(idx-2))
        child(sp,'p','spPr');body=child(sp,'p','txBody');child(body,'a','bodyPr');child(body,'a','lstStyle');child(body,'a','p')
    child(child(notes,'p','clrMapOvr'),'a','masterClrMapping')
    return new,notes
