# Style lock: Emergency Mobility Relay dashboard (web/)

Direction: "Ajrak Sitrep", a flood situation report set in Sindhi ajrak cloth. Full contract: `.impeccable/surfaces/web-app-page-tsx.md`. Tokens live in `web/app/globals.css` (`:root`); components use semantic roles only.

## Color contract (measured, WCAG 2.x)
- Rail `#11163a` with rail text `#e8eaf6`, muted `#a7add3` (7.97:1).
- Ground `#f3f4f8`, surface `#ffffff`, text `#2a2e44`, muted `#50556f`, quiet `#646985` (4.90:1 on ground, 5.38:1 on white).
- Served / routes / primary `#303c85` (9.95:1 white on it; 7.93:1 on `#e2e5f3`).
- Cut off / closed `#a6302b` (6.82:1 both ways with white); strong `#8a2420` on `#f7e3e0` 7.23:1.
- Not enough seats: text `#7a5008` on `#f7eedb` 6.11:1; fill `#c08a2a` is UI-only (3.04:1 on white).
- One meaning per colour: indigo = served/route/action, madder = cut off/closed, haldi = seats/fleet shortfall.

## Type
Bricolage Grotesque 550-650 (titles, lead sentence, figures), Hanken Grotesk 400-650 (UI), JetBrains Mono 500-700 (ids). Tabular numerals globally.

## Shape and density
Radius 4 (blocks), 6, 9, 12 (panels). 1px hairlines, no panel shadows; `--pop` shadow only on floating map controls and popups.

## Motion
Ported from the ornyx voice-agent kit: `choreo` helmet-rule entrance, odometer `Num` roll, `riseBars`, chart hover fade+blur, plus `stamp` (block repeat printed row by row) and route draw-on via MapLibre line-gradient. One perpetual loop: the closure ring. All gated by prefers-reduced-motion.
