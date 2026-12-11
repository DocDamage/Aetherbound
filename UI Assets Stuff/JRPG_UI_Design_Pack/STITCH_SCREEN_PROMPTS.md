# Google Stitch — JRPG screen generation prompts

Use `DESIGN.md` as the design system for a single desktop project. Paste the master prompt once, then the individual screen prompts in order. Generate a 1920×1080 landscape design for each screen; keep the approved main menu as the reference. Do not generate every screen before approving the visual system. For each screen, request a separate design for materially different states if Stitch combines them. These are instructions for generating the mockups, not existing rendered mockups.

## Master prompt (paste first)

> Design the complete visual system of a fullscreen, controller-first PC/console turn-based JRPG. Use the supplied DESIGN.md as the binding visual system. The layout should evoke the compact menu architecture of the original 1997 Final Fantasy VII without copying its art or characters. The visual identity is original industrial steampunk: dark carbon-black iron, heavily scratched aged bronze, tarnished brass, weathered leather, smoked glass, rivets, engraved metal, restrained mechanical gears and warm indicator lamps. Every window is an elaborate mechanical frame with a quiet dark interior for readable information. Modern clean sans-serif typography; classic white pointing-glove focus cursor. Fast lightweight 2D mechanical panel transitions. Exactly five characters, all five active in battles, with no reserves. Use actual supplied portrait/model/map assets if present; otherwise use neutral design-only portrait/viewport regions, never invent the canonical cast or world. Build a game UI, not a website: no browser navigation, hamburger menus, marketing copy, oversized landing-page headers, pill cards, mobile-first layout, or SaaS dashboards. Design at 1920×1080 with safe margins and scalable widgets; keep 16:10, 4K and ultrawide in mind. Include controller button hints and clearly distinguished focus, pressed, disabled and error states. Menus cover the full screen over a lightly blurred, paused game scene. Use reusable, separately exportable panels, frames, bars, icons, pointer, labels and decorative components. Keep all text and live values editable, not baked into texture artwork. Present only the requested screen in each generation. Maintain the same design tokens and frame family across the entire project.

## 01 — Main menu (generate first)

> Create the main pause menu as the definitive design reference. 1920×1080, fullscreen game overlay. The actual paused gameplay scene is lightly blurred and visible between mechanical frames. Left 70% contains EXACTLY five vertically stacked party character cards, right 30% contains a single compact vertical command list and a separate information plate. Every card has a vertical portrait in an industrial ID-card frame, name, class, level, numerical HP/MP, thin green/blue bars, horizontal mechanical amber Limit gauge, XP and XP remaining to next level, and status icons. The selected character's card expands inline to show equipment, elemental affinities and additional stats; four other cards compress while retaining essential information, never disappear or become reserves. A white pointing glove selects the command or character. All top-level commands visible together: Items, Magic, Equipment, Skills, Status, Formation, Journal, World Map, Encyclopedia, Statistics, Settings, Save, Return to Game. Use compact 48px-ish command rows and sensible vertical spacing; group without hiding commands. The right-hand bottom information plate shows currency, playtime, location, current objective, completion percentage and in-game date/time if supplied. Context help and device glyphs for select, confirm, back, quick resume, help and switching command/character modes sit at the bottom safe area. Emphasize heavy weathered metal on frame edges, not text areas. Do not add Materia or any reserve slots. Produce command-selected and character-expanded variants. Use sample numbers only if labeled design data.

## 02 — Title screen

> Create a minimalist title menu over an atmospheric dark background. Center or left-align the actual game logo if supplied; otherwise leave the logo region unbranded. Beneath it a restrained vertical menu for New Game, Continue, Load Game, Settings, Credits and Quit. White glove pointer, one narrow brass line/ornament, minimal animation, no fake world lore or invented title. Show Continue disabled when no valid save exists. Fullscreen 16:9 composition, readable gamepad hints. Match the menu's typography and aged material language without surrounding every title element with a huge frame.

## 03 — Inventory

