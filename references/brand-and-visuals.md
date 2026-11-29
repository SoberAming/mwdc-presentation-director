# Brand and visual direction

## Reference-first brand contract

Inspect the reference file, not only its text extraction. Sample cover, chapter, content and dense data pages. Inspect `ppt/theme/`, `slideMasters`, `slideLayouts`, embedded media, color/font tokens and logo aspect ratio. Record what must remain invariant (logo, colors, clear space, name, content, evidence). When editing an original file, retain original slide masters, theme and layouts if the authoring path permits; verify after saving. When recreating a file, compare against the reference visually and state that it is reconstruction. Never claim exact matching based only on copying the logo.

Suggested contract (record in the single `DESIGN.md`; exact token values in `design-tokens.json`):

| Item | Decision |
|---|---|
| Audience & medium | Decision-maker / teaching / board / handout; distance and duration |
| Canvas & grid | 16:9 by default; 12-column grid or a simpler explicit unit; choose content margins by page family and verified projection needs |
| Color roles | Primary for brand, surface for backgrounds, text, muted, accent for focus, semantic status colors only if required |
| Type | CJK font with matching Latin family; 2–3 weights; explicit fallback, check installed glyphs |
| Signature motif | One recurring visual cue derived from brand, not random ornament |
| Rhythm | Hero → narrative → analytical → evidence; chapter pages provide breathing room |
| Evidence | Original screenshot/data/case; source pointers, redaction and use rights |
| Rebuild mode | Preserve / extend / reconstruct; confirm tradeoffs |

## Art-direction system

- Cover: large distinct promise + brand identifier + single focal subject. Usually asymmetrical, with one half intentionally quiet for text. Use a strong metaphor unique to subject, not a generic futuristic robot. Establish the visual key with this image.
- Section hero: keep the cover's visual materials and design grammar, vary the subject (method = layered progression; system = modular architecture; evidence = streams converging). Make the chapter title legible at glance.
- Analytical slide: prefer clean solid surfaces, restrained use of brand accents, native diagrams/charts. A hero background beneath dense text generally hurts clarity.
- Evidence slide: use actual screenshots or photos; crop to the decisive area and label what to read. Add context, date/sample if supplied and limitations. Preserve the original file too. If sources absent, reserve a clear placeholder labelled “待补真实截图”, or choose a text/diagram slide instead.
- Closing: echo cover motif; one action, relevant contact/URL. No fake QR code.

## Image generation brief (provider-agnostic)

Prepare one brief per unique asset: audience, aspect ratio, subject/metaphor, composition and safe area (e.g. left 48% quiet), materials, palette with HEX values, lighting, camera, style reference and prohibitions. Generate backgrounds without text, numbers, logos, dashboards, or invented evidence. Put official logo and editable copy on top in the PPT itself. For chapters, reference the chosen cover image as style anchor, not a random new style. Before insertion check crop, local luminance behind text, artifacts, false symbols, focal point, resolution and asset rights. Generate only images that solve a communication problem. Use V1.3 per-element asset router: without image generation, choose a suitable tested local SVG/HTML visual, approved existing media, licensed stock discovery where permitted or native visual; never pretend generated. For exact evidence, require approved authentic source.

Example: “16:9 enterprise technology hero; dark navy ground, brand-blue translucent geometric material inspired by approved emblem; right half a single knowledge-core motif and a few network orbits; left 48% low-detail uniform dark tone; no text, no invented product UI, no copied logo, no people; clean precise lighting. Match chosen cover in palette and material; keep top-left and bottom-left quiet.”

## Typography for Chinese enterprise decks

Default to available Chinese sans such as 思源黑体 / Noto Sans CJK SC / Microsoft YaHei (choose verified installed font and audience-compatible fallback). Use explicit font name, don't rely on theme fallback. Western numbers and English should have consistent weight and baseline; use tabular numerals when available. No awkward line breaks between digits and units, mixed fullwidth punctuation, tiny body text, or orphaned final character. Projected: title 32–44 pt, body 18–24 pt as targets; handout 14–18 pt if necessary. Adjust for reference and actual display, never shrink solely to fit. Use the V1.3 default of 4.5:1 for all generated text tokens; actual large titles also aim for 4.5:1, and any deliberate exception must be reviewed for projection readability. Photos/gradients need local inspection, not just palette math. No font files bundled; confirm rendering environment.

## Editorial anti-patterns

- Five successive identical 3-card pages; unnecessary badge/line/outline on every title; overdecorated gradient panels.
- Competing visual centers; hero graphic intrudes into subtitle; logo recolored/distorted; generic tech motifs on non-tech subjects.
- Half slide empty without deliberate focal composition, dense microtype, inconsistent spacing.
- Imagery of a fake dashboard labeled as a screenshot, decorative graphs implying unprovided metrics, screenshots so small no evidence is readable.

### Page-family content margins

For an existing deck, inspect a few approved pages of each role first. On a 13⅓-inch wide teaching deck, 2.3 cm (0.906 in) is a starting point for explanation pages. A wide table may need about 1.65 cm (0.65 in), or its original usable width. Confirm the result with the longest teaching title and a dense table. Give priority to the project’s approved reference, actual canvas and legibility.

Store the approved inches in `design-tokens.json → layout.margin_by_family_in`. Select `teaching` or `dense` once per applicable page; `layout.margin_in` supplies the general fallback. For custom canvas widths, supply the actual width and calibrate the margins. The planner accepts this layout as `content_layout` in the storyboard and `page_family` on individual slides. Explicit master/slot overrides take precedence. Leave existing cover or full-bleed compositions outside this adjustment unless their alignment is part of the brief.

With the editable presentation writer, pass `{pageFamily, layout: tokens.layout, slideWidthIn}` to the title helper as part of its theme. Use `contentFrame(pageFamily, tokens.layout, slideWidthIn)` for header rules and body columns. On existing slides, move related labels and their backgrounds together; retain icon and photo proportions. Check line wrapping at the existing font size, screenshot fidelity, and the real left edge of rendered title text.
