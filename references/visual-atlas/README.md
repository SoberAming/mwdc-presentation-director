# 原创关系图谱

公共目录包含 25 个自拟结构案例、22 个关系族以及两组可复用的原生组件。案例的名称、节点、示意数据和构图说明在本项目内编写。每项都可以和读者当前需要判断的关系对照。颜色、字号、尺寸、节点数量和方向根据实际材料定。

## 从读者问题选关系

1. 摘出这页需要回答的问题，明确节点是谁、边传什么、读者从哪里开始。如果只是同级归属，保留无向关系。
2. 查 `family-registry.json` 的族号和规则，再查 `original-catalog.json` 的案例。检索可以返回命中词、结构建议和核对项。关键词只用于本地匹配。
3. 检查候选的节点角色、边方向和条件。案例可以启发构图；正式图的关系以当前任务的原材料为依据。多个关系混在一页时，确定主问题后用概览加局部页表达。
4. 用 `diagram-plan.json` 记录选定关系与真实对象名称。关系模型不同或检索无结果时，按当前材料用原生对象重画，并写明理由。

```sh
python scripts/find_model.py --query "跨部门 交接" --grouped --explain
python scripts/find_model.py --query "收敛 发散" --batch foundations
python scripts/find_model.py --family F15 --batch workflows --grouped
python scripts/find_model.py --relation relation.json --explain
```

| 读者要看懂的问题 | 关系 | 原创案例 |
|---|---|---|
| 各组依靠哪一层的产物 | F01 层级支撑、F11 系统架构 | SYN-F01 山地观测站、SYN-F11 展馆设备台账 |
| 谁共同使用同一项服务 | F02 中心连接 | SYN-F02 社区工具间的借用单 |
| 几项条件怎样共同形成结论 | F03 双目标、F05 证据、F21 共同作用 | SYN-F03 自习分区、SYN-F05 排练室、SYN-F21 焊台预约 |
| 哪些对象并列、归谁管、规则影响哪些环节 | F04 职责、F06 横切治理、F14 树 | SYN-F04 旧书修护、SYN-F06 权限标准、SYN-F14 展柜维护 |
| 下一步是什么，什么条件会回到上一步 | F07 回流、F13 时序、F17 分支 | SYN-F07-SINGLE 苗箱复测、SYN-F13 周检、SYN-F17 停电分流 |
| 哪些先汇入中间产物，之后向哪里展开 | F08 漏斗、F09 枢纽 | SYN-F08 排练室预约、SYN-F09 设施事件记录 |
| 行列不同会导致什么结果 | F15 二维矩阵 | SYN-F15 出借防护 |
| 谁在什么时候交接，访客在各阶段经历什么 | F16 泳道、F18 服务蓝图 | SYN-F16 展品借出、SYN-F18 夜间阅览 |
| 如何对应旧分类、新类别、诊断与验收 | F10 跨框架映射、F19 诊断策略 | SYN-F10 零件标签、SYN-F19 馆藏差错 |
| 哪些前置工作让目标可达 | F12 目标推进 | SYN-F12 路灯试点 |
| 设备之间传递了什么，数据如何比较 | F20 载荷流、F22 量化数据 | SYN-F20 自行车照明、SYN-F22 馆藏处理量 |

## 原生制图

`scripts/spatial_kit.py` 提供层级、架构、中心节点、收敛发散、漏斗、双旅程、双循环、目标路径和证据舞台。调用 `draw(slide, kind, (x, y, w, h), spec, theme=None, prefix='unique')`。尺寸为英寸，`prefix` 在页内唯一，图框偏窄时优先减少节点或拆页。函数返回定向边列表。给每条边加上从 1 开始的 `slide` 后写入 `edges.json`。

| kind | spec 字段 | 适用节点与审查点 |
|---|---|---|
| stack | layers, caption? | 2–5 层，按自下至上填写 |
| architecture | layers, constraint?, caption? | 2–4 层，横切约束单独标注 |
| orbit | center, nodes, cycle?, caption? | 2–8 个外围节点，有序循环至少 3 个 |
| hourglass | inputs, outputs, pivot, left_title?, right_title? | 两侧各 2–5 项，说明枢纽作用 |
| funnel | stages, caption? | 2–6 个定性阶段，有实际比例时绘制数据图 |
| dual_journey | pre, post, pivot | 两段各 2–4 项，分别标对读取方向 |
| dual_loop | left:{center,nodes}, right:{center,nodes}, base? | 两环各 3–5 项，两个闭环各自返回起点 |
| target_path | stages, goal, caption? | 2–5 个前置工作和一个目标 |
| stage | hero, pillars, caption? | 2–4 组同级证据，以结论为首视对象 |

业务结构的参数和绘制核对项见[原生业务图组件](business-diagrams.md)。两个示例入口 `examples/batch-01/generate.py` 与 `examples/batch-02/generate.py` 可直接生成可编辑对象并写出连线清单。改尺寸、字体或节点标签后，用目标应用实机看一次。

## 维护案例

先固定每个案例要表达的关系和自己编写的设定，再确定结构、起止节点和录入字段。检查现有族是否已覆盖该拓扑。以参与角色、边的语义和度量变化判断是否需要新增族，配色和装饰变化作为显示参数。为新增案例留生成依据和验证状态。旧项目需要核查历史编号时，可使用 `scripts/diagram_plan_audit.py --atlas-dir` 读取项目自己保留的目录。新图可迁移到同族的当前示例，按需记录按原材料重画的理由。
