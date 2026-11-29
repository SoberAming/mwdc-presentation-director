# 旧稿局部修订、可编辑性和结构回读

适用于真正的 PPTX 文件。Python 需要 the local XML parser，处理替换图片和运行合成回归时还需要 the local image library。输入的页号是演示顺序，对象号是该页的原生 ID；同名文本用页号和 ID 区分。

## 关键对象能改到哪一步

先声明业务上希望保留的对象能力，再对导出的文件做回读。示例意图可写成：

```json
{"objects":[{"page":3,"object":"4","expected":"chart-with-workbook","meaning":"客户需在演示软件中修改此图的数据"}]}
```

```sh
python package-audit/package_audit.py receipt output.pptx --intent expected.json --out receipt.json
```

回执区分原生文字、形状、组合的成员、表格、图表与内嵌工作簿、图片和矢量插图。校验图表时同时打开内嵌工作簿，找到工作簿和工作表引用。对象降级、丢失或缺少可读数据源会体现在对应页和对象的结论里。制作前还未分配原生 ID 时，可在生成草稿后登记 ID，以此份草稿作为批准的编辑范围。交付前，在实际接收端重开、改字并改一个数据点；保存后要核对图形、数据表及周边内容。静态插图的内部文字不具备独立改字能力。

## 只动指定对象

```sh
python package-audit/package_audit.py scope source.pptx --page 4 --object 3 --out title-scope.json
python package-audit/package_audit.py delta source.pptx revised.pptx --scope title-scope.json --out title-delta.json
```

范围记录锁定原文件指纹，页内保留未指定的对象、对象顺序与其余 XML；同时比较其他页、媒体、母版、备注和嵌入对象的部件字节。按原有精排工具修改标题并另存新稿。多个已批准对象用重复的 `--allow-object 页:对象号`；对部件级修改仅在预期会修改该部件时使用 `--allow-part 完整成员路径`。文件级允许范围不等于核准某一元数据或某个数值，关键数据仍需独立断言。

替换共享图片前，范围清单会列出引用原图的页面与对象，并预测新增媒体名称。选择一张 PNG/JPEG 后执行以下两步：

```sh
python package-audit/package_audit.py scope source.pptx --page 4 --object 50 --image approved.png --out picture-scope.json
python package-audit/package_audit.py replace-image source.pptx revised.pptx --page 4 --object 50 --image approved.png --expect-sha256 <原稿指纹> --out picture-result.json
```

替换过程为当前图片增加独立引用，保留原对象的框、裁切和共享原件；在临时副本上核查预期部件、对象范围与最终嵌入图片的指纹后，发布到新的输出文件。已经存在的输出不会被覆盖。换图后应检查真实裁切窗及其他引用页的渲染。含特殊效果、在线链接或 SVG 替代版本的图片转人工处理。

## 交付结构验收

`delta` 的 `introduced`、`pre_existing`、`resolved` 分别列出新增、原有、已移除的问题，能找到上下文时带页号和对象号。检查覆盖源关系与目标、成员类型登记、备注及版式引用、图表轴交叉引用、嵌入工作簿；远程关系仅列作待核验。零新增只表示这些特定检查通过；遇到未知对象、复杂图表、扩展 XML 或外部数据，仍需在接收端检查。编辑器整套另存可能改写无关部件，需要保留差分记录，不应整包放行。

运行 `python package-audit/regression.py 空的本地测试目录` 可用项目母版和合成数据生成四页可重放样本与预期回执。样本覆盖整页图片、图形模拟条图、真图表与工作簿、原生表格、备注和跨页共享图片。测试故意修改一处图表轴和一张图片的引用，要求分别定位到真实页和对象。它也检查局部标题改动和独立换图对旁页的影响范围。
