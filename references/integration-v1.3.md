# Integration decisions and conflict matrix

| Tension | Unified resolution |
|---|---|
| Frontend design distinctiveness vs. user brand/master fidelity | Source/approved brand invariants win. Novelty is brief-specific, not mandatory. No imported font bans, motion rules or generic UI chrome. |
| DESIGN.md vs. prior design-contract.md | One task contract named DESIGN.md; old name is alias. JSON is canonical for exact role values. PD format is local and not promised to be upstream-compatible. |
| Theme generation | One local OKLCH builder manages tones. Keep the seed separate from readable text variants. |
| New palette vs. native component semantics | `legacy_kit_theme` adapter for light analytical slides, preserves white labels on dark enough fills. Exact brand seed remains unchanged. Atlas topology and core primitives retained. |
| Stronger aesthetics vs. precision | Native/editable charts and semantic relationships, separate illustration layer. Decorative 2.5D not quantitative. No AI-generated evidence. |
| Web-based rendering vs. editable deck | HTML/SVG only for independent assets by default; native PPT authoring remains canonical. Browser adapter disables JS/network. |
| AI image availability vs. execution guarantee | Host capability states and permissions explicitly recorded; local probes do not pretend to enumerate host tools. Route per asset and reroute failed attempt. No keys or provider dependencies. |
| Stock selection vs. commercial/legal assurance | Stock route is discovery, not insertion. Item-level review and manifest gate before use; rights/attribution are not certified by metadata. |
| New aesthetic rubric vs. old G0–G4 gates | One rubric ≥85 plus ≥4/5 each dimension; no veto override. G0/G2 still independent. Review attached to final hash. |
| Optional 3D vs. offline availability | Host-tested a local 3D renderer only, otherwise use actual original SVG 2.5D or omit; do not claim 3D. |

Release regression checks relation-family retrieval and native edge audit against the current catalog and fixtures. No external Skill is executed by the default workflow. See `TEST-RESULTS.md` for the tested scenarios.
