# 关系、数据和证据页

## 选择可编辑逻辑图

在选型前用 `python scripts/find_model.py --relation 关系.json --grouped` 验证关系，并在既有图谱中查找适用组件。关系类型为 comparison、hierarchy、sequence、feedback、handoff。各节点填 id、label；各连接填 from、to、meaning。时序、反馈与交接还须提供包含所有节点的 order。反馈回边加 type=feedback；交接的节点另填 owner。二元比较填写 dimensions，双方 values 按相同维度给出内容，未知字段可以留 null。

示例：`{"kind":"handoff","order":["a","b"],"nodes":[{"id":"a","label":"接收样片","owner":"登记员"},{"id":"b","label":"核对编号","owner":"核验员"}],"edges":[{"from":"a","to":"b","meaning":"交付样片与编号"}]}`。按验证的节点、交接含义与方向使用原生文字和连接符。多方比较先用矩阵，含双亲的层级考虑关联网络。

## 可改数据的图表

原始数据能提供序列、类别、单位、统计期、出处、精度时，使用原生分类图表、嵌入工作簿与配套原生表格。目标客户端无法可靠编辑图表但需保留原始证据时，可放经过核验的原图并提供原始数据表，标明图像和数据表各自的编辑能力。含组合坐标轴、散点或地图的图表另行按其数据结构校准。

在目标页预留一张**单图组分类图表**、尺寸匹配的数据表及来源文字，给三个对象取独立名称。数据清单示例：

```json
{"page":2,"chart":"核验量图","table":"明细表","source_shape":"资料出处",
 "source":"登记台账（合成示例）","period":"2026Q3","unit":"件","precision":0,
 "additive":true,"categories":["七月","八月","九月"],
 "series":[{"name":"已核验","values":[18,24,21]}]}
```

运行 `python evidence-engine/chart_table.py 既有稿.pptx 数据.json --write 修订稿.pptx`。另存后以同一命令省略 --write 检查交付稿。数据、源表、原生数据标签与明细表同步。仅对 additive 明确为 true 的系列按类别求和；百分率、均价等指标须自行按口径确定。未知项进入 needs_source。新增类别导致表格尺寸变化时重新排版。共享图表或工作簿应先分离引用，再执行单页操作。直接在演示软件里手工改一个对象后，应重新执行核查或从源清单同步其他对象。

## 核对证据和阅读顺序

对需要审阅的页提供 page、原生 title 占位符名和按顺序排列的 order 对象名。claims 填结论对象 object、应出现的 text、figure、source_object，以及 source、date、unit 的可见文本。statuses 记录状态对象和可见文字。pictures 记录对象名、实际嵌入图像的 sha256、应出现在替代文字中的 alt_contains，以及需要保护的坐标轴或图例。

```json
{"pages":[{"page":3,"title":"原生标题","order":["原生标题","结论","研究图","资料出处"],
"claims":[{"object":"结论","text":"甲批4件","figure":"研究图","source_object":"资料出处","source":"抽检表","date":"2026-09-30","unit":"单位：件"}],
"pictures":[{"object":"研究图","sha256":"填写实际原图sha256","alt_contains":"甲批4件","protected_regions":[{"label":"横轴批次","box":[0.10,0.80,0.80,0.15]}]}]}]}
```

box 为**原图**归一化坐标 [左, 上, 宽, 高]。图像裁切和位于坐标轴上方的有内容对象会报告页码和对象。透叠、旋转、复杂轮廓等回到原生渲染目检。对阅读辅助要求严格的项目，将所有有信息的对象纳入 order，另外使用目标读屏软件做语音检查。

`python evidence-engine/evidence_review.py 成稿.pptx 证据.json` 回读文件。Windows 下可用 `evidence-engine/client_order.ps1 -Deck 成稿.pptx -Out order.json` 在注册的演示软件中读取对象真实叠放顺序，再加 `--client order.json` 核对。叠放顺序、可访问标题及文字标记属于可核查线索，语音播报仍需单独实测。
