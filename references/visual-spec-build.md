# 可编辑 PPTX 的视觉规格与整稿构建

适用于从已锁定内容新建可编辑 PPTX。先试排代表页，确认封面、普通讲解页或证据页的阅读顺序。把文案、数据和关系写入内容文件，把版心、字阶和底材写入视觉规格。生成后用目标 PowerPoint 重开成稿，核对同一页的文字、形状与渲染。局部修订已有 PPTX 时，优先采用保留原对象的编辑路径。

## 探测与运行

先在当前宿主执行 `probe`，记录可使用的 Python 路径和探测结果。启动器同时报告 `material_art`，用于区分可编辑构建环境和本地材质生成能力。明确知道另一环境可用时，可在 `probe`、`build` 或 `verify` 前加 `--python "<解释器绝对路径>"`。若可编辑构建入口不可用，将同一内容规格交给宿主支持的可编辑工具，在适合质感的页面使用原生渐变。回读成稿并记录实际采用的入口。

完整版在技能目录执行。以下尖括号替换为项目文件绝对路径。

```text
python scripts/run_visual_spec.py probe
python scripts/run_visual_spec.py build --brief "<brief.json>" --contract "<visual.json>" --check
python scripts/run_visual_spec.py build --brief "<brief.json>" --contract "<visual.json>" --out "<deck.pptx>" --receipt "<build.json>"
python scripts/run_visual_spec.py verify --brief "<brief.json>" --contract "<visual.json>" --deck "<deck.pptx>" --receipt "<build.json>" --out "<verify.json>"
```

WorkBuddy 轻量版从解包目录执行。将同样的 `build`、`verify` 及参数接在启动器路径之后。项目路径用绝对路径，文件保留在项目目录。

```text
python release-engine/run_workbuddy.py scripts/run_visual_spec.py probe
python release-engine/run_workbuddy.py scripts/run_visual_spec.py build --brief "<brief.json>" --contract "<visual.json>" --out "<deck.pptx>" --receipt "<build.json>"
python release-engine/run_workbuddy.py scripts/run_visual_spec.py verify --brief "<brief.json>" --contract "<visual.json>" --deck "<deck.pptx>" --receipt "<build.json>" --out "<verify.json>"
```

`--check` 在内存中检查这份内容能否构建。正式构建为 PPTX 和收据各指定一个新文件名，以保留已有版本。先试排最容易读错关系或放不下正文的页面，再构建整套。保留首次运行与修正的时间，分别记录内容及视觉准备、构建写入、成品核验、PowerPoint 重开与渲染。

需要确认 WorkBuddy 的默认调用路径时，在新会话从普通制作请求启动，核对同一轮会话确实探测运行环境、保存规格、调用构建并返回成稿。将会话用时与已锁定内容后的引擎用时分别记录。

### 自动背景和兜底

上述启动器的 `build` 和 `verify` 默认启用自动背景。普通讲解、流程或结构页可省略角色的 `background`，也可给出作为底色的 `solid`。构建器结合 `brief.visual_direction`、项目色和页面职责选低对比柔光或材质。例如书籍与展览类可以用浅纸面，工业讲解可以用边缘细线，一般用途以柔光保护信息层次。用 `brief.background_theme` 可显式指定项目有依据的 `recipe`、`light` 色槽、`strength`、`focal`、`quiet` 或 `angle`。密集比较和经确认的纯底按页面角色或显式声明执行。

有些页面适合纯色。密集条形图和核对页可直接用纯底，品牌规定或其他静底要求用 `solid` 搭配 `intent: quiet` 或 `locked: true`。`type: auto` 可在指定背景上声明自动策略，`intent: texture` 可显式要求质感。已指定的 `material`、`image` 和 `gradient` 按原规格执行。获准图片的路径写入 `image`。资产缺失属于构建错误，应检查源文件或确认设计决定。

自动选择的材质生成失败时，入口保留项目色，写入原生低对比渐变，并在构建收据登记实际类型和原因。回读需要确认所声明的图片或渐变确实存在，且处在预期层级。普通内页先用 PowerPoint 看一张，检查纹理所在侧、文字区、页间一致性。复现历史规格或需要字面保留全部显式背景时，在两次启动器调用中加 `--exact-backgrounds`。

纸纹配方把阅读区保持在原底色，将细纤维和柔光留在外围。用相同文字与布局比较静底和质感版。优先看小字附近及两张连续内页，再看缩略图中的层级。如果浅色卡片和底材混成同一色阶，先减底材的染色和强度。

### 角色字体进入成稿

