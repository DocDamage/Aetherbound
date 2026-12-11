# Unreal C++ / UMG implementation plan

## Objective and boundaries
Implement the approved JRPG UI in the existing Unreal game; do not create a replacement gameplay framework. Use C++ for state adapters, menu routing, data validation, actions, focus rules and tests; UMG for widget layout, textures and animations. Controller first. This pack includes a standalone runtime plugin source foundation, not a full tested UI or a set of Widget Blueprint `.uasset` files. The actual game project, engine executable, approved Stitch exports and data APIs are not available here. Adapt class names and gameplay interfaces to the repo. Do not implement fake game data, hardcode canonical character names or fabricate assets. The 125 answers are design requirements; the suggested dimensions/colors/font and timings are proposed defaults.

## 1. Integrate the C++ foundation

Copy `Unreal/JRPGUI` to `<ExistingProject>/Plugins/JRPGUI`. Enable the JRPGUI plugin in the `.uproject` or Plugins UI. Regenerate IDE project files and compile the existing game/editor target. If the project's C++ code references plugin types, add `JRPGUI` as a dependency in that game's relevant `.Build.cs`. Do not change project engine version or replace the project. The code assumes a standalone local-player gameplay session and one owner of pause/input mode, not multiplayer, split-screen or coexistence with another menu framework. In the actual project, integrate pause with its existing pause-reason owner before enabling it; this is important when dialogue, cutscenes and external overlays also control time. Call `CloseAll` before map travel. Do not use the router to take over unrelated existing UIs. If a screen class cannot be added, retain the previous screen or restore gameplay. If a pre-existing game pause is detected, closing the menu must not unpause it. The plugin includes a simple screen stack and returns to GameOnly on close; if the project uses custom input modes, use the existing input owner to restore them instead. Modal overlays should be children of the active screen rather than pushing the simple router's replacement-screen stack. Root menu focus must target an enabled, visible, focusable widget; configure UMG widgets accordingly.

Supplied code:
- `UJRPGUIScreen`: UMG screen base with initial focus target, remembered focus and activation/deactivation lifecycle.
- `UJRPGUIMenuRouter`: local player subsystem; OpenRoot, Push, Back, CloseAll, input mode, cursor switching and owned pause handling.
- `FJRPGPartyMemberView`, `FJRPGSaveContext`, `UJRPGUIViewData`: UI snapshots, safe ratios, exact five-unique-character validation, manual save policy, localized unavailability reason.
- Automation test source: `JRPG.UI.SaveRules` and `JRPG.UI.PartyView`. Tests supplied but not executed against Unreal here. Build/engine-version validation and project-specific integration remain required.

Example call from an existing controller or C++ input handler (adapt actual widget class property and project include context):

```cpp
#include "Engine/LocalPlayer.h"
#include "JRPGUIMenuRouter.h"

// In your existing controller's menu-open input handler, where MainMenuClass is
// an existing TSubclassOf<UJRPGUIScreen> configured with the approved UMG asset:
if (ULocalPlayer* LP = GetLocalPlayer())
{
    if (UJRPGUIMenuRouter* Router = LP->GetSubsystem<UJRPGUIMenuRouter>())
    {
        Router->OpenRoot(MainMenuClass, true, false);
    }
}
```

Handle Back and Quick Resume in the focused UMG layer using the project's remappable action routing; don't assume gameplay input actions will execute in UIOnly mode or while paused. Provide an always reachable cancel/back action. Controller input and actual mouse cursor are different from the decorative white glove, which follows UI focus. No hardcoded button binding or placeholder UI sounds are included. Test both controller and keyboard/mouse.

## 2. Architecture

| Layer | Responsibility |
|---|---|
| Existing game domain | Authoritative combat, characters, inventory, spells, skills, quests, shops, saves, maps, progression, discovery |
| Read adapters | Convert actual data to immutable display snapshots; never expose hidden data to the UI |
| Action adapters | Validate and execute existing commands, equip/unequip, purchase, learn/respec, save/load, travel, retry; return success/error and updated data |
| UI routing | Screen stack, modal ownership, focus, device glyphs, pause state, return path |
| UI settings | User settings persist font/UI scaling, motion, opacity, accessibility, minimap, key bindings; no unlockable themes |
| UI presentation | UMG screen layouts, dynamic lists, text localization, original art, short animations, preview regions |

Use separate files per concern, generally below 300–500 LOC where practical. Prefer game-state change delegates over per-frame bindings; initial snapshot plus updates on relevant data change, not polling every stat every frame. Store stable IDs in widget items; do not rely on list index after sorting/filtering. Disable unavailable actions using authoritative reasons; revalidate at confirm. Never treat a UI-only forecast or cached display value as game state. No fake game data in production. UI preview sample data may only exist in dedicated design/test fixtures.

