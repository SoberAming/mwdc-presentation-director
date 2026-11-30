# PPT视觉总监

简体中文 · [English](README.en.md)

一套用于制作、改版和审阅可编辑 PowerPoint 的 Agent Skill。它从观众需要理解、比较或决定的事出发，把原始材料转成逐页分镜、版式和成稿验收。适用于企业介绍、商务提案、教学课件、发布会及现有演示稿。

## V2.3.0-rc.5 完整候选版

- **修复普通提示词下的自动锁版。** 新稿遇到无来源的版面锁定时会释放它，让普通内页继续参与构图和参考案例选型。用户指定的布局、现有母版或品牌规范仍可锁定，构建记录保存约束来源及原因。
- **恢复按页选择背景。** `background` 用来提供基色。开放内页整批使用无理由的纯底时，构建器恢复自动选择，可按主题和文字位置生成局部柔光。密表、照片证据和有明确理由的页面可以保留纯底。自动分配的字色会同时检查基色与柔光端点。[新稿设计与成稿验证](references/candidate-delivery.md#背景配色和字形)

### 陶器修补夜场 · PowerPoint 实机前后对照

![陶器修补夜场的两个六页稿。图中比较照片叠字、收件条件、接缝细节和加场门槛。](docs/media/pottery-powerpoint-key-pages.jpg)

用同一份虚构简报、原图和普通提示词，在两次 Codex 新会话中分别生成 RC4 与 RC5。RC4 给六页都写了锁定和纯底。RC5 的五张内页保持开放，第 2 页收件条件和第 6 页加场门槛用柔光，第 3–5 页的照片证据和两张表格用纯底。两套稿均由 Microsoft PowerPoint 16.0 导出，并复核了修改标题、渐变和原生表格后保存重开的结果。

[发布说明](https://github.com/SoberAming/presentation-director/releases/tag/v2.3.0-rc.5) · [下载完整版](https://github.com/SoberAming/presentation-director/releases/download/v2.3.0-rc.5/mwdc-presentation-director-v2.3.0-rc.5-full.zip) · [六页实机对照](https://github.com/SoberAming/presentation-director/releases/download/v2.3.0-rc.5/pottery-powerpoint-before-after.jpg) · [RC4 可编辑 PPTX](https://github.com/SoberAming/presentation-director/releases/download/v2.3.0-rc.5/pottery-before.pptx) · [RC5 可编辑 PPTX](https://github.com/SoberAming/presentation-director/releases/download/v2.3.0-rc.5/pottery-after.pptx)

## V2.3.0-rc.4 完整候选版

1. **先排字，再裁图。** 用真实标题确定断行和文字区，再按实际图框定位并保护照片主体。
2. **让渐变在主体前消退。** 构建器根据裁切画面和文字颜色选择遮罩方向、颜色和强度。网页试排与可编辑 PPTX 使用同一设置。照片、渐变和文字在 PowerPoint 里各自可调。
3. **让字形和颜色服务阅读顺序。** 标题、抬头、说明、数字和图注按各自用途选字。样稿用思源宋体承载主句、无衬线体承载短标签和说明，以暖白保持文字清晰，用少量暖棕标示抬头与引导线。[照片与文字在同一画面](references/photo-and-type-composition.md)

### 湿地步道 · PowerPoint 实机对照

![同一张湿地步道照片与同一组标题的 PowerPoint 实机前后对照。渐变版压暗文字背后的天空，右侧栈道和灯光保留。](docs/media/wetland-powerpoint-before-after.jpg)

两版使用相同的照片、文案、字体和位置。第 1 页加入渐变，第 2、3 页的实机页图一致。在 Microsoft PowerPoint 16.0 中修改标题和渐变透明度后，已保存并重新打开核对。对比图来自 PowerPoint 实机导出。

[发布说明](https://github.com/SoberAming/presentation-director/releases/tag/v2.3.0-rc.4) · [下载完整版](https://github.com/SoberAming/presentation-director/releases/download/v2.3.0-rc.4/mwdc-presentation-director-v2.3.0-rc.4-full.zip) · [无遮罩版 PPTX](https://github.com/SoberAming/presentation-director/releases/download/v2.3.0-rc.4/wetland-before.pptx) · [渐变版 PPTX](https://github.com/SoberAming/presentation-director/releases/download/v2.3.0-rc.4/wetland-after.pptx)

## 一张内页怎样决定画什么

RC3 将网页试排、PowerPoint 背景、角色色、字体和实际交付文件连在同一条生成路径上。可用最终 PPTX 的收据复核拷贝或改名后的文件，并按真实业务要求检查整套稿。[可编辑成稿与视觉规格](references/candidate-delivery.md)

同一份仓储复盘里，验收员要认出破损，主管要核对数字，班组长要判断哪一步返工。三种任务各有合适的画法，也决定了接手者在 PowerPoint 里可以改什么。

![根据观众要判断的事选择可编辑对象。损伤位置用原图对照，损伤率用可改数的图表，返工责任用绑定节点的回线。](docs/media/reading-task-zh.png)

这套稿的照片页试过把箱壁破口放大，但那样容易忽略同样要检查的箱角压折。最后两图等宽并排，让两处损伤落在同一视线上。[照片试排与可编辑对象指南](references/editable-artboards.md)

## 一条设计规则怎样留下来

V2.1.4 开始用相同材料试两种方向，并留一张普通内页检验整套风格。V2.2.0 用 13 组相邻内页解释何时放大、何时并排。到 V2.3.0-rc.1，选中的浏览器构图可以直接生成可编辑的 PowerPoint 对象。[版本记录](docs/usage.zh-CN.md) · [相邻内页对照](references/brand-visual-learning/tradeoffs.md)

![用同一材料试排两种阅读顺序，选定规则后应用到另一张内页。在 PowerPoint 改稿并重开，清楚就保留规则和样例，发现问题就定位对象并修订。](docs/media/design-check-zh.png)

七列经营表就走过这条回路。初稿加一行后，新增记录与表下合计叠在一起。修正列宽并留出增行空间后，再次加行、保存、重开，表底与合计文字之间仍有约 36 磅。这个结果给下一份需要追加记录的表提供了验收办法。[本版实测记录](https://github.com/SoberAming/presentation-director/releases/tag/v2.3.0-rc.1)

## V2.3.0-rc.2 完整候选版

可编辑试排会先按实有图片、表格和文字筛选参考案例，再按观众任务排名。收据列出所用参考页、规则和对象变化。浏览器试排和原生 PPTX 回读会拦截前景叠字，支持按具体对象对声明有意叠印。[构图选型、叠层与回读](references/editable-artboards.md)

## V2.3.0-rc.1 完整候选版

[GitHub 预发布与实测说明](https://github.com/SoberAming/presentation-director/releases/tag/v2.3.0-rc.1)

在同一份稿里按页选择浏览器试排或原生构建。用相同文案和图片比较两种阅读顺序，选中的文本、裁切、图形、表格、图表和连接线进入可编辑的 PowerPoint。新增运行入口、可直接复现的小样和验收方法见[普通内页试排指南](references/editable-artboards.md)。

## V2.2.0 已发布基线

默认构建会参考 13 组原创相邻内页，根据观众在本页要完成的判断安排图文。要辨认细节，就在原图定位并放大同一处。要判断差异，就让同一原图的两个裁切保持相同尺度。要找待处理项，就突出对应记录，并把原因留在同行。查看[三组 PowerPoint 内页对照](references/brand-visual-learning/tradeoffs.md)和[案例调用方法](references/brand-visual-learning/case-use.md)。

五页前后稿已用 Microsoft PowerPoint 导出，抽查的文字与图片修改在重新打开后保留。WorkBuddy V2.2.0 的新会话自动调用仍待登录后复验。

## V2.1.9-rc.2 候选版

默认构建器读取现场演讲或会后阅读要求，安排可裁切主图、可选页框、标题和比较页的强调面积。支持按成稿依赖定位局部修改影响的页面。[操作与验收](references/viewing-layout.md)

## V2.1.9-rc.1 候选版

整份改稿可按[逐页诊断与关键段](references/revision-decisions.md)冻结范围和试排预算。记录页按内容量确定行高，条形比较可按对象强调。用[参考稿拆解](references/reference-reconstruction.md)测量字体、颜色和边距，再在新内容上验证。

## 能做什么

- 从文档、提纲或原有 PPTX 整理内容，把阅读焦点与视觉层级落实到每一页。
- 根据关系选择流程、对照、矩阵或网络等图解。需要后续修改的文字、节点、连线和表格优先使用原生对象。
- 结合场景安排配色、背景、图片、图注和留白。正式品牌项目可沿用已批准的字体、母版与颜色。
- 对新稿和旧稿做结构与成稿复核。检查放映中的文字、裁切、表格、箭头、图片边界及跨页节奏。

## V2.1.8 默认视觉选型与实图复核

新建可编辑 PPTX 时，构建入口默认启用自动背景。普通内页可根据项目色和页面任务在本地生成柔光或纹理，材质生成失败时写入原生渐变，并在收据中记录。静底、品牌锁定和已指定的图片按规格保留。成稿回读核对实际背景类型和媒体。[查看自动构建与回读](references/visual-spec-build.md#自动背景和兜底)

同一入口按实际文案选择标题、节点和正文的中西文字族，保留获准字族与回退记录。交付前从最终文件导出普通内页，复核首读对象、底材与字体层次。审阅记录绑定实际页图和 PPTX 文件。[查看字体应用与实图核对](references/visual-spec-build.md#角色字体进入成稿)

## V2.1.7 自有母版与原创示例

新建演示稿可从项目自建的 PowerPoint 母版开始。关系图谱以自拟场景覆盖 22 类关系，示例提供可编辑的节点、连线和图表。用项目自己的内容替换示例时，按信息关系和阅读焦点重新确定布局。

构建器分别读取已核准内容与项目视觉规格，支持本地生成材质与柔光底图、按焦点裁切项目原图，以及写入原生几何元素。用中心分支表示多方关联，用二维矩阵表示两个条件的交叉。构建结果可逐页回读实际图片、原生形状、节点绑定和矩阵轴。

在宿主探测可用的构建环境后，先用普通内页验证已声明的视觉对象，再批量生成。材质底图可在本地生成。摄影和叙事图片由项目素材或宿主实际可用的生图工具提供。WorkBuddy 新会话的自动选路需要在相应环境复验。[构建、回读与实机复验](references/visual-spec-build.md)

## V2.1.4 视觉试排与普通内页复验

确定整套视觉方向时，用同一份文案、数据和配图试排封面、核心讲解页和证据页。把选定的版心、字体、背景、强调色用途及各类页面可变的布局写入项目设计规格，再按这些规则独立做一张未试排的普通内页。在目标 PowerPoint 重开，查看第一眼读到什么、两侧留白和对象能否编辑，连看相邻页与整套缩览。

在一套七页试点稿中，首轮普通内页的强调色让视线先落到例外项。复验把重点移到要先执行的动作，三个并列事项回到同一层级。V2.1.3 基线的高对比首尾在快速扫读时仍更醒目。项目可根据演示场景选择自己的配色、字形和节奏。[查看试排和复验流程](references/project-delivery.md#同内容试排与独立内页复验)

## V2.1.3 原生表格对齐

短状态或行标签可在行高内垂直居中，供逐项阅读的多行说明可在同列首行顶对齐。制作时设置原生单元格的对齐、行高和内边距。验收时在 PowerPoint 重开并导出成稿，再量字面的实际留白。

原创样例《新品陈列开班检查》用一张 5 × 3 的原生表格混排短状态和两至三行说明。首轮 1920 × 1080 实机导出中，核验的 15 格均符合预设容差。四格短状态的上下留白各差 1 像素，四格多行说明的首笔均距格顶 20 像素。

[下载可编辑的单页示例](examples/v213/native-table.pptx) · [查看 PowerPoint 实机页图](examples/v213/native-table-preview.png)

## 安装与使用

[下载 V2.3.0-rc.5 完整候选版](https://github.com/SoberAming/presentation-director/releases/download/v2.3.0-rc.5/mwdc-presentation-director-v2.3.0-rc.5-full.zip)

**Codex 本地使用。** 解压完整版，将整个 `mwdc-presentation-director` 文件夹放入项目的 `.agents/skills/`，或用户目录下的 `~/.agents/skills/`。确认文件夹内直接包含 `SKILL.md`。之后在 Codex CLI 或 IDE 扩展中用 `/skills` 选择技能，或在请求中输入 `$mwdc-presentation-director`。安装后若没有出现在列表中，可重启 Codex。[Codex 技能安装与发现](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

[使用指南](docs/usage.zh-CN.md) · 查看各版本更新、模型建议、Codex 和 WorkBuddy 调用方法，以及五条示例提示词。

### 示例提示词

> 使用 $mwdc-presentation-director，把现有 PPTX 优化成 12 页可编辑讲稿。保留品牌、讲稿备注和源数据，重点检查短状态与多行表格说明的垂直对齐。

## 审阅成稿

结构核验可在本地执行。将命令中的文件名替换为实际成稿。

```sh
python scripts/pptx_audit.py final.pptx --out structural.json
```

对表格做字面测量时，从 PowerPoint 导出对应页图，先记录需要检查的单元格、文字取样区和容差。核验报告覆盖已登记区域，交付前仍应在目标放映环境检查可读性、裁切和动画。

```sh
python precision-engine/table_alignment.py page.png table-cells.json --out table-check.json
```

从 [Skill 主入口](SKILL.md)、[表格对齐指南](references/table-alignment.md) 与 [成稿验收规则](references/quality-gates.md) 继续阅读。


## 许可证

本项目以 [MIT 许可证](LICENSE)发布。
