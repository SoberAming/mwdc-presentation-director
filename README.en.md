# PPT Visual Director

[简体中文](README.md) · English

An agent skill for creating, redesigning, and reviewing editable PowerPoint presentations. It starts with what the audience needs to understand, compare, or decide, then turns the source material into slide plans, layouts, and checks on the finished deck. Use it for company introductions, business proposals, training, launch presentations, and existing decks.

## V2.3.0-rc.1 full candidate

[GitHub pre-release and validation notes](https://github.com/SoberAming/presentation-director/releases/tag/v2.3.0-rc.1)

Choose browser proofs or native construction per slide. Compare two reading orders with identical content, then build editable text, photos with crops, shapes, tables, charts with embedded data and attached connectors. Preview one ordinary slide first and use a held-out slide to test consistency. Run the bundled [example](examples/editable-artboards.json) using the trial, build and verify commands in the [artboard guide](references/editable-artboards.md).

## Published V2.2.0 baseline

The default build draws on 13 original pairs of consecutive slides. When readers need to inspect a detail, mark it in the source image and show a close-up. When comparing two regions from the same image, match their scale. When a record needs action, highlight it and keep the reason on the same line. See [three PowerPoint comparisons](references/brand-visual-learning/tradeoffs.md) and the [case selection guide](references/brand-visual-learning/case-use.md).

Both five-slide versions were exported from Microsoft PowerPoint. Sample text and picture edits survived reopening. Automatic selection in a fresh WorkBuddy session still requires a signed-in test for V2.2.0.

## V2.1.9-rc.2 candidate

The default build path reads viewing intent, places editable focal photographs and adjusts title geometry, framing and comparison emphasis. A package dependency check identifies slides affected by local edits. [Usage and verification](references/viewing-layout.md)

## V2.1.9-rc.1 candidate

Review an existing deck in display order, allocate trials by decision and misreading risk, fit record rows to the copy, and highlight selected data items. Measure reference slides and transfer approved type, colors and margins to a new editable slide. [Reference workflow (Chinese)](references/reference-reconstruction.md)

## Capabilities

- Turn a document, outline, or existing PPTX into a slide-by-slide plan with a clear visual hierarchy.
- Select flows, comparisons, matrices, or networks based on the relationship being explained. Keep text, nodes, connections, and tables native when they need to remain editable.
- Choose colors, backgrounds, imagery, captions, and spacing for the presentation context. Use approved fonts, masters, and colors for branded projects.
- Review both new and revised decks. Inspect text, cropping, tables, arrow directions, image boundaries, and visual pacing in the rendered output.

## Default visual choices and rendered review in V2.1.8

The editable PPTX entry point enables automatic backgrounds by default. It can generate subtle local lighting or texture for regular body slides from the project palette and slide role. If material generation fails, the builder writes a native gradient and records the reason. Quiet or locked backgrounds and specified images follow the project specification. Readback verifies the actual background and embedded media. [Build and verify a visual specification](references/visual-spec-build.md)

The same entry point checks the actual slide text and selects East Asian and Latin font families for headlines, nodes, and body copy. It records approved faces and any fallback. Review a regular body slide from the finished deck for reading order, background interference, and typography. The review binds those observations to the slide image and its PPTX file. [Review typography and the rendered deck](references/visual-spec-build.md#角色字体进入成稿)

## Project-authored masters and examples in V2.1.7

New decks can start from the project's own PowerPoint master. The diagram catalog uses fictional scenarios for 22 relationship families, with examples that include editable nodes, connectors, and charts. Choose the layout and reading focus for the new content when adapting an example.

The builder reads approved copy and a project visual specification separately. It can generate material and soft-light backgrounds locally, crop a project image around its focal point, and add editable geometric artwork. A hub diagram expresses several relationships to a central item. A two-axis matrix places items at the intersection of two conditions. Readback checks embedded backgrounds, native artwork, connector endpoints, and matrix axes in the resulting PowerPoint file.

Probe the host and verify the requested elements on a regular body slide before building the rest of the deck. The host must supply an approved file or a working image-generation tool for photographic or narrative imagery. Use a fresh WorkBuddy conversation to check automatic route selection in your environment. [Build and verify a visual specification](references/visual-spec-build.md)

## Visual direction and body-slide review in V2.1.4

Compare visual directions on a cover, a key explanation slide, and an evidence slide using the same copy, data, and imagery. Give the builder a project specification with the chosen margins, typography, backgrounds, accent roles, and layout choices that can vary by slide role. Apply those rules independently to a regular body slide that was left out of the trials. Reopen the deck in the target PowerPoint environment to check reading order, left and right margins, editability, and transitions between adjacent slides and across the full deck.

In a seven-slide pilot, the first body-slide draft drew attention to an exception. Moving the accent to the first required action made the intended reading order clearer and kept three parallel items at the same level. The V2.1.3 baseline’s high-contrast opening and closing slides still stood out more in a quick scan. Each project can choose its own typography, palette, and pacing for its audience and setting. [Read the trial and review workflow](references/project-delivery.md#同内容试排与独立内页复验)

## Native table alignment in V2.1.3

Center short statuses or row labels vertically when their role calls for it. Top-align multiline explanations to give each column a consistent reading start. Set alignment, row heights, and margins on the native cells. Open the finished deck in PowerPoint, export the page, and measure the visible text clearance.

An original store-opening checklist used a 5 × 3 native table to combine short statuses with two- or three-line explanations. All 15 cells passed the preset tolerances on the first 1920 × 1080 PowerPoint export. The top and bottom clearance of each of the four short statuses differed by one pixel. Each of the four multiline explanations started 20 pixels below its cell’s top edge.

[Download the editable example](examples/v213/native-table.pptx) · [View the PowerPoint render](examples/v213/native-table-preview.png)

## Install and use

[Download the full V2.3.0-rc.1 release candidate](https://github.com/SoberAming/presentation-director/releases/download/v2.3.0-rc.1/mwdc-presentation-director-v2.3.0-rc.1-full.zip)

**Codex.** Extract the full ZIP and place the entire `mwdc-presentation-director` folder in your project’s `.agents/skills/` directory or your user-level `~/.agents/skills/` directory. The folder should contain `SKILL.md` directly. In the Codex CLI or IDE extension, select it in the skill picker or mention `$mwdc-presentation-director` in a prompt. Restart Codex if the skill does not appear after installation. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

[Usage guide (Chinese)](docs/usage.zh-CN.md) · Version history, recommended models, Codex and WorkBuddy setup, and five prompts you can copy.

### Example prompt

> Use $mwdc-presentation-director to refine my existing PPTX into a 12-slide editable presentation. Preserve the brand, speaker notes, and source data. Check how short statuses and multiline explanations align vertically in the tables.

## Review the finished deck

Run the structural check locally. Replace the placeholder with your finished PPTX file.

```sh
python scripts/pptx_audit.py final.pptx --out structural.json
```

For table text measurements, export the slide from PowerPoint and record the cells, text regions, and tolerances you want to check. The report covers the marked regions. Review readability, cropping, and animation in the target playback environment before delivery.

```sh
python precision-engine/table_alignment.py page.png table-cells.json --out table-check.json
```

See the [skill instructions](SKILL.md), the [table alignment guide](references/table-alignment.md), and the [final deck review guide](references/quality-gates.md).


## License

This project is released under the [MIT License](LICENSE).
