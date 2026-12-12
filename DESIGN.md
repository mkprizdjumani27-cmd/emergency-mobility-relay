---
name: Emergency Mobility Relay
description: A flood situation report for Hyderabad, Sindh, set in the colours and grid of Sindhi ajrak cloth.
colors:
  indigo-950: "#11163a"
  indigo-900: "#1a2152"
  indigo-800: "#252e68"
  indigo-700: "#303c85"
  indigo-600: "#4251a3"
  indigo-400: "#8790c6"
  indigo-200: "#c7cce6"
  indigo-100: "#e2e5f3"
  indigo-50: "#f0f1f8"
  madder-700: "#8a2420"
  madder-600: "#a6302b"
  madder-200: "#ebc3be"
  madder-100: "#f7e3e0"
  haldi-700: "#7a5008"
  haldi-500: "#c08a2a"
  haldi-200: "#ecd7aa"
  haldi-100: "#f7eedb"
  ink-900: "#141729"
  ink-700: "#2a2e44"
  ink-500: "#50556f"
  ink-400: "#646985"
  n-300: "#cacddb"
  n-200: "#e0e2ec"
  n-100: "#f3f4f8"
  n-50: "#f8f9fc"
  white: "#ffffff"
  rail-text: "#e8eaf6"
  rail-muted: "#a7add3"
  map-ground: "#f1f2f7"
  map-water: "#d6dcef"
  map-road-major: "#5f6ab0"
  map-road-mid: "#8d96cc"
  map-road-minor: "#b9bfe0"
typography:
  display:
    fontFamily: "Bricolage Grotesque, Hanken Grotesk, system-ui, sans-serif"
    fontSize: "clamp(26px, 2.6vw, 34px)"
    fontWeight: 720
    lineHeight: 1.12
    letterSpacing: "-0.02em"
  lead:
    fontFamily: "Bricolage Grotesque, Hanken Grotesk, system-ui, sans-serif"
    fontSize: "clamp(18px, 1.55vw, 21px)"
    fontWeight: 550
    lineHeight: 1.42
    letterSpacing: "-0.01em"
  figure:
    fontFamily: "Bricolage Grotesque, Hanken Grotesk, system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "-0.015em"
    fontFeature: "\"tnum\""
  headline:
    fontFamily: "Bricolage Grotesque, Hanken Grotesk, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 640
    lineHeight: 1.25
    letterSpacing: "-0.012em"
  title:
    fontFamily: "Bricolage Grotesque, Hanken Grotesk, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 620
    lineHeight: 1.3
    letterSpacing: "-0.005em"
  body:
    fontFamily: "Hanken Grotesk, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "\"tnum\""
  body-sm:
    fontFamily: "Hanken Grotesk, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "13.5px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "\"tnum\""
  label:
    fontFamily: "Hanken Grotesk, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "12.5px"
    fontWeight: 400
    lineHeight: 1.5
  button:
    fontFamily: "Hanken Grotesk, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "14.5px"
    fontWeight: 600
    lineHeight: 1
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, monospace"
    fontSize: "11px"
    fontWeight: 600
    lineHeight: 1
rounded:
  block: "4px"
  badge: "5px"
  sm: "6px"
  md: "9px"
  lg: "12px"
spacing:
  repeat-gap: "6px"
  stack: "14px"
  panel-x: "18px"
  page-gap: "26px"
  main-x: "36px"
  rail-gutter: "48px"
