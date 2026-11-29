"""Compare real image crops in a page frame and trace an approved crop to its PPTX picture."""
import argparse
import json
import math
from pathlib import Path
import re
import sys
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw, ImageOps
from manifest_audit import audit
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'quality'))
from deck_parts import NS, file_sha, node_name, presentation, project_file, relations, sha

def write(path, data):
    Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')

def box4(values):
    if len(values)!=4 or any(type(x) not in (float,int) or not math.isfinite(x) for x in values):
        raise ValueError('frame must be four finite normalized values')
    x,y,w,h=values
    if min(x,y)<0 or min(w,h)<=0 or x+w>1.000001 or y+h>1.000001:
        raise ValueError('frame must fit on canvas')
    return values

def trial(job, root, output):
    out = Path(output); out.mkdir(parents=True,exist_ok=True)
    rows = job['candidates']
    if not rows:
        receipt={'status':'missing','options':['改用已获准的项目原图','用原生示意图并注明示意','保留素材缺口等待原始出处'],'candidates':[]}
        write(out/'trial.json',receipt)
        return receipt
    width,height = job['canvas']
    vals=box4(job['slot'])
    x,y,w,h=[round(value*edge) for value,edge in zip(vals,[width,height,width,height])]
    if not (64<=width<=3840 and 64<=height<=3840 and w>=2 and h>=2):
        raise ValueError('unsupported preview size')
    thumb_w=540; thumb_h=round(thumb_w*height/width)
    board=Image.new('RGB',(thumb_w*min(3,len(rows)),(thumb_h+30)*math.ceil(len(rows)/3)),'#edf0ef')
    catalog={}
    for index,row in enumerate(rows):
        key=row['id']
        if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,60}',key) or key in catalog:
            raise ValueError('invalid or duplicate asset ID')
        src=project_file(root,row['path'])
        with Image.open(src) as im:
            original=ImageOps.exif_transpose(im).convert('RGB')
        fx,fy=row.get('focus',[.5,.5])
        if not (0<=fx<=1 and 0<=fy<=1): raise ValueError('focus is normalized')
        ow,oh=original.size
        cw=min(ow,round(oh*w/h)); ch=min(oh,round(ow*h/w))
        left=max(0,min(ow-cw,round(fx*ow-cw/2))); top=max(0,min(oh-ch,round(fy*oh-ch/2)))
        cropbox=(left,top,left+cw,top+ch)
        crop=original.crop(cropbox)
        crop_name=key+'.png'
        crop.save(out/crop_name)
        preview=Image.new('RGB',(width,height),'#ffffff')
        preview.paste(crop.resize((w,h),Image.Resampling.LANCZOS),(x,y))
        d=ImageDraw.Draw(preview)
        for reserved in job.get('title_zones',[]):
            a,b,c,e=box4(reserved)
            d.rectangle((round(a*width),round(b*height),round((a+c)*width)-1,round((b+e)*height)-1),outline='#be513d',width=max(2,width//550))
        thumb=preview.resize((thumb_w,thumb_h),Image.Resampling.LANCZOS)
        bx=(index%3)*thumb_w; by=(index//3)*(thumb_h+30);board.paste(thumb,(bx,by))
        ImageDraw.Draw(board).text((bx+8,by+thumb_h+5),key,fill='#1d3c45')
        catalog[key]={'original':row['path'],'original_sha256':file_sha(src),'crop':crop_name,
                      'crop_sha256':file_sha(out/crop_name),'source_box_px':cropbox,'source_size_px':[ow,oh]}
    board.save(out/'choices.jpg',quality=90)
    receipt={'status':'trial','canvas':job['canvas'],'slot':vals,'role':job['role'],'candidates':catalog}
    write(out/'trial.json',receipt)
    return receipt

def bind(deck, project_root, trial_path, manifest, selected, page, object_id, reason):
    root=Path(project_root)
    record=json.loads(Path(trial_path).read_text(encoding='utf8'))
    if not str(reason).strip() or record.get('status')!='trial':
        raise ValueError('missing crop selection or reason')
    item=record['candidates'][selected]
    matches=[r for r in manifest['assets'] if r.get('id')==selected]
    if len(matches)!=1: raise ValueError('selected image missing or duplicate in rights manifest')
    asset=matches[0]
    issues=audit({'schema_version':manifest['schema_version'],'assets':[asset]},root,formal=True)
    if issues: raise ValueError(' / '.join(issues))
    if asset['role']!=record['role'] or page not in asset['slides']:
        raise ValueError('role or slide differs from approved asset')
    if record['role'] in {'evidence','logo'} and (asset.get('backend')!='existing' or not asset.get('owner_approval')):
        raise ValueError('company proof requires the accountable original and its approval reference')
    if asset['sha256']!=item['original_sha256'] or file_sha(project_file(root,item['original']))!=asset['sha256']:
        raise ValueError('approved original differs from crop source')
    crop=project_file(Path(trial_path).parent,item['crop'])
    if file_sha(crop)!=item['crop_sha256']:
        raise ValueError('trial crop has changed')
    with ZipFile(deck) as z:
        slides, (cw,ch)=presentation(z)
        if page<1 or page>len(slides): raise ValueError('slide outside presentation')
        part=slides[page-1]; page_xml=ET.fromstring(z.read(part))
        tree=page_xml.find('p:cSld/p:spTree',NS)
        found=[]
        for pic in tree.findall('p:pic',NS):
            prop=pic.find('p:nvPicPr/p:cNvPr',NS)
            if prop is not None and prop.get('id')==str(object_id): found.append(pic)
        if len(found)!=1: raise ValueError('named picture is missing, ambiguous or grouped')
        pic=found[0]; xfrm=pic.find('p:spPr/a:xfrm',NS)
        if xfrm is None or any(xfrm.get(k) not in (None,'0','false') for k in ('rot','flipH','flipV')):
            raise ValueError('transformed picture requires manual overlay review')
        off=xfrm.find('a:off',NS); ext=xfrm.find('a:ext',NS)
        actual=[int(off.get('x'))/cw,int(off.get('y'))/ch,int(ext.get('cx'))/cw,int(ext.get('cy'))/ch]
        if max(abs(a-b) for a,b in zip(actual,record['slot']))>.001:
            raise ValueError('picture frame differs from selected trial')
        if abs(cw/ch-record['canvas'][0]/record['canvas'][1])>.01:
            raise ValueError('trial page aspect differs')
        src_rect=pic.find('p:blipFill/a:srcRect',NS)
        if src_rect is not None and any(int(v) for v in src_rect.attrib.values()):
            raise ValueError('additional PowerPoint crop differs from approved trial')
        blip=pic.find('p:blipFill/a:blip',NS); rels=relations(z,part)
        media=rels[blip.get('{%s}embed'%NS['r'])]
        if sha(z.read(media))!=item['crop_sha256']:
            raise ValueError('embedded picture differs from approved crop')
        rights=asset['rights']
        if rights['attribution_required']:
            credits=[''.join(page_xml.itertext())]
            for target in rels.values():
                if target.startswith('ppt/notesSlides/') and target in z.namelist():
                    credits.append(''.join(ET.fromstring(z.read(target)).itertext()))
            if not any(rights['attribution'] in entry for entry in credits):
                raise ValueError('agreed attribution is missing from the page or its notes')
    return {'status':'bound','slide':page,'object_id':object_id,'part':media,'pptx_sha256':file_sha(deck),
            'image':item,'page_slot':record['slot'],'reason':reason,'source':rights['source_url'],
            'author':rights['author'],'license':rights['license_url'],'rights_basis':rights['basis'],
            'checked_by':rights['reviewer'],'attribution':rights['attribution'],'owner_approval':asset.get('owner_approval')}

def main():
    cli=argparse.ArgumentParser(description=__doc__); sub=cli.add_subparsers(dest='mode',required=True)
    a=sub.add_parser('trial');a.add_argument('job',type=Path);a.add_argument('output',type=Path)
    b=sub.add_parser('bind');b.add_argument('deck',type=Path);b.add_argument('trial',type=Path);b.add_argument('manifest',type=Path)
    b.add_argument('--asset',required=True);b.add_argument('--page',type=int,required=True);b.add_argument('--object',type=int,required=True)
    b.add_argument('--reason',required=True);b.add_argument('--out',type=Path,required=True)
    args=cli.parse_args()
    def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
    if args.mode=='trial': trial(read(args.job),args.job.parent,args.output)
    else: write(args.out,bind(args.deck,args.manifest.parent,args.trial,read(args.manifest),args.asset,args.page,args.object,args.reason))

if __name__=='__main__': main()
