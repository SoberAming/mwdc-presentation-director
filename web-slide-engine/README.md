# 从已确认的静态网页样页生成可编辑 PPT

客户或项目已选定某一张网页稿、认可可复用的图片与母版，并需要继续在 PowerPoint 中编辑时，使用此流程。先把原始材料固定在项目目录。将母版保存为普通 .pptx，保留所选布局，并准备一张空白目标页。现有稿件从副本中操作。

## 标出需要转换的对象

一个本地 HTML 文件包含一个按最终像素画幅定宽高的根元素 `data-slide`。其直接子元素按文档顺序分层，每个元素提供唯一的英文字母开头 ID 及 `data-ppt`。页面使用内联 CSS、绝对定位，画布起点为 (0,0)。

| 类型 | 源码约定 | 交付方式 |
| --- | --- | --- |
| text | 单一字型、字号、字重、前景色，明确行高、左对齐。纯文字可自动断行或用 br 分行。 | 一个原生文本框。逐行读取 Edge/Chromium 的实际文字范围，保留观测到的换行和行距。 |
| rect | 无内容的实心矩形。 | 可移动、改色、改尺寸的原生形状。 |
| image | 本地已授权的 PNG、JPEG，提供 alt。支持居中 contain、cover 或 fill。 | 原图嵌入，可替换。等比缩放或中心裁切记录在原生图片上。 |
| raster | 可列明原因的独立无文字装饰层，如多色渐变。 | 隐藏其他对象后单独采集该层，作为可移动的图片放回原位。原因、范围与最终图片指纹进入回执。 |

复杂文字要拆成已确认的独立对象，图表按专业图表流程另外制作。对于源文件中没有明确归属的可见元素，先确认应如何保留，再制作。仅用于本地静态页面的转换；脚本、联网加载、外部字体、交互状态、未登记图片和未明确批准的局部栅格化会终止转换。

## 记录本次批准范围

approval.json 中记录 `scope: html-slide-transfer`、`decision: approved`、选定依据 basis、画幅 canvas 与目标页序 page。html、template 和 assets 的每项包含相对路径 path、文件 sha256、批准标记 approved 和所依据的来源或授权 basis。图片另含 mime。raster 按装饰对象的 ID 记录其转为图片的具体原因。示例使用的批准依据必须来自真实任务或明确标出的内部样稿试验；缺失时保留待确认。

```json
{
  "scope": "html-slide-transfer", "decision": "approved", "basis": "项目已确认的版式及材料范围",
  "page": 1, "canvas": [1280, 720],
  "html": {"path":"source.html","sha256":"填入实际摘要","approved":true,"basis":"本次采用的网页样稿"},
  "template": {"path":"template.pptx","sha256":"填入实际摘要","approved":true,"basis":"指定母版及空白页"},
  "assets": [{"path":"sample.jpg","sha256":"填入实际摘要","approved":true,"basis":"项目自有示意图","mime":"image/jpeg"}],
  "raster": {"strip":"保留斜向多色渐变的视觉效果"}
}
```

## 生成与复核

需要 Python、the local XML parser、Node、the local browser automation backend 与 a local browser。使用宿主自带的依赖，或设置环境变量 PPT_CHROMIUM_PATH 指向本机 Edge/Chromium。工具仅读取批准目录下的资源，浏览器请求由内存中的批准文件应答。运行 `python web-slide-engine/html_slide.py approval.json 新输出目录`。

输出包包含可编辑 editable.pptx、浏览器实图 web.png、逐项测量 measured.json、局部装饰图片以及 transfer.json。回执包含输入和输出指纹、浏览器版本、每个对象的原生 ID、原生坐标及网页边界；所有文本按行回读，母版、布局和主题部件逐一比对文件内容。选择非空页时工具会要求提供专用空白页。其他页面继续保留。

用目标演示软件打开 PPTX，按与网页相同的像素尺寸导出。对照主标题是否仍为两行、文字笔画、原图裁切、色带和细分隔线；实际改一个字，保存并重新打开。文字框坐标一致不保证跨平台字形完全重合。字体替代、基线和抗锯齿差异应在目标环境记录。只有完成实机对照后，才能报告成稿的实际视觉偏差。

运行 `python web-slide-engine/test_html_slide.py` 检查授权边界、活动内容拒绝、原生文字及图片、局部装饰和受保护母版。该离线回归使用合成输入；实际页面另做浏览器和演示软件实测。
