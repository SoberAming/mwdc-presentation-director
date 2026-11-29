"""Compose stage/readback editions, audit actual objects and time a cue rehearsal."""
import argparse
import json
import math
from pathlib import Path
import wave
import hashlib
from zipfile import ZipFile
from lxml import etree as ET
from notes import allocate_notes
from stage_io import relations, NS, EMU_PER_PIXEL, tag, dump, presentation, layers, box, move, texts, file_sha, note_part, notes_text, add_notes, add_caption, stage_reveal, replace_parts

def load(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def save(path,obj):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8')

def validate(plan,profile):
    size=profile['canvas']
    if len(size)!=2 or not all(isinstance(v,int) and 0<v<=8192 for v in size):raise ValueError('invalid pixel canvas')
    if profile['mode'] not in ('show','readback'):raise ValueError('unknown performance mode')
    if profile.get('approval') not in ('simulated','venue-confirmed'):raise ValueError('declare simulated or venue-confirmed screen')
    if profile['approval']=='venue-confirmed' and not profile.get('approved_by'):raise ValueError('confirmed venue needs a source')
    for zone in profile['zones']:
        x,y,w,h=zone['bounds']
        if x<0 or y<0 or w<=0 or h<=0 or x+w>size[0] or y+h>size[1]:raise ValueError('zone outside canvas: '+zone['name'])
    for i,page in enumerate(plan['pages'],1):
        if len(page['cues'])==0 or not page['flip'].strip():raise ValueError(f'page {i}: missing cue or flip')
        for cue in page['cues']:
            if not cue['action'].strip() or not cue['trigger'].strip() or not cue['spoken'].strip() or cue['pause_s']<0:raise ValueError(f'page {i}: incomplete cue')
    if len(profile['pages'])!=len(plan['pages']):raise ValueError('page mapping count mismatch')

def issue_regions(shapes,profile,page_number):
    issues=[];w,h=profile['canvas']
    zones=profile['zones']
    for sid,shape in shapes.items():
        try:x,y,sw,sh=box(shape)
        except ValueError as exc:
            issues.append({'page':page_number,'object':sid,'zone':str(exc)});continue
        if x<-.1 or y<-.1 or x+sw>w+.1 or y+sh>h+.1:
            issues.append({'page':page_number,'object':sid,'zone':'canvas bounds'})
        for z in zones:
            zx,zy,zw,zh=z['bounds']
            dx=min(x+sw,zx+zw)-max(x,zx);dy=min(y+sh,zy+zh)-max(y,zy)
            if dx>.1 and dy>.1:issues.append({'page':page_number,'object':sid,'zone':z['name'],'overlap_px':[round(dx,2),round(dy,2)]})
    return issues

def cue_lines(page):
    lines=['演出执行']
    for cue in page['cues']:
        lines.append(f"触发「{cue['trigger']}」　{cue['action']}")
        lines.append(f"口播　{cue['spoken']}")
        if cue['pause_s']:lines.append(f"留白　{cue['pause_s']:g} 秒")
    return lines+[f"翻页　{page['flip']}"]

def compose(source,output,plan,profile):
    validate(plan,profile)
    if file_sha(source)!=plan['source_sha256']:raise ValueError('cue plan belongs to a different source version')
    parts={};presentation_part='ppt/presentation.xml'
    with ZipFile(source) as z:
        slide_parts,_=presentation(z)
        if len(plan['pages'])!=len(slide_parts):raise ValueError('source page count mismatch')
        presentation_xml=ET.fromstring(z.read(presentation_part));s=presentation_xml.find('p:sldSz',NS)
        for key,n in zip(('cx','cy'),profile['canvas']):s.set(key,str(n*EMU_PER_PIXEL))
        s.attrib.pop('type',None);parts[presentation_part]=dump(presentation_xml)
        for page,part,layout in zip(plan['pages'],slide_parts,profile['pages']):
            root=ET.fromstring(z.read(part));objects=layers(root)
            if set(map(int,layout['objects']))!=set(objects):raise ValueError(part+': provide placement for every source layer')
            for key,coords in layout['objects'].items():move(objects[int(key)],coords)
            existing=root.find('p:timing',NS)
            if existing is not None:
                if profile['mode']=='readback' and layout.get('resolve_existing_timing')=='verified-final-frame':root.remove(existing)
                else:raise ValueError(part+': existing effect requires explicit static final-frame review')
            if profile['mode']=='show':
                reveal=[int(c['reveal']) for c in page['cues'] if 'reveal' in c]
                if len(set(reveal))!=len(reveal) or any(sid not in objects for sid in reveal):raise ValueError('unknown or repeated reveal target')
                stage_reveal(root,reveal)
            if layout.get('caption'):
                add_caption(root,max(objects,default=1)+1,layout['caption'])
            try:
                notes=note_part(z,part); nr=ET.fromstring(z.read(notes))
            except ValueError:
                if any(p.startswith("ppt/notesSlides/") for p in relations(z,part).values()):raise
                notes,nr=allocate_notes(z,parts,part)
            add_notes(nr,cue_lines(page)+['版本　'+profile['name']])
            parts[part]=dump(root);parts[notes]=dump(nr)
    replace_parts(source,output,parts)
    return audit(output,plan,profile,source)

def audit(deck,plan,profile,source=None):
    validate(plan,profile);issues=[];pages=[];summary=[]
    if source is not None and file_sha(source)!=plan['source_sha256']:raise ValueError('incorrect source file')
    with ZipFile(deck) as z:
        slides,actual=presentation(z);src=ZipFile(source) if source is not None else None
        try:
            if len(slides)!=len(plan['pages']) or list(actual)!=[x*EMU_PER_PIXEL for x in profile['canvas']]:raise ValueError('wrong slide count or dimensions')
            for i,(sp,page,layout) in enumerate(zip(slides,plan['pages'],profile['pages']),1):
                r=ET.fromstring(z.read(sp));objects=layers(r);n=notes_text(ET.fromstring(z.read(note_part(z,sp))))
                flags=issue_regions(objects,profile,i)
                reveal=[int(v) for v in r.xpath('.//p:timing//p:set/p:cBhvr/p:tgtEl/p:spTgt/@spid',namespaces=NS)]
                expected=[c['reveal'] for c in page['cues'] if 'reveal' in c] if profile['mode']=='show' else []
                if reveal!=expected:flags.append({'page':i,'zone':'reveal targets differ'})
                for line in cue_lines(page):
                    if line not in n:flags.append({'page':i,'zone':'missing note','line':line})
                inventory={}
                original=layers(ET.fromstring(src.read(sp))) if src else {}
                asset_links=relations(z,sp)
                if src:
                    src_notes=[n for n in relations(src,sp).values() if n.startswith('ppt/notesSlides/')]
                    if src_notes and notes_text(ET.fromstring(src.read(src_notes[0]))) not in n:
                        flags.append({'page':i,'zone':'source notes no longer intact'})
                for sid,shape in objects.items():
                    kind=ET.QName(shape).localname
                    if shape.find('.//c:chart',NS) is not None:kind='native-chart'
                    elif shape.find('.//a:tbl',NS) is not None:kind='native-table'
                    elif kind=='sp' and texts(shape):kind='native-text'
                    content={}
                    for node in shape.iter():
                        for key,rid in node.attrib.items():
                            if key not in (tag('r','embed'),tag('r','id')) or rid not in asset_links:continue
                            asset=asset_links[rid]
                            dependencies=[asset]
                            if asset.startswith('ppt/charts/'):
                                dependencies.extend(t for t in relations(z,asset).values() if t.startswith('ppt/embeddings/'))
                            for dep in dependencies:
                                content[dep]=hashlib.sha256(z.read(dep)).hexdigest()
                                if src and (dep not in src.namelist() or src.read(dep)!=z.read(dep)):
                                    flags.append({'page':i,'object':sid,'zone':'changed source media or data','part':dep})
                    inventory[str(sid)]={'type':kind,'text':texts(shape),'bounds_px':box(shape),'content':content}
                for sid,orig in original.items():
                    if sid not in objects or texts(orig)!=texts(objects[sid]):flags.append({'page':i,'object':sid,'zone':'source layer or text missing'})
                if layout.get('caption') and layout['caption']['text'].split('\n')!=texts(objects[max(objects)]):
                    flags.append({'page':i,'zone':'reading caption differs'})
                row={'page':i,'reveal':reveal,'speaking_cues':len(page['cues']),'gradient_fills':len(r.xpath('.//a:gradFill',namespaces=NS)),
                     'notes_present':bool(n),'objects':inventory,'issues':flags,'density':round(sum(len(''.join(v['text'])) for v in inventory.values())/(profile['canvas'][0]*profile['canvas'][1]/1e6),2)}
                pages.append(row);issues.extend(flags)
                if len(pages)>1 and min(row['density'],pages[-2]['density'])>=125 and not page.get('intentional_pair'):
                    summary.append({'pages':[i-1,i],'observation':'连续高密度页；复看两页是否竞争同一注意力'})
        finally:
            if src:src.close()
    return {'status':'review' if issues else 'pass','source_sha256':plan['source_sha256'],'output_sha256':file_sha(deck),'profile':profile['name'],
            'screen_assumption':profile['approval'],'issues':issues,'rhythm':summary,'pages':pages}

def wav_length(path):
    with wave.open(str(path),'rb') as f:return f.getnframes()/f.getframerate()

def rehearse(plan,audio_dir,target_seconds):
    if target_seconds<=0:raise ValueError('target duration must be positive')
    start=0;rows=[]; options=[]
    for i,page in enumerate(plan['pages'],1):
        t0=start;cue_rows=[]
        for j,c in enumerate(page['cues'],1):
            path=Path(audio_dir)/f'{i}-{j}.wav'
            duration=wav_length(path)
            if not duration>0 or c['pause_s']<0:raise ValueError('invalid interval')
            cue_rows.append({'trigger':c['trigger'],'start_s':round(start,2),'spoken_s':round(duration,2),'pause_s':c['pause_s']})
            start+=duration+c['pause_s']
            if c.get('trim_option'):
                candidate={'page':i,'cue':j,'original_s':round(duration,2),'suggestion':c['trim_option']}
                short_file=Path(audio_dir)/f'{i}-{j}-short.wav'
                if c.get('short_spoken') and short_file.is_file():
                    short=wav_length(short_file)
                    candidate.update(short_spoken=c['short_spoken'],saving_s=round(max(0,duration-short),2))
                options.append(candidate)
        rows.append({'page':i,'start_s':round(t0,2),'end_s':round(start,2),'cues':cue_rows,'advance':page['flip']})
    return {'source_sha256':plan['source_sha256'],'measurement':'measured PCM speech audio plus scheduled silence','pages':rows,
            'duration_s':round(start,2),'target_s':target_seconds,'overrun_s':round(max(0,start-target_seconds),2),
            'compression_candidates':sorted(options,key=lambda x:-x.get('saving_s',0)) if start>target_seconds else []}

def overlay(image,profile,dest):
    from PIL import Image,ImageDraw
    with Image.open(image) as src:im=src.convert('RGBA')
    w,h=profile['canvas']; sx,sy=im.width/w,im.height/h
    if abs(sx-sy)>.005:raise ValueError('render and overlay aspect differ')
    layer=Image.new('RGBA',im.size);d=ImageDraw.Draw(layer)
    for z in profile['zones']:
        x,y,sw,sh=z['bounds'];rect=[round(x*sx),round(y*sy),round((x+sw)*sx)-1,round((y+sh)*sy)-1]
        d.rectangle(rect,fill=(244,145,70,45),outline=(239,146,69,195),width=max(1,round(sx)))
    Image.alpha_composite(im,layer).convert('RGB').save(dest)
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='mode',required=True)
    for name in ('compose','audit'):
        s=sub.add_parser(name);s.add_argument('deck',type=Path);s.add_argument('plan',type=Path);s.add_argument('profile',type=Path)
        if name=='compose':s.add_argument('output',type=Path)
        else:s.add_argument('--source',type=Path)
        s.add_argument('--report',required=True,type=Path)
    s=sub.add_parser('rehearse');s.add_argument('plan',type=Path);s.add_argument('audio_dir',type=Path);s.add_argument('--limit',type=float,required=True);s.add_argument('--report',type=Path,required=True)
    s=sub.add_parser('overlay');s.add_argument('image',type=Path);s.add_argument('profile',type=Path);s.add_argument('output',type=Path)
    a=p.parse_args()
    if a.mode=='overlay':overlay(a.image,load(a.profile),a.output);return
    if a.mode=='compose':result=compose(a.deck,a.output,load(a.plan),load(a.profile))
    elif a.mode=='audit':result=audit(a.deck,load(a.plan),load(a.profile),a.source)
    else:result=rehearse(load(a.plan),a.audio_dir,a.limit)
    save(a.report,result)
    if result.get('issues'):raise SystemExit(1)
if __name__=='__main__':main()
