# 项目打样、修订与交付

## 同内容试排与独立内页复验

需要决定整套视觉方向时，先锁定用来比较的页序、任务、文案、关系、数据、原图和画幅。至少选两个方向，各用相同的封面、核心讲解页和证据页试排，或选当前项目中承担这些任务的页面。字体、图文比例、裁切、背景或色彩应体现方向差异。用同一接收端及导出尺寸出图，先看讲解与证据能否读对，再看三页是否连贯。已有基线需要比较时，用同一批文案和素材出图。

把选中的方向写入项目 `DESIGN.md` 和可由构建器读取的项目设计规格。共享项写清画幅、两侧版心、标题与图注的对齐锚点、字体角色与字号、前景底色和强调色的含义、反相条件、反复出现的题头与页脚。注明坐标指文字框还是可见字面，区分显式效果和母版继承。可变项写到页面职责，例如图文比例、列数、正文组织、配图与否、裁切和分隔。分镜为每页写出希望观众先看到什么以及接下来的判断或动作；构建时读取共享项并按页面任务落实可变项。无图内页可用字重、细线或留白组织，同级事项共用可见基线，连线用于实际关系。首要动作和例外同时出现时，按当页阅读目标分配强调。

选一张未参加试排的普通内页。先把页文案、阅读任务和已选规则交给独立制作者，或从独立的制作上下文只读这些资料，完成后再看候选图。用目标 PowerPoint 或约定接收端重开并查看全尺寸页图，让读者指出第一眼看哪里、接下来怎么读，再核对双侧留白、字面、关系、非预期阴影及原生可编辑性。按最终顺序连看相邻页与整套缩略图，检查共有的标题位置和字形、节奏转折以及收束动作是否清楚。记录选中规则版本、实际观察和剩余取舍。执行偏差可按同一规则修订后重渲染；改变共享规则后，要换未试排的页面复验。无法使用目标应用时，标出实际接收端与未验证项。

## 用封面和内页选方向

用以下脚本核对候选角色与实图。候选和新页要能在接收端继续改字。

用 `quality/render_evidence.py capture` 生成真实渲染。把各候选的页号及原生对象 ID 填入配置，再将选中证据页的标题、主图和正文框写入项目设计规范。面积单位为全页面面积的比例。工作副本中使用相同画幅。

    python review-engine/direction.py select candidates.pptx frames/frames.json directions.json --choice B --out project-direction.json
    python review-engine/direction.py verify extended.pptx project-direction.json holdout.json --out extended-check.json

`directions.json` 的 directions 是按 A、B 分组的对象。每组有 cover 与 evidence 两行。每一行含 page、role、logical_id 及 objects（title、hero、body 对应的原生 ID）。不同候选同一角色使用相同 logical_id。根级 reason 填写实际选用理由。选择结果的 profile.slots 为归一化的左、上、宽、高。制作另一张尚未打样的证据页时读取此配置；以新 logical_id 和实际 ID 组成 `{"page":{…}}` 再核对标题起点、主图面积与中心、正文占比。此路径检查原生段落、原图数据与可解析连接关系；图表和复杂组合用独立的数据验收与实图审阅补充。

## 字体、背景、符号和证据

机制页承担主要讲解时，给 `directions.json` 增加顶层 `"inner_role":"mechanism"`，让所有候选都用 `cover` 与 `mechanism` 两行对照。证据页继续使用默认 `evidence`。把同一命题、同一主要对象和边及其载荷冻结后再试排。无法自动解析的原生关系用真实渲染和逐边清单核查。背景或字体的单变量试验保持同一版式，另见[关系图与内页选型](diagram-reading.md)。

视觉质量取决于最终画面。投影样张使用原稿里的中文、数字、单位和长英文；按[字体工具](../brand-engine/README.md)读取目标渲染结果和替代字体。背景可用纯色或无颗粒的平滑材质，图像纹理按项目另选；在实际标题、图例和 Logo 的位置比较局部。小图标按动作及使用场景检索，记录使用理由、来源和投影尺寸，见[背景与图标工具](../renderers/README.md)。

行业存在比较、父子、先后或跨角色交接时，先给出关系再选图形。原生图表、配套数据表和需要读屏或来源核对的证据页使用[关系、数据与证据工具](../evidence-engine/README.md)。制作演讲稿时，先把讲者动作与原始证据写入备注，再用不同画幅和讲者站位打样；讲者没有提供真实站位时标出模拟条件。见[舞台与会后阅读](../stage-engine/README.md)。

## 在真实截图上圈选一个对象

以一个工作目录保存版本和局部渲染。每条修改前从当前页导出批注页，拖动圈选，选对象与动作，保存 JSON。小段修改预览只重渲这页，最终交付时再渲整套。

    python review-engine/feedback.py init draft.pptx --project revisions
    python review-engine/feedback.py preview --page 4 --board review-page.html --project revisions
    python review-engine/feedback.py apply request.json --project revisions
    python review-engine/feedback.py export final.pptx --project revisions

换图请求需同时提供 `--image 核准原图.png`。移动使用占页幅的相对位移。改标题保留单一文本片段的原格式；多行富文本或带变换的组合需单独审查。每次提交保留来源版本、截图、圈选位置、对象、动作及输出文件指纹；重发原请求可查询已应用结果。目标输入或截图过期时，从当前版本重新圈选。交付前，在桌面演示软件中，核查新的整套输出与原稿保护范围。

## 单页和单图的专项交付

需要从网页样页交付 PPT 时，在[受支持的元素范围](../web-slide-engine/README.md)内复现，并用原生对象和渲染双重核验。重做章节图片按[单图换版方法](../asset-engine/chapter-art.md)确认目标和相邻页。演讲需要用揭示步骤解释关系时，从[时间轴与静态稿](../stage-engine/motion.md)选择相应交付格式。

## 完整版与轻量版

交付清单区分技能自带内容、项目内的客户文件/项目素材、以及轻量版略去的历史大样。新增第三方字体、图片和图标需要逐文件记录版本、来源、许可和再分发依据；没有依据的材料留在项目或以原创替代。发行工具只接受已核查的文件指纹。

    python release-engine/profiles.py inventory.json new-release-directory

WorkBuddy 上传包的根目录 `SKILL.md` 在 YAML frontmatter 中保留稳定的英文技能 ID，中文展示名为「PPT视觉总监」。核对中英文展示名和中英文描述均已写入最终 ZIP 入口，特别是平台解析使用的 `display_name_en`、`description_zh`、`description_en`。重新打包和浅层链接改写后再次读取实际入口。

轻量 ZIP 的 SKILL.md 在根目录，最多下一层目录。按最终 ZIP 全部成员的解压字节数之和验收，包含入口、映射和附加说明。发行目标严格小于 3,000,000 字节，为 WorkBuddy 显示的 3,145,728 字节上限留出余量。包内链接改写完成后重新核对实际总量。WorkBuddy 的入口可直接调度相同底层脚本，或在项目区还原常规目录以连续工作。发布前分别验证解包和运行，并记录轻量包省略了哪些历史样例、哪些归档回归需要完整版。
