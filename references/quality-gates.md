# Quality gates and reviewer protocol

正文页抽查同一页的设计选择与实际渲染。按本项目涉及的项目记录证据：背景可替换层是否进入正确页并保护文字，图标和短标签是否对应，图注实际字边或中轴是否落在所选图片锚点，主体组两侧是否符合事先选定的画面框。讲解稿检查第一次点击之前、每次推进及最后的可读状态。已锁定的母版、刻意偏置、纯色或静态阅读稿按自己的设计目标评审。入口见[正文视觉、图注与现场讲解](../SKILL.md#正文视觉图注与现场讲解)。

## G0 — Content and evidence
- User-approved outline/order and factual claims preserved; every substantive change is recorded.
- Source pointers exist for nontrivial numbers and quotations; illustrative vs actual is labelled; no private/internal details inadvertently exposed.
- Audience, takeaway and desired action clear.

## G1 — Art direction (editorial, visual judgment)
Review cover + chapter + dense page before full build. 3-second test: can reader identify main point, focal visual, and brand? V1.3 uses the single eight-dimension weighted rubric in `quality/aesthetic-review.md`: ≥85/100 and every dimension ≥4/5, no vetoes. This is reviewer judgment, not a scientifically validated score. Evidence integrity remains a mandatory G0 hard gate. Red flags: no focal point, small type, visually misleading diagram, fake evidence, motif unrelated to topic. Fix actual findings rather than inflating score.

## G2 — Deterministic preflight
- Run ZIP/XML audit. Resolve malformed XML, slides missing, negative extents, severe out-of-bounds (intentional bleed requires explicit `--allow-bleed`; use sparingly), named semantic arrows pointing in wrong direction or landing on wrong node.
- Check meaningful text overlaps, clipping, font substitution, text against local image background; optional robust vendor validators can help. Geometry cannot certify visual quality or all OOXML schema and relation issues. Review warnings, including group transforms and overlaps.
- Verify charts/tables/data and diagram topology from original data/manifest. Check edge direction in actual rendered output for **every** directed diagram. For movable diagrams, check the actual source and target shapes, their ports and arrow direction. Move a representative node in a copy. Measure the visible diagram against its available frame, including return paths and labels. For a matrix or grouped comparison, verify membership directly.

## G3 — Independent rendered review
For authored tables, use the [cell alignment review](table-alignment.md). Reopen the final PPTX in PowerPoint, render it, and compare visible text clearance with the intended alignment of the actual cell. Review mixed-length neighboring cells together.

For new or rebuilt relationship pages, use [the diagram selection acceptance checks](diagram-selection.md). Compare the intended reader question and source relationship with the current objects and rendered page. Rerender repairs and record the observable evidence in the review. For style-only edits, keep the inspection within the affected scope.

Render current output to PDF/PNG. Inspect contact sheets for rhythm, alignment, density; inspect each slide at readable resolution for clipping, unreadable labels, font, unintended wrap, flow direction, contrast, false icons and source proof. For reference edits compare key pages against source. Separate roles when possible: one agent builds; another receives brief, rendered slides and edge semantics but not authoring code, and reviews them. If no second agent, do an explicit fresh-eye reviewer pass yourself. Record slide numbers, defect, priority, proposed fix, resolution. Re-render after any edit, invalidate review if file hash changes.

## G4 — Delivery
Reconcile the final visual assets with the approved manifest, actual rights and credit placement. Run token contrast and hash-bound review consistency checks where possible. Reopen final PPTX in available environment; for critical client work prefer actual target PowerPoint as final cross-render check (a desktop presentation renderer can differ). Verify final slide count, no placeholder text, links/QRs, format and editability. Save `qa/review.md` with actual file SHA256 (`pptx_audit.py` outputs it), renderer, inspected slide count, manual edge checks, remaining limitations. Never reuse stale approval. If dependencies absent, deliver with explicit limitations; a draft is not an audited final.

### Example review report
```
File: output.pptx
SHA256: [from audit]
Renderer/version: ...
Slides actually inspected: 1–N
Structural/edge audit: PASS/FAIL, warnings addressed: ...
Manual edge checklist: slide 3 A→B yes; B→C yes; C↩A yes
Visual issues and repairs: slide 4, label overlap, fixed and re-rendered
Target PowerPoint open: verified / not available
Known limitations: ...
```

## 关系图语义专项检查
- 检查父子树（归属）与时序流程是否混淆；折返的编号和箭头是否连贯；泳道中的交接是否连接到正确角色与阶段。
- 判断分支要写明各出口条件。单选分支须能唯一判定去向，可同时触发的分支说明并行与后续汇合条件。反馈线需核对回到哪个节点以及箭头方向。流程主干与反馈边分别标注。
- 旅程图保持统一阶段轴，矩阵确保行列定义及所有数据对应；定性情绪曲线写明示意；空白与0不等价。
- 核实策略映射的一对一/一对多关系；目标值、计划、示范和事实不可混用。所有样本数据仅作设计参考。
- 拼色必须有稳定类别/状态意义；浅色背景上避免浅橙、浅灰正文，避免装饰线箭头被误读为业务关系。

## V1.7 — Precision alignment (additional mandatory gate for formal slide work)

For each page family, record actual recurring title/content/footer rails, repeated-column/row equal dimensions and gaps, and internal text insets. Audit the chosen constraints against native PPTX (default geometry tolerance 0.5pt), then compare rendered text starts and baselines where measurable. Run `precision-engine/precision.py` and `precision-engine/render_alignment.py` or equivalent target-host checks. Known unintended misalignment is an independent defect; it cannot be offset by an aesthetic score. Preserve purposeful asymmetry and semantic/dimension encodings. Unknown text or transformed/connected geometry must be reviewed manually. Do not claim overall layout accuracy from a limited tested subset. The final file must be re-rendered and all applicable existing gates repeated after repairs.
