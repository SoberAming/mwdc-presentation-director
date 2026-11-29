# Verification notes

## V2.1.7 project-authored master

The old and new full editions built the same seven-slide fictional handoff deck using the same copy, artwork, and visual specification. Microsoft PowerPoint 16.0 build 20326 exported both decks at 1920 × 1080. Each pair of exported slides had identical RGB pixels. The checked slides included generated material, a fused background image, a native gradient, a hub diagram, a matrix, and a feedback loop. The workflow read back six native node-bound connectors in the candidate.

The diagram index covers 22 relationship families with 25 fictional scenarios. The index checks cover retrieval by audience task, relationship selection, and structure and connector verification. File and package provenance is documented in [Release file origins](PROVENANCE.md).

All 18 shipped example decks opened in the same PowerPoint installation and exported to slide images. One historical precision sample still requires visual review for line alignment because the host's PDF text map repeats some CJK glyphs. The packaged samples use slide images for their public previews.

An edit-and-save check in PowerPoint changed a headline, moved a hub node by four points, and edited one native table cell. Readback confirmed all three changes and preserved all three hub connector endpoint bindings.

## V2.1.3 mixed-content table

The [editable example](examples/v213/native-table.pptx) defines one native table with five rows and three columns. All 15 cells passed the declared checks on the first 1920 × 1080 PowerPoint export. Four one-line status cells had a one-pixel difference between top and bottom text clearance. Each of the four explanation cells started 20 pixels from the top of its cell. The checks describe the measured cells.

## Earlier regression results


The tests used a local authoring and rendering environment. The fixtures ran with local fonts.

- `scripts/selftest.py` — 2 test cases PASS: four diagonal orientations, four native loop directions (right/down/left/up), reversed expected relation detected, missing edge detected, actual saved arrow intentionally flipped and detected, missing manifest warns.
- `scripts/inspect_pptx.py` — verified structural inventory output.
- `examples/demo.cjs` — 3 slides generated as .pptx. Audit: 3 slides, 4 edges checked, 0 errors, 0 warnings.
- Demo rendered to PDF and three PNGs; all three reviewed visually. Slide 2 sequence and feedback arrows point at expected targets; slide 3 labels and percent axis correct. This is a deliberately simple regression fixture, not a showcase deck or design-quality benchmark. Actual Microsoft PowerPoint opening was not tested.

Remaining limitations: no installation into the user's Codex environment, no image-generation service bundled, no full OOXML schema validator, no automated claim verification, no guarantee of perfect font compatibility or automated measurement of text clipping/overlap/contrast. Rotated, grouped, curved connectors require independent manual review. Audit is a preflight gate, not proof of presentation quality.

# V1.3 verification — 2026-11-25

Actual local capabilities confirmed by the probe are listed below.

| Test | Result / scope |
|---|---|
| `python scripts/selftest.py` | 2 unittest groups PASS; old straight arrow round trip, diagonals, actual corrupt flip rejected. |
| `python scripts/selftest_adaptive.py` | 5 unittest groups PASS; 8 presets × 6 seed cases (48 sets), 14 solid token pairs per set = 672 pair checks; seed roundtrip, legacy white-label adapter, intentional contrast failure, route profiles and failure/privacy/permission rules, manifest rejection cases, 4 SVG recipes × 2 sides, stale hash/hard veto tests. |
| Local deep probe | Editable PPTX writing, vector rasterization, browser image capture and rendering PPTX to PDF and PNG passed. First browser probe had a quote-escaping error; corrected and rerun. Host-only generation/search/reviewer/3D remain unknown in the local probe. |
| JSON schema | Actual gallery token files and asset manifest validated with installed jsonschema. |
| Visual diff | Identical rendered PNG returns 0 changed pixels; different slide reports changes. No perceptual quality inference. |
| Original gallery | 4 independently themed SVG illustrations rasterized to 1920×1080 + native editable strategy-mapping slide; 6 native arrows checked in XML; manifest passes file integrity and required metadata checks. All 5 exported PNGs inspected. No severe overlap or reversed arrows seen. Existing kit has default shadow in a desktop presentation renderer; gallery is a capability sample, not a final brand deck. |
| Static HTML | Trusted CSS source rendered to actual PNG in the local browser; network requests blocked, JS disabled. |

The four host scenarios tested capability inputs. The five gallery pages were individually rendered and inspected as examples.

Byte comparison against shipped V1.2: 23 inherited atlas/component/fixture files identical.

# V1.4 verification — 2026-11-25