components:
  button-primary:
    backgroundColor: "{colors.indigo-700}"
    textColor: "{colors.white}"
    typography: "{typography.button}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-primary-hover:
    backgroundColor: "{colors.indigo-800}"
  button-secondary:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink-900}"
    typography: "{typography.button}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-secondary-hover:
    backgroundColor: "{colors.n-50}"
  segmented:
    backgroundColor: "{colors.n-100}"
    rounded: "{rounded.md}"
    padding: "3px"
  segmented-option:
    textColor: "{colors.ink-500}"
    rounded: "{rounded.sm}"
    padding: "5px 11px"
  segmented-option-active:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink-900}"
  rail:
    backgroundColor: "{colors.indigo-950}"
    textColor: "{colors.rail-text}"
    padding: "22px 18px 18px 18px"
    width: "248px"
  nav-item:
    textColor: "{colors.rail-text}"
    rounded: "{rounded.sm}"
    padding: "8px 10px"
  nav-item-active:
    backgroundColor: "{colors.indigo-900}"
    textColor: "{colors.white}"
  panel:
    backgroundColor: "{colors.white}"
    rounded: "{rounded.lg}"
  lead:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink-900}"
    typography: "{typography.lead}"
    rounded: "{rounded.lg}"
    padding: "18px 22px"
  figure-cell:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink-900}"
    typography: "{typography.figure}"
    padding: "14px 18px 15px"
  badge-served:
    backgroundColor: "{colors.indigo-100}"
    textColor: "{colors.indigo-700}"
    rounded: "{rounded.badge}"
    padding: "0 8px"
    height: "22px"
  badge-cut:
    backgroundColor: "{colors.madder-100}"
    textColor: "{colors.madder-700}"
    rounded: "{rounded.badge}"
    padding: "0 8px"
    height: "22px"
  badge-seat:
    backgroundColor: "{colors.haldi-100}"
    textColor: "{colors.haldi-700}"
    rounded: "{rounded.badge}"
    padding: "0 8px"
    height: "22px"
  badge-never:
    backgroundColor: "{colors.n-100}"
    textColor: "{colors.ink-500}"
    rounded: "{rounded.badge}"
    padding: "0 8px"
    height: "22px"
  block-reachable:
    backgroundColor: "{colors.indigo-50}"
    textColor: "{colors.ink-900}"
    rounded: "{rounded.block}"
    padding: "8px 9px"
  block-cut:
    backgroundColor: "{colors.madder-600}"
    textColor: "{colors.white}"
    rounded: "{rounded.block}"
    padding: "8px 9px"
  block-never:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink-900}"
    rounded: "{rounded.block}"
    padding: "8px 9px"
  block-alloc:
    backgroundColor: "{colors.haldi-100}"
    textColor: "{colors.haldi-700}"
    rounded: "{rounded.block}"
    padding: "8px 9px"
  block-alloc-fill:
    backgroundColor: "{colors.indigo-700}"
    textColor: "{colors.white}"
  table-head:
    backgroundColor: "{colors.n-50}"
    textColor: "{colors.ink-900}"
    padding: "9px 14px"
---

# Design System: Emergency Mobility Relay

## Overview

**Creative North Star: "The Ajrak Sitrep"**

A flood situation report printed on Sindhi ajrak cloth, the block-printed textile of Hala and Matiari beside Hyderabad. The structure is a sitrep: a dated masthead, one sentence a reviewer can repeat, a strip of key figures, the real road network, numbered steps. The material is the cloth: an indigo-dyed rail, a printed border band of madder diamonds and resist dots, a pale indigo-tinted resist ground, and white sheets laid on it. Each of the cloth's three dyes carries exactly one meaning on the data: indigo is served and routed, madder is cut off or closed, haldi is the fleet running out of seats.

Density is operator-grade under a demo-first surface. Panels are flat white sheets on 1px hairlines; there are no panel shadows. Hierarchy comes from type (a warm grotesque display for sentences and figures, a plain grotesque for UI, mono for identifiers) and from the dyes, never from decoration. The one recurring ornament is the ajrak band, and it is printed at the cloth's own scale, never stretched into a background.

The signature is the block repeat: each pickup point is a square block, printed onto the page row by row like a woodblock pressed across cloth, coloured by its flood status, and on the allocation screen filled from the bottom with indigo by the share of its people served. Blocks link by hover and focus to square pins on the map. Numbers roll on an odometer drum when they change.

**Key Characteristics:**
- Indigo rail edged by a printed ajrak band; indigo-tinted ground; white sheets; 1px hairlines.
- Three dyes, three meanings: indigo served, madder cut off, haldi seat shortfall.
- Bricolage Grotesque sentences and figures, Hanken Grotesk UI, JetBrains Mono ids, tabular numerals everywhere.
- The pickup block repeat with resist-dot print as the signature component.
- Motion as printing: stamp, roll, rise, draw-on; all gated by reduced motion.