> Two-column inventory: left approximately 65% contains category tabs, list of item icons and names, owned quantities and focus; right contains focused item's gameplay description, mechanical effects and lore. No rarity colors, weight meters, inventory capacity or artificial total limit. Categories from game data, e.g. consumables, equipment and key items if applicable. Include sort/filter, favorite and lock/unlock actions; protected items cannot be sold or discarded without explicit unlock. Selecting a usable item opens a five-character target overlay where applicable. Show empty, no-match, unusable and locked states. Controller shoulder tabs and contextual help at bottom.

## 04 — Magic menu

> Classic categorized textual spell list, no Materia or slot system. Left strip shows five character portraits with current selection, central list shows spell, MP cost, element, availability; right panel shows description, target type, known effects and current caster MP. Sort/filter by element, function, cost and name where supported. Include field-cast target selection for the five party members only when spell rules permit. Gray out unavailable spells and provide the reason. Same white glove, mechanical frames and bottom prompts.

## 05 — Equipment

> Center large framed live-character viewport with original 3D model rendered later by Unreal; anatomical gear slots surround the body: primary weapon, secondary weapon/shield, headgear, chest armor, gloves, accessories. No leg armor, boots or cosmetic slots unless later game rules add them. Left or adjacent list of compatible inventory items, right panel side-by-side current vs candidate statistics with signed green/red comparisons and arrow/symbol equivalents. Provide rotate, zoom, combat stance and animation preview prompts, shoulder character switch and visible five-portrait strip. Include optimize overall, optimize selected stat, and named loadout save/restore dialogs. No item rarity colors. Clearly show locked, incompatible and empty slot states; accessories count comes from gameplay data, not a design assumption.

## 06 — Character status

> Center a full-body live 3D character viewport. Place HP, MP, XP, Limit, level and class in compact left panels; stats, equipment summary, conditions and elemental affinities in aligned right panels. Surround the central model rather than forcing model into a left sidebar. Top strip of five character portraits and tabs for Statistics, Biography, Abilities, Equipment and Combat History. Selectable animation library in contextual preview panel; camera rotate/zoom. Use live data and compact stat typography. Highlight active tab and selected character with glove. Do not invent stat types or character facts; show design-only example labels where necessary.

## 07 — Character biography and relationships

> Reuse status layout, with a portrait/3D viewport, readable biography, character relationships and personal story milestones. Biography evolves with story progression; unrevealed milestones remain undisclosed. Provide clear tabs, vertical scrolling and a visible focus state. Use supplied content only, no fabricated lore or relationship mechanics.

## 08 — Character abilities and combat history

> Reuse status shell. Ability tab shows learned abilities with description, cost and available conditions; history tab shows actual battle statistics supplied by game data, such as battles, damage and healing where recorded. Character switching with shoulder buttons and five-portrait bar. Do not display fabricated records or unlocks.

## 09 — Skill tree

> Fullscreen branching mechanical skill network: circular brass gear nodes linked by engraved pipes, over a dark blueprint-like surface. Clearly distinguish unlocked, available, selected and locked through shapes/icons as well as brightness. Show current character and skill points, selected skill description, and an explicit learn confirmation with actual cost and remaining points. Free respec outside combat, with confirmation and before/after point totals. Controller directional node navigation, zoom/pan, recenter and switch character. No skill animation preview, no automatic highlighted upgrade paths; do not invent prerequisites. Keep branch lines unobstructed and text outside tiny gear faces.

## 10 — Formation

> Five-character formation screen with portrait list, front/back row positions and a live battlefield schematic/preview. All five always belong to the active party; do not offer reserves or bench. Controller select/swap/reorder, keyboard equivalent, mouse drag-and-drop. Highlight origin/destination slots, confirm legal swaps, provide reset/back actions. Number and arrangement of formation positions follow actual gameplay rules. Keep front and back clearly identified.

## 11 — Battle HUD (generate immediately after main menu approval)

