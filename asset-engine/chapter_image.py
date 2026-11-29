"""Plan a single conceptual chapter image revision, apply the selected crop and compare real slide renders."""
import argparse
import json
import math
from pathlib import Path
import tempfile
from zipfile import ZipFile

from PIL import Image, ImageChops, ImageOps
import sys
ROOT = Path(__file__).resolve().parents[1]
for section in ('quality', 'package-audit', 'review-engine'):
    sys.path.insert(0, str(ROOT / section))
from deck_parts import file_sha, project_file, presentation, sha
from direction import box
from package_audit import Package, by_id, inspect_scope, local, ns, replace_image
from render_evidence import read_receipt

def read(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), 'utf8')

def required(record, *keys):
    for key in keys:
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ValueError(f'{key}: a nonempty description is required')

def checked_file(root, row):
    asset = project_file(root, row['path'])
    if file_sha(asset) != row.get('sha256'):
        raise ValueError('stale file: '+row['path'])
    return asset

def overlap(a,b):
    x,y,w,h = a
    l,t,bw,bh = b
    return min(x+w,l+bw)>max(x,l) and min(y+h,t+bh)>max(y,t)

def inspect_series(deck, series, root):
    states = {}
    with ZipFile(deck) as z:
        pkg = Package(z)
        slides, canvas = presentation(z)
        for item in series:
            page = item['page']
            if type(page) is not int or page in states:
                raise ValueError('each chapter must identify a unique page')
            part = pkg.page(page)
            tree = pkg.roots[part]
            obj = by_id(tree,item['picture_id'])
            if local(obj) != 'pic':
                raise ValueError('the designated hero is not a picture')
            info = pkg.native(part,obj)
            if not info.get('media_part'):
                raise ValueError('only embedded pictures can be revised')
            if obj.find('p:blipFill/a:srcRect',ns) is not None:
                src = obj.find('p:blipFill/a:srcRect',ns)
                if any(int(v) for v in src.attrib.values()):
                    raise ValueError('bake the approved crop into the project image first')
            tr = obj.find('p:spPr/a:xfrm', ns)
            if tr is None or any(tr.get(k) not in (None,'0','false') for k in ('rot','flipH','flipV')):
                raise ValueError('transformed picture requires a separate visual check')
            frame = box(obj,canvas)
            if min(frame)<0 or not min(frame[2:])>0 or frame[0]+frame[2]>1.000001 or frame[1]+frame[3]>1.000001:
                raise ValueError('picture frame outside the canvas')
            original = checked_file(root,item['asset'])
            if file_sha(original) != sha(z.read(info['media_part'])):
                raise ValueError(f'page {page}: project image differs from embedded picture')
            protected = []
            if not item['native_text_ids']:
                raise ValueError('declare native text that must remain separate from the image')
            for identifier in item['native_text_ids']:
                native = by_id(tree,identifier)
                text = ''.join(native.xpath('./p:txBody/a:p//a:t/text()',namespaces=ns))
                if not text.strip():
                    raise ValueError('a protected title or value is missing native text')
                rect = box(native,canvas)
                if overlap(rect,frame):
                    raise ValueError('target image overlaps a protected text box; use a separate quiet-area review')
                protected.append({'id':str(identifier),'text':text,'box':rect})
            required(item,'subject','purpose','previous_prompt','previous_version')
            if item['purpose'] != 'chapter-concept':
                raise ValueError('regeneration is only for chapter concept art, not evidence, logos or data')
            states[page] = {'page':page,'picture_id':str(item['picture_id']),'asset':item['asset'],
                            'subject':item['subject'],'purpose':item['purpose'],'frame':frame,
                            'target_ratio':frame[2]*canvas[0]/(frame[3]*canvas[1]),'quiet_text':protected,
                            'previous_prompt':item['previous_prompt'],'previous_version':item['previous_version']}
    return states, len(slides)

def prepare(deck, spec, root):
    required(spec, 'style', 'new_prompt', 'new_version')
    states,count = inspect_series(deck,spec['series'],root)
    target = states[spec['target_page']]
    if target['previous_version']==spec['new_version']:
        raise ValueError('use a separate prompt revision for the new image')
    refs=[]
    for ref in spec['references']:
        required(ref,'basis','source')
        if ref.get('generation_allowed') is not True:
            raise ValueError('the reference was not cleared for this generation')
        checked_file(root,ref)
        refs.append(ref)
    return {'deck_sha256':file_sha(deck),'slide_count':count,'target':target,'chapters':list(states.values()),
            'style':spec['style'],'new_prompt':spec['new_prompt'],'new_version':spec['new_version'],
            'references':refs}

def crop_image(source, rect, ratio, output):
    if not isinstance(rect,list) or len(rect)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in rect):
        raise ValueError('crop needs normalized left, top, right, bottom')
    l,t,r,b = rect
    if not (0<=l<r<=1 and 0<=t<b<=1):
        raise ValueError('crop is outside original image')
    with Image.open(source) as opened:
        im = ImageOps.exif_transpose(opened).convert('RGB')
        bounds = tuple(round(v*edge) for v,edge in zip(rect,im.size*2))
        width,height = bounds[2]-bounds[0],bounds[3]-bounds[1]
        if min(width,height)<1 or abs(width/height/ratio-1)>.005:
            raise ValueError('candidate crop differs from target picture aspect')
        im.crop(bounds).save(output,'PNG')
        return {'source_size':im.size,'crop_pixels':bounds,'output_size':[width,height],'sha256':file_sha(output)}