## Colors

Three natural dyes on an indigo-tinted ground: deep indigo for structure and success, madder red for loss, turmeric haldi for shortage.

### Primary
- **Ajrak Indigo** (`indigo-700`): the action and "served" colour. Primary buttons, people-served fills, vehicle routes on the map, served badges, figures with good news, the strong emphasis in the lead sentence. It hovers to **Deep Dye Indigo** (`indigo-800`).
- **Night Indigo** (`indigo-950`): the rail, the cloth's ground dye, the dark field of the ajrak band. Raised rail elements (active nav, pressed scenario) step up to `indigo-900`.
- **Focus Indigo** (`indigo-600`): focus outlines and the hot-block ring; also the dashed study-area outline on the map.
- **Pale Indigo washes** (`indigo-400`, `indigo-200`, `indigo-100`, `indigo-50`): resist-dot print and block borders (`indigo-200`), served badge and active run-phase backgrounds (`indigo-100`), reachable block ground, map frame and hot table row (`indigo-50`), baseline chart series (`indigo-400`).

### Secondary
- **Madder Red** (`madder-600`): cut off and closed. Cut-off blocks and pins, roads marked closed (dashed), the pulsing closure ring, the 3px top edge of an alert lead, the madder diamond in the ajrak band and the brand mark. Text on light madder uses **Deep Madder** (`madder-700`) on `madder-100`; borders of error states use `madder-200`.

### Tertiary
- **Haldi** (`haldi-500`): not enough seats or vehicles. UI fill only (3.04:1 on white, never text): unserved chart series, the seat segment of the demand bar, the hatched fleet segment. Text is **Deep Haldi** (`haldi-700`) on `haldi-100`, which also grounds waiting allocation blocks and simulated-data warnings; `haldi-200` draws their borders and dot print.

### Neutral
- **Ink** (`ink-900` strong text and headings, `ink-700` body text, `ink-500` muted, `ink-400` quiet and "never reachable"): every neutral is tinted toward indigo.
- **Resist Ground** (`n-100`): the page background, segmented-control track, delta and plain badges, bar track.
- **Sunk Sheet** (`n-50`): table headers, row and secondary-button hover.
- **Hairlines** (`n-200` default border, `n-300` strong border under table heads, around secondary buttons and dashed never-blocks).
- **Sheet White** (`white`): every panel, figure strip, lead and step strip.
- **Rail text** (`rail-text` on the rail, `rail-muted` for its secondary lines, 7.97:1) and the rail hairline `rgba(232, 234, 246, 0.12)`.
- **Map basemap** (`map-ground`, `map-water`, and three road weights `map-road-major`, `map-road-mid`, `map-road-minor`): the OSM network is redrawn in indigo tints so vehicle routes and closures read above it.

### Named Rules
**The One Dye, One Meaning Rule.** On any data surface (figures, blocks, pins, badges, bars, charts, lead sentence) indigo means served or routed, madder means cut off or closed, haldi means not enough seats or vehicles. No dye is borrowed for emphasis or decoration. The rail and the ajrak band are cloth, not data, and print all three dyes as ornament.

**The Semantic Roles Rule.** Components read the semantic custom properties (`--accent`, `--cut`, `--seat`, `--served-bg`, `--text-muted`...) declared on `:root`, never the raw primitives, except inside the block repeat and key swatches where the dye itself is the content.

**The Haldi Never Speaks Rule.** `haldi-500` is a fill. Any haldi text is `haldi-700` on `haldi-100` (6.11:1).

## Typography

**Display Font:** Bricolage Grotesque (with Hanken Grotesk, system-ui)
**Body Font:** Hanken Grotesk (with system-ui, -apple-system, Segoe UI, sans-serif)
**Label/Mono Font:** JetBrains Mono, weights 500-700 (with ui-monospace)

**Character:** Bricolage's slightly wonky, ink-trapped grotesque carries the sentences and the numbers people repeat; Hanken stays out of the way for controls, labels and tables; mono marks anything that is an identifier (pickup ids, vehicle ids, hospital ids, nav numbers).