> Create the default in-combat interface over a full 3D battlefield at 1920×1080. Preserve the original FFVII-inspired geometry: bottom-left vertical command box, bottom-right broad stacked status table with EXACTLY five rows, and top-center horizontal turn-order timeline. Keep the center battlefield unobstructed. At the reference size, bottom region approximately 275–310px high; left command region about 380px wide and right party region uses remaining safe width. Each party row has character name, numeric current/max HP and MP, subtle HP/MP bars, horizontal classic-style amber mechanical Limit gauge, status icons and active-character indicator. Primary commands Attack, Magic, Abilities, Items, Defend. Secondary/context commands cover Limit Break, Combination Attack, Escape, Analyze, Change Formation and character-specific actions where eligible. Limit Break is a separate command, never replaces Attack. Combination Attack appears automatically when eligible. White glove cursor at selected command. Horizontal timeline includes ally portraits and enemy icons, highlights current turn, and shows known predictions only. Show discovered target/weakness details in compact contextual windows, not a permanent enemy HP bar for unscanned regular enemies. Fixed overview camera at command selection. Controller shortcut prompts stay below/within safe HUD edges. Keep panel interiors dark and text readable. Provide normal command selection, acting character, five-row low-health/status and HUD-hidden attack-animation states. No sixth party row or ATB bar.

## 12 — Battle magic, abilities and items

> Preserve battle HUD and timeline; replace or overlay the command region with a scrollable list. Each row has name, description context, cost and elemental icon where relevant; display current resources and explain disabled actions. Do not introduce numerical damage prediction (not selected). Allow back to commands without losing turn or cursor. Provide distinct Magic, Abilities and Items variants, matching inventory categorization where appropriate. Use contextual help without obstructing targets.

## 13 — Battle target selection

> Keep five-row battle HUD and fixed camera, show white glove targeting pointer above selected combatant and contextual panel with name, known HP, statuses and discovered weaknesses/resistances. Cycle individual valid targets with controller. If a move inherently affects a group, display its predetermined affected targets without a user-selected group-toggle mode. Unscanned regular enemy HP remains hidden; never reveal hidden predictions. Show cancel and confirm. Include ally healing, regular enemy unknown HP, analyzed enemy and invalid target examples.

## 14 — Turn order and combat information

> Detail the horizontal timeline component across normal and preview states: ally faces, enemy icons, current marker, upcoming turns, known predicted target or discovered enemy action, and ability-induced order preview when gameplay rules expose it. Differentiate actual from preview positions with outline/ghosting and text, avoid fabricated predictions. Show selected attack name, contextual combat instructions and discovered affinity information. Include tooltip/status detail with remaining turns and descriptions; no stacking-count UI requirement.

## 15 — Boss battle

> Reuse normal battle HUD and add a clearly labeled boss HP bar beneath or near the timeline, phase markers and space for actual special-mechanic indicators. Show boss status/known weaknesses on target focus. Keep damage/critical/weakness/resistance text distinct with words/icons, not color alone. Show state variants for phase transition and active cinematic, with normal HUD restored afterward. Do not invent boss mechanics or phase counts.

## 16 — Limit Break and combination attacks

> Show two variants. Limit Break: separate command, ready mechanical gauge, selection list and description of eligible move, resource/target conditions from game data; HUD disappears during cinematic as appropriate. Combination: contextual command automatically appears when eligible; shows actual eligible participating characters, their portrait icons and requirements, then confirms. Disable ineligible options with reasons. Never add new meters or independent resources without gameplay approval.

## 17 — Battle speed and automatic combat

> Small controller-accessible combat settings overlay showing normal and supported faster speeds (propose 1×/2×/3×), auto-combat Off, Attack Only, Intelligent and Per-Character modes. Per-character panel lists all five with Offensive, Defensive and Balanced behavior presets. No Gambit editor or scripting language. Keep Stop Auto easy to reach and clearly indicate automation/speed while active. Actual speed support depends on engine simulation. Avoid accidentally triggering gameplay actions while the overlay has focus.

## 18 — Victory and rewards

> Classic mechanical results screen over animated victory scene. Show all five party members, earned experience, current level, level-up highlights, progress toward next level, ability/skill progression if granted, currency and item rewards with quantities. Compact reward summary, per-character progression detail, optional page advancement and confirm-to-continue. Do not display rewards before they are awarded. Use original victory art/animations from game assets.

## 19 — Defeat / Game Over

> Restrained dark industrial defeat screen with Game Over, Retry Battle, Reload Checkpoint, and Return to Title where appropriate. Disable options when no valid recovery state exists and explain why. Confirmation for abandoning progress; default safe selection. No fabricated checkpoint data or guaranteed retries. Keep text legible and transitions short.

## 20 — Exploration HUD

