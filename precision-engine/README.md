# V1.7 · Precision Layout / 精准排版与视觉基线

图组、图片说明、来源署名以及有意偏置的版式，按[图注锚点与图组留白](figure-layout.md)从最终图框和显示字形量测。

## Why
V1.6 normalized a small number of text frames, but its composition audit allowed arbitrary positions within slots. A slide may therefore pass without cross-role alignment, equal spacing or actual text-origin agreement. V1.7 adds a constraint-based layer after the V1.5 plan and V1.6 normalization; it does not replace either.

**统一视觉秩序，而非机械统一全部页面。** Group similar pages by role. Lock recurring title/subtitle/footer slots, brand safety zones, columns, card geometry, heading baseline and text insets. Preserve intentional asymmetry, data-encoded dimensions, reading order, and all approved content. Never infer a grid from unrelated objects or align different semantic levels just because they are nearby.

## Required execution for formal decks
1. Render original reference; inventory actual PPTX; identify standard page families, special pages, semantic nodes, anchors, logos and screenshots. Read `normalize-engine/README.md` for role identification and font/size normalization first. Never apply global changes to all shapes.
2. Use one point-based grid (72pt/in). Define page margins, header/footer rails, content top/bottom rails, column widths, gaps and text insets as part of the task's `DESIGN.md`. Base on approved brand/masters/reference first. Prefer one source of geometry; do not repeatedly set x/y with hand-chosen constants. For repeated elements, derive positions from the same frame/row/column parameters. Prefer native objects with stable names or IDs; record intentional overlay pairs and reason. Use a small set of spacing steps (e.g. 4/8/12/16/24pt), adjusted for canvas and content. Exact brand placements override defaults.
3. Generate `precision-spec.json` from a visually reviewed object-role mapping. For same-role repeated pages use shared explicit targets; for rows/columns use equal-cell grids or ordered equal edge gaps. Do not use an equal-size grid for values encoding magnitude, actual product photographs, or logos. For diagrams rebuild nodes and edge geometry together; the precision patcher deliberately refuses to move shapes on connector-bearing or opaque/group geometry pages. Use original diagram helpers and edge manifest; manually review curved lines, rotated groups, inherited elements and chart internals.
4. Execute inventory → plan → audit → repair new copy. All constraints must be mutually compatible. A blocked plan is atomic: fix mapping/reflow in source, remove no genuine requirements, then regenerate. No overwrite, no automatic font substitution, no aggressive text shrink. For newly generated slides, use the same constraints to construct objects before rendering and audit afterward. Keep normalized title/body styles from brand engine; `text_layout` only changes margins, anchor, paragraph alignment/spacing. Do not duplicate font decisions.
5. Re-render and check actual PDF first-paragraph text origins/baselines using `render_alignment.py`. Choose comparison sets with actual matching roles and similar scripts/type sizes; compare different font roles only when they are meant to share a left edge. Native frame alignment and rendered alignment are separate gates. A long wrapped first paragraph, nonunique text, rasterized text or missing export is **UNVERIFIED**, not a pass. Use bounding box and baseline as typographic proxies, not true optical glyph ink. Inspect actual slides for overflow, cropping, alignment and balance at presentation size. If visual conflict persists, correct approved targets and regenerate; review each modified page again. No scoring or previous approval overrides a known alignment/semantic defect.
6. Run existing logo, font, composition, arrows, assets and visual review gates. Attach actual before/after geometry/render reports and unresolved cases. Target PowerPoint environment still needs recheck. For all formal decks, no hidden severe defects and no claimed verification without actual evidence. If code/runtime unavailable, reproduce the rule set using native alignment/distribution tools and actual visual inspection; explicitly report which numeric checks were not possible.

## Commands
Use a new work directory. Point units, tolerance defaults to 0.5pt (max 1pt for geometry); actual PDF coordinates default 1pt (may explicitly set 0.5pt for high-precision or up to 3pt for mixed fonts when justified). Do not loosen tolerances to hide errors.

```bash
python precision-engine/precision.py inventory input.pptx --out work/inventory.json
python precision-engine/precision.py plan input.pptx --spec work/precision-spec.json --out work/precision-plan.json
python precision-engine/precision.py audit input.pptx --plan work/precision-plan.json --out work/before-geometry.json
python precision-engine/precision.py apply input.pptx --plan work/precision-plan.json --output work/precise.pptx --out work/repair.json
python precision-engine/precision.py audit work/precise.pptx --plan work/precision-plan.json --out work/after-geometry.json
python precision-engine/render_alignment.py work/precise.pptx --spec work/precision-spec.json --render-dir work/render --out work/render-alignment.json
```
For pixel measurements of visible text within native cells, see [table alignment](../references/table-alignment.md).