### Hierarchy
- **Display** (720, clamp(26px, 2.6vw, 34px), 1.12, -0.02em): the masthead question or screen title, one per page, balanced wrap.
- **Lead** (550, clamp(18px, 1.55vw, 21px), 1.42, max 78ch): the one repeatable sentence. Strong spans take weight 650 in indigo; emphasised loss spans take madder.
- **Figure** (600, 26px, 1.15): key-figure values; unit in Hanken 500 14px quiet. Block counts use the same face at 650 22px/1.
- **Headline** (640, 20px, 1.25): section heads between panels. Step titles use 620 17px/1.3, empty-state titles 620 18px.
- **Title** (620, 16px, 1.3): panel heads; scope column heads at 620 15px.
- **Body** (400, 15px, 1.5): running copy; masthead subline at 15px muted, max 74ch. Secondary copy 14px; tables 13.5px with 650 12.5px heads.
- **Label** (400-600, 12.5-13px): figure labels (13px muted), notes, keys and meta rows (12.5px). Rail labels 600 11.5px muted.
- **Mono** (600, 11px, 1): block ids; inline `.mono` runs at 0.9em, -0.01em; nav numbers 500 11px.

### Named Rules
**The Tabular Everywhere Rule.** `font-variant-numeric: tabular-nums` is set on `body` and on chart text; numbers never jitter when they roll or update.

**The Sentence Face Rule.** Bricolage is for sentences, titles and figures only. Controls, labels, tables and notes stay in Hanken; no uppercase-tracked labels anywhere.

## Layout

A two-column shell: a sticky 248px indigo rail and a main column (`minmax(0, 1fr)`), with 48px of left padding on main so the ajrak band on the rail's edge has room. Main pads 30px 36px 40px; the page is a single grid capped at 1320px, centred, with 26px between blocks.

Page order is fixed by the sitrep: masthead (dateline row, display title, subline, ajrak hem), lead sentence panel, key-figure strip (`--cols`, five on the briefing), then map at roughly two-thirds beside a 380px pickup panel, then numbered steps and scope. Inside panels, heads pad 13px 18px and bodies 16px 18px; stacks gap 14px; splits gap 18px; the block repeat gaps 6px in 3-5 columns chosen by count.

Breakpoints are max-width: at 1180px the map split stacks and the figure strip drops to three columns; at 900px the rail becomes a top bar (nav and scenario scroll horizontally, labels and footer hidden, the band runs along its bottom at 5px), main pads 20px 16px 32px, every split, scope and step strip goes single column, figures go two-up, the map shrinks to a 420px minimum, and table cells tighten to 8px 10px. Hover styles sit inside `@media (hover: hover)`.

## Elevation & Depth

Flat by default. Depth comes from tonal layering: indigo-tinted ground, white sheets, 1px hairlines, a sunk `n-50` for table heads. Panels, figures and steps never cast shadows. Shadow appears only where something floats over the map or answers a state.

### Shadow Vocabulary
- **Pop** (`box-shadow: 0 1px 2px rgba(17, 22, 58, .06), 0 6px 20px rgba(17, 22, 58, .1)`): map tool segments, map key, map popups. Nothing else.
- **Pressed segment** (`box-shadow: 0 1px 2px rgba(17, 22, 58, .1)`): the active option of a segmented control.
- **Pin** (`box-shadow: 0 1px 3px rgba(17, 22, 58, .25)`): square map pins; cut-off pins add a white 3px halo (`0 0 0 3px rgba(255, 255, 255, .9), 0 1px 4px rgba(17, 22, 58, .35)`).
- **Hot ring** (`box-shadow: 0 0 0 2px var(--surface), 0 0 0 4px var(--indigo-600)`): a hovered-from-map or focused block; mouse hover uses `indigo-400`.
- **Current page bar** (`box-shadow: inset 2px 0 0 var(--madder-600)`): the active rail item.

### Named Rules
**The Sheets On Cloth Rule.** Panels are paper on cloth: white, 1px `n-200` hairline, 12px corners, no shadow. Only map overlays earn Pop.

## Shapes

