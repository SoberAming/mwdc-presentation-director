#!/usr/bin/env python3
"""Bounded candidate planning and evidence-bound comparative review (not a vision model)."""
import argparse, collections, hashlib, json, math, re, sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
for d in ('composition-engine','quality','scripts'):sys.path.insert(0,str(R/d))
from planner import plan,LIB
from review_check import WEIGHTS
from pptx_audit import audit as structural_audit
W={k:v for k,v in WEIGHTS.items() if k!='rhythm'}
ROLES={'cover':100,'diagram':85,'architecture':85,'evidence':80,'data':75,'compare':70,'closing':65,'roadmap':60,'statement':55,'section':50,'summary':45,'editorial':40}
PROFILES={'quick':(0,1,1),'standard':(6,2,2),'premium':(12,3,3)} # extra render budget, max per key page, repair rounds

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canon(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def norm(s):return re.sub(r'\s+','',s)
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
def write(p,v):p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def inside(root,path):
    if not isinstance(path,str) or not path or Path(path).is_absolute():raise ValueError('relative artifact path required')
    p=(root/path).resolve()
    if not p.is_relative_to(root.resolve()) or not p.is_file():raise ValueError('missing or unsafe artifact: '+path)
    return p

def trial_rank(slide, role, priority):
    rank = ROLES.get(role, 0)
    reason = 'Page role'
    need = slide.get('review_need')
    if need is not None:
        if not isinstance(need, dict) or not isinstance(need.get('reason'), str) or not need['reason'].strip():
            raise ValueError('review_need requires a concrete reason')
        levels = [need.get(key, 0) for key in ('decision', 'misread', 'evidence')]
        if any(type(v) is not int or not 0 <= v <= 2 for v in levels):
            raise ValueError('review_need levels must be integers between zero and two')
        rank = min(185, 40 * sum(levels)) + rank / 10
        reason = need['reason']
    override = {'critical': 200, 'routine': -200, 'locked': -200}
    return rank + override.get(priority, 0), reason


def schedule(story,profile='standard',extra_budget=None):
    if profile not in PROFILES:raise ValueError('unknown profile')
    extra,limit,rounds=PROFILES[profile];extra=extra if extra_budget is None else extra_budget
    if type(extra)!=int or extra<0 or extra>100:raise ValueError('invalid extra_budget')
    base=plan(story);byid={s['id']:s for s in story['slides']};tasks=[];remaining=extra
    for p in base['slides']:
        original=byid[p['id']];priority=original.get('design_priority','auto')
        if priority not in ('auto','critical','routine','locked'):raise ValueError('invalid design_priority')
        # Explicit layout locked: compare alternate arrangement within the same skeleton only, or keep one.
        candidates=[{'id':p['id']+'-A','layout':p['layout'],'direction':'baseline','plan':p}]
        rank, reason = trial_rank(original, p['role'], priority)
        tasks.append({'slide_id':p['id'],'page':p['page'],'role':p['role'],'priority':priority,'rank':rank,'reason':reason,'candidates':candidates,'source_digest':canon(original)})
    for t in sorted(tasks,key=lambda v:(-v['rank'],v['page'])):
        if remaining==0 or limit==1 or t['priority'] in ('routine','locked') or (t['rank']<70 and t['priority']!='critical'):continue
        s=byid[t['slide_id']];p=t['candidates'][0]['plan'];options=[]
        if not s.get('layout'):
            for alt in p['alternatives']:
                try:
                    q=plan({**story,'slides':[{**s,'layout':alt,'mirror':False}]})['slides'][0];q['page']=p['page']
                    if any('budget exceeded' in e for e in q['issues']):continue
                    options.append((alt,'alternate-composition',q))
                except ValueError:continue
        if p['layout'] in ('hero-asymmetric','editorial-split') and not s.get('slot_overrides') and not s.get('reserved_slots'):
            try:
                q=plan({**story,'slides':[{**s,'layout':p['layout'],'mirror':not s.get('mirror',False)}]})['slides'][0];q['page']=p['page'];options.append((p['layout'],'mirror-layout-not-assets',q))
            except ValueError:pass
        # Same-layout different hierarchy is a request for original candidate, not a fake rendered variant.
        options.append((p['layout'],'recompose-focus-within-locked-slots',p))
        for lay,kind,q in options[:min(remaining,limit-1)]:
            t['candidates'].append({'id':t['slide_id']+'-'+chr(65+len(t['candidates'])),'layout':lay,'direction':kind,'plan':q});remaining-=1
    return {'profile':profile,'extra_render_budget':extra,'extra_allocated':extra-remaining,'repair_round_limit':rounds,'tasks':tasks,'limits':'Only candidate briefs; not renders or scores. Keep source, page order and brand contract locked.'}

def native_texts(p):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    deck=Presentation(str(p))
    if len(deck.slides)!=1:raise ValueError('candidate must be one slide')
    # Exact native text contract for newly-authored demos. Inherited/unsupported shapes require a separate manual route.
    texts=[]
    for s in deck.slides[0].shapes:
        if s.shape_type==MSO_SHAPE_TYPE.GROUP or getattr(s,'has_chart',False) or getattr(s,'has_table',False):raise ValueError('group/chart/table: native-text-only gate cannot certify; use manual comparison route')
        if s.has_text_frame and norm(s.text):texts.append(norm(s.text))
    return collections.Counter(texts),[int(deck.slide_width),int(deck.slide_height)]

def assess(root,brief,c):
    err=[];points=0;score=None
    try:
        p=inside(root,c['pptx']);im=inside(root,c['render']);review=c['review']
        if c.get('brief_sha256')!=canon(brief):err.append('brief hash mismatch')
        if review.get('pptx_sha256')!=digest(p) or review.get('render_sha256')!=digest(im):err.append('stale PPTX/render review hash')
        if review.get('reviewer_type') not in ('independent_agent','fresh_eye_same_agent','human'):err.append('reviewer type missing')
        if not review.get('renderer') or review.get('inspected_full_size') is not True:err.append('actual full-size inspection not declared')
        from PIL import Image
        with Image.open(im) as pic:
            pic.verify();size=pic.size
        texts,canvas=native_texts(p)
        if abs(size[0]/size[1]-canvas[0]/canvas[1])>.01 or min(size)<500:err.append('render canvas mismatch/too small')
        if canvas!=brief['canvas_emu']:err.append('slide canvas changed')
        if texts!=collections.Counter(norm(t) for t in brief['locked_texts']):err.append('locked native text changed (including extra/missing text)')
        edges=c.get('edges',[])
        if collections.Counter((e['from'],e['to'],e['meaning']) for e in edges)!=collections.Counter(tuple(e) for e in brief.get('locked_edges',[])):err.append('locked semantic edges changed')
        ar=structural_audit(p,{'edges':edges})
        if ar['errors'] or ar['warnings']:err+=['structure: '+x for x in ar['errors']+ar['warnings']]
        if ar['edges_checked']!=len(edges):err.append('edge count mismatch')
        if not isinstance(review.get('hard_vetoes'),list):err.append('hard veto assessment missing')
        elif review['hard_vetoes']:err+=['veto: '+str(x) for x in review['hard_vetoes']]
        for key in ('facts','rights','brand','editability','visual_integrity'):
            g=review.get('gates',{}).get(key,{})
            if g.get('status')!='pass' or not isinstance(g.get('reason'),str) or not g['reason'].strip():err.append('gate unverified: '+key)
        for k,w in W.items():
            v=review.get('dimensions',{}).get(k,{});s=v.get('score');reason=v.get('reason')
            if type(s) not in (int,float) or not math.isfinite(s) or not 0<=s<=5 or not isinstance(reason,str) or not reason.strip():err.append('dimension unreviewed: '+k);continue
            points+=s*w/5
            if s<4:err.append('dimension below 4/5: '+k)
        score=round(points/sum(W.values())*100,2)
        if score<85:err.append('comparative score below 85')
    except Exception as e:err.append(str(e))
    return {'id':c.get('id'),'score':score,'status':'ELIGIBLE_REVIEW_DECLARED' if not err else 'REJECTED','errors':err,'note':'Checks exact native text, declared topology, artifact hashes, and review completeness; not autonomous aesthetic/rights verification.'}

def select(bundle,root):
    root=Path(root).resolve();brief=bundle['brief'];cs=bundle['candidates'];ids=[c['id'] for c in cs]
    if not cs or len(ids)!=len(set(ids)):raise ValueError('empty or duplicate candidate IDs')
    results=[assess(root,brief,c) for c in cs];eligible=sorted([v for v in results if v['status']=='ELIGIBLE_REVIEW_DECLARED'],key=lambda r:(-r['score'],r['id']))
    # Identical renders cannot represent different visual candidates.
    unique={}
    for c,r in zip(cs,results):
        if r['status']=='ELIGIBLE_REVIEW_DECLARED':unique.setdefault(c['review']['render_sha256'],[]).append(c['id'])
    if any(len(v)>1 for v in unique.values()):return {'status':'DUPLICATE_RENDER','selected':None,'results':results,'duplicate_groups':[v for v in unique.values() if len(v)>1]}
    if not eligible:return {'status':'REPAIR_REQUIRED','selected':None,'results':results}
    if len(eligible)==1:return {'status':'PROVISIONAL_ONLY','selected':eligible[0]['id'],'results':results,'note':'Only one eligible; no comparative quality claim.'}
    gap=eligible[0]['score']-eligible[1]['score'];status='TIE_REVIEW_REQUIRED' if gap<2 else 'SELECTED_FOR_ASSEMBLY'
    return {'status':status,'selected':eligible[0]['id'] if status=='SELECTED_FOR_ASSEMBLY' else None,'leading_candidates':[x['id'] for x in eligible[:2]],'gap':round(gap,2),'results':results,'note':'Per-slide seven observed dimensions, existing weights renormalized; deck rhythm excluded until assembled. Final G0–G4 review still required.'}

def repair_queue(selection,round_no,max_rounds):
    if not 0<=round_no<=max_rounds or max_rounds<1:raise ValueError('invalid repair round')
    if selection['status']=='SELECTED_FOR_ASSEMBLY':return {'status':'ASSEMBLE_AND_REVIEW_FINAL','tasks':[]}
    if round_no>=max_rounds:return {'status':'STOP_DISCLOSE_UNRESOLVED','tasks':[]}
    tasks=[{'candidate':r['id'],'issues':r['errors'],'action':'repair implicated objects only; rebuild, re-render, refresh hashes and review; preserve brief and brand'} for r in selection.get('results',[]) if r['errors']]
    if not tasks:tasks=[{'candidate':None,'issues':[selection['status']],'action':'compare genuine distinct options or obtain documented tie-break; no fabricated score'}]
    return {'status':'REVIEW_AGAIN','next_round':round_no+1,'tasks':tasks}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('plan');a.add_argument('storyboard');a.add_argument('--profile',choices=PROFILES,default='standard');a.add_argument('--extra-budget',type=int);a.add_argument('--out',required=True)
    a=sub.add_parser('select');a.add_argument('bundle');a.add_argument('--out',required=True)
    a=sub.add_parser('repair');a.add_argument('selection');a.add_argument('--round',type=int,default=0);a.add_argument('--max-rounds',type=int,default=2);a.add_argument('--out',required=True)
    a=p.parse_args()
    if a.cmd=='plan':r=schedule(read(a.storyboard),a.profile,a.extra_budget)
    elif a.cmd=='select':r=select(read(a.bundle),Path(a.bundle).resolve().parent)
    else:r=repair_queue(read(a.selection),a.round,a.max_rounds)
    write(a.out,r);print(a.out, r.get('status','planned'))
