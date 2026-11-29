# 持续维护视觉参考库

从[规则库模板](library.json)建立项目自己的视觉规则库，保存可定位的观察和验证结果。案例细节放在同一项目的记录中，按当前页的任务选用规则。

## 一次新增

1. 给新册分配案例 ID。记录短标题、阅读器页数、资产类型、作者层和材料权限。一次案例审核使用同一套页码。
2. 为每条新观察标注案例 ID、页码、作者层和可观察事实。涉及不同作者或页面任务时分别写观察。一册重复应用算一个案例来源。
3. 与已有规则比较。适用条件与机制一致时，署名追加观察。若只适用某类稿件或和已有建议冲突，把条件写清后分成不同规则。记录同一方法什么时候失效。同一汇编方复用的目录、页眉和章扉纳入同一编辑来源组。品牌原件的作者与源头需要独立依据。
4. 通过试排后更新状态，记录哪个项目、哪种软件、哪项通过，以及仍留待验证的环节。保持版本连续，更新顶层版本号和改动记录。

## 状态

| 状态 | 使用方式 |
| --- | --- |
| `observed` | 有页码依据。作为提案中的候选方向。 |
| `trial` | 至少一个项目通过对应试排。使用时带上验证范围和适用条件。 |
| `reusable` | 两个独立项目均通过，或至少一个项目实测通过且有来自不同案例和不同已确认来源组的观察。可在适用场景主动检索。 |
| `retired` | 被撤回、替代或失去适用性。保留原依据与退役理由，作为历史查阅。 |

状态要给证据留空间。编者的视觉组织规则能迁移到案例演示，并独立标注来源。试排通过指当前页面用途、受众和介质，跨现场或平台表现需要新的确认。

## 结构与录入

`library.json` 顶层包含 `schema_version`、`library_version`、`cases` 与 `rules`。案例含唯一 `id`、`title`、`page_count`、`source_kind`，可另加用途或材料权限。规则含唯一 `id`、`title`、`status` 及 `observations`。观察含 `case_id`、从 1 开始的 `pages`、`attribution` 和 `summary`。作者层可用 `editor`、`brand-artifact`、`author-commentary`。验证记录含 `id`、`project_id`、`result` 和 `scope`，结果为 `pass`、`partial` 或 `fail`。

案例的 `evidence_lineage` 可记录不同作者层已确认的来源组。例如 `{"editor":"publisher-01","brand-artifact":"original-author-08"}`。相同来源组用同一个 ID，哪怕文件名、页面或品牌不同。尚未独立核实的层级可省略。未确定作者层的内容留在案例观察中，择取后再入可晋级的规则证据。

在模块目录用本机 Python 运行。

```text
python tools/visual_library.py check library.json
python tools/visual_library.py append library.json new-observations.json
python tools/visual_library.py append library.json new-observations.json --write
```

新案例与新规则的录入文件形如 `{"case": {...}, "rules": [{...}]}`。第二条命令只预检。第三条才写入。

新手册为已有规则补充佐证时，在录入文件中增加 `"observations": [{"rule_id": "V02", "observation": {...}}]`。嵌套的观察使用本批案例 ID，其余字段与规则观察相同。`rules` 可为空。新建规则自己的观察写在该规则内。重复录入原样的观察会跳过，已有规则的验证状态保持原值。

变更规则状态时，按带证据的 JSON 差异修订并运行 `check`，同步保留原观察和已有验证记录。修订时核对案例说明中的页码和版本字段。
