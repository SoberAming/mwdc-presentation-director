# 原生业务图组件

## 画图顺序

1. 用一句话概括这页的主要关系，再列节点、边、角色和共同轴。数字在绘制前核对单位、起止时间和分母。
2. 在可用版心内先排主干，再规划分支、交接和返程通道。并列卡片等权。真实判断逐个标出口。必要时拆出局部页。
3. 为关系类型定义线型。归属、审批、物品流和先后在一页同时出现时，分别标注。共享标准可使用带标题的连续区域。
4. 在可编辑成稿中检查原生对象、起止节点、箭头、交叉和文字净空。对照渲染复核阅读顺序及两侧留白。

## 调用与边界

`business_kit.draw(slide, kind, (x, y, w, h), spec, theme=None, prefix='unique')` 接收英寸尺寸与品牌主题，返回原生定向边。写清节点 ID，把 `slide` 按从 1 开始的最终实际页号加到边清单。示例见 `examples/batch-02/generate.py`。窄栏或长结论优先拆组，避免只缩字。

| kind | 写入 spec 的内容 | 核对内容 |
|---|---|---|
| roadmap | stages, caption? | 3–8 个阶段。折返方向、号与箭头一致 |
| tree | root, branches:[{title,items}] | 2–4 支，区分根、分支与末端节点 |
| matrix | rows, cols, cells | 2–4 行、2–4 列。行列标签对应交叉格与审查任务 |
| swimlane | roles, stages, actions, edges | 2–4 个角色、3–5 个阶段。只登记有任务节点的跨轨边 |
| decision | input, question, yes, no, yes_label?, no_label? | 维护两个出口的条件与去向。复杂嵌套可另行原生绘制 |
| journey | stages, tracks:[{name,values}] | 3–5 个阶段、2–4 条轨道。轨道内容数量与阶段一致 |
| mapping | headers, rows | 3 列，2–4 行。问题、动作和核验内容逐行对应 |
| exchange | roles, forward, back | 3 角色，两组各有两个明确载荷。有额外分支时按材料重画 |
| triad | factors, center | 3 个要素支撑一个结果。真实数据面积另用图表 |

列顺序用于阅读，连接线用于传递已被材料证实的关系。矩阵与根树可依靠视觉对齐和归属线；只要方向成立，再给边加箭头。让品牌色指向清晰的功能语义，并检查载荷文字、箭尖和节点边界在投影时仍能辨认。
