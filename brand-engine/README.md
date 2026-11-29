# V1.4｜品牌排版系统（字体、色彩、Logo）

## 单一设计契约与实际执行

1. `design-system/expressive.py` 在 V1.3 原有 `tokens.build` 基础上生成配色。输出仍是原有 `design-tokens.json` 契约（schema_version 1.3，为保持旧渲染器兼容），新增 `expression.version=1.4`。原有七对/主题检查与新增六对/主题统一经 `quality/contrast_check.py` 重算。选色模式与风格 ID 是正交维度：风格控制构图和材质，配色控制视觉强调。不要把二者当成两套视觉指令。
2. `typography.py` 对实际本地字体进行精确家族匹配、字重与字符覆盖检查，按七种文字角色分配中文和拉丁字体。用可用的本地字体检验器读取实际字形，并核对静态字体和字体集合的支持情况。用 `--texts` 输入本次实际文本，品牌锁定用 `--locks`。`--tokens` 将角色方案合并回同一规范。`--approved-hashes` 只接受负责人已核验的准确文件 SHA-256 清单。缺少可核实字形或品牌锁定字体时，检查角色结果并对经批准的替代字形重排。目标系统可用性、授权和字体嵌入需另外检查。仅输出字体家族、元数据和版式。
3. `logo_layout.py` 根据经过批准的素材变体、画布、视觉占用、安全区、页面角色、背景、锁定锚点，给出精确图片放置坐标。the local image library 用于透明边界测量、像素分离启发式。Logo 本体仅允许用批准过的原始文件；授权裁透明空边时使用独立输出，不处理不透明底、不切字、不改色。默认 0.25×可见标高是无规范时的建议值；品牌明确的最小尺寸/保护区/定位优先。封面/章节/正文/证据/结束页可使用不同规格，同类页必须一致。横版、竖版、图标、深色字、反白版由实际资产清点和人工批准决定，不能根据比例臆造替代版。
4. 建立 `logo-plan.json` 和 `font-manifest.json`；新绘制的 Logo 图片用 `PDLogo:<id>` 标识，并核验原始二进制哈希、位置、裁切、旋转。旧母版上的 Logo 尽可能直接继承，逐页检查母版继承和重复覆盖，不强制重绘。图像背景上的 Logo 必须看实际画面；若不够清晰，先换已批准版本或调整背景构图；仅在品牌规范允许时使用安静底板。不能凭启发式自动证明视觉清晰。
5. 原生字体写入需同时设置 East Asian (a:ea) 与 Latin (a:latin)，用真实字重，不以合成粗体替代未安装字体。字号角色是 16:9 建议，标题、正文、数字、说明按版面重排；标题可用字号/字重/对齐/字距/单行分段/几何遮罩实现原创字效，保留原生可编辑文字。禁止声称生成完整字体或自动商业许可；若企业要定制字标，单独取得授权并做字形设计与验收，不改官方 Logo。

## CLI 示例

参考页的字体名可直接参加选型。将标题、正文、数字分别写入项目的 `font-preferences.json`，例如 `{"title":{"cjk":["等线","MiSans"]},"number":{"latin":["Bahnschrift"]}}`。字体名须与本地字体文件中的家族名匹配。用 `--preferences work/font-preferences.json` 和 `--texts` 一起打样。优先使用已锁定的品牌字体，其后按给出的次序检查候选。字体缺失、字重不符或缺少实际文本的字形时继续选择，最后回到原有风格候选。未命中的品牌锁会在角色结果中标为阻塞。查看角色的 `preference.selection` 可以辨别参考命中、风格回退或品牌锁，再用接收端导出核实实际字族。

提取参考页的三色后，可将主色、强调色、辅助色分别传入 `--brand`、`--accent`、`--support`。例如开放选型时使用 `--recipe cobalt-orange --brand '#FF6B42' --accent '#5BA3EB' --support '#8E7EF0'` 试排代表性内页，按主路径、反馈、次要区域确定用量。辅助色生成各自的浅底、深底可读文字组合。使用 `--locked` 的项目，辅助色只可重复已经批准的主色或强调色，传入第三种颜色会报错。未传辅助色时沿用原有计算方式。

```bash
python design-system/expressive.py --style enterprise-tech --recipe cobalt-orange --brand '#087CBC' --out work/design-tokens.json
# 若品牌严格锁色，增加 --locked；只有明确允许的强调色才传 --accent
python brand-engine/typography.py --style enterprise-tech --texts work/role-texts.json --tokens work/design-tokens.json --out work/design-tokens.json
python quality/contrast_check.py work/design-tokens.json
python brand-engine/logo_layout.py --requests work/logo-requests.json --out work/logo-plan.json
python brand-engine/typography_audit.py output.pptx --manifest work/font-manifest.json
python brand-engine/logo_layout.py --requests work/logo-requests.json --audit-pptx output.pptx --out work/logo-audit.json
python scripts/selftest_brand.py
```

