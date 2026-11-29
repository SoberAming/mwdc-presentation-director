# 按讲稿呈现图解

先选一个确实需要逐步读的关系。分层展开适合先总后分，分段揭示适合成对读数或先后步骤，局部聚焦适合新增结论、标注或强调笔画。每步都落在讲稿中的具体短语上。单页静态足够说明内容时，直接交付该页。

**可编辑序列**　制作同画幅的普通 PPTX，第 1 页作为开场，后续每页是一次揭示完成后的状态。保持现有对象位置，给目标对象和需要持续保留的节点设置唯一的原生名称。最后一页要能独立理解。按项目需要保留文字、连接与图片的原始编辑能力。线条和标注的布置要体现实际关系。该工具处理增量揭示和局部强调，跨页重排、摄影机位移和旋转对象另作视觉核查。

**画面来源与站位**　从此份 PPTX 真实渲染全部页面，使用输出目录中的 `frames.json`。画幅与 P1 舞台配置一致，并声明面部、字幕、顶部等实际需要保护的区域。未实采的区域标记为 `simulated`。程序会检查待展现对象、既有原生对象与区域的相交，并将每步的像素变化限定在所列对象范围内。

    python quality/render_evidence.py capture states.pptx render --engine native --width 1920

**时间线**　JSON 根节点包含 `deck_sha256`、`fps`、`duration_s`、`dependencies` 和 `steps`。例如，某一步可以写为：

    {"effect":"hierarchy","cue":"说到两种读数时","start_s":2.96,"end_s":3.84,"targets":["分支横线","左读数","右读数"]}

`effect` 可选 hierarchy、reveal、focus，分别在局部对象范围内向下展开、渐显或由局部向外强调。steps 依次对应静态稿第 2 页起的每一页。给开头、相邻动作和结尾留出停留帧；持续时间按指定帧率量化。用 `dependencies` 中的名称对标明应持续成立的语义关系，例如 `[["读数总称","左读数"]]`。关系必须无环；子节点出现时，父节点应已可见。脚本不代替人工审查标签、方向及事实。

    python stage-engine/motion.py states.pptx render/frames.json cues.json screen.json talk.mp4 --report motion-check.json --audio rehearsal.wav

提供对齐时长的 PCM WAV 可导出有声版，省略则输出无声版。使用本机 FFmpeg、ffprobe 和 libx264 编码器，可用 `--ffmpeg`、`--ffprobe` 指明路径。输出后实际解码开场、各动效中点、揭示完成和最终帧，比较全画面及目标区域；有声版核查音轨和口播波形的同步性。报告保留渲染、PPTX、时间线和输出视频的指纹。缺少视频工具时，交付已经核对的静态序列与最后一页。
