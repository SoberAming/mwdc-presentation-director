"""Select observed reading patterns by audience task and available project evidence."""
import json
from functools import lru_cache
from pathlib import Path


LIBRARY = Path(__file__).resolve().parents[1] / 'references/brand-visual-learning/library.json'


@lru_cache(maxsize=1)
def cases():
    records = json.loads(LIBRARY.read_text('utf-8'))['cases']
    return [case for case in records if 'study' in case]


def select(page, brief, style):
    if style.get('frame_locked') or brief.get('reference_guidance') == 'off':
        return None
    focus = str(page.get('reading_task', '')).casefold()
    heading = ' '.join((page['title'], page.get('lead', ''))).casefold()
    detail = ' '.join(i['title']+' '+i['body'] for i in page['items']).casefold()
    request = str(brief.get('request', '')).casefold()
    fig = page.get('figure') or {}
    has_photo = bool(fig.get('src'))
    available = {'detail':has_photo, 'callout':has_photo,
                 'compare':has_photo and len(fig.get('regions') or []) == 2,
                 'record':style['composition']=='ledger', 'exception':style['composition'] in ('ledger','bars'),
                 'pause':style['composition']=='cover'}
    return rank((focus, heading, detail, request), available)


TASK_TERMS = {
    'callout': ('定位', '标出', '标注', '指出', '找到位置', 'locate', 'point to', 'identify the location'),
    'detail': ('放大', '近看', '特写', 'inspect closely', 'magnify', 'close-up'),
    'compare': ('对照', '比较', '对比', 'same scale', 'compare'),
    'exception': ('异常', '例外', '未达标', '偏离', 'outlier', 'exception'),
    'record': ('核对条款', '逐条核对', '交接说明', 'check each', 'verify each'),
}


def rank(fields, available, *, task_match=True):
    ranked = []
    for case in cases():
        study = case['study']
        if not available.get(study['operation']):
            continue
        terms = study['terms']
        scores = [sum(term.casefold() in field for term in terms) for field in fields]
        # Require local evidence. A deck-wide theme alone cannot select every page.
        operation = study['operation']
        task = task_match and any(term in fields[0] for term in TASK_TERMS.get(operation, ()))
        if not any(scores[:3]) and not task:
            continue
        score=sum(a*b for a,b in zip(scores,(7,4,2,1))) + (9 if task else 0)
        ranked.append((score,case['id'],case))
    if not ranked:
        return None
    case=max(ranked,key=lambda row:(row[0],row[1]))[2]
    study=case['study']
    return {'case':case['id'],'pair':study['pair'],'preview':study['preview'],
            'first':study['first'],'transfer':study['retain'],'adapt':study['vary'],
            'operation':study['operation']}


def prepare(brief, spec, enabled):
    if not enabled or not brief.get('request') or brief.get('reference_guidance')=='off':
        return {}
    picks={}
    for page in brief['pages']:
        if '_case' in page: raise ValueError('_case is a reserved computed field')
        style=spec['roles'][page['role']]
        pick=select(page,brief,style)
        if pick:
            page['_case']=pick
            picks[str(page['number'])]=pick
    return picks


def emphasis(page,style):
    if style['composition']!='ledger' or (page.get('_case') or {}).get('operation') not in ('exception','record'):
        return set()
    ids={item['id'] for item in page['items']}
    selected=page.get('emphasize_items',[])
    if not isinstance(selected,list) or any(not isinstance(k,str) or k not in ids for k in selected):
        raise ValueError('ledger emphasize_items must refer to existing item IDs')
    return set(selected)

