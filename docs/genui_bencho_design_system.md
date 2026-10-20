# GenUI: Bencho as the design system

`/genui` opens the interactive component collection. Its 106 registry entries have
live previews, search, family filters and a direct **Open** action. Opening a card
uses that schema's defaults; it does not ask the grounder to guess the component.
Generated scenes use the same renderers and the existing props/action API.

## Source first

Twenty ACRE components use sixteen Bencho source blocks fetched through the MCP.
The original TSX and CSS snapshots live in `web/frontend/bencho/`. Their source,
retrieval date and licence are recorded in `bencho/provenance.json`. Preserve those
licence terms; these snapshots are embedded application dependencies.

| ACRE schema | Bencho block |
| --- | --- |
| task_list, interactive_checklist | checklist |
| accordion_card | faq-accordion |
| dropdown_select | fold-dropdown |
| text_input | label-input |
| tabs_card, segmented_control | tab-bar |
| file_tree | tree-view |
| sidebar_navigation | collapsing-sidebar |
| timezone_clock | world-clock |
| countdown_timer, pomodoro_timer | segment-timer |
| range_slider | range |
| tag_input | tag-input |
| reorderable_list | liq-arrange |
| expense_breakdown, budget_tracker | billing-card |
| bar_chart | stacked-bars |
| split_pane | resizable-panels |
| notification_center | toast-stack |

These are **source implementations with application adapters**, not a claim that
every configuration is pixel-identical to Bencho's demonstration. They reuse the
actual DOM, CSS, geometry, springs and animation code. `integrations.mjs` binds
ACRE data and removes demo behaviors: automatic task resets, invented chart data,
notification recycling, and similar showcase-only state. Necessary additions,
such as Pomodoro phases and tab panel content, sit outside the source block.
Long labels and narrow containers receive small fit adjustments.

For a future match, call `search_blocks` and `get_block`, inspect the data and
interaction contract, and then integrate the actual source. Do not implement a
visual approximation and label it as a source match. Build-time replacements
assert their anchors and fail when upstream code no longer matches.

## Rules for the remaining components

Eighty components use shared primitives in `components.tsx` and `design-system.css`.
The six diagram components retain the existing diagram engine and editor with
the shared palette applied, including refresh on theme changes. No registry entry
falls back to a JSON property dump.

* Bencho supplies the component geometry and motion. The palette is sampled from
  the user's **Traffic** screenshot (20 October 2026): background `#171717`, card
  `#262626`, controls `#333333`, white `#FFFFFF`, and chart colours `#9D7BF5`,
  `#5B8DEF`, `#9AB8DB`, `#F2C46D`. Negative/error data uses `#E5484D`.
  `application-theme.css` defines these base colours; neutral opacity and source
  motion effects remain. `palette.ts` cycles the four data colours, with dark tile
  labels and discrete heatmap bands. No extra categorical hues or teal ramps.
  Dark is the initial theme; an explicitly saved light preference is respected.
  Light mode reverses the same neutral colours and retains the exact accents.
  Source snapshots stay untouched; app adapters and overrides apply the palette.
* Use Inter at 400/500/600; text hierarchy comes from size, spacing and ink level.
  Keep monospace for actual code and diagnostic values.
* Default surfaces have no decorative gradients or elevation. Use restrained
  boundaries, 20 px card corners, concentric inner corners and 8 px spacing units.
* A control has one clear state transition. Retain source motion constants;
  custom controls use the shared easing and durations. Honor reduced motion.
* Color communicates data categories, selection or status. Avoid arbitrary
  colored badges, decorative emoji, uppercase metadata and nested card borders.
* Match data structure to layout: tables for records, aligned list rows for
  events, compact fields for input, and proportional plots for numeric data.
* Keep focus, keyboard operation and instance identity intact after scene updates.
  Empty input data must produce an explicit empty state.

Some Bencho demos do not match ACRE's actual contract. Its upload block animates
sample files over a simulated wire; ACRE's file control accepts real selections,
checks extensions/size and records local attachment metadata. It does not claim
to upload file contents. Likewise, media controls require a real source URL and
never animate a fake playback state. These are system designs, not source matches.

## Architecture and maintenance

The React bundle mounts inside the existing Python-served page. The semantic
registry, grounding pipeline and action engine are unchanged. `bridge.tsx`
debounces property updates and protects optimistic input against older server
responses. The page serializes actions, preserves mounted cards/focus, and ignores
actions from an earlier scene. Removed roots release effects and observers.

Library previews keep their own state. A viewport observer mounts only nearby
previews. **Open** creates an editable scene, and generated scenes use identical
renderers. Component counts come from the registry instead of hardcoded totals.

The source preview fits at mount, when fonts are ready, and when its available
width or stage height changes. It must never fit again because an animated child
changes height: that rescales the animation while it is running. Extra controls
such as Pomodoro phases count toward the reserved space. Billing's adapter fixes
the upstream 300 px frame / 340 px card mismatch, reserves its expanded height,
and lays out full currency amounts without wrapping; its original grid-row
transition and staggered lines remain intact. Vendor snapshots remain untouched.

Run in `src/acre/reference_app/web/frontend`:

```text
npm ci
npm run build
npm run typecheck
```

Commit `web/assets/` with source changes. Python serves allowlisted asset files;
production needs no Node process. React, motion, CSS, Inter and the diagram
renderer are bundled locally. The larger Mermaid bundle loads only when needed.
External images remain the image URLs supplied by the schema data.

Run browser contracts from the repository root:

```text
PYTHONPATH=src python -m pytest tests/test_genui_bencho_ui.py -q
```

The browser contracts enumerate every registered preview, check real source
options, task persistence, fast typing/focus, slider constraints, independent
instances, themes, responsive overflow and asset routing. Existing browser tests
use accessible checkbox roles rather than requiring native checkbox elements.