## 3. Proposed UMG asset map

Put reusable widgets under `/Game/UI/Components`, screens under `/Game/UI/Screens`, styles/data under `/Game/UI/Styles`, original textures under `/Game/UI/Textures`. Use game-specific existing structure if it already exists. Prefer reusable composition to one massive Widget Blueprint.

| Widget family | Core widgets and screens |
|---|---|
| Frame & controls | WBP_MechanicalFrame, WBP_CommandRow, WBP_FocusGlove, WBP_TabBar, WBP_ContextHelp, WBP_InputHints, WBP_ConfirmModal, WBP_ScrollList, WBP_StatusIcon |
| Gauges | WBP_HPBar, WBP_MPBar, WBP_XPBar, WBP_LimitGauge, WBP_BossGauge |
| Party | WBP_PartyCard, WBP_PartyRow, WBP_Portrait, WBP_CharacterSwitcher, WBP_MainMenu, WBP_Status, WBP_Biography, WBP_Formation |
| Gear & skills | WBP_Inventory, WBP_ItemDetails, WBP_Magic, WBP_Equipment, WBP_EquipSlot, WBP_StatComparison, WBP_CharacterPreview, WBP_SkillTree, WBP_SkillNode, WBP_SkillLink |
| Combat | WBP_BattleHUD, WBP_BattleCommands, WBP_BattlePartyTable, WBP_TurnTimeline, WBP_TargetInfo, WBP_TargetMarker, WBP_BossHUD, WBP_CombatSpeed, WBP_AutoBattle, WBP_Victory, WBP_Defeat |
| Exploration | WBP_ExplorationHUD, WBP_Minimap, WBP_InteractionPrompt, WBP_QuestTracker, WBP_Dialogue, WBP_DialogueHistory, WBP_Notification, WBP_WorldMap, WBP_RegionMap |
| Other | WBP_Title, WBP_Shop, WBP_QuestJournal, WBP_Encyclopedia, WBP_EncyclopediaEntry, WBP_SaveLoad, WBP_Statistics, WBP_Settings, WBP_Controls, WBP_Accessibility, WBP_Tutorial |

Widget properties refer to style data rather than copying brush definitions. Use soft asset references where appropriate; preload core menu assets. Use pooled/virtualized lists for inventory and encyclopedia. Skill-tree nodes and connectors may use a canvas with explicit controller graph navigation; only create/render visible nodes as needed. Treat every decoration as non-interactive. Expose runtime text as FText for localization. Keep focus and hit testing independent from decorative frame shapes. Avoid painting the whole UI as a single screenshot.

## 4. Responsive layout and art implementation

- UMG reference 1920×1080, full-screen overlay, 48px reference safe margin, 24px gap. Use anchors, safe zones, size boxes, vertical/horizontal boxes, overlays and scroll boxes; avoid fixed positions except intentionally anchored ornamental layers or skill-tree graph geometry. Use the shortest-side DPI scaling rule as initial configuration, then tune the curve in the real project; it is a proposal, not a baked engine default. Avoid multiplying DPI and user UI scale twice. Separate text-scale from layout-scale. Check Epic DPI scaling: https://dev.epicgames.com/documentation/en-us/unreal-engine/dpi-scaling-in-unreal-engine .
- Design at 1080p. Check 1280×720, 1920×1200, 2560×1440, 3840×2160, 3440×1440, 5120×1440. At very wide aspect ratios use anchored panel edges with bounded text columns. At high font scaling maintain navigation and allow controlled scrolling if five full cards no longer fit; at standard 1080p all five must be visible. Respect platform display safe area.
- Main menu proposed allocation: 70% left, 30% right. Right command list always shows all top-level entries; auxiliary data plate and context strip should fit without clipping. At 1080p allocate top/bottom margins and compact rows, use expanded character detail only on selected member. Expanded region should never hide another character in the standard layout. If text localization expands labels, adjust using measured text and fallback wrapping instead of shrinking to unreadable sizes.
- Combat HUD proposed bottom region 275–310px high, left command panel about 380px, party table in remainder. Five rows, always visible in command selection. Do not use a horizontal five-card HUD. Top-center turn timeline, boss gauge below, safe central battlefield. A selected ability list overlays command region rather than obscuring all five combatants.
- Use nine-slice brushes for frame edges; nonrectangular ornaments are anchored layers. Use a background blur behind paused menus, adjustable through UI settings. Profile Slate/UMG and render targets; avoid many concurrent captures. Do not attach a background capture actor to a tick that changes game state while paused.
- UMG animations are 2D transforms, opacity, mask/material parameters and sprites. 80ms focus, 160ms panel, 220ms transition starting suggestions. Keep mechanical shutter animation visually optional; input should remain reliable and reduced-motion should complete instantly. Decor must not require unpausing the world.

