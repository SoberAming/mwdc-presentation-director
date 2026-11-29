# 强视觉方向

先用同一份正文、案例材料和品牌约束打样，再确定跨页节奏。行业画像继续决定真实证据、合适构图和限制。视觉方向补充色板、字体层级、背景与原生元素，适合作为一套可编辑 PPT 的统一起点。

| 方向 ID | 封面与内页 | 字体与检视重点 |
|---|---|---|
| `editorial-book` | 封面以书籍跨页分配短标题和主图。内页把访谈、案例照片和引文分区，搭配来源档案签。适合品牌史、出版、社群和文旅。 | 中文衬线标题与无衬线正文。拉丁标题可用笔画对比清晰的衬线体。检查书脊处没有断行，正文列宽足够。 |
| `cinematic-stage` | 用单一画面焦点做发布与演讲。内页可留宽光域，高对比深色段用于短主张、台词或短视频脚本。里程碑用实际时间间隔。 | 粗重标题、大尺度数字，拉丁标题可用紧凑的无衬线体。检查人物、画面和字幕各自完整。 |
| `fabrication-lab` | 工件或设备横图与过程说明共页。工序与质检使用宽版布局、明确参考线和来源。适合制造、硬件与供应链。 | 中文稳定无衬线，参数、时刻与批次可用清晰的等宽字。检查细线、单位和原图尺寸。 |
| `beauty-studio` | 柔光、干净釉面与照片留白贯穿叙事。内页放材质特写、使用动作或门店实景，小做局部批注。 | 中文衬线标题与无衬线正文，拉丁标题可用衬线体，正文和数字可选同一清晰字系。检查实拍肤色与材质的呈现。 |

## 建立同一份项目设计令牌

~~~text
python design-system/tokens.py --style fabrication-lab --out work/design-tokens.json
python brand-engine/typography.py --style fabrication-lab --tokens work/design-tokens.json --texts work/role-texts.json --out work/design-tokens.json
~~~

`role-texts.json` 为角色到实文的映射。可用角色为 `hero`、`title`、`subtitle`、`body`、`label`、`footnote` 和 `number`。每一角色分别检查所需中文及拉丁字符的字体、字重、文件哈希与授权依据。使用 `--locks` 指定已批准的确切字体族，支持 `latin_number`、`cjk_hero` 等角色，也支持原有 `latin_title`、`latin_body`、`cjk_title`、`cjk_body` 锁定项。字体缺失时先检查候选回退；仍未通过时记录所需替代并在目标软件核验。只使用实际安装并经核验的字体文件，继续跑字号、断行和真实字体检查。

从目标环境的已批准字体中选候选。可变文件与静态文件分别检查；脚本选择经过直接字形抽检的静态文件。项目分发或嵌入时单独查所选文件的许可与技术限制。

## 背景与局部深底

~~~text
python design-system/tokens.py --style editorial-book --out work/book-tokens.json
python renderers/background_svg.py --tokens work/book-tokens.json --recipe book-gutter --strength moderate --quiet .07 .12 .40 .68 --out work/book.svg
python design-system/tokens.py --style cinematic-stage --out work/stage-tokens.json
python renderers/background_svg.py --tokens work/stage-tokens.json --recipe stage-pool --mode light --strength moderate --shade .08 .18 .36 .56 --quiet .55 .66 .38 .19 --out work/stage.svg
~~~

`book-gutter` 使用暖纸留白、平滑书脊分区和折页斜光。`stage-pool` 使用跨画幅主光、舞台暗部和下沿反射。制造路径可延用 `rim-light` 或 `precision`。美容路径优先比较 `satin` 和 `plaster`。公开证据页用 `solid`，或以 `--quiet` 指出整块图表、下方脚注与外标轴。背景和页模板保持在任务目录。

`--quiet` 以 `x y w h` 的画幅比例设置实色留白。 `--shade` 以相同参数为浅色页面增加独立深色区域，区域中的文字改用令牌 `themes.dark.text`，区外沿用 `themes.light.text`。两种区域的实色内核需要各有自己的空间。适用于大字、引文或图组，留出调和过渡所需的周边。背景示意使用纯矢量渐变且无需颗粒、噪点滤镜或栅格抖动。

## 生成画面元素

~~~text
python renderers/elements.py --tokens work/design-tokens.json --recipe timeline --positions 0 .25 .78 1 --width 620 --height 90 --out work/milestones.json
python renderers/elements.py --tokens work/design-tokens.json --recipe archive-label --width 250 --height 66 --out work/evidence-label.json
python renderers/elements.py --tokens work/design-tokens.json --recipe image-frame --width 450 --height 300 --format svg --out work/frame.svg
~~~

- 时间刻度、档案签与图像定位角均可输出原生重建数据。坐标使用点值，英寸坐标按 72 点每英寸换算。线条使用 `start_pt`、`end_pt` 和描边。矩形、圆及椭圆使用 `rect_pt` 和填色。标题、数据、图片实际内容与来源使用原生可编辑对象。
- 时间位置由核准日期的相对间隔决定。仅有步骤顺序时用标明顺序的流程节点。档案签填入已核实的标题、来源和日期。图像定位角旁的引用与说明使用 `caption_below` 锚点。SVG 路径可作为可移动图片插入，需要分件编辑时按 JSON 重建。
- 图表和证据版面保留轴、图例、刻度与来源的安全底。将背景与正文叠合后在目标软件实际打开、导出原图，并在正常阅读比例复核。检查局部深色框内外是否都清楚，图表颜色能否区分，图例与正文是否误落在高光中。
- 去噪检查覆盖整套背景：100% 查看平坦区和光线衔接。将空白处放大核对，避免颗粒、杂点或色带压过内容。发现块状噪点时重新输出平滑 SVG 或高分辨率无损 PNG，并在目标软件复查。

四种方向均可跨行业组合。制造交流会可使用发布方向，美容数据复盘可使用工艺式宽留白与原生数据布局。品牌规范与页面任务优先，审稿时锁住信息层级、颜色和证据来源，再比较视觉方案。

