# 可编辑 PPTX 的视觉规格与整稿构建

适用于从已锁定内容新建可编辑 PPTX。先试排代表页，确认封面、普通讲解页或证据页的阅读顺序。把文案、数据和关系写入内容文件，把版心、字阶和底材写入视觉规格。生成后用目标 PowerPoint 重开成稿，核对同一页的文字、形状与渲染。局部修订已有 PPTX 时，优先采用保留原对象的编辑路径。

## 探测与运行

先在当前宿主执行 `probe`，记录可使用的 Python 路径和探测结果。启动器查找已安装且能加载所需模块的 Python。明确知道另一环境可用时，可在 `probe`、`build` 或 `verify` 前加 `--python "<解释器绝对路径>"`。探测不可用时，选已验证的原生构建路径，并带上同一份内容与设计规格。用对象检查和目标应用实图交代实际落地范围。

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

## 内容文件 `brief.json`

- 根级 `project` 与 `footer` 为文字。`pages` 按成稿顺序排列，每页含从 1 开始的 `number`、对应视觉规格的 `role`、`title`、`lead`、`note` 和 `items`。可不显示的导语和注释用空字符串。封面用 `items: []`。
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
| `backgrounds` | 自定义背景名。`type` 可选 `solid`、`gradient`、`material` 或 `image`，配合反相用的 `tone: light` 或 `dark`。纯色填 `color`，渐变填依序的两个 `stops` 与 `angle` 角度。颜色引用色槽。可选 `motif: grid`，在样页确认纹样避开主体。 |
| `roles` | 键对应内容中的 `role`，每项写 `composition`、`background`。可用 `highlight` 引用强调色槽，`title_weight` 选 `bold` 或 `regular`。同类页可共享选择，也可用不同 `role` 区分。 |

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

最后在目标 PowerPoint 检查字体回退、裁字、字面留白、背景安静区、箭头落点与上屏阅读顺序，并连看相邻页和整套缩略图。文字、节点、连线、条形和纯色或渐变底为原生对象。条形可逐个改形状，要求通过数据表驱动时选择可编辑数据图表。素材沿用原图文件并可换图。遇到目标应用无法渲染，记录已核验的范围以及仍需复验的页面。
