"""Exercise business decisions, compatibility, and downstream dimensions on the shipped planner."""
import importlib.util
from pathlib import Path
from planner import plan

spec = importlib.util.spec_from_file_location('visual_brief', Path(__file__).resolve().parents[1] / 'industry-visual/brief.py')
brief = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brief)

def main():
    profiles = brief.load_profiles()
    records = {}
    for industry, profile in profiles.items():
        scenario = next(iter(profile['directions']))
        direction = brief.build_brief(profiles, industry, scenario, '项目评审', '核对同一材料')
        sample = dict(id='sample', role='evidence', takeaway='同一份材料', visual_available=True)
        def run(**changes):
            return plan({'industry_brief': direction, 'slides': [dict(sample, **changes)]})['slides'][0]
        item = run()
        assert len(set(item['business_composition']['reading_order']) - set(item['slots'])) == 0
        assert item['business_composition']['subject'] and len(item['alternatives']) >= 1
        assert run(role='explanation')['role'] == 'editorial'
        assert run(layout='editorial-split')['layout'] == 'editorial-split'
        assert run(composition_task='data-led',composition_reason='统一核对记录')['layout'] == 'data-led'
        records[industry] = item
    assert len({records[k]['layout'] for k in ['beauty','manufacturing','ecommerce','government']}) == 4
    assert plan({'slides':[sample]})['slides'][0]['layout'] == 'editorial-split'
    assert plan({'industry':'beauty','slides':[dict(sample,visual_available=False)]})['slides'][0]['layout'] in {'editorial-stack','editorial-split'}
    assert plan({'industry':'beauty','slide_size':[8,7],'slides':[sample]})['slides'][0]['layout'] == 'editorial-stack'
    assert plan({'industry':'beauty','slides':[dict(sample,slot_overrides={'text':[.05,.25,.30,.55]})]})['slides'][0]['layout']=='editorial-split'
    print(f'{len(records)} industries checked, matched 4 target evidence layouts; overrides and fallbacks verified.')

if __name__ == '__main__':
    main()
