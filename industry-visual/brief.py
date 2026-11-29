#!/usr/bin/env python3
"""Prepare task-specific visual direction and permission-neutral asset requests."""
import argparse
import json
from pathlib import Path

PROFILES = Path(__file__).with_name('profiles.json')
PAGE_PATTERNS = Path(__file__).with_name('page-patterns.json')
PAGE_ROLES = ('cover', 'explanation', 'evidence')
BACKGROUND_MODES = ('auto', 'solid', 'textured')
# Each pair describes a cover treatment and a quieter explanation-page treatment.
TEXTURED_RECIPES = {
    'beauty': ('satin', 'paper'),
    'technology': ('rim-light', 'ambient'),
    'real-estate': ('plaster', 'paper'),
    'manufacturing': ('rim-light', 'precision'),
    'healthcare': ('paper', 'paper'),
    'food-service': ('satin', 'paper'),
    'government': ('plaster', 'paper'),
    'nonprofit': ('paper', 'paper'),
    'ecommerce': ('rim-light', 'satin'),
    'short-video': ('precision', 'ambient'),
}


def load_profiles():
    return json.loads(PROFILES.read_text(encoding='utf-8'))


def resolve_industry(profiles, query):
    target = query.strip().casefold()
    for key, entry in profiles.items():
        if target in {value.strip().casefold() for value in (key, entry['name'], *entry['aliases'])}:
            return key, entry
    raise ValueError(f'未找到行业 {query}。用 --list 查看可用行业，或按实际任务撰写自定义视觉简报。')


def background_plan(industry, preference):
    if preference not in BACKGROUND_MODES:
        raise ValueError('背景模式必须为 auto、solid 或 textured。')
    result = {role: {'recipe': 'solid'} for role in PAGE_ROLES}
    if preference != 'solid':
        for role, recipe, strength in zip(PAGE_ROLES, TEXTURED_RECIPES[industry], ('moderate', 'subtle')):
            result[role] = {
                'recipe': recipe, 'strength': strength,
                'status': 'candidate' if preference == 'auto' else 'requested',
                'acceptance': '以实际标题、正文、图例和 Logo 的位置划定安静区，检查该区及边缘。按目标尺寸渲染对照纯色方案。',
            }
    result['evidence']['acceptance'] = '证据页先用均匀对比底，保留图表、来源和截图的可读性。'
    return result