字体开放选型时，正常 `build` 自动用真实文字、角色字重和当前可用字体选字族。可用 `brief.visual_direction` 传入合适的项目风格。书面叙述可试宋体标题和黑体正文，技术讲解可试清晰的无衬线与便于对齐的数字。兼容字段 `title_family`、`lead_family`、`body_family` 提供回退。项目要求锁定这些字族时，可用 `typography.font_selection.mode: locked` 或启动参数 `--exact-fonts`。批准的单一字种通过 `typography.faces` 或 `typography.font_selection.locks` 指定。序列化的收据保存实际选字及原因，`verify` 按同一结果回读成稿。

临时专门打样时可以另跑字体规划，比较合适的角色用字。可选 `--preferences` 传入参考字族候选，`--locks` 传入批准的品牌锁。

```text
python scripts/run_visual_spec.py plan-fonts --brief "<brief.json>" --contract "<visual.json>" --style editorial-book --out "<visual-fonts.json>" --report "<font-plan.json>"
```

WorkBuddy 在同一条命令前使用 `python release-engine/run_workbuddy.py`。专门打样后，`build` 与 `verify` 都读取打样选定的 `visual-fonts.json`。有效规格中的 `typography.faces` 可按 `title`、`lead`、`node`、`body`、`number` 分别填 `east_asian` 与 `latin`。选字报告标明实际文字未使用的字种、匹配项和回退。成稿保存字体名称，目标 PowerPoint 仍应核对断行和具体字形。存在替换疑问时，用目标 PowerPoint 导出可检索 PDF 并检查用字。

## 内容文件 `brief.json`

- 根级 `project` 与 `footer` 为文字。`pages` 按成稿顺序排列，每页含从 1 开始的 `number`、对应视觉规格的 `role`、`title`、`lead`、`note` 和 `items`。可不显示的导语和注释用空字符串。封面用 `items: []`。
- `visual_direction` 可用验收场景相符的现有风格标识，如 `editorial-book`、`industrial` 或 `consulting`。字族和纹理按实机和阅读情况判定，保留项目已指定的颜色、字体和素材。
- 每个 `items` 条目含同页唯一的 `id`、可见的 `title` 和 `body`。比较条形需要大于零且不超过同页上限的数值 `value`，`body` 写观众实际看到的同一数值与单位。支持多段的正文可在字符串中用 `\n` 分开。
- 可选 `asset` 写到使用它的页面。路径相对于内容文件，使用该目录内的本地栅格文件。图位适合标识等小图。需要主体图片、特殊裁切、图文融合或多图时，按页面任务选适合的构建路径。
- `relationships` 以页码字符串为键。顺序或闭环页提交 `edges` 数组，每条为 `[起点条目 ID, 终点条目 ID]`。顺序页边按条目顺序提交，闭环页追加末项回到首项。并列或核对页由排版表达关系。中心分支、二维矩阵各按下方约定声明。多层树、一般网络或更复杂的交叉关系选用能表达源关系的构建路径。

## 视觉规格 `visual.json`

根级为 `schema: 1`、`canvas_pt: [宽, 高]`、`anchors`、`palette`、`typography`、`backgrounds`、`roles`。

| 字段 | 写法 |
| --- | --- |
| `anchors` | `left`、`right` 为两侧页边距。`title`、`lead`、`body_top`、`body_bottom`、`note`、`footer` 为由上到下的纵向位置，单位 pt。留出文字盒和节点的真实高度。 |
| `palette` | 色值为不带井号的六位 RGB 字符串。内置颜色槽包括 `ink`、`muted`、`white`、`mist`、`paper`、`night`、`night_inset`、`rule`、`rule_dark`、`ghost`、`blue`、`blue_light`。键名是构建接口，实际色值由主题和品牌确定。 |
| `typography` | `title_family`、`lead_family`、`body_family` 写目标设备的字体族。`cover`、`title`、`lead`、`node`、`body`、`note`、`footer` 填 pt 字号。 |
| `backgrounds` | 自定义背景名。`type` 可选 `auto`、`solid`、`gradient`、`material` 或 `image`。配合反相用 `tone: light` 或 `dark`。纯色填 `color`，渐变填依序的两个 `stops` 与 `angle` 角度。颜色引用色槽。可选 `motif: grid`，在样页确认纹样避开主体。 |
| `roles` | 键对应内容中的 `role`。每项写 `composition`，必要时指定 `background`。可用 `highlight` 引用强调色槽，`title_weight` 选 `bold` 或 `regular`。同类页可共享选择，也可用不同 `role` 区分。 |