> Full 3D exploration scene, persistent compact corner HUD. Upper-right octagonal brass mechanical minimap with north arrow, player, tracked quest/interaction markers, zoom and rotate/fixed-north option. Current objective and tracked quests in nearby slim panel. Party health compact, environmental conditions (actual day/time/weather/region only if available), contextual interaction prompt near relevant object and bottom-safe control hints. No enormous permanently open panels or minimap revealing undiscovered map data. HUD visibility and opacity adjustable. Show exploration, indoor, and active interaction states.

## 21 — Dialogue

> Bottom-screen mechanical dialogue box with a static portrait, speaker name, readable multi-line text, optional advance icon and choice list; original character portrait art only. Add Auto, Skip, History, and configurable text speed access through appropriate device glyphs. History panel shows actual prior lines and speaker names. Choices use white glove focus; no animations on portrait. Important scenes may use the same chosen static dialogue style, not an unrequested cinematic dialogue redesign.

## 22 — Shop

> Original industrial shop menu over shop-type background, visible merchant and animated merchandise preview region where supported. Tabs Buy, Sell, Buyback only. Item list with price and quantity, player currency and selected item details. For equipment show current vs candidate stats and which of the five characters can equip it. Purchase quantity modal with total cost and confirmation; insufficient funds/locked item states; sell confirmation and buyback availability from actual game logic. No special orders or appraisal systems. Same frames, glove and text hierarchy.

## 23 — Full world map

> Interactive 3D world view rendered later by Unreal. Original Victorian mechanical cartography frame and map controls; actual map geography supplied by game assets, not generated as canonical geography. Show discovered locations, regional layer switch, selected destination info, route options and route preview. Pan, orbit, zoom, recenter, select destinations and confirm eligible travel. Undiscovered destinations remain undisclosed. Include visual travel animation state and loading/failure states. Do not invent transportation modes or costs.

## 24 — Regional map

> Detailed Victorian cartography with engraved contour lines, town/castle/dungeon icons, routes, landmarks, quest markers and legend, based only on supplied map data. Pan/zoom, select known locations and track quest. Distinguish player location from tracked objective. Reuse octagonal compass design in a small corner. No fabricated names or locations.

## 25 — Quest journal

> Left categories for main, side, character, exploration, completed and failed quests; central compact quest list; right detailed description, current and completed objectives, actual rewards, known locations and history. Track/untrack multiple quests; configurable tracked HUD list; nearby auto-tracking option. Filter/sort and clearly mark progress with text and icons. No hidden story spoilers. Use controller tabs and white glove.

## 26 — Save and load

> Scrollable save cards with actual screenshots, slot label, location and playtime/metadata where available. Manual save available at designated save points, or anywhere outside towns, castles and dungeons, excluding combat/restricted transitions. If unavailable, show exact reason and disable save while preserving navigability. Do not assume autosave slots. Load existing saves, select empty slot, overwrite confirmation defaulting Cancel, loading/failed/corrupted/no-save states. Thumbnail unavailable fallback uses a neutral decorative frame; never fabricate a screenshot.

## 27 — Encyclopedia index

> Full encyclopedia with categories Enemies, Items, Characters, Locations, Lore and Tutorials. Search/filter, discovery counts from game data and compact lists. Entries use matching illustrated icon or actual game asset. Unrevealed facts remain locked/unknown. Help/tips can be revisited. Show empty category, unseen entry and search results variants.

## 28 — Bestiary detail

> Reuse encyclopedia shell, central model or artwork preview, known name, discovered statistics, known affinities, status immunities, drops and lore only if revealed by game rules. Unknown fields marked Unknown rather than fabricated values. Character model viewport controls where supported. No spoiler leaks. Keep regular enemy analysis separate from boss visibility rules.

## 29 — Encyclopedia item, location, lore and character details

> Four detail variants with same shell. Item: effects and lore; location: supplied map thumbnail and unlocked history; lore: readable article, related revealed entries; character: supplied portrait and current known bio. Long text scrolls; preserve selected entry and scroll position on Back. Do not generate canonical lore, names or acquisition locations.

## 30 — Statistics and achievements

