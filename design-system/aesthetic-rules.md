# Art direction: quality before style

## Establish the visual argument
1. Write the takeaway and intended response before thinking about form. Separate narrative role (cover/transition/argument/diagram/data/evidence/closing) from semantic relationship. Use the 22-family atlas for relationships; the style library controls visual expression only.
2. Compare two small visual concepts: which subject-specific symbol has genuine meaning? For GEO, search/evidence/visibility suggested a knowledge core, not a stock robot. Do not recycle this motif for unrelated industries.
3. Lock brand invariants. Choose one focal point, hierarchy, dominant color and restrained accents. A preset is a starting hypothesis, not a hard template or requirement to change the user's reference.
4. Create and actually render three calibration slides (hero, dense diagram/data, evidence). Test readability at thumbnail and presentation scale. Fix the design contract before expanding. No mandatory user confirmation when the brief is clear.

## Composition and texture
- Use large scale difference, purposeful negative space, contrast and consistent alignment. Preserve the safe area behind editable titles. Shape, edge and whitespace imply grouping; do not add borders or numerals unless meaningful.
- Use depth selectively. One material/lighting direction per motif; back faces softer, front faces clearer. Prefer 2.5D for conceptual spatial layers, flat for precise quantities. Restrict glow/shadow to visual assets; do not sacrifice label contrast. Avoid fake product screens and decoration that resembles evidence.
- Use CJK fonts appropriate for the brand and actually installed; no prohibition on common fonts. Body copy must be readable, not stylized. Use one or two coherent families and consistent weights. Keep key words and number-unit pairs together. Never add English pseudo-labels just for style.
- Differentiate cover/section/evidence/analysis. Hero covers can be bold; content pages must support comprehension. Avoid repeated central orbits, gradients, rounded cards, icon grids and giant decorative numbers unless the content genuinely warrants them.
- Palette roles come from the task token file. The brand seed is not automatically a readable text color. Use `primary_text`, `on_primary`, and `accent_text` for contrast-safe roles; verify actual composite backgrounds separately. Category colors require persistent meanings and labels. Do not use color alone to signal risk or outcome.
- Compare before/after with the reference and brief; preserve the approved story and brand facts. Review all output visually. An abstract programmatic image is illustration, not proof.

## Decision precedence
User's explicit requirements and source facts > rights/privacy and honest capability gates > approved brand contract > semantic correctness and editability > aesthetic preset and renderer preference. If a requirement is impossible, disclose and choose an honest partial result, not a misleading image or unapproved data change. Never import web UI interaction/animation rules into static PPT. No blanket requirement for asymmetry, motion, novelty or 3D.

## Existing components integration
Use `tokens.legacy_kit_theme(tokens, verified_font)` with `business_kit.draw` or `spatial_kit.draw` on **light** analytical slides. It maps the older palette's fixed white labels to contrast-safe blue/deep fills, while preserving the separate exact brand seed for logos and identity. Do not just pass a bright seed into legacy `blue`/`deep` (e.g. yellow or white). Check actual diagram pairs, not only the canonical theme. For a dark analytical page, explicitly redesign component role mapping and re-render; legacy kit is not automatically dark-mode compatible. For JS helpers, map their explicit color parameters to task tokens and check actual fills/foregrounds.
