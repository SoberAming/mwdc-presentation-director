#!/usr/bin/env python3
"""Original deterministic page-role planner. Geometry is a candidate, not an aesthetic judgment."""
import argparse,json,math,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
LIB={x['id']:x for x in json.loads((ROOT/'layouts.json').read_text(encoding='utf8'))['layouts']}
ROUTING=json.loads((ROOT.parent/'industry-visual/composition-routes.json').read_text(encoding='utf8'))
ROLES={r for x in LIB.values() for r in x['roles']}
BUDGET={'low':85,'medium':220,'high':360} # rough mixed-language equivalent units, advisory only
DENSE={'architecture','evidence','data','diagram'}
def units(text):
    # Chinese character ~= unit; Latin token ~= two units, punctuation ignored. Not font measurement.
    return len(re.findall(r'[\u3400-\u9fff\uf900-\ufaff]',text))+2*len(re.findall(r'[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*',text))
def intersects(a,b,eps=1e-6):
    return min(a[0]+a[2],b[0]+b[2])-max(a[0],b[0])>eps and min(a[1]+a[3],b[1]+b[3])-max(a[1],b[1])>eps
def validate_slots(slots):
    for k,b in slots.items():
        if len(b)!=4 or any(not math.isfinite(v) for v in b) or min(b[:2])<0 or min(b[2:])<=0 or b[0]+b[2]>1.000001 or b[1]+b[3]>1.000001:raise ValueError('invalid slot '+k)
    keys=list(slots)
    for i,k in enumerate(keys):
        for j in keys[i+1:]:
            if intersects(slots[k],slots[j]):raise ValueError(f'exclusive zones overlap: {k}/{j}')
for v in LIB.values():validate_slots(v['slots'])
for v in ROUTING['layouts'].values():validate_slots(v['slots'])

def business_route(slide, deck, aspect):
    role = {'editorial':'explanation', 'explanation':'explanation', 'evidence':'evidence'}.get(slide['role'])
    if not role or aspect < 1.4 or slide.get('mirror'):
        return None, None
    brief = slide.get('industry_brief', deck.get('industry_brief', {})) or {}
    industry = slide.get('industry', brief.get('industry', deck.get('industry')))
    industry = industry.get('id') if isinstance(industry, dict) else industry
    brief_owner = brief.get('industry', {})
    brief_owner = brief_owner.get('id') if isinstance(brief_owner, dict) else brief_owner
    if brief_owner and industry != brief_owner:
        brief = {}
    scenario = brief.get('scenario', {})
    scenario = scenario.get('id') if isinstance(scenario, dict) else scenario
    inputs = brief.get('composition_inputs', {}).get(role, {})
    declared = slide.get('composition_task') or inputs.get('task')
    pair = ROUTING['scenarios'].get(f'{industry}/{scenario}', ROUTING['profiles'].get(industry))
    task = declared or (pair[1 if role == 'evidence' else 0] if pair else None)
    if not task:
        return None, None
    if task not in ROUTING['layouts']:
        raise ValueError(f"{slide['id']}: unknown composition_task {task}")
    recipe = ROUTING['layouts'][task]
    if slide.get('visual_available') is False and 'whole' in recipe['slots']:
        return None, None
    old_pattern = next((page.get('layout', {}) for page in brief.get('calibration_pages', []) if page.get('role') == role), {})
    layout = dict(recipe, id=task, density='medium', roles=['editorial','evidence'], min_aspect=1.4)
    evidence = {'industry': industry, 'scenario': scenario, 'task': task,
                'subject': slide.get('subject') or inputs.get('subject') or old_pattern.get('focal_point',''),
                'reading_order': recipe['reading_order'], 'reason': slide.get('composition_reason') or inputs.get('reading_reason') or old_pattern.get('reading_order') or recipe['intent']}
    return layout, evidence
def read_focus(slide):
    """Keep the editorial decision and its object bindings together through planning."""
    if 'reading_focus' not in slide:
        return None
    value = slide['reading_focus']
    label = f"{slide['id']}: reading_focus"
    if not isinstance(value, dict):
        raise ValueError(f'{label} must contain a target, its task and the four design decisions')
    result = {}
    for key in ('target', 'task', 'typography', 'allocation', 'background', 'color'):
        text = value.get(key)
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f'{label}.{key} must describe the decision for this slide')
        result[key] = text.strip()
    for key in ('slots', 'objects'):
        if key not in value:
            continue
        entries = value[key]
        if not isinstance(entries, list) or not entries or any(not isinstance(entry, str) or not entry.strip() for entry in entries):
            raise ValueError(f'{label}.{key} must be a nonempty list of names')
        if len(set(entries)) != len(entries):
            raise ValueError(f'{label}.{key} contains a repeated name')
        # PowerPoint object names are exact. Preserve intentional spaces.
        result[key] = list(entries)
    return result

