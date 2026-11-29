"""Generate nine original synthetic, editable diagram examples. Run from any working directory."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from presentation_seed import blank_layout, new_presentation
from spatial_kit import draw,Kit
from pptx.util import Inches
from pptx.dml.color import RGBColor
P=new_presentation();P.slide_width=Inches(13.3333);P.slide_height=Inches(7.5)
# text is synthetic GEO/business explanation, not a third-party client's actual facts.
EX=[
('stack','01 / 分层支撑','让内容资产成为能力底座','同一中轴，分层而非分量。','适合：方法体系、能力成熟度、价值层级。','阅读：自下而上；椭圆大小不表示数量。',{'layers':['品牌事实与资料','内容资产与知识库','AI 可见度','业务价值']}),
('architecture','02 / 系统架构','数据从基础能力走向业务应用','纵向依赖与横切治理，分开表达。','适合：数据平台、产品能力架构、系统依赖。','阅读：箭头向上表示下层支撑上层，不是运行时调用链。',{'layers':['品牌数据与外部信源','知识解析与治理','内容与监测能力','业务应用与报告'],'constraint':'质量治理'}),
('orbit','03 / 生态平台','以统一平台承载多类业务能力','用中心与外围的关系，表达同级模块。','适合：平台生态、服务矩阵、能力地图。','阅读：外围模块并列，无明确顺序，不加流程箭头。',{'center':'品牌\n增长平台','nodes':['品牌知识','内容创作','站点分发','可见度监测','线索管理','品牌概览']}),
('hourglass','04 / 收敛发散','从分散事实提炼可复用知识','中间的关键产物，是整张图的视觉焦点。','适合：策略提炼、设计转译、信息加工。','阅读：左侧输入，中间提炼，右侧面向场景输出。',{'inputs':['企业资料','产品参数','项目案例','真实问答'],'pivot':'结构化\n知识','outputs':['官网内容','行业指南','客服答案','选型材料']}),
('funnel','05 / 转化漏斗','从被发现到商机沉淀','转化链路用顺序表达，数据另行核验。','适合：获客过程、决策递进、转化阶段。','阅读：从上到下；本图为概念示意，不含转化率。',{'stages':['问题覆盖','品牌提及','有效访问','销售咨询','商机沉淀']}),
('dual_journey','06 / 双旅程','一次成交不是客户旅程的终点','以成交为腰部，连接售前与售后。','适合：B2B 销售、客户成功、续约经营。','阅读：两段旅程均向下；下半部扩展代表价值经营，不代表人数增长。',{'pre':['目标客户','有效线索','商机评估'],'pivot':'成交','post':['使用激活','持续服务','复购 / 转介绍']}),
('dual_loop','07 / 双循环','内容运营与监测复盘相互支撑','两个独立闭环，共享一个数据底座。','适合：双系统协同、复盘机制、生命周期。','阅读：每个环的箭头顺序独立，底座代表共享资源。',{'left':{'center':'内容\n运营','nodes':['选题','创作','发布']},'right':{'center':'监测\n复盘','nodes':['采样','诊断','复盘']},'base':'品牌知识与运营数据'}),
('target_path','08 / 目标牵引','阶段推进指向明确的业务目标','空间上的提升，对应业务上的推进。','适合：项目攻坚、增长路线、阶段性目标。','阅读：先建基础，后完成验证，再扩大规模。',{'stages':['建立监测基线','首批内容上线','同口径复测','优化并扩大覆盖'],'goal':'可持续获客'}),
('stage','09 / 证据舞台','可信的结果需要可核验的支撑','中央结论聚焦，底部证据保持同级。','适合：技术优势、价值宣言、证据分类。','阅读：证据共同支撑结论，不能把圆环读成占比。',{'hero':'可信的\n品牌表达','pillars':['真实资料','权威信源','采样留痕','持续复测']})]
all_edges=[]
for i,(kind,kicker,title,subtitle,use,read,spec) in enumerate(EX,1):
 s=P.slides.add_slide(blank_layout(P));s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string('F8FBFD');
 h=Kit(s,(0,0,13.3333,7.5),prefix=f'header{i}')
 h.shape((0,0,.012,1),'blue');h.text((.055,.048,.70,.036),f'PRESENTATION DIRECTOR  /  结构练习 A    ·    {kicker}',12,True,'blue','left');h.text((.055,.106,.89,.09),title,30,True,'ink','left');h.text((.056,.207,.88,.06),subtitle,16,False,'muted','left');h.shape((.055,.289,.89,.003),'line')
 h.text((.056,.375,.28,.08),'应用规则',17,True,'deep','left');h.text((.056,.46,.25,.18),use,17,False,'ink','left');h.text((.056,.65,.26,.18),read,15,False,'muted','left');h.shape((.326,.35,.002,.50),'line');
 ed=draw(s,kind,(4.65,2.45,8.0,4.34),spec,prefix=f's{i}-{kind}')
 for e in ed:e['slide']=i;all_edges.append(e)
 h.text((.056,.938,.75,.037),'原创示例｜概念图，不含真实业绩或统计比例｜文字与形状可编辑',10,False,'muted','left');h.text((.87,.93,.07,.05),f'{i:02d}',12,True,'blue','right')
out=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parent/'output');out.mkdir(parents=True,exist_ok=True);P.save(out/'B01-editable-diagrams.pptx');(out/'edges.json').write_text(json.dumps({'edges':all_edges},ensure_ascii=False,indent=2),encoding='utf-8');(out/'specs.json').write_text(json.dumps([{'kind':k,'spec':spec} for k,*_,spec in EX],ensure_ascii=False,indent=2),encoding='utf-8');print(f'{len(EX)} examples, {len(all_edges)} directed edges')