def build_brief(profiles, industry, scenario, audience, purpose, brand_reference='', delivery='', background='auto'):
    industry_id, profile = resolve_industry(profiles, industry)
    if scenario not in profile['directions']:
        valid = '、'.join(f"{key}（{value['name']}）" for key, value in profile['directions'].items())
        raise ValueError(f"{profile['name']}可选场景为 {valid}。")
    if not audience.strip() or not purpose.strip():
        raise ValueError('请填写实际受众和演示目的。')
    direction = profile['directions'][scenario]
    page_patterns = json.loads(PAGE_PATTERNS.read_text(encoding='utf-8'))[industry_id]
    scenario_patterns = page_patterns.get('scenarios', {}).get(scenario, {})
    patterns = {role: scenario_patterns.get(role, page_patterns[role]) for role in ('explanation', 'evidence')}
    routes = json.loads(PAGE_PATTERNS.with_name('composition-routes.json').read_text(encoding='utf-8'))
    pair = routes['scenarios'].get(industry_id + '/' + scenario, routes['profiles'][industry_id])
    composition = {}
    for role, task in zip(('explanation', 'evidence'), pair):
        pattern = patterns[role]
        composition[role] = {'task': task, 'subject': pattern['focal_point'],
                             'reading_reason': pattern['reading_order']}
    backgrounds = background_plan(industry_id, background)
    hero_role = direction['hero_role']
    requests = [
        {'id': 'cover-hero', 'role': hero_role, 'external_allowed': False},
        {'id': 'core-explanation', 'role': 'semantic_diagram', 'must_editable': True},
        {'id': 'evidence-page-proof', 'role': 'evidence', 'external_allowed': False},
    ]
    if background != 'solid':
        requests.append({'id': 'optional-texture', 'role': 'decorative', 'external_allowed': False})
    return {
        'schema_version': '1.0',
        'industry': {'id': industry_id, 'name': profile['name']},
        'scenario': {'id': scenario, 'name': direction['name']},
        'audience': audience.strip(),
        'purpose': purpose.strip(),
        'brand_reference': brand_reference.strip(),
        'delivery': delivery.strip(),
        'direction': {k: direction[k] for k in ('hero', 'background', 'composition', 'evidence', 'avoid')},
        'composition_inputs': composition,
        'background_preference': background,
        'background_by_page_role': backgrounds,
        'iconography': {
            'use': '图标可用于动作、对象或状态的识别。一个含义用一个符号。按需选用。',
            'family': '优先用已批准的品牌图标。每套稿固定轮廓或实心体系、线宽、光学校准和强调色规则。',
            'native': '关系、流程、图表和承载定量意义的元素使用原生可编辑图元。',
            'source': '素材保存在项目内。先看已批准的图标和本地原创符号，再按需使用获授权的固定版本矢量图标。',
        },
        'calibration_pages': [
            {'role': PAGE_ROLES[0], 'focus': direction['hero'], 'observe': '画面是否能识别品牌主题，标题区是否清楚？'},
            {'role': PAGE_ROLES[1], 'focus': direction['composition'], 'layout': patterns['explanation'], 'observe': '隐去品牌色、背景和图片后，阅读路径是否依然符合这个行业场景？'},
            {'role': PAGE_ROLES[2], 'focus': direction['evidence'], 'layout': patterns['evidence'], 'observe': '主证据是否一眼可辨，图注和来源是否贴近证据？'},
        ],
        'review': profile['review'],
        'starter_asset_requests': requests,
        'usage_notes': [
            '行业建议是设计起点。先按实际受众、用途、核验过的品牌规范与项目素材补齐具体画面简报。',
            '素材请求是草案。把与页面无关的占位请求移除，根据实际主张与素材调整角色，再交给素材路由器。',
            '指定的商品、项目实拍或已有视频帧走 evidence 路线。明确登记已批准原件及素材 ID，缺失则保留待补项。',
            '业务数据使用实际口径。缺少留存、成交或影响数据时，用明确的待补项表达缺口。',
            '真实项目、商品、人物和数据按证据要求核验。权限、工具能力、素材可用性和成品质量以实际检查为准。',
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list', action='store_true', help='列出行业和场景')
    parser.add_argument('--industry', help='行业名称或 ID')
    parser.add_argument('--scenario', help='实际演示场景 ID')
    parser.add_argument('--audience', default='', help='实际受众')
    parser.add_argument('--purpose', default='', help='听众看完要了解什么或做什么')
    parser.add_argument('--brand-reference', default='', help='批准使用的品牌规范或参考文件')
    parser.add_argument('--delivery', default='', help='投影、发送阅读、具体画布或平台等')
    parser.add_argument('--background', choices=BACKGROUND_MODES, default='auto',
                        help='背景偏好。solid 生成纯色计划，auto/textured 为封面和讲解页提供质感方案。')
    parser.add_argument('--out', type=Path, help='输出视觉简报 JSON')
    parser.add_argument('--asset-requests-out', type=Path, help='另存供人工核对的素材请求草案')
    args = parser.parse_args()
    profiles = load_profiles()
    if args.list:
        for key, entry in profiles.items():
            scenarios = ', '.join(f"{s} ({v['name']})" for s, v in entry['directions'].items())
            print(f"{key} ({entry['name']}): {scenarios}")
        return
    if not (args.industry and args.scenario and args.out):
        parser.error('请提供 --industry、--scenario 和 --out，或使用 --list。')
    if args.asset_requests_out and args.asset_requests_out.resolve() == args.out.resolve():
        parser.error('视觉简报和素材请求需要两个输出文件。')
    try:
        brief = build_brief(profiles, args.industry, args.scenario, args.audience, args.purpose,
                            args.brand_reference, args.delivery, args.background)
    except ValueError as error:
        parser.error(str(error))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if args.asset_requests_out:
        args.asset_requests_out.parent.mkdir(parents=True, exist_ok=True)
        args.asset_requests_out.write_text(
            json.dumps(brief['starter_asset_requests'], ensure_ascii=False, indent=2) + '\n',
            encoding='utf-8',
        )
    print(args.out)


if __name__ == '__main__':
    main()

