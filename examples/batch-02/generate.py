"""9 independent, editable original diagram specimens. Synthetic scenarios; not customer claims."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
from presentation_seed import blank_layout, new_presentation
from business_kit import draw
from spatial_kit import Kit
from pptx.util import Inches
from pptx.dml.color import RGBColor
P=new_presentation();P.slide_width=Inches(13.3333);P.slide_height=Inches(7.5)
EX=[
('roadmap','路线推进','复杂流程要有明确的起点、终点和阅读方向','适用于 6–8 个连续阶段；空间不足时折返，不增加虚假的回路。','合成业务演示',{'stages':['诊断建档','明确目标','梳理资料','规划选题','内容生产','审核发布','复测反馈','阶段复盘'],'caption':'仅表示执行先后，不表示耗时与进度比例。'}),
('tree','树状分解','从企业目标拆解三类核心工作','树形表达父子归属，使用无箭头连接线；不要把同级能力画成流程。','合成业务演示',{'root':'AI 获客增长','branches':[{'title':'品牌建设','items':['品牌事实','知识库','资质案例']},{'title':'内容经营','items':['意图覆盖','内容创作','渠道发布']},{'title':'效果评估','items':['真实采样','信源分析','线索复盘']}]}),
('matrix','多维矩阵','让不同类型的内容策略可横向比较','行列分别表达内容策略和业务阶段；格内短标签避免密集堆字。','合成业务演示',{'rows':['内容目标','核心素材','承接动作'],'cols':['认知探索','厂商评估','决策验证'],'cells':[['理解问题','形成候选','降低顾虑'],['行业知识','选型标准','案例与参数'],['查看指南','获取清单','预约咨询']]}),
('swimlane','角色协作','跨部门交付以阶段与职责为主轴','只有明确的交接动作才画箭头；空白格不意味着该角色无职责。','合成业务演示',{'roles':['策略顾问','内容运营','品牌负责人'],'stages':['诊断','生产','确认','发布'],'actions':[['确定缺口',None,None,None],[None,'内容初稿',None,'正式发布'],[None,None,'事实审核',None]],'edges':[[[0,0],[1,1],'任务交接'],[[1,1],[2,2],'提交审核'],[[2,2],[1,3],'确认发布']]}),
('decision','条件分支','让质检流程拥有明确的通过与返工出口','判断不是并列选项；两个分支要有互斥条件，并区分继续与返回。','合成业务演示',{'input':'待审稿件','question':'审核通过？','yes':'提交发布','no':'修改后复审','yes_label':'通过','no_label':'未通过'}),
('journey','服务蓝图','以客户决策旅程组织内容与承接动作','共享阶段轴将用户需求、触点、内容和交付对应起来，不伪造情绪数据。','合成业务演示',{'stages':['发现','了解','比选','验证','咨询'],'tracks':[{'name':'客户问题','values':['有什么问题','有哪些方案','哪些厂商合适','品牌是否可信','如何开始合作']},{'name':'内容资产','values':['行业科普','方案指南','选型标准','证据案例','服务说明']},{'name':'承接触点','values':['AI 问答','行业信源','官网专题','案例页','咨询表单']}]}),
('mapping','策略映射','将监测问题逐条转化为可验收动作','同一行构成问题—策略—交付物的追溯链，而不是三份独立列表。','合成业务演示',{'headers':['诊断发现','对应策略','交付 / 验收'],'rows':[['品牌事实错述','统一可信资料','品牌事实表'],['采购意图缺失','补充选型内容','选型指南'],['引用证据不足','完善信源布局','来源核验清单']]}),
('exchange','多方流转','区分企业、平台与客户的请求和回传','双向流分开绘制并标注对象；避免一根双头线混淆信息流与交付流。','合成业务演示',{'roles':['品牌方','内容平台','潜在客户'],'forward':['品牌资料','专业内容'],'back':['反馈记录','需求问题']}),
('triad','共同作用','可信品牌表达需要三类要素协同','三元关系只表示共同支撑；没有明确集合交集时不使用重叠面积。','合成业务演示',{'factors':['用户真实需求','品牌事实证据','AI 可读结构'],'center':'可信的\n品牌表达'})]
all_edges=[]
for i,(kind,kicker,title,sub,src,spec) in enumerate(EX,1):
 s=P.slides.add_slide(blank_layout(P));s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string('F8FBFD');h=Kit(s,(0,0,13.3333,7.5),prefix=f'header{i}')
 h.shape((0,0,.012,1),'blue');h.text((.055,.045,.82,.046),f'PRESENTATION DIRECTOR / 结构练习 B     {i:02d}  ·  {kicker}',12,True,'blue','left');h.text((.055,.105,.90,.10),title,30,True,'ink','left');h.text((.056,.218,.89,.055),sub,15,False,'muted','left');h.shape((.055,.296,.89,.003),'line')
 for e in draw(s,kind,(.77,2.43,11.8,4.35),spec,prefix=f's{i}-{kind}'):e['slide']=i;all_edges.append(e)
 h.text((.055,.942,.84,.035),f'原创结构练习 · {src}',10,False,'muted','left');h.text((.90,.937,.044,.045),f'{i:02d}',12,True,'blue','right')
out=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parent/'output');out.mkdir(parents=True,exist_ok=True);P.save(out/'B02-editable-diagrams.pptx');(out/'edges.json').write_text(json.dumps({'edges':all_edges},ensure_ascii=False,indent=2),encoding='utf-8');(out/'specs.json').write_text(json.dumps([{'kind':k,'spec':s} for k,*_,s in EX],ensure_ascii=False,indent=2),encoding='utf-8');print(f'{len(EX)} examples, {len(all_edges)} directed edges')
