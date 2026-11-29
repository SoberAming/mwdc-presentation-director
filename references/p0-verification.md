# 实施与验收 · 1.9.0-preview.2

以下命令从技能根目录执行。客户文件、候选图片和本次渲染保存在当前项目。Python 脚本需要 Python 3.10 以上；图像检查使用 the local image library。命令中的路径和对象 ID 按实际任务替换。

## 建立回归样稿

将客户旧稿、舞台稿、同内容的多行业页各保存一份锁定基线，记录来源和可使用范围。发行包只配原创合成例。对目标页登记页序、稳定对象 ID，并决定哪些其他页应逐部件保持一致。原生图表会继续追踪嵌入工作簿。视觉回归在相同渲染器、字体和分辨率下比较。版本变化导致的差异先审查再更新基准。

    python quality/regression.py freeze examples/p0-native/fixture.pptx examples/p0-native/spec.json --out baseline.json
    python quality/regression.py compare candidate.pptx baseline.json --out replay.json

要保护画面，在定义里加 `"render_pages":[1,2]`，为每个版本从实际 PPTX 生成渲染凭据，再给两个命令分别加 `--render <该版本的frames.json>`。修订范围内的对象允许变化时，请定义为单独的视觉目标，避免把合法修改误报为回归。

## 旧稿、品牌与字头

从有依据的 2 张同类参考页选取稳定对象，另留 1 页独立验证。没有书面批准时记为候选来源。标出页族、对象用途、例外、冲突和许可范围。参看 [品牌规则](../brand-engine/README.md) 与[精确测量](../precision-engine/README.md)。先检查母版和当前页覆盖，再对参考页与修订页分别测实际可见字头。不同字形、两行标题和图文挤压需要在实图上作判断。

    python brand-engine/reference_rules.py reference.pptx brand-spec.json brand-rules.json --optical optical-reference.json
    python precision-engine/optical_titles.py project.pptx render-folder title-spec.json optical.json

按 [部件保护说明](../package-audit/README.md) 将允许改动的页和对象列明。将原生文字、表格、带工作簿的图表、分组形状、矢量插图、位图区分登记。对需要改数的图表，在可用的演示软件中实际修改数据并复开；注明所用宿主。单页换图先独立复制共享图片引用。

    python package-audit/package_audit.py receipt output.pptx --intent editable-intent.json --out editable-receipt.json
    python package-audit/package_audit.py delta old.pptx output.pptx --allow-object 4:5 --out protected.json

## 行业简报转成内页

调用 [行业简报](industry-visual.md) 后，把完整 `industry_brief` 与行业标识传入 [构图器](../composition-engine/README.md)。讲解和证据有不同阅读任务。已有明确页型约束时优先使用该约束。对新方向，锁定同一内容和素材来打样，再隐藏行业名称和色彩，检查首先看到的主体、对照路径和证据所在区域。

## 网络图像选用

先运行原有的[来源检索](web-image-research.md)，复核原始发布者和许可。对可用候选提供项目内原图及焦点，用真实标题区及图框查看试裁。输入格式如下，框坐标为画幅比例的左、上、宽、高，焦点取原图的比例坐标。一个项目可比较多个候选。

    {"role":"generic_photo","canvas":[1280,720],"slot":[0.55,0.1,0.4,0.8],"title_zones":[[0.05,0.1,0.45,0.15]],"candidates":[{"id":"tool","path":"images/tool.jpg","focus":[0.5,0.45]}]}

    python asset-engine/photo_use.py trial photo-job.json trial
    python asset-engine/photo_use.py bind draft.pptx trial/trial.json asset-manifest.json --asset tool --page 3 --object 7 --reason "两件工具及尺度参照均完整" --out selection.json

`trial/choices.jpg` 是并排试裁，红框标出标题区。使用选中后的裁切 PNG 按原框嵌图，保持比例。最终绑定检查对象、位置、裁切、二进制媒体、清单及所需署名；未支持的组合变换需人工叠图复核。企业产线实证另须有可追溯的原件授权 `owner_approval`。无候选时输出可行的替代，权利未明的候选停在审查阶段。

## 与实际像素关联的审稿

从最终 PPTX 输出到**新的**目录。可选 `--engine native`（Windows 的本机演示软件）、`libreoffice`（需本地演示导出及 PDF 转图能力）或 `artifact`（需宿主已提供演示渲染能力）。版本和字体记录在项目。相同修订的前后使用相同渲染器和输出宽度。

    python quality/render_evidence.py capture final.pptx qa/final --engine native
    python quality/render_evidence.py region qa/final/4.png --box 0.04 0.09 0.65 0.21 --out qa/title.png

整套审稿沿用八维评分，并为每维的 `observations` 填写实际观察 ID。报告的 `render_receipt` 相对报告目录；各观察填写 `id, slide, region, region_sha256, observed`。区域是比例坐标的左、上、右、下。修复记录还要填 `kind: repair, change, before_slide, before_region, before_region_sha256` 和报告级 `before_deck, before_receipt`。用已检查像素生成裁切指纹。

    python quality/review_check.py final.pptx qa/review.json
    python quality/render_evidence.py verify-regions final.pptx qa/repair-observations.json

只审指定区域用第二条；此结果只覆盖列出的观察。完整评审须另读所有页面并判断语义、真实性和审美。更换文件或截图后重新渲染。
