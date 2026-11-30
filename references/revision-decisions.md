# 旧稿改版与关键段试排

整稿改版先按放映顺序导出原稿。运行 `python scripts/revision_plan.py 原稿.pptx --inventory review.json` 生成页号、文本线索和原稿摘要。对照实图，逐页填 action（keep、local、rebuild）、reason（指向事实或具体可见对象）及 scope（允许改的范围和需要保留的关系）。视觉修订沿用已定页序、数据和品牌。单页或只改字的任务只检查其影响范围。

在关键连续段落的 segments 写 pages、question、evidence、decision。用观众进入时的问题、支撑判断的现有证据、看完能采取的动作安排标题和信息出现的时机。运行 `python scripts/revision_plan.py 原稿.pptx --check review.json` 校验记录与源文件；独立读者看完后复述并指出依据，记录其实际回答。

试排预算沿用 review-engine/competition.py。在需要上下文排序的分镜页上提供 `review_need`，字段 decision、misread、evidence 各取 0、1、2（影响低、中、高），reason 写明听众会做的决定、可能混淆的事情或需同时核对的依据。保留 design_priority 的人工覆盖和旧稿的锁定范围。试排顺序与改稿页序分别处理。

记录页按实际字面和两栏宽度决定行高。用本机实际字族试最长标签、数字加单位和长说明；需要时调整栏宽、按语义分页。条形比较默认同组同色；若需要指出特定对象，可在内容页的 emphasize_items 列出该页 item ID，在 bars 样式给 comparison_color 指定其余柱的调色板键。灰阶或投影下仍应能通过标签找到同一对象。

交付同一 PowerPoint 环境导出的原版、可编辑优化版、逐页对应图；如有改序、拆合另注对应关系。留出一张普通页检验字体角色、强调色及版心是否能迁移。