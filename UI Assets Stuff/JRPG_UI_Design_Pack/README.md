# JRPG UI design pack

## Start here
1. Import `DESIGN.md` into a single Google Stitch project, or paste its body if the current UI does not expose file import.
2. Paste the master prompt and then screen 01 from `STITCH_SCREEN_PROMPTS.md`. Approve the main menu before creating the rest. Keep all screens in that same project. Use the approved screen as visual reference; provide actual cast art, real map art and game data once available.
3. Generate subsequent screens and their state variants. Export designs, separate art if available, and screenshots. Do not expect Stitch to deliver game-ready layered PNGs or Unreal widgets automatically; isolate or recreate elements where required. The browser preview is not the shipping game UI.
4. Use `UI_ASSET_CHECKLIST.md` to produce the original UI textures and icons, then `UNREAL_IMPLEMENTATION.md` for IDE implementation.
5. `Unreal/JRPGUI/` contains a small C++ runtime module foundation for menu stack, input focus and pause ownership, plus view-data and save-context utilities. It is source, not a compiled plugin or finished game. Integrate it into the existing Unreal project, configure module/plugin and actual game adapters, author UMG widget trees, and compile/test in the installed engine. No project source, actual character assets or UI sound pack was provided in this session.

## Scope and limitations
- This is a complete *design specification and prompt catalog*, component/asset checklist, and a runtime implementation foundation. It does not contain Stitch-generated finished mockups or a complete tested game UI. Those require the actual Stitch output and existing Unreal gameplay code.
- The exact color values, IBM Plex Sans, layout measurements, proposed screen names and animation timings are design recommendations, not separately confirmed user choices.
- Save anywhere is allowed outside towns, castles and dungeons, or at designated save locations. Do not allow manual saves in combat or restricted transitions. The existence and behavior of checkpoint persistence is a gameplay integration question; no automatic-save policy has been assumed.
- All five characters participate in combat, no reserves, and party formation manages positions, not roster substitution. No item rarity color system or unlockable UI themes.
- Automatic combat has Attack-only, intelligent and per-character behavior modes, with offensive/defensive/balanced presets; no Gambit editor.
- Source references: https://github.com/google-labs-code/design.md/blob/main/docs/spec.md and https://blog.google/innovation-and-ai/models-and-research/google-labs/stitch-design-md/ ; Unreal DPI docs: https://dev.epicgames.com/documentation/en-us/unreal-engine/dpi-scaling-in-unreal-engine ; Unreal widget/input overview: https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-widgets-in-unreal-engine .
