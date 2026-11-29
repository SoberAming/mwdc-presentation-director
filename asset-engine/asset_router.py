#!/usr/bin/env python3
"""Deterministic plan (not executor). Rights/evidence/editability gates precede routing.
Each attempt needs a real artifact, manifest approval and visual review before insertion."""
import argparse, json
from pathlib import Path
ROLES={'evidence','logo','data','semantic_diagram','abstract_hero','concept_illustration','generic_photo','decorative','complex_3d'}
MODES={'native','existing','svg','html','three','imagegen','stock_research'}

def route(req,report):
    role=req.get('role');
    if role not in ROLES:raise ValueError('unsupported asset role')
    caps=report['capabilities']; available=lambda k:caps.get(k,{}).get('state')=='available'
    native=any(available(k) for k in ('host_pptx','python_pptx','pptxgenjs'))
    # Approved existing asset is per-element, not just a folder capability. Actual manifest audit is separate.
    approved=req.get('approved_existing') is True and bool(req.get('existing_asset_id'))
    external_ok=req.get('external_allowed') is True and (req.get('contains_private') is not True or req.get('private_transfer_authorized') is True)
    generation_ok=external_ok and req.get('allow_generated',True) is True
    search_ok=req.get('allow_stock',True) is True and req.get('web_search_allowed') is True and external_ok
    strict=req.get('must_editable',False) is True or role in {'data','semantic_diagram'}
    feasible={'native':native,'existing':approved,'svg':available('svg_source') and (available('svg_raster') or available('html_render') or req.get('host_svg_import') is True),'html':available('html_render'),'three':available('three_render'),'imagegen':available('image_generation') and generation_ok,'stock_research':available('web_search') and search_ok}
    policy_reason={'native':'native PPTX writer not verified','existing':'no approved per-element asset ID','svg':'SVG creation plus verified import/raster path required','html':'offline HTML render not verified','three':'host 3D smoke test not attested','imagegen':'model unavailable/unverified or external generation disallowed','stock_research':'web or search/data-transfer permission unavailable'}
    if role in {'evidence','logo'}:
        order=['existing']; constraint='Only approved authentic asset; cannot synthesize or substitute stock as evidence/official identity.'
    elif strict:
        order=['native']; constraint='Core factual data and semantic diagrams must remain native/editable; no silent flattening.'
    else:
        order={ 'abstract_hero':['existing','imagegen','svg','html','three','stock_research','native'], 'concept_illustration':['existing','imagegen','svg','html','three','stock_research','native'], 'generic_photo':['existing','stock_research','imagegen'], 'decorative':['existing','svg','html','imagegen','three','stock_research','native'], 'complex_3d':['existing','three','svg','html','imagegen','native'] }[role]
        # Explicit request for photograph/documentary authenticity cannot be met by generated scene.
        if req.get('must_be_photographic_record') is True: order=[x for x in order if x in ('existing','stock_research')]
        constraint='Illustration only; validate relevance, legibility, rights and final appearance.'
    preferred=req.get('preferred_backend');
    if preferred is not None and preferred not in MODES:raise ValueError('unknown preferred_backend')
    if preferred in order and role not in {'evidence','logo'} and not strict:order=[preferred]+[x for x in order if x!=preferred]
    failed=set(req.get('failed_backends',[]));candidates=[]
    for b in order:
        allowed=feasible[b] and b not in failed
        candidates.append({'backend':b,'eligible':allowed,'reason':('eligible; subject to output/rights/visual gate' if allowed else 'previous attempt failed' if b in failed else policy_reason[b])})
    winner=next((v['backend'] for v in candidates if v['eligible']),None)
    if winner is None: action='request_authentic_asset_or_mark_missing' if role in {'evidence','logo'} else 'handoff_native_or_disclose_incomplete' if strict else 'omit_or_reframe_without_fabrication'
    elif winner=='stock_research':action='research_then_review_license_before_use'
    elif winner=='existing':action='verify_manifest_and_reuse'
    else:action='produce_candidate_then_review'
    return {'id':req.get('id','asset'),'role':role,'selected':winner,'action':action,'constraint':constraint,'candidates':candidates,'failed_backends':sorted(failed),'needs_manifest':True,'needs_visual_review':True,'warning':'Selection is a plan, not proof a tool ran, an asset exists, or a license is valid. Re-route after actual failure; no more than two candidate iterations by default.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capabilities',type=Path,required=True);p.add_argument('--requests',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=json.loads(a.requests.read_text(encoding='utf8'));r=r if isinstance(r,list) else [r];c=json.loads(a.capabilities.read_text(encoding='utf8'));d={'schema_version':'1.3','plans':[route(x,c) for x in r]};a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8');print(a.out)