Gently squared. Radii step 4px (blocks, tags, step numbers, delta chips), 5px (badges), 6px (rail items, scenario buttons, segment options), 9px (buttons, segmented tracks, map key, popups, skeletons), 12px (panels, lead, figure strip, map, error and warning boxes). Map pins are 3px squares, deliberately echoing the blocks; hospitals are the only circles (white with an ink ring). Badge swatches are 7px squares with 1.5px corners.

The ajrak band is the recurring silhouette: a 16 x 12 repeat of a madder lozenge with a resist-white centre dot and corner dots on night indigo. It runs down the rail's right edge at 12px x 9px, along the masthead's foot as a 12px hem at 16px x 12px (9px tall on mobile), and along the bottom of the mobile top bar at 5px. The brand mark is the same medallion at 34px. Blocks carry a 9px resist-dot print (`radial-gradient`, 1px dots); never-reachable states use a -45deg hatch and dashed borders.

## Components

### Buttons
Plain and firm.
- **Shape:** gently rounded (9px), 40px tall, 16px side padding, 16px icons with an 8px gap.
- **Primary:** Ajrak Indigo with white text; hover to Deep Dye Indigo.
- **Secondary:** white with a `n-300` border and ink-900 text; hover to `n-50` with an `ink-400` border.
- **Press / Busy / Disabled:** `scale: .96` on active; busy buttons emit a 1.4s indigo ring pulse (`rgba(48, 60, 133, .45)` to 10px transparent); disabled at 0.55 opacity.

### Segmented control
- **Style:** `n-100` track with 3px padding and a hairline; options 550 13px muted, 5px 11px.
- **State:** the pressed option becomes a white chip with ink-900 text and the pressed-segment shadow. Over the map the track turns 94% white with Pop and no border.

### Badges (status chips)
- **Style:** 22px tall, 5px corners, 600 12px, a 7px square swatch of `currentColor` before the label.
- **Variants:** served (indigo on `indigo-100`), cut off / no route (Deep Madder on `madder-100`), seats or fleet shortfall (Deep Haldi on `haldi-100`), never reachable (muted on `n-100`, hatched swatch), plain (no swatch).

### Cards / Containers
- **Corner Style:** 12px.
- **Background:** white on the `n-100` ground.
- **Shadow Strategy:** none (see Elevation).
- **Border:** 1px `n-200`; head separated by the same hairline.
- **Internal Padding:** head 13px 18px, body 16px 18px. Folds (`details`) open on a 1px top hairline with a rotating chevron (0.2s).
- **Figure strip:** one white sheet split by 1px vertical hairlines into equal cells (14px 18px 15px). Value tones: indigo for served, madder for cut off. Delta chips are 600 12.5px on 4px corners.
- **Lead:** a white sheet, 18px 22px; the alert tone swaps the border to `madder-200` and prints a 3px madder line along the top.

### Tables
13.5px Hanken, cells 8px 14px with `n-200` row rules; heads 650 12.5px on `n-50` over an `n-300` rule; numeric columns right-aligned; row hover `n-50`; the row linked to a hot block is `indigo-50`. Wide tables scroll inside their wrapper.

### Navigation
The indigo rail: brand mark and name (Bricolage 650 16px, white) with a 11.5px muted subline; a "Screens" list of three items, each a mono number chip (11px, 1px rail-line border, 4px corners) beside a 500 14px label, 8px 10px padding. Hover lightens to `rgba(232, 234, 246, .07)`; the current page raises to `indigo-900` with the madder inset bar and a solid madder number chip. Scenario options are bordered rail buttons (600 13.5px name, 12px muted detail) that raise to `indigo-900` when pressed. A muted footer states the planning-demonstrator limits. On mobile the rail becomes a top bar with horizontally scrolling items.

### Masthead
A dateline row (place, data status, date, separated by 3px quiet dots, 12.5px muted), the display title, a muted subline, and the 12px ajrak hem 30px below.

