# V1.5 · 整页构图与视觉叙事引擎

### V1.9 P0 · 行业简报落到内页

将 brief.py 的完整结果放在故事板或单页的 `industry_brief`。讲解页使用 `editorial` 或 `explanation`，证据页使用 `evidence`。规划结果的 `slots` 是以英寸为单位的实际版心，`business_composition` 给出阅读顺序、首要观察对象和选用理由。制作端需采用这些位置，先完成真实内页打样。缺图时显式传 `visual_available: false`，需要整体实物图的构图会退回通用候选。

仅提供 `industry` 英文 ID 也会采用该行业的缺省讲解与证据路线。单页遇到跨行业共同任务时，用 `composition_task` 和 `composition_reason` 指定真实的阅读任务，例如先按行查数再回看原件时可选 `data-led`。任务及槽位见 `../industry-visual/composition-routes.json`；它们是候选，明示的原版式、母版约束和人工复核优先。狭窄画幅会沿用原有纵向方案；应在目标设备复核兼容性。

**定位：** V1.4 决定字体、色彩、Logo 和素材；V1.5 决定这些元素如何共同表达一条消息，以及连续页面如何形成节奏。使用原有视觉关系库、色彩和素材路由，不重复制定标准。版式是候选骨架，不是必须遵循的样式。策划与构图先于批量生成。

分镜可用逐页字段 `reading_focus` 传入具体观察对象、观众任务及四项视觉决定。构图结果交给本次 PPT 的制作端，用渲染来检验各页最先被看见的内容。字段与实用示例见[按阅读焦点设计](../references/reading-focus.md)。

## 1. 从内容到空间的决策链

1. 识别受众、场景（大屏/会议/手持阅读）、单页核心结论、证据来源及是否锁定顺序。按[原创关系图谱](../references/visual-atlas/README.md)选择因果、层级、比较或时间等关系。
2. 为每页标注职责（cover/statement/section/diagram/architecture/compare/evidence/data/editorial/roadmap/summary/closing）、信息密度、真实素材及已证实数据。记录 `source_refs`；不可用占位符代替真实证据。角色不同但不强制每页不同；同类财报页可以有意保持一致。
3. 为每页比较至少两种可行构图（如果确实存在）。先选主要焦点，再组织阅读顺序和视觉重心，最后分配空间。大面积、色彩、对比、位置和留白会影响视觉显著性；确保它们共同指向核心结论，不用所有元素竞争焦点。
4. 利用 `planner.py` 输出候选槽位、版式原因、备选结构、字量风险及连续密集页面提示。它不会改写正文、重新排序或自动插页。密度是初筛，不是字体测量；超预算先精炼或换版式，锁定内容则保留文字并协商拆页。
5. 先校准封面、复杂正文、真实证据页，再扩展整个课件。保留母版允许的字体/色彩、页码和 Logo。把实际 logo 保护区/母版区域纳入保留槽，调整正文区域；若冲突则改布局，不能擅自移动或改造品牌标识。
6. 构建时每个原生顶层对象注册唯一名称、所属页面、槽位和用途（`composition-manifest.json`）。有意义的图形和数据维持 native 默认；独立图像资产走 V1.3 路由与授权门禁。
7. 实际导出后执行 composition audit、原有 arrow/brand/contrast/license QA、逐页渲染审稿，再做整套节奏复核。评分沿用原八维规则，不新增一个相互竞争的分数。

## 2. 13 种候选构图

| 候选 | 主要职责 | 不适用 |
|---|---|---|
| hero-asymmetric | 独立视觉主体+标题安全区 | 没有适合的主视觉、狭窄画幅 |
| hero-centered | 对称品牌主张、无图封面/收尾 | 复杂文字或强信息架构 |
| typographic-statement | 一句洞察/结尾 | 多个并列关键观点 |
| section-number | 章节切换、呼吸页 | 不应切断紧密分析链 |
| editorial-split | 图文叙述、截图证据 | 图需要全宽可读、窄画幅 |
| editorial-stack | 图在上文在下 | 证据细节在缩小后不可读 |
| diagram-stage | 一张逻辑主图+结论 | 节点太多、标注必须更大 |
| diagram-full | 分层、复杂关系图 | 简单观点不必填满空间 |
| balanced-compare | 同口径左右对比 | 不是同一维度的指标 |
| stacked-compare | 窄画幅上下对照 | 同一时间轴需要横向对齐 |
| metric-led | 已验证的数字+证据 | 无数据、混用不同分母 |
| timeline-spine | 有明确顺序的执行/时间轴 | 无顺序的并列能力；无真实日期时不标注日期刻度 |
| editorial-summary | 结论+下一步行动 | 新增未经证实的论据 |

## 3. 主视觉构图与视觉隐喻

