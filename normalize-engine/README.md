# V1.6 · 旧稿规范化引擎（先统一，再优化）

既有 PPTX 的修复不是重新生成所有页面。用户说「排版很乱、先统一」时，默认走 **normalize-first**，在原文件副本上做保守的原生对象修复，再按用户范围做局部设计升级。不得将视觉-only任务转成内容改写或强制大改版。

## 1. 全局扫描、识别和分组

- 读取实际 PPTX、母版/布局/主题，先看渲染图和版式重复规律，必要时使用 `scripts/inspect_pptx.py`。识别标题、章节标题、副标题、正文/正文列、说明、图表/表格标签、页脚/页码、Logo、装饰和内容图形；不能只看字号。识别层级、文本位置、框尺寸、字体族、字号、字重、颜色、对齐、行距、项目符号、Logo 安全区。
- 分组必须先于统一。封面、章节、观点、正文、架构、表格/数据页按职责和实际布局分族；不能把所有正文列挤到同一个矩形。封面等特殊页优先保护，章节/结束/特殊页明确标记 `skip_pages` 或采用独立 `groups`。母版上锁定的标题/Logo/页码继承优先；不自动改母版。
- 脚本 `inspect` 提取原生顶层文本框和显式占位符/名称、坐标及显式字号、字体与段落对齐。通用 TextBox 上的可能标题、可能正文仅是候选；Agent 看图及内容确认后以 `assignments` 的 `page:shape_id` 指定角色。标签重复、组、表格、图表、旋转对象、艺术字、内嵌字段及连到节点的连接线不能当普通正文搬移；复杂图内统一标签样式时应独立、按语义分组处理并复验方向。PDF/图片稿不能承诺原生角色与对象恢复。

## 2. 目标规范

顺序：用户/品牌锁定规范 → 用户指定优秀参考页 → 同一版式族的稳健中位数候选 → V1.4 已验证品牌角色字体 + V1.5 安全网格。不得把旧稿里出现最多的错误视为标准。`suggest` 只提供每族/角色的中位数坐标和字号、字体分布与偏移指标供复核，不替换字体。用旧的品牌引擎核验实际字体、字形、授权和目标平台；没有可验证字体时保留旧字体并报告。可为每族指定独立的标题/正文矩形，或只指定字号和字体不移动。标题可统一字重，正文默认保留原有加粗、斜体、颜色、项目符号及超链接。需要统一行距、段间距时，由 Agent 在原生编辑器中处理并重新渲染，当前脚本不强制更改。不同正文列用显式不同角色（例如 `body-left`、`body-right`）；只有同族同角色每页唯一的对象才自动移动。

## 3. 执行

```bash
python normalize-engine/normalize.py inspect original.pptx --spec work/spec.json --out work/inventory.json
python normalize-engine/normalize.py suggest original.pptx --spec work/spec.json --out work/consensus.json
# 根据实际渲染、品牌标准及字体检查确认 spec，必要时添加明确 assignments/groups。
python normalize-engine/normalize.py plan original.pptx --spec work/spec.json --out work/normalize-plan.json
python normalize-engine/normalize.py apply original.pptx --plan work/normalize-plan.json --output normalized.pptx --report work/normalize-audit.json
python scripts/render.py normalized.pptx --out work/normalized-render
```

例：`examples/v16/normalize/verified/spec.json`（英寸/pt）。`font_policy_acknowledged: true` 是操作者已做字体检查的声明，不是许可证证明。`protect_first` 默认为 true；封面之外其他特殊页需从实际视觉识别并纳入保护名单。`roles` 以页面族为键，角色目标可以指定 `rect_in` `[x,y,w,h]`、`size_pt`、`cjk`、`latin`、`align` (`l/ctr/r/just`)、`anchor` (`t/ctr/b`)、`bold`。缺省位置/字号保留；字号显式统一后关闭自动缩小，须实际检查字是否溢出。严格锁定标题/内容/字体时不要指定冲突覆盖。计划包含源文件哈希；apply 重新计算计划以防过期或手改参数绕过检查，禁止覆盖原稿或已有文件。

## 4. 保护和验收

局部改动 OOXML 中已确认的原生文本框属性，保持原始 PPTX 的其他部件字节不变；不重建母版、布局、媒体、图表数据、关系和对象身份。只对有显式几何的顶层对象操作。保护原有业务文字、数量、图片/Logo、节点、数据及方向；`skipped` 的原因需要 Agent 逐一复核。新碰撞、越界、拟合风险或未识别几何时不自动修改。全幅背景识别为候选例外，必须检查实际画面；已有交叠没有增加不等于修好原稿。没有自动证明字符渲染/复杂文本溢出、继承字体、母版元素、组/表格/图表内部标签、非直线箭头、目标 PowerPoint 兼容性。原有组装/方向/素材/视觉质量门禁仍需执行。`NORMALIZED_PENDING_RENDER_REVIEW` 不是最终验收。

## 5. 后续优化与多候选关系

用户仅要求规范化：保留同族结构，跳过构图竞争；直接出修复版、变更记录与待确认项。用户还要求视觉升级：先统一全局字体/网格/Logo 约束，再对关键页启动 `review-engine` 多候选，其他页保留标准布局。不得把旧稿中受保护的结构当竞争候选自动推翻。每次改动重新渲染，原审稿记录因哈希变化失效。