## 5. Gameplay integration requirements

### Party and status
Exactly five actual party members; all active in combat. Validate stable unique IDs; do not insert empty extra roster slots. Main menu selects command then character or character then command. All five visible, selected card expands to show equipment and elemental affinities; show HP/MP, Limit, XP/remaining, class, level, status, portraits and actual current equipment. Detailed status has central live 3D model, stats surrounding it, five-character switcher, selectable animation preview library, biography that changes with story and milestones. Character combat history displays recorded data only. If story temporarily changes availability, reconcile with gameplay design instead of inventing an additional roster system.

### Character preview
Use one controlled 3D preview per relevant screen (e.g., SceneCapture2D to render target + preview actor isolated from gameplay, or project's existing preview framework). Equip slots surround character anatomically: primary, secondary/shield, head, chest, gloves, accessories. Do not add leg/boots/cosmetic slots. Rotate, zoom, stance and animation previews are non-authoritative; preview gear does not equip before commit. During gameplay pause, only the isolated preview actor/animation/capture may be allowed to update, with explicit tick-while-paused configuration and a tested unscaled timing strategy. Normal world actors/time, AI, physics and weather remain paused. Release preview resources on close or deactivate. Test input, animation and capture while paused. Actual preview implementation depends on game meshes/rigs and installed engine; no source assets supplied here.

### Combat
Battle state must expose only permitted information: active actor, known turn-order and forecast, eligible commands, known targets, party status, known enemy HP, known discovered weaknesses and statuses. Always show boss HP; unscanned regular enemies must not expose hidden HP. Predicted actions/targets display only revealed information. Turn order preview should use a simulation/preview call with no gameplay mutation. Use stable combatant IDs to select/cycle one legal target; multi-target moves have a predetermined target rule rather than a user-facing group-toggle. Show Limit as a separate command; Combo appears only when eligible. Command menu primary Attack/Magic/Abilities/Items/Defend plus secondary/context Limit, Combo, Escape, Analyze, Change Formation and character-specific. Preserve command focus when canceling target selection. Ability selection list includes cost, description and elemental icons, not fabricated numerical damage predictions. Conditions use icon, remaining turns and description. Color plus labels for crit/weakness/resist. Boss phase and mechanic indicators driven by actual events. Use fixed overview camera at command selection, hide HUD during attack/Limit/cinematic where appropriate and restore through explicit sequence-end/cancel/failure events. Never accept commands while a cinematic or action is resolving. Five-character victory results, actual progression and loot. Defeat offers Game Over/Retry/Reload Checkpoint only as valid per domain.

### Speed and auto battle
Define normal and supported faster speeds; proposed 1x/2x/3x is not yet a gameplay-engine contract. Do not implement global time dilation blindly; integrate with existing battle scheduler, animations, audio, cooldowns and UI time. Attack Only, Intelligent, Per-Character with Offensive/Defensive/Balanced presets. No Gambits. Auto modes submit the same validated battle command API as manual controls. Add a reliable stop action and cancel pending auto commands when switching to manual. Do not implement automation logic without actual combat data APIs.

### Inventory, gear, skills, shop
Unlimited inventory (no weight or slot cap added). Existing quantities governed by domain. Categorized icon list with mechanics + lore descriptions, filters, favorites, locks, and equipment recommendations. No rarity color system. Optimize gear overall or selected stat, save/restore loadout, validate legality and ownership. Respect locked inventory and handle item scarcity. Compare side-by-side and signed differences. Magic is a normal sortable categorized list, no Materia. Skills use points, gear nodes/pipes, description preview only, free respec outside combat; prerequisites and transactional cost come from actual game design. Shop Buy/Sell/Buyback only, compare equipment, show currency and quantity, merchant preview/background where supplied. Revalidate transactions and return errors, never mutate inventory from the widget itself.

### Exploration, dialogue, maps and journal
Persistent octagonal minimap with rotation/north/zoom, quest tracker, party health, environmental status and contextual prompts. Static dialogue portraits, speed, history, auto advance and skip. World 3D map plus Victorian regional maps, discovered destinations, route selection, travel animation driven by game travel system. Quest categories main/side/character/exploration/completed/failed; multiple track/untrack, nearby auto-track toggle. Encyclopedia uses reveal flags for enemies/items/characters/locations/lore/tutorials; no spoilers from raw data asset bindings. Statistics shows actual achievements and records. Notifications queued by actual event and priority. Tutorial text/cards/interactive replay. No headquarters screen.

### Save/load
Manual save anywhere outside a town, castle or dungeon, or at a designated save point. Block during combat or transition. Unknown location fails closed. The supplied `EvaluateManualSave` is a pure UI helper; enforce the same policy again in the authoritative save service using current context, not an old cached snapshot. A designated save point is a domain state, not a button that bypasses rules. The user did not select autosaving; do not add it. The existing checkpoint/retry behavior is separate and must be confirmed with the game code. Save screenshot thumbnails come from real runtime captures; if not available, neutral empty frame. Handle overwrite, corrupted files, failed saves/loads, invalid checkpoint and storage issues with honest messages. Do not show success until save service completes.

## 6. Input, accessibility and sound

Controller-first directional focus, explicit neighbors for irregular skill-tree and anatomical slots, shoulder tabs/character switching, keyboard/mouse equivalent actions, device prompts from actual remapped bindings, focus restoration, no mouse-only UI. Use existing input system, likely Enhanced Input if project already uses it; ensure UI action handling in UIOnly and paused states. Mouse hover should not create a fake focus when gamepad is active. Keep a safe path to Back and Quick Resume regardless of remapping; disallow destructive binding conflicts or require explicit resolution. Provide sliders/toggles for UI scale, text size, opacity, motion/flashing, high contrast, colorblind palettes, HUD visibility/simplified mode, minimap controls. Status and comparison colors must have textual/icon equivalents. Apply/restore settings through the game's settings persistence; support preview and cancel where appropriate.

Use the user-provided UI sound pack with explicit events: focus changed, confirm, back, error, open/close, notification and Limit-ready if supplied. Do not generate a substitute. Debounce focus sounds, prevent rapid repeat spam, obey UI sound volume. Separate cue playback from business logic. No unlockable UI themes.

## 7. Milestone and verification gates

| Milestone | Implementation | Required exit check |
|---|---|---|
| UI-01 | Approve main menu in Stitch, export design system + art | Exactly five cards, all commands, clear cursor, no website chrome |
| UI-02 | Approve battle HUD and variants | Exactly five stacked rows, timeline, hidden HP rules, HUD restored after animations |
| UI-03 | Import component art, configure DPI, build reusable UMG primitives | Same component art across screens, no flattened screenshot, scale and focus validated |
| UI-04 | Integrate router, pause, controller, settings | Back/resume from every screen; world truly paused; pre-existing pause preserved; input restored; no focus trap |
| UI-05 | Main menu, status, equipment, inventory, magic, skills, formation | Actions invoke real domain services, five members, preview does not mutate gameplay |
| UI-06 | Battle commands/targets/timeline/Limit/Combo/boss/results/speed | Play actual encounter, confirm no turn double-submit or hidden data leaks, valid targeting, HUD lifecycle |
| UI-07 | Exploration, dialogue, map, journal, shop | Track real quests, route/travel, transaction and dialogue states |
| UI-08 | Save/load, encyclopedia, statistics, title, tutorial | Save restrictions match domain, screenshot cards, reliable failures, no fabricated records |
| UI-09 | Accessibility, responsive variants, audio, performance | Controller-first all screens; localization and 150% text; 720p/1080p/4K/ultrawide; profile on target hardware |

Acceptance tests beyond supplied pure helpers: five visible rows at standard layout; selected main-menu card expands and closes; switching focus modes; controller unplug/replug; keyboard/mouse switch; list sort retaining stable ID; all selection edge cases; modal defaults to Cancel; pause from exploration and pre-paused world; menu close during travel; unscanned enemy and hidden actions; boss phases; target removed while choosing; Combo becomes invalid before confirm; all five downed/affected states; auto/manual switch; defeat with missing checkpoint; save inside every restricted zone with/without save point; transition/combat save blocked; invalid/corrupted save; text expansion, high contrast and reduced-motion; no focus cursor on hidden widget; low-resource/empty lists; render target released; no unintentional gameplay tick while pause menu is open. Add Unreal functional tests and gameplay-adapter unit tests in the actual repo.

## 8. IDE handoff

> Read DESIGN.md, STITCH_SCREEN_PROMPTS.md, UI_ASSET_CHECKLIST.md and the approved Stitch exports. Audit the existing game code and asset inventory before changing architecture. Implement one milestone at a time in existing Unreal C++/UMG. Use the included plugin only where it fits current ownership of UI and input; merge rather than duplicate an existing subsystem. Preserve exactly five party members, all active, and every locked decision. No fabricated game data, no temporary placeholder art unless explicitly authorized, no copied FFVII art, no recreation of the game project, no browser UI embedded instead of UMG. List unavailable assets/API inputs as blockers. Implement real working code, compile and run functional tests in the project's installed engine, and document specific changes and remaining blockers. Use actual Stitch art as reference, recreate layered UI widgets, validate controller-first navigation, full world pause, correct save policy, responsiveness, accessibility and combat information visibility. Keep logic separate from layout, gameplay authoritative, and report verification evidence for each milestone.
