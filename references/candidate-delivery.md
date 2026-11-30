# 从试排到可编辑成稿

规格沿用 `editable-artboards/1`。普通制作请求可从 `examples/editable-artboards.json` 起步。把客户原话放进顶层 `request`，先明确谁要根据本页做什么，再把真实图、数据和文字排进相应对象。页的两套候选构图使用同一份内容和素材。用 `trial` 看过两种阅读顺序，写好 `choice` 和 `reason`，再让 `deliver` 生成入选稿。

```sh
python scripts/run_visual_spec.py probe
python scripts/run_visual_spec.py trial --artboards deck.json --page comparison --out trial
python scripts/run_visual_spec.py deliver --artboards deck.json --trial-receipt trial/trial.json --out delivery
python scripts/run_visual_spec.py check-delivery --pptx delivery/final.pptx --receipt delivery/delivery.json
```

## 背景、配色和字形

新稿设置 `design_intent: new` 并保留用户的 `request`。未声明意图、但提供原始请求的画板也走新稿默认。原模板保真与修订可声明 `preserve` 或 `revision`。新稿的版面限制用页级 `frame_lock` 登记，例如 `{"source":"existing-master","reason":"客户要求沿用母版的两栏比例"}`。允许的来源为 `user-request`、`existing-master`、`brand-guideline`。没有该来源的遗留 `frame_locked` 在新稿中会释放，标题框与照片框仍按已选构图写入。

普通开放内页的 `background` 是基色。自动模式用主题色和文字安静区生成柔光，密表、长文及全幅照片按阅读需要保留静底。由构建器生成的主文字、次文字和强调色会兼顾柔光两端的对比；显式品牌色角色和字色继续按作者规格进入成稿。纯底有具体目的时用 `surface: {"kind":"flat","reason":"便于比较物件本色"}`。如果开放内页全部被写成无说明的纯底，构建器恢复它们的自动选择。成稿收据在 `appearance[页名].design_decision` 留下实际取舍。

可选的顶层 `visual_design` 支持 `brand_color`、`paper`、`colors` 与 `type_direction`。经批准的品牌色优先，其次可取输入照片的中位色。颜色角色包括 `$ink`、`$muted`、`$accent`、`$brand`、`$paper`、`$light`、`$stripe`、`$stroke`。重要数据、判断或动作才使用强调色。在同一主题中，摄影页的背景可从主图取色，密表和证据页可以保持纯底。

按页用 `surface` 描述光源和阅读区。举例，`{"kind":"soft-light","color":"F5F3EF","light":"DDC8B6","focal":[0.8,0.24],"quiet":[0.04,0.15,0.52,0.62],"strength":0.45}`。坐标为画面比例，`quiet` 依次为左、上、宽、高。可选类型为 auto、flat、gradient、soft-light、paper、linen、precision 和 contour。给出内容或设计请求时，构建器会按文字区和页面密度选择背景。纹理与柔光由本地生成，网页和幻灯片嵌入相同像素。需要纯矢量的渐变可选 gradient 并提供角度。复杂材质降级时在收据中记录。正文、节点、表格和图表各自保留编辑能力。

`type_direction` 支持 neutral、editorial、technical。依据实际文字、目标机器安装的字族、字重和字形覆盖选择中文和西文。块级 `style.font` 指定中文，`style.font_latin` 指定西文。保留明确的品牌字体，并在交付机复核。相同字族可服务多种角色，选型实效看字面、数字、断行和投影可读性。

## 最终文件的证据

`deliver` 在新目录中保存 PowerPoint、试排记录、所选构图、背景和字体信息、对象清单与文件摘要。再次提交整套改动使用新目录。交付时可将文件改名，再对实际交出的文件运行 `check-delivery`。对必须使用外部构建器的局部改稿，用 `accept-external --pptx 修改稿.pptx --generator 构建器名称 --checks checks.json --out external-review`。收据会标明实际生成方式和检查范围。

可给 `deliver` 附加 `--checks checks.json`。独立检查可用 `python scripts/slide_reading_audit.py --pptx 成稿.pptx --checks checks.json --out review.json`。合约根节点为 `checks` 数组，可按指定页检查文字、表格、图例、刻度、线条及相邻页必须出现的判断依据。计数轴可设 `integer_ticks: true` 或指定 `major_unit`。实机仍需核对每页字面、行间距、图注、图片重裁和图表编辑后的可读性。

## 照片叠字的渐变遮罩

先按[照片与文字在同一画面](photo-and-type-composition.md)确定标题、实际图框与须保留的主体。将照片放在目标文字前面；文字框应完整落在照片框内。主体保护区使用对应构图的画板坐标 `[左,上,宽,高]`，和 `layouts` 的单位一致。必要时在试排前修改图框或标题位置。

```json
{
  "scrim": {
    "photo": "hero-photo",
    "targets": ["headline", "subhead"],
    "direction": "left",
    "protect": [[860, 105, 350, 460]]
  }
}
```

`direction` 表示遮罩较实的一边。可用 left、right、top、bottom，省略时从能在主体前消退的方向中选择覆盖较窄的一边。可另指定 `color`（六位 RGB）及 `strength`（0–1）。省略色和强度时，构建器根据裁切图像和实际文字颜色比较浅、深罩色，选择有足够对比的低强度。保护区逼近文字时，重新构图以给渐变留出空间。

HTML 试排与 PPTX 使用同一色值、方向、强度及停止点。PPTX 中的渐变为名为 `Photo text scrim` 的独立原生形状，照片和文字各自可编辑。收据的 `photo_scrims` 记录实际选择与估算对比度。该估计基于缩小后的照片和预计字面范围。用目标 PowerPoint 导出页图检查真实笔画、右侧亮部及主体；换图、改色或改长标题后重新校核。