> A dense but readable statistics screen with categories Combat, Exploration, Collections, Quests and Achievements. Use actual totals, discoveries and completion ratios, progress bars, labeled records and achievement descriptions. No fabricated achievements, secret spoilers or assumed completion formula. Use filters, clear categories and optional locked secret titles. Keep numbers tabular.

## 31 — Settings hub

> Left vertical categories Gameplay, Controls, Display, Audio, Interface, Accessibility. Right aligned options and descriptions. Controller-first focus, keyboard/mouse parity, Apply, Restore Defaults, Back and confirmation for risky settings. Sliders/toggles/selectors have focused/disabled states. UI settings include opacity, scaling, font size, animation speed, HUD visibility, minimap rotation/zoom, simplified HUD and accessibility presets. No unlockable theme selector. Preserve current settings until committed or canceled according to actual settings logic.

## 32 — Controller remapping

> Show input device detection, action list and current bindings, controller diagram or labeled glyphs, keyboard/mouse equivalents, remap capture modal, conflict resolution and reset defaults. Support cancel during remap and preserve a safe usable navigation path. Display both Xbox and PlayStation glyph variants; actual assets required. Remember last focus. No game action triggered from the remap capture itself.

## 33 — Accessibility

> Dedicated settings panel for high contrast, colorblind presets, reduced motion/flashing, scalable text, UI scaling, HUD opacity, simplified HUD, configurable animations and visibility. Show live preview of a party row, a battle warning, a focus cursor and a dialogue box. Provide text/icon redundancy and no color-only states. Keep readable focus when large text is applied; do not crowd or clip the fifth party member.

## 34 — Tutorials and help

> Traditional contextual text window, illustrated tutorial card and interactive tutorial variants. Reuse encyclopedia tutorial library for replay. Provide Back, Next, Skip and replay actions; prompts follow input device. Make contextual help accessible via dedicated Help action and optional tooltip, not mouse-only. During interactive tutorials, highlight actual control/target without blocking required gameplay input.

## 35 — Notifications and pickups

> Create three sizes of lightweight mechanical notification: ordinary item/currency toast, important reward panel and key-item acquisition presentation. Include icon, item name, quantity and actual contextual text; no intrusive full-screen overlay for ordinary pickups. Support queued notifications and reduced-motion states, screen-safe placement away from minimap/quest text. Distinguish priority by size, labels and icons, not just color.

## 36 — Common dialogs, errors and loading

> Component gallery showing confirm/cancel, destructive confirmation, disabled explanation, loading/progress, no-results/empty, save failure, connection-independent local data errors and contextual Help. Use darkened parent, original frame, readable text, focused safe default and correct back action. Never imply success until runtime confirms it. Keep loading animation lightweight and compatible with reduced motion.

## 37 — Reusable UI asset/component sheet

> Create a dedicated component sheet, not a game screen, with each reusable original UI element isolated against a neutral background and labeled separately: large/small mechanical panel corners and edges, dark body textures, normal/focus/pressed/disabled command rows, white glove pointer, portrait ID frames, HP/MP/XP bars, Limit gauge empty/fill/ready layers, tabs, status icons, elemental icons, minimap octagonal frame, compass markers, scrollbars, slider/toggle, notification frames, modal frames, keyboard/controller glyph holders, separators, shutters, ornamental pipes and rivets. No text baked into art. Consistent material thickness and lighting direction. Request actual separate exportable artwork if available; otherwise use the sheet as reference for independent texture production.

## 38 — Responsive and large-text variants

> Create 1280×720, 1920×1080, 2560×1440, 3840×2160, 1920×1200, 3440×1440 and 5120×1440 reference layouts for main menu and battle HUD, plus 150% text scale and high contrast. Keep exactly five party members; preserve visible active focus and no overlap. At ultrawide, anchor panels rather than stretch textures. If constrained, use safe scrolling or an expandable detail area. No hidden essential controls. Do not change the core design language across sizes.

## Iteration prompt (use on any drifted screen)

> Compare this design with the approved Main Menu and DESIGN.md. Preserve all actual game functionality, placement and data fields. Fix deviations in frame material, typography, spacing, cursor, status colors, controller prompts and ornament scale. Remove website/SaaS patterns, extra party members, fabricated game content and baked-in text. Keep the UI compact and game-like. Do not redesign unrelated screens. Return a refined version of the selected screen and its requested states only.