- `scripts/selftest_brand.py`: 4 test groups PASS. 12 palette recipes × 5 seed cases + 12 locked brand cases + 1 explicit approved-accent locked case = 73 valid configurations, 26 solid contrast pairs each (1,898 checks); exact seeds retained; intentional identical foreground/fill fails. Locked mode uses neutral backgrounds, no new chromatic accent hue. These are mathematical checks, not aesthetic or color-vision certification. Color distance warning is heuristic.
- Exact local font discovery verified Noto Sans CJK SC and Inter static regular/bold faces, including actual demo role copy cmap checks. Negative cases for missing locked family, absent font, missing codepoint, and deliberate wrong East Asian expected face pass. Font file rights need exact-version provenance review; no fonts created, modified, embedded in PPTX, distributed or installed. PDF render is local QA only. Target PowerPoint and Windows host behavior not tested. Python the local font inspector optional dependency was already installed. Font audit checks native explicit runs in named shapes, not all master/chart/table objects or actual rendering substitutions.
- Logo planner: transparent visible bounds and permissioned crop tests, light/dark variant selection, locked-anchor collision, unapproved source rejection, native placement/hash/no-crop round trip, deliberately stretched logo fails. The demo's first trial had a transparent-padding collision and was blocked correctly; the synthetic mark was exported with tight alpha bounds, regenerated and rendered. The raster heuristic is not proof of contrast or rights; manually review logo on actual backgrounds, exact brand position, master and grouped assets.
- Six-page synthetic V1.4 gallery: 109 native text runs passed explicit Latin/East Asian font and bold checks, 3 named raster logos passed position/hash/rotation/crop checks, structural audit had zero errors/warnings (no directed connectors required). Actual a desktop presentation renderer PDF/PNG render succeeded, montage and full-size typography slide inspected; visual design examples deliberately use different palette recipes, not a unified client deck. No formal subjective aesthetic score claimed. Orange outline on logo examples is an illustrative guide only. The demo's sample 98.6% is explicitly marked non-business data. No target-host installation performed.
- Font and palette checks used the exact local files. Verify fonts, target device, custom logo crop, master inheritance and gradients in each finished deck.

# V1.5 verification — 2026-11-25

- `selftest.py` (2), `selftest_atlas.py` (3), `selftest_adaptive.py` (5), `selftest_brand.py` (4), `selftest_composition.py` (5) all passed: 19 unittest methods total. Composition tests exercise all 13 candidates, 12 roles, narrower layout selection, theme/brand reservation conflicts, cover visual absence, density and missing evidence, order, rhythm, protected crop, and corrupted actual exports (moved shape, undeclared object and overlapping text). Narrow canvas tests validate geometry, not actual visual parity.
- Nine-slide original cohesive synthetic deck generated with the native presentation writer, installed static CJK/Latin faces, one original SVG hero rasterized by the local vector rasterizer, and native editable diagram/typography. Composition audit: 154 top-level objects, 93 text boxes, zero errors/warnings. Font XML audit: 97 runs, zero errors. Structural audit: 6 native directional connectors, zero errors/warnings. Final deck SHA-256 in `examples/v15/verified/layout-audit.json`. Original hero manifest passes metadata/hash audit. No font files, client evidence or original commercial template assets distributed.
- Local export produced a PDF and nine PNG files. All pages reviewed in contact sheet; cover, hybrid layers and timeline inspected at full size. First version repeated near-identical process and timeline layouts; revised slide 8 into an alternating timeline with native directional connectors and rerendered. Some shapes retain their default shadows in the preview. This is a cohesive capability demonstration, not a scored formal aesthetic benchmark. No claim of an independent second reviewer or all-page full-size formal review.
- `composition-engine/planner.py` produces candidate regions and warnings, not an autonomous visual quality score or universal layout generator. `image_fit.py` handles aspect-preserving crop planning from declared focal/protected regions; actual subject detection and image-rights validation are not automatic. Composition audit checks top-level bounds and declared text-box overlap, not actual rendered text overflow or grouped/master/chart internals. No real Windows PowerPoint, Codex installation, remote service calls, additional open-source downloads or host-specific image tool tests. See `references/integration-v1.5.md` for conflict policy.

# V1.6 verification — 2026-11-25

- Built incrementally from shipped V1.5. No previous atlas, original visual assets, arrow tools, components or test fixtures removed. No new required package downloaded; optional native normalization uses already-installed lxml/python-pptx. The governing Skill resolves legacy composition guidance in favor of bounded candidate budgets and normalize-only scope.
- Regression: six actual test commands completed successfully: `selftest.py` (2), `selftest_atlas.py` (3), `selftest_adaptive.py` (5), `selftest_brand.py` (4), `selftest_composition.py` (5), `selftest_v16.py` (4): 23 methods total. V1.6 tests cover budget/order, real candidate manifest selections, stale hashes, duplicate renders, bounded repair, same-family consensus, exact text/identity, protected cover, target positions/sizes, no overwrite, tampered plan, new collision and coarse fit risk rejection.
- Four distinct one-slide PPTX files (two cover + two process compositions) exported using the local presentation renderer; all four full PNGs reviewed by the **same Agent in a separate fresh-eye pass**, not an independent sub-agent. Native text/semantic manifest and six actual connectors (three per process candidate) checked. The existing subjective rubric without deck rhythm ranked cover A (90.67) over B (85.78), flow A (89.44) over B (86.00). These are reviewer declarations, not an objective quality measurement; selected for possible assembly only, no final deck approval or independently measured aesthetic gain. Original reviewer notes include visible background edge, decorative ring crossing and default shadows. `examples/v16/verified/` contains candidates, actual PNGs and hash-bound selection results; no external generated model call.
- Normalization: original four-slide synthetic test (one protected cover, three intentionally inconsistent text layouts) read, proposed and patched into new PPTX. Six standalone native text frames (three titles + three body boxes) normalized; three slide XML parts changed; 41 other ZIP parts including untouched cover remain byte-identical. All slide text strings and top-level shape identities retained. Both decks rendered (four PNGs each), comparison of three changed slides visually checked at montage size. No specific Windows/PowerPoint target test, actual client deck auto-rewrite, inherited/master normalization or group/chart/table internal normalization. All skipped/ambiguous roles need operator review. Geometry and text-fit are conservative heuristics, not proof of actual rendering or all overlap/typography issues. `font_policy_acknowledged` is a caller declaration; original font licenses and actual faces/target compatibility remain governed by V1.4. No font binaries or private source assets included.