def plan(data):
    W,H=map(float,data.get('slide_size',[13.333333,7.5]));
    if not math.isfinite(W) or not math.isfinite(H) or min(W,H)<=0 or W/H<1 or W/H>2.4:raise ValueError('supported landscape ratio 1:1 to 2.4:1; other ratios require explicit layout')
    aspect=W/H;slides=data['slides'];allowed=set(data.get('allowed_themes',['light','dark']));
    if not allowed or allowed-{'light','dark'}:raise ValueError('allowed_themes must contain light/dark')
    ids=set();out=[];notes=[]
    for i,s in enumerate(slides,1):
        id=s['id'];role='editorial' if s['role']=='explanation' else s['role'];title=s.get('takeaway','').strip();copy=s.get('copy','')
        if not isinstance(id,str) or not id or id in ids or role not in ROLES or not title:raise ValueError(f'slide {i}: duplicate/missing id, unknown role or empty takeaway')
        ids.add(id);count=units(title+' '+copy);d=s.get('density') or ('high' if count>220 else 'medium' if count>85 else 'low');
        if d not in BUDGET:raise ValueError('invalid density')
        issues=[]; flags=set(s.get('verified_flags',[]));possible=[x for x in LIB.values() if role in x['roles'] and x['min_aspect']<=aspect+1e-6 and set(x.get('requires',[]))<=flags]
        business, decision=business_route(s,data,aspect)
        if business and not s.get('layout') and set(s.get('slot_overrides',{}))-set(business['slots']):
            business,decision=None,None
        if business:possible.append(business)
        if not possible:raise ValueError(f'no compatible layout for {id}')
        reading_focus = read_focus(s)
        focus_slots = reading_focus.get('slots', []) if reading_focus else []
        if focus_slots:
            needed = set(focus_slots) | set(s.get('slot_overrides', {}))
            locked = s.get('layout') or s.get('composition_task')
            candidates = [layout for layout in possible if not locked or layout['id'] == locked]
            possible = [layout for layout in candidates if needed.issubset(layout['slots'])]
            if not possible:
                names = sorted({name for layout in candidates for name in layout['slots']})
                raise ValueError(f'{id}: reading_focus.slots and slot_overrides must fit one compatible layout'
                                 f' ({locked or role}); requested {sorted(needed)}, available {names}')
        def score(x):
            n=0;k=x['id'];
            if business and k==business['id']:return 20
            if x['density']==d:n+=5
            if role=='cover':n+=6 if (k=='hero-asymmetric' and s.get('visual_available') is True) or (k=='hero-centered' and s.get('visual_available') is not True) else 0
            if role=='roadmap' and k=='timeline-spine' and d!='high':n+=7
            if k=='metric-led' and 'verified_metric' in flags:n+=8
            if k=='editorial-split' and s.get('visual_available') is True:n+=4
            if k=='diagram-full' and d=='high':n+=4
            if role=='closing' and k=='typographic-statement':n+=3
            if out and out[-1]['layout']==k and out[-1]['role']!=role:n-=2
            return n
        def rank(layout):
            industry_choice = business is not None and business['id'] == layout['id']
            natural_focus = bool(focus_slots) and layout['focus'] == focus_slots[0]
            return (bool(focus_slots) and not industry_choice, not natural_focus, -score(layout), layout['id'])
        ranked=sorted(possible,key=rank);requested=s.get('layout')
        if requested:
            if requested not in [x['id'] for x in possible]:raise ValueError(f'{id}: requested layout incompatible with role/aspect/verified data')
            chosen=next(x for x in possible if x['id']==requested)
        else:chosen=ranked[0]
        if count>BUDGET[chosen['density']]:issues.append('copy budget exceeded; reflow or split only with permission; do not reduce to tiny type')
        if role=='evidence' and 'authentic_evidence' not in flags:issues.append('authentic proof missing: labelled gap; never substitute generated or stock imagery')
        if role=='data' and 'verified_metric' not in flags:issues.append('no verified metric flag: do not invent numbers or chart')
        if role=='cover' and s.get('visual_available') is not True and chosen['id']=='hero-asymmetric':issues.append('hero unavailable: use typographic alternative or verified asset')
        theme=s.get('theme') or ('dark' if role in {'cover','section','closing','statement'} else 'light')
        if theme not in {'light','dark'}:raise ValueError('invalid theme')
        if theme not in allowed:
            if s.get('theme'):raise ValueError(f'{id}: requested theme violates approved theme set')
            theme='light' if 'light' in allowed else 'dark'
        slots={k:list(b) for k,b in chosen['slots'].items()}
        if s.get('mirror'):
            if chosen['id'] not in {'hero-asymmetric','editorial-split'}:raise ValueError('mirror is only for asymmetric compositions; never flip graph geometry/brand assets')
            for k in slots:
                if k not in {'footer','header'}:x,y,w,h=slots[k];slots[k]=[1-x-w,y,w,h]
        # Opt-in page families use the same content rails as the title/build helper.
        if 'page_family' in s:
            family=s['page_family']
            defaults=json.loads((ROOT.parent/'design-system/content-margins.json').read_text(encoding='utf8'))
            layout=data.get('content_layout',defaults)
            margin=layout.get('margin_by_family_in',{}).get(family,layout.get('margin_in',defaults['margin_in']))
            if not isinstance(margin,(float,int)) or not math.isfinite(margin) or margin<0 or margin*2>=W:
                raise ValueError(f'{id}: content margins must leave a positive usable width')
            frame=[box for name,box in slots.items() if name not in {'footer','identity','background'}]
            if frame:
                left=min(box[0] for box in frame)
                right=max(box[0]+box[2] for box in frame)
                scale=(1-2*margin/W)/(right-left)
                for box in frame:
                    box[0]=margin/W+(box[0]-left)*scale
                    box[2]*=scale
        # Existing masters / logo safety zones: explicit normalized overrides, no automatic collision bypass.
        for k,b in s.get('slot_overrides',{}).items():
            if k not in slots:raise ValueError(f'{id}: unknown slot override {k}')
            slots[k]=list(b)
        for k,b in s.get('reserved_slots',{}).items():
            if k in slots or k=='background':raise ValueError(f'{id}: reserved slot name conflicts: {k}')
            slots[k]=list(b)
        validate_slots(slots)
        out.append({'page':i,'id':id,'role':role,'takeaway':title,'relation':s.get('relation','statement'),'source_refs':s.get('source_refs',[]),'layout':chosen['id'],'alternatives':[x['id'] for x in ranked if x['id']!=chosen['id']],'focus':chosen['focus'],'intent':chosen['intent'],'theme':theme,'density':d,'estimated_copy_units':count,'slots':{k:[round(x*W if j%2==0 else x*H,5) for j,x in enumerate(b)] for k,b in slots.items()},'issues':issues})
        if business and chosen['id']==business['id']:
            out[-1]['business_composition']=decision
        if reading_focus:
            if focus_slots:
                out[-1]['focus'] = focus_slots[0]
            out[-1]['reading_focus'] = reading_focus
    # Never insert or reorder pages. Rhythm flags are suggestions, not universal quotas.
    for j in range(2,len(out)):
        a=out[j-2:j+1]
        if len({x['layout'] for x in a})==1:notes.append({'pages':[x['page'] for x in a],'note':'Repeated composition: intentional series OK; otherwise consider an alternate layout without changing the narrative.'})
    for j in range(3,len(out)):
        a=out[j-3:j+1]
        if all(x['density']=='high' or x['role'] in DENSE for x in a):notes.append({'pages':[x['page'] for x in a],'note':'Sustained analysis density; consider a short synthesis/breathing page only if content/order allows.'})
    result = {'version':'1.5','slide_size':[W,H],'locked_order':True,'slides':out,'rhythm_notes':notes,'limits':'Planning geometry and heuristics only; actual typography, optical alignment, semantic arrows, image crop/contrast, and brand contract need render QA.'}
    if any('reading_focus' in slide for slide in out):
        result['focus_reviews'] = [
            {'page': slide['page'], 'window': [peer['page'] for peer in out[max(0, index-1):index+2]]}
            for index, slide in enumerate(out) if 'reading_focus' in slide
        ]
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('storyboard',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();d=plan(json.loads(a.storyboard.read_text(encoding='utf8')));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8');print(a.out)