- 视觉隐喻必须能用一句话解释内容：轨道=围绕中心的关系（不默认有流向）；层叠=信息或能力层级（不代表权重）；桥梁=连接两端（不默认转化成功）；漏斗=真正阶段性筛选（不虚构数字）；放大镜=诊断/证据（不生成假数据）。不能为了画面酷而改变关系。
- 焦点、视线引导、平衡、留白、比例是组合决策，不设无条件黄金比例、三分法或深浅页比例。主次可由位置、大小、色彩与负空间共同形成。只在主体清晰且不影响投屏时采用高饱和撞色、强透视、光影；密集结构优先留白、标签和精确连接。
- 图片在构图前定义使用角色、输出比例、焦点坐标和不可裁切区域；不默认居中裁切。用 `image_fit.py` 得到保留比例的 contain 或经授权 cover crop。Logo/证据截图/数据图禁止裁切，除非由更高优先级专项规范及用户明确许可并保留完整证据；通用 fitter 保守地拒绝 cover。受保护主体装不进裁切窗口则改版或 contain，不拉伸。焦点/保护框由 Agent 根据实际图像确认，不是自动视觉识别。
- 背景与前景分层，标题、数据和关键标签保留原生可编辑对象。背景图需要干净文字安全区；不要用纹理覆盖文字，不能用图像化标题代替正文。

## 4. 全套叙事节奏

| 场景 | 推荐组织逻辑（可调整） |
|---|---|
| 品牌宣介/产品发布 | 主张 → 市场或客户问题 → 核心洞察 → 方法/产品 → 真实证据 → 价值/行动 |
| 咨询/决策汇报 | 先结论 → 依据与选项 → 取舍/风险 → 推荐 → 行动与责任 |
| 企业培训 | 核心概念 → 示例 → 关系拆解 → 演示/练习 → 复盘与行动 |
| 技术方案 | 目标约束 → 逻辑架构 → 核心链路 → 边界/治理 → 验证及交付 |

节奏不是固定页数公式；由叙事与受众决定。章节页只出现在真正转折处，信息密集后可以使用短结论页或证据大图。保留一组重复对比页时，用相同网格和尺度便于比较。每页关注：视觉焦点、阅读入口、语义方向、阅读终点、与前后页的联系。全套关注：设计语言、信息密度变化、视线节奏与章节呼应。连续三页相同版式及四页持续分析密度只触发建议，不自动拆页/否决。不同内容不应因为版式库而同质化；同一内容也不应因为样式差异被错误暗示成不同权重。

## 5. 运行说明

```bash
python composition-engine/planner.py examples/v15/storyboard.json --out work/composition-plan.json
python composition-engine/image_fit.py work/image-request.json --out work/image-fit.json
python examples/v15/generate.py work/v15-demo
python composition-engine/audit.py work/v15-demo/composition-narrative-demo.pptx --plan work/v15-demo/composition-plan.json --manifest work/v15-demo/composition-manifest.json --out work/layout-qa.json
python scripts/selftest_composition.py
```

`planner.py`、`image_fit.py` 使用 Python 标准库；导出审计需要已安装的 the native presentation writer，示例还使用 the local image library、the local vector rasterizer、the local font inspector 和已安装合法字体。没有可执行环境则根据同一结构手工规划和审查，不虚构运行结果。13 个候选都以横向 1:1–2.4:1 画幅几何定义，窄画幅禁用不合适的分栏；实际字体、图形和母版适配必须重新测量，不能认为支持任意画幅。

输入页面字段见 `examples/v15/storyboard.json`。可选 `layout` 强制选择相容候选，`mirror` 只对两种非对称布局生效（不镜像 Logo/箭头/照片），`allowed_themes` 限制明暗页，`slot_overrides` 与 `reserved_slots` 都是 `[x,y,w,h]` 归一化分数，需互不重叠。比如 `slot_overrides:{"header":[0.055,0.05,0.66,0.14]},reserved_slots:{"logo_clearance":[0.75,0.05,0.195,0.14]}`；此处是预留区，仍需 V1.4 Logo planner 按实际资产检查。版式结果单位为英寸；既有真实品牌规则优先。

图像请求例：`{"source_pixels":[2400,1600],"target_box":[7,1,5.5,5.5],"role":"illustration","mode":"cover","crop_authorized":true,"focal_point":[0.65,0.5],"protected_box":[0.45,0.2,0.35,0.6]}`。输出 `box_in` + 0–1 比例的 `crop`，应用时用原有图片对象，并核验源图/授权。若 contain 留白过多，应调整版式而非拉伸。

**审计边界：** `audit.py` 只检查顶层对象名称、实际文件坐标、槽位、未登记对象、必要文本是否存在、文本框几何交叠、全屏背景必须在底层，以及焦点槽是否有内容；不检查实际字形墨迹、文本溢出、组合内部、图表内部、语义、母版冲突、实际遮挡或美观。文本重叠只允许逐对注明理由并视觉复核。不能将 `PASS_GEOMETRY_ONLY` 当成审美通过。真实投屏与 Windows PowerPoint 仍需测试。
