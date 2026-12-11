# UI asset production checklist

All art original. Exact numbers are proposed starting quantities, not limits. Use the approved Stitch mockups to guide separate exports or recreation. Do not ship a flattened screenshot. UI sounds will be supplied by the developer; do not replace them with generated sounds.

| Asset family | Required deliverables | Suggested source/export |
|---|---|---|
| Frame system | 3 sizes; each has corners/edges/body; ornate outer silhouette; separate pipes/rivets/gears | Vector master or layered source; transparent PNG at 1×/2×, nine-slice compatible flat edges |
| Material backgrounds | Iron, bronze, brass, leather, smoked-glass dark plate | Seamless low-noise 512–1024 textures, avoid high contrast under text |
| Command selection | Normal, focus, pressed, disabled; white glove; focus/hover distinction | Transparent PNG or vector; cursor 64–128 source pixels; exact pivot and transparent padding |
| Portrait cards | Normal, focused, status border, expanded frame | Separate corners, inner image mask, status overlay and decorative label strip |
| Party portraits | Exactly 5 tall portraits; timeline faces; static dialogue portraits | Developer's actual cast; individual RGBA portraits, matching crop/lighting, 512px+ source |
| Live model previews | Portrait/viewport frame, ground plate, neutral background | Unreal actual characters, animation library and equipped variants; no baked fictional model |
| Gauge system | HP, MP, XP, Limit empty/fill/ready layers, ticks, overlay, disabled/empty state | Separate non-stretched endcaps and repeatable center; 256–512px strip; runtime fill mask |
| Status effects | Icons matching game's real statuses | SVG masters or 64/128 PNG; text labels remain runtime |
| Element icons | One per actual element; immunity/weak/resist symbols | Shared silhouette/stroke and color-independent distinction |
| Combat indicators | Ally/enemy timeline frame, current turn marker, target glove, boss phase and mechanic frames, damage/critical labels | Layered PNG; runtime text, portrait and HP values |
| Item and equipment | Actual item icons, slot icons for primary/secondary/head/chest/gloves/accessory, item lock/favorite | Use existing game assets; consistent square composition; no rarity color tiers |
| Skill nodes | Locked, available, unlocked, selected gear nodes; pipe straight/elbow/junction | Individual transparent sprites; runtime graph geometry and symbols |
| Maps | Octagonal minimap frame, compass, north arrow, player/quest/waypoint/region markers, route lines, legend | Decorative frame + dynamic map; actual world/region imagery from game data |
| Dialogue | Speaker plate, portrait frame, dialogue box, choice focus, advance symbol | Layered art; runtime speaker name/text |
| Journal and encyclopedia | Category icons, discovery/unknown/complete/fail indicators | Reuse menu icon vocabulary, readable silhouettes |
| Shops | Merchant/preview frame, quantity stepper, price/currency icon if supplied | Separate components, actual merchandise/merchant from game |
| Save cards | Screenshot frame, empty/corrupt/loading states | Actual runtime save thumbnails; neutral fallback frame |
| General controls | Tabs, scrollbars, sliders, toggles, steppers, modal, separators, help, back, apply, reset | Complete focus/normal/disabled states |
| Input glyphs | Xbox, PlayStation, keyboard/mouse, fallback generic | Use appropriately licensed glyphs, runtime action mappings, device detection |
| Motion | 2D shutter masks, panel slides, focus highlights, gauge ready, notification entry | Lightweight separated sprites/transforms; reduced-motion static versions |
| Typography | Chosen licensed sans-serif family, regular/medium/semibold, locale fallback | Verify license; import font assets into Unreal; use runtime text |
| Audio | Open, close, move, confirm, cancel, error, notification, item acquisition, Limit ready if available | User-provided sound pack; map actual assets; do not invent missing sounds |

## Export standards
- Use alpha where needed. Preserve transparent padding and stable pivots. Export paired layers with matching dimensions. Do not bake dynamic text, numerical values, focus glyphs, portrait faces, currency names, localization or filled meters into panels.
- Nine-slice: make straight border segments tile/stretch safely; keep ornamental corners fixed. Large nonrectangular silhouette can use separately anchored ornaments. In UMG set appropriate Box/Border draw mode and margins; verify at multiple DPI values.
- Store art by component family, use names such as `T_UI_Frame_Large_Corner_TL` and `T_UI_Gauge_Limit_Fill`. Preserve original sources separately from optimized textures. Choose UI texture compression and sRGB settings based on color vs mask usage. Validate alpha fringes in engine.
- Runtime: separate decorative layers from focus/hit-testable elements; art must never capture pointer events. UI material effects should remain cheap. No ticking decorative 3D geometry.
- Preview actual art at 1080p, 720p and 4K with a controller from a realistic viewing distance. Test high contrast, 150% font scale, colorblind presets, disabled states and localization. Do not rely on glow for legibility.

## Inputs the developer still needs to supply
- Existing Unreal project source and game-state interfaces for actual integration.
- Five actual character models and portrait art; animation previews; equipment meshes and attachment definitions.
- Canonical item, spell, skill, stat, affinity, status, combat command, quest, location, lore and achievement definitions.
- World/map assets and discovery/travel rules, save-point/context rules, retry/checkpoint API and save screenshot source.
- UI sound pack and approved game logo/title, plus any licensed fonts or controller glyph sets already owned.
- Approved Stitch mockups and separate original UI artwork for production. Stitch HTML/CSS can be reference but is not native UMG.
