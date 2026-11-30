# 先试排普通内页，再做可编辑成稿

一套稿可以同时有摄影页、七列表、趋势图和条款页。先写下观众翻到每一页要辨认的对象、要比较的数值或要采取的动作。在构图可能改变阅读顺序的普通页上打样。照片、表格里的文字、数据和条件都从同一份冻结材料取用。

## 如何决定走哪条路

| 页面的实际任务 | 先做什么 | 成稿中检查什么 |
|---|---|---|
| 识别照片里的细节 | 试一版等尺度并置，再试上下文与局部取景。把两种方向都缩到放映缩略图 | 焦点、证据尺度、图注归属。两种对象同等重要时，保持视觉权重相当 |
| 看长文或中英混排 | 用最长的真实段落试行宽、字体和段间距。留出一页给接手者独立续排 | PowerPoint 重开后的末行、加字后的框高和下一行间距 |
| 查表或读趋势 | 优先用原生表格或图表。数据密集、需要调图文占比时，可让浏览器先对比两个构图 | 单位、数值、零基线、强调对象、原始分子分母和可修改的工作簿 |
| 判断条件和返工方向 | 明确每条边的含义，把进入、离开、回流分开走线；优先原生连接器 | 拖节点后两端仍附着。观察箭头和条件文本是否仍能配对 |
| 改现有页的局部字段、保留客户母版 | 走既有对象级修订入口，渲染本次受影响的页 | 编辑的范围、对象身份和母版保真 |

试排要改变实际阅读动作，例如先看全貌再查局部，或同时辨认两种样本。换一层底色、把同样的三栏向右挪，通常不足以作选型。用相同字号约束、原图和文案比较。记录选择理由，例如“并列方案里，两个破损部位落在同一视线高度，图注各归其图”。把选中的色彩用途、字体角色和内页版心带到留出页，由新任务决定具体布局。

## 执行

在绘制布局前，先写每页的 reading_task 和真实 blocks。运行 `python scripts/run_visual_spec.py plan-cases --artboards content.json --out plan`。这一步可以省略 layouts；reference-plan.json 会给出入选案例、相邻页码、可迁移的规则和目标对象。trial 和 build 自动重算，区分 applied（留有具体变化）、guidance（仅供选型）、no-match 和 disabled。源码材料或已选页的试排规则改变后，重新取得收据。

- 同一张原图用于两个对照图窗时，比较类案例可把图窗调到相同尺寸。细节页可在 photo.subject_point 写入从原图观察到的横纵位置（各为 0–1）；仅在实际发生裁切时调整取景。明确指定的 focus 优先。标为 caption_for 的图下说明可与其照片共用起边。
- 表格中的 evidence_row 须来自原始判定，0 为表头。符合异常记录任务时可强调该行；长说明列可以顶对齐。页面 frame_locked 或 reference_guidance 为 off 时沿用作者规格。收据 changes 的每项列出对象、属性、原值和结果，涉及图窗时还列出构图名。
- trial 检查浏览器中字行的实际交叠。build 和 verify 在原生 PPTX 的前景文字对象上复查，原生字面位置由字体和对齐方式估算。明确需要叠印时，在页内 intentional_overlaps 列出对象对，例如 `[{"objects":["shadow","title"],"layout":"poster","reason":"同文异色叠印"}]`。白边相交、原图上的独立图注和无字背景本身不构成叠字。此检查不能取代目标 PowerPoint 的实际放映。

入口为 scripts/run_visual_spec.py。Python 3.10+、python-pptx、lxml、Pillow 构建原生对象；浏览器试排还需 Python Playwright 与可启动的 Chromium、Edge 或 Chrome。纯原生任务沿用现有入口与依赖。下面使用包内可以直接运行的原创小样，输出目录必须是新目录。

~~~sh
python scripts/run_visual_spec.py trial --artboards examples/editable-artboards.json --page compare --out proof
python scripts/run_visual_spec.py build --artboards examples/editable-artboards.json --trial-receipt proof/trial.json --out deck
python scripts/run_visual_spec.py verify --artboards examples/editable-artboards.json --out deck
~~~