缺少可执行的字体解析工具时，使用宿主 PPT 应用检查字形，记录未能执行的检查。Windows 可使用 `--font-dir` 指定额外目录。字体清单不自动下载或安装字体。需要安装时，根据来源和具体版本核对用途许可。

## Logo 请求示意

```json
{"slide":2,"logo_id":"primary","role":"body","slide_size":[13.3333,7.5],"background":"#FFFFFF","anchor":"top-right","anchor_locked":true,"margin_in":0.48,"clearspace_ratio":0.25,"occupied":[{"id":"title","box":[0.7,0.3,9.5,0.8]}],"variants":[{"id":"dark-lockup","path":"approved/logo-dark.png","approved":true},{"id":"light-lockup","path":"approved/logo-light.png","approved":true}]}
```

`occupied` 为英寸 x,y,w,h；应涵盖标题、页码、关键内容、已有母版图形、视觉主体。未知背景省略 `background` 并必须进行渲染审查。`anchor_locked=true` 锁定角落/中央锚点（不是精确坐标）；如冲突即返回 blocked，不擅自移动品牌标识。多品牌并列：分别规划，按合同排序，以光学高度而非等宽对齐，先确定最小可读大小，无法满足则独立品牌页。每个 Logo 的授权、文件哈希和实际使用页面纳入原有资产台账。SVG/PDF 矢量 Logo 优先使用支持该格式的宿主或经批准的无损/高分辨率派生图；本模块仅支持列出的栅格输入，不能声称自动识别任意矢量或从截图重建标志。

## 颜色强度与语义

12 个候选配色，6 个模式；不强制更换主品牌色。`--brand` 保留准确主色，开放创意时派生对比色；`--locked` 使用中性底色与灰阶，并不派生未经批准的新彩色相，明确批准 `--accent` 时才保留该强调色。主题从风格继承原背景，品牌另有明确背景色则修改同一 token 并重新生成/核验派生角色。`expression.roles` 提供各颜色的图形填充、其上的文字、在页面底色上的文字，不能混用。原生图形组件使用 `legacy_kit_theme` 安全适配，禁止直接把亮黄填充加白字。强烈撞色用于封面/重点页，数据图使用直接标签、线型或图例辅助，不宣称色盲安全。相近色距离告警是启发式。实际图像、透明度、投影效果仍必须审查。

## 从既有参照页提取规则
为每个被读对象列出页码、对象 ID、页面家族、角色和用途。至少两张参照页使用 `reference`，另一张留出页标记 `holdout`。分别指定标题、副标题、品牌色块、Logo 或裁图；封面与内容页使用不同家族。审批事实填写在 `approval`，沿用的旧稿应标明候选参照。运行
```
python brand-engine/reference_rules.py brand.pptx samples.json rules.json --optical optical.json
```
样本格式为 `{"approval":"候选参照","scope":"正文讲解页","tolerance_pt":1.5,"samples":[{"page":2,"id":5,"family":"讲解","role":"title","use":"reference"},{"page":4,"id":5,"family":"讲解","role":"title","use":"reference"},{"page":6,"id":5,"family":"讲解","role":"title","use":"holdout"}]}`。光学记录由精排目录工具产生，与被提取的 PPTX 哈希对应。缺少这项证据时，只会给出文件内可查到的几何值。
输出为每项候选附上具体页、对象和覆盖值来源。颜色、字体或留白相互矛盾时保留所有候选；复用前先查看留出页的偏差与角色适用范围。工具读取首段首个正文字符段的样式，复杂混排、渐变颜色变化和内部组变换另行核对屏幕画面。主题颜色记录的是基础值，仍需结合页面上的明暗、透明度效果。测试用 `python brand-engine/test_reference_rules.py`。

## 渲染端实际用字

在项目里从标题、正文、数字和脚注各取真实文本，保留中英文、标点、数字和单位，给候选文字框设定稳定的对象名称。分别在设计端与目标端输出同一页的可检索 PDF。测试缺失字体时在副本里临时指定未安装的名称，或只在隔离的网页测试中移除首选项。记录两端软件与设备；HTML 复现只能代表浏览器渲染。

定义示例为 `{"page":4,"roles":{"sample-title":"title","sample-body":"body","sample-number":"number","sample-note":"footnote"}}`。用 `python brand-engine/rendered_fonts.py deck.pptx roles.json --pdf design design.pdf 4 --pdf venue venue.pdf 4 --out font-render.json` 读取 PDF 字形实际使用的字体、换行、首行基线变化与框外距离。坐标归一到页面，可跨导出比例比较。工具适合直接放在页上的未旋转文字框。缺字、转曲、重复文本歧义或抽取顺序不一致会列为未复核。软件自行回退后，检查真实数字和形态；需要稳定风格时显式采用双方可用且适合的字族，再导出复看。
