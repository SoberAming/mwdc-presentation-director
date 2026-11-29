# 按可见边界核对图注、文字和箭头

用于需要复核的局部。先从本次交付 PPTX 获取实际渲染图，圈定图片的可见边框、图注笔画、箭头与色块等部位。选区之间可有不同颜色。给主流程、反馈或辅助连线单独指定本页采用的线宽区间。相邻但语义不同的轮廓线、装饰线及边框单独处理。

```sh
python quality/render_evidence.py capture output.pptx work/optical-render --width 1600 --pages 4 5 7
python scripts/pptx_audit.py output.pptx --optics work/optics.json --out work/optical-result.json
```

清单中的 `render_receipt` 相对于清单所在目录。可同时传 `--edges` 复核实际箭头方向。另一次导出改用目标显示尺寸，重复实测并观察整页。屏幕宽度、箭头形状、卡片边框或字体变化后重新取样。真实设备放映距离另行目视核对。

下面给出清单写法。示例位置和颜色需要按项目中的实际对象更新。

```json
{
  "render_receipt": "optical-render/frames.json",
  "pages": {
    "4": {
      "regions": {
        "picture": {"box":[0.325,0.216,0.930,0.372],"color":"#CFDEF0"},
        "caption": {"box":[0.325,0.868,0.531,0.893],"color":"#1259B4","tolerance":55}
      },
      "checks":[{"id":"caption-ink","kind":"align","items":["picture","caption"],"side":"left","max_pt":1.2}]
    },
    "7": {
      "strokes":[{"shape":"primary-path","role":"主流程","range_pt":[3,3.5]}],
      "regions":{
        "card":{"box":[0.06,0.45,0.271,0.459],"color":"#EAF2FC"},
        "arrow":{"box":[0.246,0.475,0.305,0.501],"color":"#1259B4","tolerance":55}
      },
      "checks":[{"id":"arrow-tail-gap","kind":"gap","axis":"x","items":["card","arrow"],"min_pt":3,"stroke":"primary-path","min_widths":1.5}]
    }
  }
}
```

- `box` 为左、上、右、下四个坐标，按实际页图宽高归一化。选区只包含目标的相关同色墨迹，沿所测轴留出余量。可用整段文字、避开文字的卡片边线、与箭头颜色不同的节点轮廓取样。颜色来自实际渲染帧，容差为每个 RGB 通道的最大差值。颜色相近的无关图元、渐变和阴影若无法隔离，改用人工放大检查或项目专用测量。
- `align` 比较两个实际可见边界，支持四个方向，差值为第二项减第一项，记录像素偏差。`gap` 的两项按从左到右或从上到下排列，正数为可见留白，负数为所选边界侵入。箭头尖、箭尾应分别圈到真实的全宽笔画，变粗或改箭头比例后再运行。卡片核对外轮廓，字面核对笔画。一个清单可同时检查相邻多个端点。
- `balance` 使用三个有序区域，例如 `{"id":"middle-ink","kind":"balance","axis":"x","items":["incoming-arrow","middle-glyph","outgoing-arrow"],"min_pt":4,"max_difference_pt":2}`。它检查中间对象两侧的有符号净空，检查每侧是否足够并报告两侧差值是否超限。`gap` 和 `balance` 都可提供最大允许值 `max_pt`。阈值单位为幻灯片上的点，取样结果为实际导出像素。
- `strokes` 按本页角色实测指定顶层对象的显式轮廓线宽。线宽范围来自本次打样，不给全库规定统一粗细。通过 `stroke` 和 `min_widths` 可把净空下限设为该对象实际线宽的倍数。对于本就要接触端口的箭头，按设计选择零间距或检查指定端口。确认线宽表示阅读层级或有依据的数量，图例和正文不得造成流量含义误读。
- 检查只覆盖申报的位置、实际取样的颜色和方向。斜向距离、曲线穿越、复杂渐变、组合内或主题继承的线宽需另行核对。可辨识的正交折线路段可单独圈选，弯角、中间障碍和箭头方向还须对整根连线复核。自动检查的每个取样区域须先目视确认包含正确对象。同色遮挡不能凭结果自动区分。已有线条方向审查不直接检查光学净空。
- 缺帧、指纹不符、空选区、所测边界被选区裁断、线条继承宽度等都会返回失败。所有声明通过时结果为 `PASS_DECLARED_CHECKS_ONLY`。仅检查原生结构时保留旧的 `PASS_STRUCTURAL_ONLY`。

