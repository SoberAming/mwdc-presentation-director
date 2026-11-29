#!/usr/bin/env python3
"""Audit authored PPTX top-level objects against explicit composition plan; does not certify optical quality."""
import argparse,hashlib,json,math
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from planner import intersects

def audit(file,plan,manifest):
    file=Path(file);p=Presentation(file);W,H=[v/914400 for v in (p.slide_width,p.slide_height)];errors=[];warnings=[];n=0
    if len(p.slides)!=len(plan['slides']):errors.append('slide count/order plan mismatch')
    if any(abs(a-b)>.01 for a,b in zip([W,H],plan['slide_size'])):errors.append('canvas mismatch')
    plans={s['page']:s for s in plan['slides']};assigned={};checked={};resolved_shapes={};text_boxes={};tol=.018
    for e in manifest['objects']:
        i,nm,k=e['slide'],e['shape'],e['slot'];key=(i,nm)
        if key in assigned:errors.append(f'duplicate assignment {key}');continue
        assigned[key]=e
        if i not in plans or not 1<=i<=len(p.slides):errors.append(f'invalid page {key}');continue
        matches=[s for s in p.slides[i-1].shapes if s.name==nm]
        if len(matches)!=1:errors.append(f'missing or ambiguous object {key}');continue
        z=matches[0];n+=1;b=[v/914400 for v in (z.left,z.top,z.width,z.height)]
        if k=='background':
            # Explicit full-bleed background only. Not a blanket exemption for content.
            if e.get('layer')!='background' or z.shape_id!=p.slides[i-1].shapes[0].shape_id or (z.has_text_frame and z.text.strip()) or any(abs(a-bb)>.02 for a,bb in zip(b,[0,0,W,H])):errors.append(f'{key}: invalid full-canvas background')
        else:
            if k not in plans[i]['slots']:errors.append(f'{key}: unknown slot {k}');continue
            x,y,w,h=plans[i]['slots'][k]
            if b[0]<x-tol or b[1]<y-tol or b[0]+b[2]>x+w+tol or b[1]+b[3]>y+h+tol:errors.append(f'{key}: outside {k} slot; actual {b}')
        if z.shape_type==MSO_SHAPE_TYPE.GROUP or abs(z.rotation)%360>.01:warnings.append(f'{key}: transformed/group bounds require manual review')
        if z.has_text_frame and z.text.strip() and k!='background':text_boxes[key]=(b,k)
        if e.get('must_have_text') and (not z.has_text_frame or not z.text.strip()):errors.append(f'{key}: required text missing')
        checked[key]=b
        resolved_shapes[key]=z
    for i,s in enumerate(p.slides,1):
        for z in s.shapes:
            if (i,z.name) not in assigned:errors.append(f'slide {i}: unassigned {z.name}')
    # Named reading targets opt in to a final-PPT check. Their visual prominence
    # is assessed on the rendered slide, not from object area or reading order.
    focus_checked = 0
    for page, page_plan in plans.items():
        focus = page_plan.get('reading_focus', {})
        focus_names = focus.get('objects', [])
        allowed_slots = focus.get('slots', [])
        used_slots = set()
        for name in focus_names:
            key = (page, name)
            shape = resolved_shapes.get(key)
            if shape is None:
                errors.append(f'slide {page}: reading target {name!r} missing or ambiguous in final objects')
                continue
            properties = shape._element.xpath('./*/p:cNvPr')
            if properties and properties[0].get('hidden', '').lower() in {'1', 'true', 'on'}:
                errors.append(f'slide {page}: reading target {name!r} is explicitly hidden')
                continue
            slot = assigned[key]['slot']
            if allowed_slots and slot not in allowed_slots:
                errors.append(f'slide {page}: reading target {name!r} assigned to {slot!r}, expected {allowed_slots}')
                continue
            used_slots.add(slot)
            focus_checked += 1
        if focus_names and allowed_slots and allowed_slots[0] not in used_slots:
            errors.append(f'slide {page}: primary reading slot {allowed_slots[0]!r} has no named reading target')
    # Only text-text overlaps; filled containers and intentional text-on-art are independent.
    allow={tuple(sorted((a['a'],a['b'])))+(a['slide'],) for a in manifest.get('intentional_text_overlaps',[]) if a.get('reason','').strip()}
    pairs=list(text_boxes)
    for j,a in enumerate(pairs):
        for b in pairs[j+1:]:
            if a[0]!=b[0]:continue
            if intersects(text_boxes[a][0],text_boxes[b][0],.025) and tuple(sorted((a[1],b[1])))+(a[0],) not in allow:errors.append(f'slide {a[0]}: undeclared text overlap {a[1]} / {b[1]}')
    # Required focus zone must contain at least one object; content may be composed of several shapes.
    for i,pl in plans.items():
        if not any(e['slide']==i and e['slot']==pl['focus'] for e in assigned.values()):errors.append(f'slide {i}: focus zone empty')
    report = {'status':'PASS_GEOMETRY_ONLY' if n and not errors else 'FAIL','file_sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'objects_checked':n,'text_boxes_checked':len(text_boxes),'errors':errors,'warnings':warnings,'limits':'Top-level geometry only. Does not measure actual text ink/overflow, inherited master objects, chart internals, groups, rendered occlusion, contrast, reading order or aesthetic quality. Inspect actual renders.'}
    if any('reading_focus' in page_plan for page_plan in plans.values()):
        report['reading_objects_checked'] = focus_checked
    return report
if __name__=='__main__':
    q=argparse.ArgumentParser(description=__doc__);q.add_argument('pptx',type=Path);q.add_argument('--plan',type=Path,required=True);q.add_argument('--manifest',type=Path,required=True);q.add_argument('--out',type=Path);a=q.parse_args();r=audit(a.pptx,json.loads(a.plan.read_text(encoding='utf8')),json.loads(a.manifest.read_text(encoding='utf8')));text=json.dumps(r,ensure_ascii=False,indent=2);print(text);a.out.write_text(text,encoding='utf8') if a.out else None;raise SystemExit(r['status']=='FAIL')