按内容选择构图，再补相应参数。`cover` 用 `title_width`，可用 `title_break_after` 指定原题文字的有效前缀以控制断行。`pairs` 用 `columns`、`gutter`、`panel`，适合配对或并列项，列数为不超过条目数的正整数。`sequence` 与 `loop` 用 `gutter`、`panel`，可选 `accent_node` 指定从 1 开始的强调项。`loop` 另设 `return_clearance` 保留回流净空。`sequence` 可用 `presentation: timeline` 表达沿轴追溯，节点间距由画布和条目数推算。`bars` 用 `panel`、`track`、`scale`，同页共用比例尺。`ledger` 用 `panel`、`label_fraction` 给可横向对读的标签留栏。间距和宽度用 pt，比率用小数。按主题另选字体、配色和材质，密集数据页可以用纯底。

### 让背景和图形真正入稿

- `material` 就地生成一张底图。填 `color` 与 `light` 引用底色及光色，`recipe` 选 `soft-light` 或 `linen`。可按主体设置 `strength`（0 到 1）、`focal: [x,y]`，以及让光纹衰减的 `quiet: [x,y,w,h]`。坐标为画布比例。光纹和颜色由主题决定。
- `image` 使用内容文件目录内的已批准图片。填相对路径 `src` 及底色槽 `color`。可选 `focal: [x,y]` 控制满版裁切、`overlay: {"color":"色槽","opacity":0.3}` 叠色。需要新的摄影级或叙事图片时，由宿主可用的生图工具或项目素材先提供文件，再写入规格。
- `roles.<角色>.art` 可选。每项以 `kind: rect`、`ellipse` 或 `ring` 生成可编辑的原生形状。提供 `box: [x,y,w,h]`、`fill` 或 `stroke` 的色槽，`width` 为描边 pt。环只用描边。图形需要配合阅读焦点，避开标题和正文的主要阅读区。

### 中心分支与二维矩阵

- `hub` 适合中心条目关联两到四个同级条目。角色填 `panel` 色槽，可选 `gutter`。在该页关系填 `center` 为中心条目 ID，`edges` 每项填 `from`、`to`，有方向依据时设 `directed: true`。每个分支只与中心连接一次。
- `matrix` 适合按两项条件交叉定位。角色填 `panel`。该页关系填 `rows`、`columns`，各有两到四个 `{"id":"轴 ID","title":"可见轴名"}`。在 `cells` 为每个内容条目提供 `item`（条目 ID）、`row`、`column`。格子可留空，同格只放一个条目。交叉位置表达关系。

## 成稿核对

构建收据记录内容、规格、资产和 PPTX 的文件指纹，并列出每页写入的背景、对象与连线。`verify` 重开 PPTX 核对手上的文件和收据，检查原生填色、应有对象、文字、标题锚点与字体、原图资产和两端绑定的连线。`PASS_STRUCTURAL_ONLY` 表示结构检查通过。对视觉规则的执行有疑问时，用同份内容另改一条规格，输出新副本，核对目标对象是否随该规则改变。

新增的底图核对实际嵌入图片、满版边界和层级。原生图形核对对象类型、位置、填色和描边。中心分支核对两端及箭头，矩阵核对可见轴名和对应位置。WorkBuddy 内的成稿验收要有本轮实际的构建输出及回读结果。保留成功跑出的入口、页号和渲染应用，便于复查同一选择是否能在其他项目复现。

### 成稿视觉验收

新建和整套重做时，从实际交付稿选有正文的普通内页。先比较正常和缩小后的首读对象，再检查文字区是否被材质干扰，以及字重、断行、标题和正文是否服务各自任务。按用途选择是否看一张不同站位或左右结构的邻页。材质、字体或排版调整后，用同一个目标渲染器重新出图。

写出所见再做 `review`。审阅 JSON 包含 `deck_sha256`、`reviewer_type` 和 `pages`。每页写 `page`、`frame_sha256`，并为 `focus`、`material` 和 `typography` 分别填写 `status: pass|revise` 与 `observation`。记录实际读到的对象、背景在哪一侧、文字如何分层或换行。有可识别的首读对象时填 `focus.object`。目标应用为 PowerPoint 时用 `--require-powerpoint` 核验证据来源。

```text
python scripts/run_visual_spec.py review --deck "<deck.pptx>" --build "<build.json>" --render "<render.json>" --review "<sample-review.json>" --out "<visual-review.json>" --require-powerpoint
```

视觉检查会拒绝旧版截图、仅结构通过的证据以及待修正的审阅结论。审阅结果覆盖已看过的抽样页。全稿仍需连看首尾和邻页，核对视觉节奏及背景强度。

最后在目标 PowerPoint 检查字体回退、裁字、字面留白、背景安静区、箭头落点与上屏阅读顺序，并连看相邻页和整套缩略图。文字、节点、连线、条形和纯色或渐变底为原生对象。条形可逐个改形状，要求通过数据表驱动时选择可编辑数据图表。素材沿用原图文件并可换图。遇到目标应用无法渲染，记录已核验的范围以及仍需复验的页面。