The audit command exits 1 if constraints fail; this is expected for an uncorrected messy original. `apply` accepts only a reproducible source-hash-bound unblocked plan. Audit reports `PASS_CONSTRAINTS_ONLY`, render reports `PASS_RENDER_ALIGNMENT_ONLY`, never a full aesthetic approval. `--reuse-receipt` uses an existing local export only if the file hashes still match. Use local PDF text coordinates for measured alignment. With target PowerPoint use its own visual export and manually compare; local receipts are not proof of Windows renderer parity.

## Contract
`protected_pages`: all covers/section/closing/custom pages by actual role (default [1] only; explicitly extend). `operations`: explicit references `{page:2,name:"title"}` or `{page:2,id:"7"}`. Duplicate or missing references fail. `place` sets exact rectangle `rect_pt:[x,y,w,h]`; `align` moves boxes left/right/top/bottom/cx/cy to target_pt (or first item's anchor), `grid` sets rows/cols over frame_pt with gap_x_pt and gap_y_pt (items row-major), `distribute` retains sizes and sets equal edge gaps in explicit order with start_pt and gap_pt; `text_layout` sets explicit margins `[left,top,right,bottom]`, anchor `t/ctr/b`, align `l/ctr/r/just`, before/after pt, line_spacing_percent. A later operation cannot silently invalidate earlier one. Exact rectangles and style are audited back from final PPTX XML. Newly increased overlaps beyond 4pt², negative/outside geometry, text-box shrink over 10%, protected/locked/complex geometry, and conflicting constraints are blocked. Existing intended overlaps must be reviewed; `intentional_overlaps` supports explicit pair and reason. Does not auto repair native diagram connections, groups, crop, charts, media, placeholders, text content, or inherited styles.

`render_alignment`: `{label, metric: origin_x|baseline_y|bbox_top, items, tolerance_pt, target_pt?}`. Each item must match a unique exact first paragraph in its rendered PDF page. Omit target_pt to measure range. The PDF can verify placement of text after renderer/font metrics, not hidden text, optical ink, paragraph fitting or every character. When unverified, manual review is required. Actual rendering and geometry audit supplement—not replace—semantic and aesthetic review.

Reference `examples/v17/verified/stress/spec.json` and `legacy/spec.json`. The stress case has deliberately inconsistent header offsets, panel size/spacing and insets; the legacy case uses the previous V1.6 synthetic output as input. Both preserve original source parts outside changed slide XML. `python scripts/selftest_v17.py` exercises fixtures, grid/distribution, conflict/protection/collision, connected pages, stale plans/receipts and actual export alignment. These are test cases, not proof of general-purpose visual accuracy.

## 检查首行实际字形与换行
选择文件列出 `objects`。例如 `{"objects":[{"page":4,"id":5,"family":"讲解","target_pt":65.4,"tolerance_pt":2,"art_top_pt":171}]}`。参考线从这套稿件的已确认页面取得；普通、密集、教学页各定范围。需要保留特殊页的某个标题时，在该对象上写 `exception` 及具体原因。页号为幻灯片顺序，对象编号为形状 ID，允许标题文字重复。

Windows 版 PowerPoint 或注册了其自动化接口的 WPS 可以从稿件直接导出同页两张图，只在临时复制页中清空指定文本。源文件以只读方式打开，两个渲染均保留相同背景和其他对象。
```
./precision-engine/export_optical.ps1 -DeckPath sample.pptx -Selection titles.json -OutputDir render
python precision-engine/optical_titles.py sample.pptx render titles.json optical.json --repair-spec corrections.json
```
查 `renderer_path` 核实实际应用。报告列出首行像素起点、每个原生文字行的文本与可见范围、末行到主图顶边的距离，以及缺失对象。多行/混排按渲染器实际换行分段。二次导出与文本控件不一致、文字不可见或效果超出可验证范围时，保留待检查状态。能提供同等原图、移除单个目标文字后的对照图、原生逐行范围、哈希和尺寸的渲染器，也可生成相同的记录。

可选修正建议按可见字头偏差移动原生文本框，并保持其右端不动。将建议交给 `precision.py plan` 检查，成功才调用 `apply`。遇到图组、连接线或覆盖风险时，查看实际关系，由制作者局部调整并重新渲染。自动修正默认跳过小于等于 0.5 pt 的偏差。注重投影的项目可用三倍或更高显示分辨率复测。测试用 `python precision-engine/test_optical_titles.py`。
