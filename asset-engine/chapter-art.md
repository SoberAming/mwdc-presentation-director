# 单张章节图重做

在同一系列封面或章页中，保留已有的版式、文字、其余图像，只更新指定的概念视觉。适用于具有独立图片框、原生标题和专属留白的页面。照片实证、产品认证标识、数据图及品牌 Logo 继续使用原始授权文件。图片上叠放文字、分组旋转或已有非零图片裁切的特殊版式，另走实图核查。

## 建立生成任务

在项目内登记系列母图及现有图片。每张写上 `page, picture_id, native_text_ids, subject, purpose, previous_prompt, previous_version, asset`。其中 purpose 取 `chapter-concept`；asset 包含项目相对路径 path 和 sha256，必须与 PPT 中实际嵌入的图片一致。对从同一母图取得的多个取景，保留原生成说明、母图身份和取景记录。每次生成的事实与数量以真实运行记录为准。

项目 spec 含 `series, style, target_page, new_prompt, new_version, references`。references 中每条记录需要 `path, sha256, source, basis, generation_allowed`；提及出处与许可用于此次参考的依据。可使用没有参考图的独立概念生成，此时 references 是空数组。

    python asset-engine/chapter_image.py prepare before.pptx series.json --out plan.json

从 plan 读取当前图片框比例及标题保护区域，使用宿主已授权的生图工具，仅对该图片生成一次候选。将新文件保存在项目内。生成记录包含 provider、revision、实际发送的 prompt、reference_sha256s 和生成结果的 result_sha256。若宿主只给出工具名，按实际记录写，不猜底层模型版本。

## 选用与复核

把新旧画面并排检查主体、比例、光向、材质及限定用途。candidate 使用 `source, generation_record` 两个路径和哈希对象，另填 `use: chapter-concept, generator, prompt_version, selected_by, style_review, crop_review, use_review`。crop 为相对图像宽高的左、上、右、下坐标，完整画面记为 [0,0,1,1]。每个框的坐标以应用 EXIF 旋转的方向计算。裁切后的宽高比须与计划中的图片框一致。项目文件里的文字与数值保留在原生层。

    python asset-engine/chapter_image.py adopt before.pptx plan.json candidate.json after.pptx --out adopted.json
    python quality/render_evidence.py capture before.pptx before-frames --engine native
    python quality/render_evidence.py capture after.pptx after-frames --engine native
    python asset-engine/chapter_image.py verify before.pptx after.pptx plan.json adopted.json before-frames/frames.json after-frames/frames.json --out verified.json

spec 与 candidate 放在同一项目素材根目录。adopt 写入一个新的 PPTX，重建所选页单个图片对象的媒体引用。verify 比较两份文件并核对同一渲染器的全套截图；保护页须逐像素一致，目标页的变化须局限在图片框内。审美和事实用途仍由视觉审阅判断。