def adopt(deck, plan, candidate, root, destination):
    if file_sha(deck)!=plan['deck_sha256']:
        raise ValueError('source deck changed since the revision was planned')
    if candidate.get('prompt_version')!=plan['new_version']:
        raise ValueError('candidate came from another prompt revision')
    required(candidate,'generator','style_review','crop_review','use_review','selected_by')
    record = read(checked_file(root,candidate['generation_record']))
    if record.get('provider')!=candidate['generator'] or record.get('revision')!=plan['new_version'] or record.get('prompt')!=plan['new_prompt']:
        raise ValueError('generation record differs from the approved recipe')
    if sorted(record.get('reference_sha256s',[]))!=sorted(r['sha256'] for r in plan['references']):
        raise ValueError('generation record used different references')
    if record.get('result_sha256')!=candidate['source']['sha256']:
        raise ValueError('generation record does not identify the selected source')
    if candidate.get('use')!='chapter-concept':
        raise ValueError('generated images cannot stand in for official product or numerical evidence')
    for ref in plan['references']:
        if ref.get('generation_allowed') is not True:raise ValueError('uncleared reference')
        checked_file(root,ref)
    for chapter in plan['chapters']:checked_file(root,chapter['asset'])
    source = checked_file(root,candidate['source'])
    target = plan['target']
    if file_sha(source)==target['asset']['sha256']:
        raise ValueError('candidate is the previous image')
    with tempfile.TemporaryDirectory() as folder:
        crop = Path(folder)/'adopted.png'
        processed = crop_image(source,candidate['crop'],target['target_ratio'],crop)
        if processed['sha256']==target['asset']['sha256']:raise ValueError('candidate crop is unchanged')
        audit = replace_image(deck,destination,target['page'],target['picture_id'],crop,plan['deck_sha256'])
    return {'status':'applied','before':plan['deck_sha256'],'after':file_sha(destination),
            'page':target['page'],'object':target['picture_id'],'frame':target['frame'],
            'generation':candidate,'crop':processed,'package_scope':audit['plan']}

def verify(before, after, plan, adoption, first_receipt, last_receipt):
    if file_sha(before)!=plan['deck_sha256'] or file_sha(before)!=adoption['before'] or file_sha(after)!=adoption['after']:
        raise ValueError('deck changed since selection')
    if (adoption['page'],str(adoption['object']))!=(plan['target']['page'],str(plan['target']['picture_id'])):
        raise ValueError('adoption belongs to a different object')
    pkg_result = inspect_scope(before,after,adoption['package_scope'])
    if pkg_result['status']!='passed-delta':raise ValueError('native objects outside the permitted scope changed')
    with ZipFile(after) as z:
        pkg=Package(z)
        for row in plan['chapters']:
            part=pkg.page(row['page']);pic=by_id(pkg.roots[part],row['picture_id'])
            media=pkg.native(part,pic)['media_part'];expected=adoption['crop']['sha256'] if row['page']==adoption['page'] else row['asset']['sha256']
            if sha(z.read(media))!=expected:raise ValueError('unexpected embedded file on page '+str(row['page']))
    if read(first_receipt)['renderer']!=read(last_receipt)['renderer']:
        raise ValueError('compare renders from the same application and version')
    first=read_receipt(first_receipt,file_sha(before),plan['slide_count'])
    last=read_receipt(last_receipt,file_sha(after),plan['slide_count'])
    changed=[];results=[]
    for page in sorted(first):
        with Image.open(first[page]) as old, Image.open(last[page]) as new:
            if old.size!=new.size:raise ValueError('render sizes differ')
            delta=ImageChops.difference(old.convert('RGB'),new.convert('RGB')).getbbox()
            row={'page':page,'identical_pixels':delta is None,'before_png':file_sha(first[page]),'after_png':file_sha(last[page])}
            if delta:
                changed.append(page)
                x,y,w,h=adoption['frame'];width,height=old.size
                area=(math.floor(x*width)-2, math.floor(y*height)-2,
                      math.ceil((x+w)*width)+2,math.ceil((y+h)*height)+2)
                if delta[0]<area[0] or delta[1]<area[1] or delta[2]>area[2] or delta[3]>area[3]:
                    raise ValueError(f'page {page}: rendered differences outside intended picture')
                row['changed_pixel_bounds']=delta
            results.append(row)
    if changed!=[adoption['page']]:raise ValueError(f'unexpected changed page set: {changed}')
    return {'status':'verified','changed_pages':changed,'renders':results,'protected_native_objects':plan['target']['quiet_text'],
            'package_scope':pkg_result['status'],'changed_parts':pkg_result['changed_parts']}

def main():
    cli=argparse.ArgumentParser(description=__doc__);sub=cli.add_subparsers(dest='mode',required=True)
    a=sub.add_parser('prepare');a.add_argument('deck',type=Path);a.add_argument('spec',type=Path)
    a=sub.add_parser('adopt');a.add_argument('deck',type=Path);a.add_argument('plan',type=Path);a.add_argument('candidate',type=Path);a.add_argument('destination',type=Path)
    a=sub.add_parser('verify');a.add_argument('before',type=Path);a.add_argument('after',type=Path);a.add_argument('plan',type=Path);a.add_argument('adoption',type=Path);a.add_argument('first',type=Path);a.add_argument('last',type=Path)
    for p in sub.choices.values():p.add_argument('--out',required=True,type=Path)
    opts=cli.parse_args()
    if opts.mode=='prepare':result=prepare(opts.deck,read(opts.spec),opts.spec.parent)
    elif opts.mode=='adopt':result=adopt(opts.deck,read(opts.plan),read(opts.candidate),opts.candidate.parent,opts.destination)
    else:result=verify(opts.before,opts.after,read(opts.plan),read(opts.adoption),opts.first,opts.last)
    write(opts.out,result)

if __name__=='__main__':main()
