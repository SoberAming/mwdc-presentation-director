# 从参考 PPT 提取和迁移视觉规律

1. 先看放映图，选两张具有代表性的普通内页，并说明听众先读什么。原生 PPTX 用 `python scripts/reference_style.py inspect reference.pptx --pages 2 3 --out facts.json` 取证。报告按放映页码、顶层对象 ID 列出版心几何、裁切百分比、显式字体、字号、字重、颜色和背景。共享母版、主题色变换、嵌套组合、图像内文字及最终渲染字面须结合母版与页图确认。只有截图或 PDF 时，将字体和动画标为待确认。
2. 把观察事实与设计判断分别记录。标明参考页和具体区块，说明字形、图文比例、冷暖或明度、留白、光影和翻页节奏怎样引导了当前读者。推断指定适用条件，例如并列比较应保持同级，唯一异常可用局部强调。
3. 用映射将选中的角色写入本项目已有视觉规格。比如 `{"typography":{"title":{"page":2,"object":4,"use_size":true}},"colors":{"ink":{"page":2,"object":4}}}`。指定色块的填充色时补 `"from":"fill"`。执行 `python scripts/reference_style.py apply --report facts.json --mapping roles.json --base project-spec.json --out new-spec.json`。已批准的目标品牌优先，仅映射允许调整的角色。对 unresolved 等不可直接复用的值，读主题或换用可测对象。字体需在目标端可用。
4. 用新文案、自己的图片和真实关系重新构图，按默认 build 生成可编辑页。并排看参考页与留出页，用缩览和目标尺寸检查首视对象、标题字面、版心、配色、裁切和关键差异。记录一项主动改变的设计及理由。用户拥有或获准复用原母版时，可选择保留母版、位置和既有资产的保真改稿路径。
要迁移版心，可在映射中给 anchors.left、anchors.right 或 anchors.title 指定参考页和对象 ID。左右分别测对象起边与末端到画布边缘的距离，按目标画布等比例换算。只有在参考对象确实占满相应版心时采用右边距。
