# 舞台演讲与会后阅读

同一份内容可以有现场、直播、超宽舞台和会后阅读等不同交付目标。用本模块在已有可编辑稿上生成新的 PPTX。它按项目给定的版式定位原生对象，保留原有图片、图表、嵌入数据与来源备注。脚本需要 Python 和 the local XML parser，辅助叠图需要 the local image library。

### 讲稿与画幅

每份讲稿声明原稿的 SHA-256，并按原演示顺序给每页写 `cues` 和 `flip`。一个 cue 至少包含 `trigger`（何时）、`action`（讲者做什么）、`spoken`（口播）和非负的 `pause_s`。可选 `reveal` 取本页原生对象 ID，表示一次单击出现。把连续两张高密度数据页设计为同系列时，可以在后一页说明 `intentional_pair` 的原因。独立的日期、数字、来源和措辞保留在已授权的项目内容中。

针对每个屏幕分别给出像素 `canvas` 以及 `pages[].objects` 的原生对象 ID 到坐标映射。所有框均为画布上的 `[左, 上, 宽, 高]`。用场地方提供的舞台图换算讲者框、拼缝、顶部保护区和直播字幕区，并把边界来源写入项目规范。本地模拟填 `approval: simulated`；场地方核可后才填 `venue-confirmed` 和 `approved_by`。竖立的人、屏幕拼缝或镜头预留发生变化时，需要重放样稿。

下面为一页输入示意。用源稿的实际哈希替换占位文字；对象号可以从 package-audit 的回执读取。

```json
{
  "source_sha256": "原稿 SHA-256",
  "pages": [{
    "cues": [{"trigger":"钟面上屏","action":"指向刻度","spoken":"请看钟面上的刻度。","pause_s":2,"reveal":3}],
    "flip":"观众看清刻度后切换。"
  }]
}
```

```json
{
  "name":"礼堂彩排","mode":"show","canvas":[1280,720],"approval":"simulated",
  "zones":[{"name":"字幕区","bounds":[0,624,1280,96]}],
  "pages":[{"objects":{"2":[80,135,490,100],"3":[680,90,500,400]}}]
}
```

在 `mode: readback` 的配置中，把口播中不可省略的解释补入 `pages[].caption`（`text`、`pt`、十六进制色值 `color` 和 `box`），关掉逐步出现后仍应读懂每页。原稿已有其他动画时，现场版要求先整理原有时间线；会后版可在核实全部对象的静态最终状态后指定 `resolve_existing_timing: verified-final-frame`。在表盘照片等真实证据旁保留出典。目标从舞台改为读者时，应按读者阅读次序重新排版。不要把超宽方案按横向比例整体拉伸。

### 制作与校验

```sh
python stage-engine/stage.py compose source.pptx cues.json show-profile.json show.pptx --report show.json
python stage-engine/stage.py compose source.pptx cues.json read-profile.json read.pptx --report read.json
python stage-engine/stage.py audit show.pptx cues.json show-profile.json --source source.pptx --report opened.json
python stage-engine/stage.py overlay render/4.png show-profile.json zones.png
```

正式交付前打开两份实际 PPTX，看看单击能否只出现预期内容，以及关闭动画后是否保留完整信息。报告逐页列出原生对象、文字、实际位置、示意图媒体、图表及嵌入工作簿指纹、渐变、显现顺序与备注检查。进入超宽场地时，另外生成该画幅。每个遮挡框的命中都列出页号和对象。现有检查限于幻灯片上直接放置的对象及组的外框。旋转对象、母版固定装饰、图像主体轮廓和真实讲者移动要配合蒙层看实图。直接对无备注母版的源稿调用时，先在编辑器中保存一页实际讲者备注以建立母版。

### 按讲稿编排原生对象动画

培训、路演、评审或答辩中，先确定听众在讲师推进前应看到什么，以及下一句需要揭示、对比或强调哪个信息。自动播放按口播定时另做彩排。阅读、归档或一眼即可看清的页面可以保持静态。先以完整静态页核对证据、方向和信息层级，再从中制作现场版。单步出现且需跨平台运行时可继续用上文的 `reveal`。

需要同次点击关联多个对象时，在 Windows 桌面 PowerPoint 上运行下例。命令需要 Python 和 the local XML parser，`-Python` 可指定解释器。静态原稿、输出各用独立文件。脚本按本页顶层对象的唯一名称绑定，也接受整组的名称。编排一组内的成员时，在原稿中将需要独立控制的对象分别命名。原有交互或动画所在页需在原时间线上协调编辑，其他页可照常处理。

```powershell
./stage-engine/native_motion.ps1 -Source static.pptx -Plan motion.json -Output live.pptx
```

```json
{"slides":[{"page":2,"beats":[
  {"cue":"请先观察基准读数，再看复测值。","effects":[
    {"target":"复测数值","effect":"fade","trigger":"click","duration":0.35},
    {"target":"复测图注","effect":"appear","trigger":"with"},
    {"target":"关联线","effect":"wipe","direction":"right","trigger":"after","duration":0.30}]},
  {"cue":"两次测量的差距集中在标记处。","effects":[
    {"target":"重点标记","effect":"pulse","trigger":"click","duration":0.24}]}
]}]}
```

每拍由一次 `click` 开始。同拍的 `with` 与前项同时开始，`after` 接在前项之后。可选 `delay` 和 `duration` 以秒计。用 `appear` 同时揭晓图片与图注，用 `fade` 引入结果，用 `wipe` 沿真实关系方向显现连接线（left/right/up/down）。短暂的 `pulse` 放大对象至 106% 再回到原大小，用于已经可见的重点。效果的数量由读者需要追踪的步骤决定。避免动画抢先给出答案，或让图注、箭头先于所属证据出现。持续阅读同一图表时保持标题和读数位置稳定。

可选的根字段 `source_sha256` 将计划绑定到某一稿。脚本用 PowerPoint 生成原生时间线，将时间线并入原稿，重开后核对对象、顺序、触发、方向和时长。有备注母版时会将逐击口令追加到演讲者备注；无备注母版的文件可按计划里的口令演示。源稿适合作为静态阅读稿，交付前另看有无初末状态叠字或仅靠口头解释的信息。讲师使用的播放环境中实际逐击放映检查首帧、每组揭示和末帧。单页 PDF 或编辑视图只能验静态画面。已有静态序列需要输出视频时使用 [motion.md](motion.md)。

使用 PowerPoint 原生对象动画编排分步出现、同时出现与局部强调。

### 可重放的排练记录

把讲者试读或经过注明的合成语音保存成 PCM WAV，文件按页号、cue 序号排列，例如 `1-1.wav`。分别录制每段，避免把同一段停顿同时写入音频和 `pause_s`。计算会列出触发、实测语音长度、约定留白以及翻页时点。单独记录麦克风和现场等待造成的偏差。

```sh
python stage-engine/stage.py rehearse cues.json recorded-cues --limit 90 --report timed-run.json
```

有时间限制时，为可压缩的段落写 `trim_option`。实录简版后写入 `short_spoken` 并提供对应的 `1-1-short.wav`，即可看到可验证的节省秒数。只有实录语音的时间可以对比；剪短时要保留事实和来源。