## V1.7 — precision layout and actual rendered baseline verification


### Real V1.6 regression fixture (not a new client deck)
- Source: previous V1.6 normalized 4-page synthetic PPTX. Three body frames updated on slides 2–4 only. Original cover retained byte-identically; 41 other PPTX parts byte-identical.
- 2/2 explicit geometry constraints failed before, 2/2 passed after (0.5pt tolerance).
- Actual local PDF first-line checks: 6/6 failed before, 6/6 passed after (0.5pt tolerance). Maximum within-slide title/body/footer text start range: 1.474pt → 0.029pt. First body/diagram-label baseline range: 2.636pt → 0.000pt (reported coordinate precision).

### Expanded stress fixture
- Source: original 4-page stress deck with independently jittered header/footer placement, panel positions/dimensions and internal paragraph/inset layout. Repaired 18 native text/shape objects across 3 slides; 41 other ZIP parts byte-identical. No text changed.
- 18/18 explicit geometry and text-layout constraints failed before, 18/18 passed after (0.5pt tolerance).
- All 9/9 rendered coordinate constraints failed before and passed after. Cross-page title baseline spread: 7.994pt → 0.000pt; max within-page panel-heading baseline spread: 26.986pt → 0.000pt; max title/subtitle/footer text-origin spread: 23.981pt → 0.028pt. The three panels use exactly the declared 19pt horizontal gap and equal width/height after repair, checked from the PPTX.
- Local a desktop presentation renderer+PDF raster tools renders generated for all 4 pages before and after in both cases, reviewed against their visual roles. Actual PDF receipts and alignment JSON in the package. Both cases are original test decks; results do not certify arbitrary presentations, actual ink, complex text clipping or Windows PowerPoint parity. No independent reviewer agent used. No client deck altered.

## V1.8 行业视觉指导

- 核对 10 类行业的 21 个场景，运行 `python scripts/selftest_industry.py` 可复核行业与场景选择、视觉简报、三类打样页和素材路由。测试包含真实商品原件缺失与已批准两条路径，以及竖屏分镜的画幅约束输入。
- 美业品牌、制造能力和政务办事指引各渲染了封面、核心讲解、证据页。封面概念图标注为示意，证据页使用待补原件或待核验的演示材料。
- 同时回归构图规划、逻辑图谱、素材路由和 V1.7 精准排版测试。行业视觉打样只覆盖上述三个场景。

## V1.8.1 内页构图与质感

- 逐一核对 21 个场景的讲解页、证据页、纯色和质感选项。电商、制造业和短视频场景做了独立前向检查。
- 3 种本地 SVG 方案均转为像素预览审查。校对了光线位置、底色、全画幅输出、无效参数及安静区像素保持均匀底色。
- 制作并检查 6 张可编辑打样。美业、制造业和政务各做一页纯色、一页材质与光感对照，同组内容、前景素材及坐标一致。对照中的材质图属于生成素材，本地 SVG 方案单独验证。图片均作为独立背景处理。

## V1.8.2 项目背景与图标

- 从完整版及轻量版的候选文件集分别执行 9 个自测脚本，均通过，包含 21 个行业场景和新增背景约束检查。
- 本地栅格化 6 种质感配方的浅色和深色版本。确认安静区内部保持底色，区外可见光影变化。原生纯色选项仍可使用。
- 11 个原创矢量图标在两种主题和四种承载底色上验证了 88 个组合，检查了 SVG 结构、透明度和对比度。
- 独立打样渲染了制造业流程页的纯色和质感对照，以及公益组织证据页。标题安全区在对照中逐像素一致，三个页面的文字保持可编辑。以实际放映尺寸核对了六个图标的可见性。上述结果来自本地渲染，WorkBuddy 导入和 PowerPoint 原生 SVG 显示仍待实机验证。