### The Block Repeat (signature)
Square pickup blocks (aspect 1:1, 4px corners, 8px 9px padding) in a 3-5 column grid with 6px gaps. Each block stacks a mono id, a Bricolage count anchored to the bottom, and a 600 11px status line.
- **Impact view:** reachable blocks are `indigo-50` with an `indigo-200` border and dot print; cut-off blocks are solid madder with white text and translucent white dots; never-reachable blocks are white, dashed `n-300`, hatched. Sorted cut off, never, reachable, then by people.
- **Allocation view:** blocks start haldi (`haldi-100`, `haldi-200` border and dots) and fill from the bottom with indigo by `scaleY(--served)` over 0.6s; fully served blocks take an indigo border; the id sits on a 92% white tag; no-route blocks turn `madder-100`.
- **Linking:** hovering or focusing a block sets it hot (focus ring) and scales its map pin to 1.35; hovering a pin does the reverse.
- **Entrance:** the `stamp` motion prints blocks row by row (420ms, 90ms per row, 28ms per column) from `scale(1.06)` and 2px blur, through a 0.985 press, to rest.

### Map
MapLibre in a 12px-cornered `indigo-50` frame (520px minimum, 420px on mobile). The OSM basemap is retinted indigo; the network draws in three indigo weights and fades in over 700ms. Vehicle routes are indigo on a white casing, drawn on with a line-gradient; roads marked closed are a dashed madder line on a white casing with a pulsing madder closure ring (the system's one perpetual loop). Hospitals are white circles with an ink ring; pickups are 22px square pins with mono numbers, madder when cut off, dashed when never reachable. Tools sit top-left, the key bottom-left, both with Pop.

### Charts and bars
Column charts in SVG with 2px-rounded bars, dashed `n-200` gridlines, 500 12px muted labels and 650 ink value labels. Bars rise from the baseline (480ms, 12ms apart). Hovering a column dims the others to 0.42 with a 1.2px blur. The 12px demand bar (3px corners, `n-100` track) segments served indigo, seats haldi, fleet as a haldi hatch, cut madder, animating flex-grow over 0.6s.

### Numbers
Every key figure is an odometer: when a value changes only the changed digits turn on a 3D drum, right to left, 440ms each and 45ms later per place. At rest the element holds plain text.

### States
Skeletons are 9px-cornered `n-100` bars with a 1.6s sheen. Errors are `madder-100` boxes with a `madder-200` border and Deep Madder text; incomplete-scenario and simulated-data warnings are `haldi-100` boxes with Deep Haldi text. Run progress shows phase chips (4px corners; active in indigo on `indigo-100`, done struck through) above a 4px indigo track that travels on a 1.3s loop.

## Do's and Don'ts

### Do:
- **Do** keep each dye to its one meaning on data: indigo (`indigo-700`) served and routes, madder (`madder-600`) cut off and closed, haldi (`haldi-500`) seat or fleet shortfall.
- **Do** lead every screen with the dated masthead and one repeatable sentence in the lead panel, then the key-figure strip.
- **Do** lay panels as white sheets on the `n-100` ground with 1px `n-200` hairlines and 12px corners, no shadow.
- **Do** print the ajrak band at its own repeat (16 x 12, or 12 x 9 on the rail edge) along an edge: the rail, the masthead hem, the mobile top bar.
- **Do** set identifiers in JetBrains Mono and every number with tabular numerals.
- **Do** read semantic custom properties in components; reach for primitives only where the dye is the content (blocks, swatches).
- **Do** animate with the kit's curves (`cubic-bezier(.22, 1, .36, 1)` for movement, `cubic-bezier(0, 0, .2, 1)` at 0.15s for UI state) and return early under `prefers-reduced-motion`.
- **Do** keep haldi text at `haldi-700` on `haldi-100`.

### Don't:
- **Don't** add shadows to panels, figures or cards; Pop is reserved for map overlays and popups.
- **Don't** use madder for emphasis, warnings that are not losses, or seat shortfalls on data surfaces.
- **Don't** set haldi `#c08a2a` as text or on any element smaller than a fill.
- **Don't** stretch, recolour or tile the ajrak band as a background field; it is a border.
- **Don't** use uppercase tracked labels or Bricolage for controls and tables.
- **Don't** add a second perpetual animation; the closure ring is the only loop on the page (busy and progress loops exist only while work runs).
