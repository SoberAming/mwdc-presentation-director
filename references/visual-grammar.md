# Semantic visual grammar

Select the layout by **relationship**, not by number of bullets. Write the slide takeaway, what a reader must notice, and the semantics of every visual before building. Do not change the underlying meaning just to fit a fashionable layout.

| Meaning | Preferred visual | Avoid / verification |
|---|---|---|
| Positioning, one claim | hero with visual metaphor, one proof statement | several competing illustrations |
| Independent capabilities | hub-and-spoke or editorial modules | arrows that imply nonexistent order |
| Ordered process | horizontal/vertical sequence or stepped path | wrong arrowheads; missing steps |
| Customer journey | stage path, swimlanes; separately labelled feedback | treating all stages as linear when they recur |
| Feedback / iterative process | directed loop, distinct dashed feedback edge | reversed closure, misleading double-head arrows |
| Hierarchy / maturity | layered pyramid, nested levels or tiered stack | quantitative funnel unless actual measures exist |
| Architecture / system | layers, input–engine–output, dependency graph | unrelated arrows; unexplained direction |
| Comparison | side-by-side, slope or grouped bars; same scale | visually unequal panels that bias conclusion |
| Composition | 100% stacked bars, labelled legend | percentages that do not sum to 100 unless explained |
| Quantitative change | paired bars/slope, time series with dates | invented intermediate points, arbitrary axes |
| Priorities | matrix/quadrant with defined axes, ranked list | arbitrary positions misread as numeric measurement |
| Evidence | annotated screenshot, document crop, comparison | invented UI and unsupported results |
| Timeline / milestones | anchored timeline with dates & deliverables | equal spacing pretending to represent unequal durations; label schematic if so |
| Attribution / conversion | pipeline or funnel with known stages | visual widths implying measured conversion when no numbers; distinguish illustrative |

## Edge contract

Use a directed graph as the source of truth, separate from the drawing. `examples/brief.example.json` shows one. For native straight arrows, create `edges.json` as:

```json
{"edges":[{"slide":2,"edge":"edge__plan__build","from":"node__plan","to":"node__build"}]}
```

Use globally unique object names within each slide (the editable presentation writer `objectName`). `from` and `to` name the native node shapes with their real bounds, not decorative shadows. Connectors should exit source boundary, arrive at target boundary; arrows must land on target side. Connect sequence and feedback distinctly. If you draw a curved/elbow connector, use a semantic manifest in storyboard and visually check every segment, since the bundled checker supports unrotated straight line geometry only. For unplanned native directed lines the audit warns when edges manifest is provided; manually review warnings. For reference/inherited slides without semantic IDs, label the arrows in a manual slide-specific edge checklist before approving.

### Why line direction bugs occur

OOXML normalizes geometry into a non-negative extent. If one only calculates min(x1,x2), min(y1,y2), abs(dx), abs(dy), the arrow may be placed at the lower-right endpoint even when the business relation requires left/up. Keep semantic source/target separate; set horizontal and vertical flips from endpoint deltas, use end-arrow, never infer from shape width sign. Use `scripts/design-kit.cjs` `arrow()` / `connect()`. Test all four diagonals and horizontal/vertical reversals with actual XML, and visually inspect them. A tail arrow is normally the end of a preset `line`; flipped transforms change where that end lands. Rotated or nested-group geometry is more complex; do not use the straight-line audit to certify it.

## Data discipline

Use editable native charts and tables for real data when possible, avoid decorative pseudo charts. Bar charts start at zero unless clearly justified; compare within same unit/scale, show units and time basis. A conceptual pyramid or funnel is a diagram, not measured area; label it accordingly. A percentage-point change is not a percent relative increase. Do not turn example data into real-case claims. Check sums, units, denominators, source and caveat on each slide.
