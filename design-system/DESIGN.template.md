# DESIGN — presentation visual contract (PD 1.5 local format)

> Record the rationale and exceptions here. Keep the exact color and typography values in the project design tokens.

## Overview / Brand
- Audience, use (projected/handout), presentation purpose, approved reference, source provenance:
- Brand invariants (logo, exact brand colors, fonts, master/layout IDs, lock status):
- Visual proposition: subject-specific metaphor, one memorable visual idea, what it communicates:
- Design direction / rejected alternative and reason:
- Industry scenario when relevant, brief path, audience goal, cover subject, light/material, evidence sources and no-crop regions:

## Colors
- Token file path / light-dark assignment / semantic mappings / color expression mode, locked brand colors and approved accent flexibility:
- Approved exact colors / accessibility treatment (use alternate foreground or neutral surface; never silently recolor logo):
- Meaningful categorical/status colors, color-independent cues (labels, patterns, shapes):

## Typography
- Installed CJK/Latin families, seven role choices, exact file provenance/hash, static weights, sample coverage, authorized substitutions, target-host validation:
- Projection distance and title/body/label/footnote targets. If content does not fit, edit layout or split, not microscopic text.

## Layout & Spacing
- Canvas, approved left/right margins for each page family, baseline and column grid, text-safe areas, image focal coordinates, crop rules:
- Approved logo variants, master presence, page-role anchors, minimum optical height, clearspace, occupied rectangles, exceptions, contrast/background, logo-plan path:
- Direction trials: compare the same cover, analytical/logic and evidence content in the target viewer. Link the winning design specification consumed by the builder. Record shared anchors, styles, accent meaning and recurring details, then identify the layout decisions allowed to vary by page role. Name the unused ordinary page, its intended first read and its adjacent-page check. See [direction trials and transfer](../references/project-delivery.md#同内容试排与独立内页复验).
- For a batch-built editable deck, link the approved copy, machine-readable visual specification, build receipt and readback findings. Record the intended first read and target-render check for the ordinary slides. See [visual specification build](../references/visual-spec-build.md).
- Representative body pages: selected background and protected reading area; recurring meanings and matching icon names when useful. Link captions to their actual images or column, and name the subject group used to assess both margins. Record intentional offset and viewing purpose where relevant.
- Live presentation, when needed: initial state, speaker cue, named objects per click and final reading state. Store the detailed choices once in the storyboard or a linked plan.
- For a mechanism page, record what each edge carries, priority of each path, role/width in pt, endpoints, port versus outside gap, and full-size/thumbnail review. For evidence labels, record the visible picture edge or glyph used as the anchor. See [diagram reading](../references/diagram-reading.md).
- Page focus: use the storyboard to name the first visible detail and the audience task. Link the actual type, content-area allocation, quiet zone and color choices to that detail. Review the rendered sequence at thumbnail and target size. See [reading focus](../references/reading-focus.md).
- Rhythm map: hero, sparse explanation, analysis, evidence, transition, closing. Avoid identical compositions for successive different messages. Record storyboard / composition-plan / object manifest paths, role per slide, chosen and alternate layout, visual focal point, protected image box, master/Logo reservation, density risks and intentional repeated layouts. Keep approved slide order.

## Depth & Motif
- Pure color or texture by slide role, lighting/focal side, quiet regions measured from actual text and logo bounds, solid-versus-textured rendered comparison:
- Texture recipe and strength by page role, actual viewer/crop, gradient edges and contrast at projection/export size:
- Icon family, role and intended meaning, outline/fill choice, optical size, stroke and alignment, theme color role and when to omit an icon:
- Inner-page structural comparisons by content role, information reading path, evidence locations and occupied area:
- Representative inner-page trials: paths to the two same-content renders, where each approved color is used, flat versus local material, actual rendered title/body/number families, decision and reason. Holdout page and what remained readable there:
- Lighting/material rules, signature shape, perspective, shadow direction, allowed decoration intensity by slide role:
- No perspective distortion for measured charts. No implied quantity from decorative area/width.

## Assets & evidence
- `capabilities.json`, `asset-plan.json`, `asset-manifest.json`, private/public authorization, generated/real distinctions, attribution locations:
- Project-local background recipes and delivered variants, icon source/version/ID, approved changes, license and final embedded file:
- Native text and quantitative charts/meaningful relationships by default; decorative raster/vector images separately.

## Do / Don't
- Brief-specific rules and known exceptions:
- G0–G4 review; 100-point aesthetic rubric under G1/G3; hard vetoes independent of score.
