"""Build and verify a timed movie from an editable, additive sequence of slide states."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import wave
from zipfile import ZipFile

from lxml import etree as ET
import numpy as np
from PIL import Image, ImageChops, ImageDraw

from stage import issue_regions
from stage_io import NS, EMU_PER_PIXEL, box, file_sha, layers, presentation, texts, transform
from render_evidence import read_receipt

EFFECTS = ('hierarchy', 'reveal', 'focus')

def native_name(shape):
    node = shape.find('./*/p:cNvPr', NS)
    return '' if node is None else node.get('name','')

def check_schedule(plan, count):
    fps = plan['fps']
    total = plan['duration_s']
    if type(fps) is not int or not 1 <= fps <= 60 or not math.isfinite(total) or not 0 < total <= 600:
        raise ValueError('invalid frame rate or duration')
    length = round(total*fps)
    if length < 2:
        raise ValueError('a movie needs at least two frames')
    frames = plan['steps']
    if count != len(frames)+1:
        raise ValueError('the static PPTX needs one opening state and one page per effect')
    previous = 0
    steps = []
    for page,item in enumerate(frames,2):
        start,end = item['start_s'],item['end_s']
        if not all(math.isfinite(n) for n in (start,end)):
            raise ValueError('non-finite cue time')
        a,b = round(start*fps),round(end*fps)
        if a <= previous or b-a<2 or b >= length or item['effect'] not in EFFECTS:
            raise ValueError(f'page {page}: require a separated transition, two frames of movement, and a final hold')
        if not item.get('cue','').strip() or not item['targets'] or len(item['targets'])!=len(set(item['targets'])):
            raise ValueError(f'page {page}: declare the spoken cue and unique object names')
        steps.append({**item,'page':page,'start_frame':a,'end_frame':b})
        previous = b
    return length,steps

def check_links(values,links):
    nodes=set().union(*(v.keys() for v in values));deps={n:set() for n in nodes}
    for parent,child in links:
        if parent not in nodes or child not in nodes:
            raise ValueError(f'unknown dependency: {parent} -> {child}')
        deps[child].add(parent)
        for page,items in enumerate(values,1):
            if child in items and parent not in items:
                raise ValueError(f'page {page}: {child} appears without {parent}')
    pending=dict(deps)
    while pending:
        ready=set(n for n,parents in pending.items() if not parents.intersection(pending))
        if not ready:raise ValueError('motion dependency cycle')
        for n in ready:pending.pop(n)
    tracked={v for edge in links for v in edge}
    for name in tracked:
        ref=None
        for page,items in enumerate(values,1):
            if name in items:
                if ref is not None and items[name]!=ref:
                    raise ValueError(f'page {page}: preserved relationship object moved or changed text: {name}')
                ref=items[name]
            elif ref is not None:
                raise ValueError(f'page {page}: preserved relationship object disappeared: {name}')

def pixel_box(bounds,canvas,frame_size):
    x,y,w,h=bounds
    sx,sy=frame_size[0]/canvas[0],frame_size[1]/canvas[1]
    return (max(0,math.floor(x*sx)-3),max(0,math.floor(y*sy)-3),
            min(frame_size[0],math.ceil((x+w)*sx)+3),min(frame_size[1],math.ceil((y+h)*sy)+3))

def read_states(deck,receipt,plan,screen):
    digest=file_sha(deck)
    if plan['deck_sha256']!=digest:raise ValueError('cue plan belongs to another static deck')
    if screen['approval'] not in ('simulated','venue-confirmed') or (screen['approval']=='venue-confirmed' and not screen.get('approved_by')):
        raise ValueError('declare the source of the stage zones')
    canvas=screen['canvas']
    if len(canvas)!=2 or any(type(v) is not int or v<=0 for v in canvas):
        raise ValueError('invalid stage canvas')
    for zone in screen['zones']:
        x,y,w,h=zone['bounds']
        if not all(math.isfinite(v) for v in (x,y,w,h)) or min(w,h)<=0 or min(x,y)<0 or x+w>canvas[0] or y+h>canvas[1]:
            raise ValueError('invalid stage zone: '+zone['name'])
    with ZipFile(deck) as z:
        parts,emu=presentation(z)
        if any(abs(v/EMU_PER_PIXEL-actual)>.1 for v,actual in zip(emu,canvas)):
            raise ValueError('scene dimensions differ from the stage')
        total,steps=check_schedule(plan,len(parts))
        paths=read_receipt(receipt,digest,len(parts))
        labels=[]; frames=[]; issues=[]
        for i,p in enumerate(parts,1):
            root=ET.fromstring(z.read(p))
            if root.find('p:timing',NS) is not None:
                raise ValueError(f'page {i}: use a static snapshot of the final page state')
            shapes=layers(root)
            issues.extend(issue_regions(shapes,screen,i))
            table={}
            for shape in shapes.values():
                xf=transform(shape)
                if xf is not None and int(xf.get('rot','0'))%21600000:
                    raise ValueError(f'page {i}: convert rotated layers to verified rectangular bounds before a stage check')
                n=native_name(shape)
                if n:
                    if n in table:raise ValueError(f'page {i}: duplicate native name {n}')
                    table[n]=(tuple(box(shape)),tuple(texts(shape)))
            labels.append(table)
            with Image.open(paths[i]) as im:frames.append(im.convert('RGB'))
        if issues:raise ValueError('stage collisions or unresolved objects: '+json.dumps(issues,ensure_ascii=False))
    check_links(labels,plan.get('dependencies',[]))
    size=frames[0].size
    if any(im.size!=size for im in frames) or any(n%2 for n in size) or abs(size[0]/size[1]-canvas[0]/canvas[1])>.002:
        raise ValueError('render size or canvas ratio changed')
    for i,step in enumerate(steps):
        later=labels[i+1]; missing=[k for k in step['targets'] if k not in later]
        if missing:raise ValueError(f'page {i+2}: missing named reveal targets {missing}')
        diff=ImageChops.difference(frames[i],frames[i+1])
        active=diff.getbbox()
        if not active:raise ValueError(f'page {i+2}: the effect changes no rendered pixels')
        outside=diff.copy()
        pen=ImageDraw.Draw(outside)
        for k in step['targets']:
            rect=pixel_box(later[k][0],canvas,size)
            pen.rectangle((rect[0],rect[1],rect[2]-1,rect[3]-1),fill=(0,0,0))
        if outside.getbbox():raise ValueError(f'page {i+2}: pixels outside the declared objects changed')
        step['changed_bounds_px']=active
    return frames,steps,total

def blended_region(before,after,t,kind):
    if t<=0:return before
    if t>=1:return after
    t=t*t*(3-2*t)
    if kind=='reveal':
        return Image.blend(before,after,t)
    width,height=before.size
    if kind=='hierarchy':
        # A continuous top-down reveal lets the trunk appear before its children.
        position=np.linspace(0,1,height,dtype='float32')[:,None]
        pos=np.broadcast_to(position,(height,width))
    else:
        # A local radial reveal expands from the start of the selected callout.
        yy,xx=np.ogrid[0:height,0:width]
        pos=np.hypot(xx/(max(1,width-1)),(yy/(max(1,height-1)))*.18)/math.hypot(1,.18)
    feather=.15
    opacity=np.clip((t*(1+feather)-pos)/feather,0,1)
    mask=Image.fromarray(np.rint(opacity*255).astype('uint8'))
    return Image.composite(after,before,mask)

def at_frame(frames,steps,n):
    for i,s in enumerate(steps):
        if n <= s['start_frame']:return frames[i]
        if n < s['end_frame']:
            box=s['changed_bounds_px']
            t=(n-s['start_frame'])/(s['end_frame']-s['start_frame'])
            out=frames[i].copy()
            out.paste(blended_region(frames[i].crop(box),frames[i+1].crop(box),t,s['effect']),box[:2])
            return out
    return frames[-1]

def audio_duration(path):
    with wave.open(str(path),'rb') as wf:return wf.getnframes()/wf.getframerate()

def encode(frames,steps,total,fps,ffmpeg,output,audio=None):
    width,height=frames[0].size
    cmd=[str(ffmpeg),'-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{width}x{height}','-framerate',str(fps),'-i','pipe:0']
    if audio:
        if abs(audio_duration(audio)-total/fps)>.5/fps+.002:
            raise ValueError('audio end and final hold are not aligned; verify cue durations')
        cmd+=['-i',str(audio),'-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','128k']
    cmd+=['-c:v','libx264','-preset','fast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(output)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        cache={}
        try:
            for n in range(total):
                # Long holds need one RGB conversion; moving frames are streamed and released.
                im=at_frame(frames,steps,n)
                if any(im is base for base in frames):
                    key=id(im)
                    if key not in cache:cache={key:im.tobytes()}
                    data=cache[key]
                else:data=im.tobytes()
                proc.stdin.write(data)
        finally:proc.stdin.close()
        if proc.wait()!=0:raise ValueError('FFmpeg video encoding failed')

def score(decoded,reference,box=None):
    ref=np.asarray(reference);received=np.asarray(decoded)
    if box:
        x,y,r,b=box;ref=ref[y:b,x:r];received=received[y:b,x:r]
    return float(np.abs(received.astype('int16')-ref.astype('int16')).mean())

def verify(movie,ffmpeg,ffprobe,frames,steps,total,fps):
    probe=[str(ffprobe),'-v','error','-select_streams','v:0','-show_streams','-show_frames','-show_entries',
           'stream=width,height,codec_name,avg_frame_rate:frame=best_effort_timestamp_time','-of','json',str(movie)]
    meta=json.loads(subprocess.check_output(probe));stream=meta['streams'][0];width,height=frames[0].size
    if (stream['width'],stream['height'])!=(width,height) or stream['codec_name']!='h264':raise ValueError('wrong encoded format')
    times=[float(r['best_effort_timestamp_time']) for r in meta['frames']]
    if len(times)!=total or any(abs(t-i/fps)>1e-4 for i,t in enumerate(times)):raise ValueError('encoded timestamps differ from timeline')
    samples={0:('opening',None),total-1:('static-final',steps[-1]['changed_bounds_px'] if steps else None)}
    for s in steps:
        for n,kind in ((round((s['start_frame']+s['end_frame'])/2),'transition'),(s['end_frame'],'revealed')):
            samples[n]=(kind,s['changed_bounds_px'])
    ordered=sorted(samples)
    expr='+'.join('eq(n\\,'+str(n)+')' for n in ordered)
    cmd=[str(ffmpeg),'-v','error','-nostdin','-i',str(movie),'-vf','select='+expr,'-vsync','0','-an','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
    result=subprocess.check_output(cmd);stride=width*height*3
    if len(result)!=len(ordered)*stride:raise ValueError('sample decode count mismatch')
    rows=[]
    for j,n in enumerate(ordered):
        decoded=Image.frombytes('RGB',(width,height),result[j*stride:(j+1)*stride]);expected=at_frame(frames,steps,n)
        kind,region=samples[n]
        overall,local=score(decoded,expected),score(decoded,expected,region)
        if overall>4 or local>9:raise ValueError(f'frame {n}: image differs from the intended rendered state')
        row={'frame':n,'time_s':times[n],'kind':kind,'frame_mean_error_rgb':round(overall,3),'target_mean_error_rgb':round(local,3)}
        if region:
            index=next(i for i,s in enumerate(steps) if s['start_frame']<=n<=s['end_frame']) if kind!='static-final' else len(steps)-1
            base=np.asarray(frames[index].crop(region),dtype='float32')
            delta=np.asarray(frames[index+1].crop(region),dtype='float32')-base
            divisor=float(np.sum(delta*delta))
            if divisor<1:raise ValueError('no changed signal within the declared targets')
            def progress(image):
                return float(np.sum((np.asarray(image.crop(region),dtype='float32')-base)*delta)/divisor)
            actual_progress,expected_progress=progress(decoded),progress(expected)
            if abs(actual_progress-expected_progress)>.09:raise ValueError(f'frame {n}: object reveal differs from cue')
            row.update(target_signal_progress=round(actual_progress,3),expected_progress=round(expected_progress,3))
        rows.append(row)
    return {'codec':'h264','resolution':[width,height],'frames':total,'fps':fps,'duration_s':round(total/fps,3),'samples':rows}

def verify_audio(source,movie,ffmpeg,ffprobe):
    command=[str(ffprobe),'-v','error','-select_streams','a:0','-show_entries','stream=codec_name','-of','json',str(movie)]
    streams=json.loads(subprocess.check_output(command))['streams']
    if not streams or streams[0].get('codec_name')!='aac':raise ValueError('expected an AAC narration stream')
    def samples(path):
        cmd=[str(ffmpeg),'-v','error','-nostdin','-i',str(path),'-map','0:a:0','-ar','12000','-ac','1','-f','s16le','pipe:1']
        return np.frombuffer(subprocess.check_output(cmd),dtype='<i2').astype('float32')
    original,decoded=samples(source),samples(movie)
    # AAC may pad the tail, but the decoded voice must begin on the original timeline.
    length=min(len(original),len(decoded))
    if not length or abs(len(original)-len(decoded))>1800:raise ValueError('narration duration changed')
    x=original[:length];y=decoded[:length]
    if max(np.abs(x).max(),np.abs(y).max())<1:raise ValueError('empty narration signal')
    corr=float(np.dot(x,y)/max(1.0,np.linalg.norm(x)*np.linalg.norm(y)))
    if corr<.9:raise ValueError(f'encoded narration timing or waveform changed: correlation {corr:.3f}')
    return {'sha256':file_sha(source),'pcm_duration_s':round(audio_duration(source),3),'codec':'aac','waveform_correlation':round(corr,5)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('deck','receipt','plan','screen','output'):p.add_argument(arg,type=Path)
    p.add_argument('--audio',type=Path,help='Optional cue-aligned PCM WAV')
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--ffmpeg',default='ffmpeg');p.add_argument('--ffprobe',default='ffprobe')
    a=p.parse_args()
    if a.output.exists() or a.report.exists():raise ValueError('choose fresh movie and report paths')
    load=lambda path: json.loads(path.read_text('utf-8-sig'))
    plan,screen=load(a.plan),load(a.screen)
    frames,steps,total=read_states(a.deck,a.receipt,plan,screen)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.report.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        draft=Path(tmp)/'motion.mp4';encode(frames,steps,total,plan['fps'],a.ffmpeg,draft,a.audio)
        report=verify(draft,a.ffmpeg,a.ffprobe,frames,steps,total,plan['fps'])
        report.update(deck_sha256=file_sha(a.deck),movie_sha256=file_sha(draft),plan_sha256=file_sha(a.plan),
                      render_receipt_sha256=file_sha(a.receipt),screen=screen,steps=steps)
        if a.audio:report['audio']=verify_audio(a.audio,draft,a.ffmpeg,a.ffprobe)
        draft.rename(a.output)
    a.report.write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf8')
    print(report['duration_s'],'seconds;',len(report['samples']),'decoded samples verified')
if __name__=='__main__':main()
