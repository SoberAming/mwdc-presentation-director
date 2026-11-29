from pathlib import Path

import json, importlib.util, subprocess, sys, tempfile
root=Path(__file__).resolve().parents[1]
def load(name, file):
 spec=importlib.util.spec_from_file_location(name,root/file)
 mod=importlib.util.module_from_spec(spec)
 spec.loader.exec_module(mod)
 return mod
brief=load('industry_brief','industry-visual/brief.py')
backgrounds=load('industry_backgrounds','renderers/background_svg.py')
router=load('asset_router','asset-engine/asset_router.py')
profiles=brief.load_profiles()
assert set(profiles)=={'beauty','technology','real-estate','manufacturing','healthcare','food-service','government','nonprofit','ecommerce','short-video'}
capabilities={'capabilities':dict.fromkeys(('image_generation','web_search','host_pptx','svg_source','svg_raster'),{'state':'available'})}
alias_origins={}
signatures=[]
for key,profile in profiles.items():
 assert len(profile['directions'])>=2 and len(profile['review'])>=2
 for alias in [key,profile['name'],*profile['aliases']]:
  norm=alias.strip().casefold()
  assert alias_origins.setdefault(norm,key)==key,(key,alias)
 for scenario,direction in profile['directions'].items():
  b=brief.build_brief(profiles,profile['name'],scenario,'实际受众','确认方案')
  solid=brief.build_brief(profiles,profile['name'],scenario,'实际受众','确认方案',background='solid')
  textured=brief.build_brief(profiles,profile['name'],scenario,'实际受众','确认方案',background='textured')
  assert all(x['recipe']=='solid' for x in solid['background_by_page_role'].values())
  assert all(x['id']!='optional-texture' for x in solid['starter_asset_requests'])
  assert textured['background_by_page_role']['explanation']['recipe']!='solid'
  assert textured['background_by_page_role']['evidence']['recipe']=='solid'
  assert all(page['recipe'] in backgrounds.RECIPES for page in textured['background_by_page_role'].values())
  assert textured['background_by_page_role']['cover']['strength']=='moderate'
  assert textured['background_by_page_role']['explanation']['strength']=='subtle'
  assert b['industry']['id']==key and b['scenario']['id']==scenario
  signature=tuple(b['direction'].values());assert all(t.strip() for t in signature)
  signatures.append(signature)
  assert {p['role'] for p in b['calibration_pages']}=={'cover','explanation','evidence'}
  assert all(set(p['layout'])=={'structure','focal_point','reading_order','spacing','avoid'} for p in b['calibration_pages'][1:])
  plans=[router.route(r,capabilities) for r in b['starter_asset_requests']]
  assert plans[1]['selected']=='native' and plans[2]['selected'] is None
  assert all(s['selected'] not in ('imagegen','stock_research') for s in plans)
assert len(set(signatures))==len(signatures)==21
ecom=brief.build_brief(profiles,'电商','campaign','品类团队','确认新品主视觉')
video=brief.build_brief(profiles,'短视频','storyboard','摄制团队','确认竖屏镜头及字幕','已批准片段','16:9 PPT 内嵌原片 9:16')
assert ecom['direction']['hero']!=video['direction']['hero']
assert ecom['background_by_page_role']['cover']['recipe']!=ecom['background_by_page_role']['explanation']['recipe']
assert ecom['background_by_page_role']['cover']['recipe']!=video['background_by_page_role']['cover']['recipe']
sku=ecom['starter_asset_requests'][0]
assert sku['role']=='evidence' and router.route(sku,capabilities)['selected'] is None
sku.update(approved_existing=True,existing_asset_id='sample-approved-original')
assert router.route(sku,capabilities)['selected']=='existing'
try: brief.build_brief(profiles,'短视频','default','摄制团队','确认竖屏')
except ValueError as e: assert 'storyboard' in str(e)
else: raise AssertionError('Unknown scenario accepted')
with tempfile.TemporaryDirectory() as temp:
 d=Path(temp)
 out=d/'brief.json';requests=d/'requests.json'
 subprocess.run([sys.executable, '-X','utf8',str(root/'industry-visual/brief.py'),'--industry','电商','--scenario','campaign','--audience','运营团队','--purpose','确认首页','--out',str(out),'--asset-requests-out',str(requests)],check=True)
 result=json.loads(out.read_text('utf-8'))
 assert json.loads(requests.read_text('utf-8'))==result['starter_asset_requests']
print('Validated all 21 industry directions, 3 calibration roles, output formats and asset authorization boundaries.')

