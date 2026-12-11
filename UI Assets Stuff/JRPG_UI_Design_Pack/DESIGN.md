---
version: alpha
name: Industrial Steampunk JRPG
description: Original weathered industrial game interface, with classic 1997 JRPG menu geometry and modern legibility. Controller-first, five-person party, Unreal Engine UMG target.
colors:
  primary: "#C1A064"
  secondary: "#96723B"
  tertiary: "#E99A36"
  background: "#101010"
  surface: "#242323"
  leather: "#382A23"
  bronze: "#614332"
  text: "#E9DFCA"
  mutedText: "#C7BDAA"
  health: "#6AC291"
  magic: "#76AEE8"
  danger: "#EF7474"
  cursor: "#FFFFFF"
  focus: "#F4CD85"
  disabled: "#8F887C"
typography:
  heading:
    fontFamily: IBM Plex Sans
    fontSize: 36px
    fontWeight: 600
    lineHeight: 1.15
  body:
    fontFamily: IBM Plex Sans
    fontSize: 24px
    fontWeight: 400
    lineHeight: 1.25
  label:
    fontFamily: IBM Plex Sans
    fontSize: 20px
    fontWeight: 500
    lineHeight: 1.2
  stat:
    fontFamily: IBM Plex Sans
    fontSize: 24px
    fontWeight: 500
    fontFeature: "'tnum' 1"
  compact:
    fontFamily: IBM Plex Sans
    fontSize: 18px
    fontWeight: 400
    lineHeight: 1.2
rounded:
  none: 0px
  small: 3px
  medium: 6px
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  safe: 48px
motion:
  focus:
    duration: 80ms
    timingFunction: ease-out
  panel:
    duration: 160ms
    timingFunction: ease-out
  screen:
    duration: 220ms
    timingFunction: ease-in-out
  reduced:
    duration: 0ms
    timingFunction: linear
components:
  menuPanel:
    backgroundColor: "{colors.surface}"
    borderColor: "{colors.primary}"
    textColor: "{colors.text}"
  menuCommand:
    textColor: "{colors.text}"
    typography: "{typography.body}"
  healthBar:
    backgroundColor: "{colors.background}"
    fillColor: "{colors.health}"
  magicBar:
    backgroundColor: "{colors.background}"
    fillColor: "{colors.magic}"
  limitBar:
    backgroundColor: "{colors.leather}"
    fillColor: "{colors.tertiary}"
---

## Overview
Create a real, fullscreen PC/console game interface, NOT a website or mobile application. The information architecture draws on the original Final Fantasy VII: compact panels, a right-hand vertical command list, left-hand character rows, a lower-left battle command list and a stacked party table. Make all artwork, materials, ornament, icons and typography original. No FFVII logos, characters, screenshots, copied textures, Materia sockets or recognizable franchise artwork. Exactly five playable party members, all five active in combat; no reserve characters, recruitment slots or six-member layouts.

## Colors and materials
Use layered, soot-darkened iron, worn brown leather, aged bronze, scratched brass and smoked glass. Metal framing has an embossed edge, engraved lines, rivets, pipe ends, miniature gears and occasional warm indicator lamps. Weathering is heavy on outer edges and restrained behind text. The selected item has a high-contrast white glove pointer plus a warm narrow highlight; never rely on color alone. Use opaque charcoal behind readable content, and gold only for accents and headings, not long body text. HP green, MP blue, Limit amber, negative values red; use labels/signs/icons alongside color. No equipment rarity color coding. These color and font tokens are proposed defaults, not an approved visual output.

## Typography
IBM Plex Sans (proposed), modern, legible, not faux-Victorian or pixelated. Tabular numbers for statistics where supported. At the 1920x1080 reference, standard body 24, labels 20, compact labels 18, headings 36. Use hierarchy rather than tiny text. Support localization, large text, high contrast, and controller couch-distance readability. Avoid text embedded in textures. Font license and Unreal font import to be verified before production.