为新项目编写规格时先生成候选，再看 PNG，最后填写 choice 和 reason。选择的收据绑定该页的文案、两套构图、字体、颜色和照片字节。已选页有变动要重新出样；续做其他页可以使用原先的选型。每页只能有一个获选构图。单一构图无需试排收据。需要直接构建和浏览器的逐页实图时，给 build 加 --preview-native。收据记录每页的实际来源、外框、素材指纹和最终 PPTX 指纹。

route 为 auto、browser 或 native。auto 在有照片、两种构图或文本回流需求时尝试浏览器，简单对象用原生几何。也可用 review 指出 crop、reading-order 或 text-flow 需求。浏览器无法启动时 auto 会记录原因并走原生构建；browser 与 trial 会报告依赖缺失。浏览器发现文字溢出、图像丢失或收据失效时，应修复相应内容。宿主无法读取完整视觉规则时，沿普通入口记录它实际调用的版本与命令。

## 规格与对象

- format 为 editable-artboards/1。canvas 为固定设计像素宽高，1 像素对应 0.75 PowerPoint 磅。blocks 列出稳定 id；layouts 按构图名提供每个对象的 [x, y, width, height]。同一页的各构图使用相同对象和内容。roles 定义字体、字号（设计像素）、颜色、对齐、行高倍率、内边距与字重，单个对象可覆盖。
- text 与 node 保留原生段落。fit_height 由浏览器按实际字面回流测高。需要客户继续增写的正文，使用固定的预留框和顶对齐。用目标机器装有的字体试排，按品牌、数字扫描和投影可读性分配字体；本机缺字或替代字体需要另验。
- photo 使用相对规格文件的本地图像路径；focus 的两值在 0 至 1 之间，对应裁去多余宽度或高度的分配比例，与 CSS object-position 等价。原始图片嵌入 PPTX，可换图、重裁。focus 不代表对照片内容的自动识别。
- rect、polygon 为独立可编辑几何。polygon 的 points 在 0–1 的局部坐标内覆盖整个边界。纯色、左右两端的原生渐变均可按页设置。复杂素材和已有母版走原先对应的视觉规格路径。
- table 用 rows、widths 和可选 heights 生成原生表。highlight_rows 指向需强调的行。短标签垂直居中；多行内容或明确列入 prose_columns 的说明顶对齐。表头为第 0 行。
- chart 当前实现单系列、从零起的非负柱形；声明 categories、values、max、label 和显示格式。百分比用真实比例加格式，同时需要口径复核时提供 ratio_source，写入可改的分子、分母和公式。其他图种由已有原生图表能力处理。
- edges 按 from、to、start、end 绑定两个 node（top/left/bottom/right）。path 支持 straight 和 elbow。同侧折返可用 detour 指定外侧通道的设计像素宽度。条件文字单独放在相应线段附近，拖动后需重看标签位置。
- 此路径支持固定演示画布上声明的这些可编辑对象。需要原有模板、复杂图表、动效或母版继承时，按项目使用原生入口。浏览器预计的字面与 PowerPoint 导出的字面分别验收。

## 实际交付

表下若另有合计或注释，先在副本追加一条长名称的记录，按实际增长的行高留净空。在数字还出现在原生标题、说明或旁栏时，把相关对象 ID 放进图表的 review_on_edit。收据会给接手人列出需同步的文字。工作簿公式可驱动图形与数据标签，独立标题及正文须随业务结论另行修订。

按页对照浏览器 PNG 与目标演示应用导出的 PNG。认清应用的进程和产品版本。遇到标题折行、表头断开、图注错位、箭头穿字或大色块抢眼，回到对应规格。冻结一个可编辑正本，在副本上换图、加字、增行、改数与拖节点，保存、关闭、重开。向用户交付前后稿和逐页实图，说明哪些页型受益、哪些应保留原稿。