## Components
- Mechanical frame: reusable nine-slice-compatible corner/edge art, separate body, ornament, focus and optional lamp layers. Outer shape can be elaborate; content rectangle must remain aligned and uncluttered.
- Command row: 48–56 px high at 1080p reference, compact text and optional icon, white pointing glove to left of selected row, normal/focused/pressed/disabled states; no cursor when mouse hover alone is not active focus.
- Party card: tall rectangular portrait in industrial ID-card frame, name/class/level, numeric HP and MP with slim bars, mechanical horizontal Limit gauge, experience and next-level amount, status icons and border. Exactly five cards, selected card expands to expose equipment, affinity and detailed stats. No clipped fifth card.
- Stats table: aligned labels and tabular values; sign plus up/down indicator for comparisons. No rarity coloring.
- Progress gauges: thin HP/MP/XP, mechanical Limit gauge with a clear ready label; no color-only warnings. Never render fictitious information as game data.
- Context help: a consistent bottom information strip, optional tooltips and dedicated Help action. Controller prompt strip shows current device glyphs and active action names, never browser shortcuts.
- List/grid: vertical controller-first focus, explicit columns, visible selection, optional scroll indicator. Preserve focus across return and filters; keep selected item visible.
- Modal: darkened parent, focused confirm/cancel row, readable explanation; no outside-click-only dismissal. Destructive actions default to Cancel.
- Status icons: icon plus text/detail on focus; display remaining turns where applicable; portrait border and subtle animation can convey condition. Reduced-motion disables decorative pulses.
- 3D preview: framed empty viewport region for Unreal to render the actual actor/model; do not bake fictional models into UI artwork. Preview has rotate/zoom/stance/animation controls where applicable.
- Map: octagonal minimap instrument; full 3D world map and Victorian regional maps; route and legend layers; north/rotation/zoom options.

## Layout
Reference design 1920x1080, desktop landscape. 48 px reference safe margin, 24 px panel gap, 16–24 px padding. Fullscreen menu overlays the lightly blurred paused world, visible through gaps and the backdrop, never a fully live unpaused game. Main menu left 70%, right 30%; show every top-level command. Five portrait rows with one expandable row; compact when not focused, preserve all five on screen at reference size. At narrow or large-text layouts allow a focused detail panel or controlled scrolling rather than overlap, an implementation adaptation. At ultrawide use anchored side panels, bounded readable content widths, expanded environment/preview space; do not stretch artwork or text. Use 16:9, 16:10, 21:9, 32:9 validation. Exploration HUD and battle HUD must not cover interaction or combat-critical zones. Controller glyph hints in lower safe region.

## Motion
Fast fades and slides, illustrated mechanical shutters and sliding frames, rendered through lightweight 2D textures/transforms. No expensive live 3D decorative gears. Decorative movement must never block input or cause delayed focus. Reduced motion removes nonessential animation and flashing. Paused menu previews may animate through a dedicated preview mechanism without advancing the gameplay world. Combat HUD dynamically hides during attack/Limit/cinematic sequences, with critical readability and reliable restoration.

## Interaction and accessibility
Controller first: D-pad/left stick directional focus, confirm/back, shoulder tabs, explicit focus order, remembered focus, remappable actions, Xbox/PlayStation glyphs based on device. Keyboard and mouse equivalent. No hover-only information. No touch or web patterns unless separately requested. High contrast, adjustable font/UI scaling, opacity, HUD visibility, animation speed, simplified HUD and colorblind presets. Never hide essential state without alternative text. Ordinary exploration HUD persists with minimap, objectives, party health, environment and context prompts. World pause only for the relevant menus; do not assume a combat HUD or cutscene is a paused menu.

## Do and don't
Do build reusable original UI art with separate layers and mechanical silhouettes. Do show the five-person party, stacked combat rows, readable values and old-school menu density. Do use actual character art supplied by the developer once available. For design-only previews, label sample data as illustrative or use neutral empty portrait frames; never invent the canonical cast, item catalog, world map, title, currency name or rules. Don't generate webpages, browser chrome, rounded SaaS cards, oversized hero text, gradients resembling modern apps, glowing sci-fi holograms, excessive ornament over text, or touch-first nav. Don't turn FFVII inspiration into a direct visual clone. Don't generate flattened screenshots as shipping runtime UI. No unlockable themes.

## References
Google DESIGN.md draft specification: https://github.com/google-labs-code/design.md/blob/main/docs/spec.md
Google Stitch design system announcement: https://blog.google/innovation-and-ai/models-and-research/google-labs/stitch-design-md/
