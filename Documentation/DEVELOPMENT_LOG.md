# Development log

## Initial development session, December 8–9, 2026

- Located Unreal Engine 5.8.4 and verified the Win64 compiler and SDK through UnrealBuildTool. Set both targets to the engine's V7 build defaults and opened the editor project.
- Anchored local `main` on the existing GitHub README commit. Set up Git exclusions for licensed asset roots, derived level packages, personal ownership data and build artifacts.
- Indexed the complete Fab export and scanned the configured and alternate vault paths. Found the ElderBoom in GLB format and confirmed Loomle Bridge and DayNightSystem load in UE 5.8.4.
- Imported a bounded ElderBoom arrival area through Interchange, added a local test pawn Blueprint and game mode, placed camera and navigation volumes and applied owned Gravel Road textures where the GLB exported a solid-black terrain material.
- Added the native exploration controller, collision-aware camera and an editor tab with catalog search, level audit and playtest launch.
- The Development package initially hit a local Zen store startup loop. Rebuilt with file-backed cooking and IoStore packaging. The packaged terrain material was recompiled after correcting the Unreal node connection.
- Rendered PIE measured motion for the keyboard and simulated gamepad, a jump and return to ground, and an intermediate FOV during the blend. The Recast build still produces zero active tiles. See the blocker entry.
- Unreal AutomationTool completed the final Win64 Development package and the direct startup loaded the Elderboom map and its local game mode. Captured 480 frame samples on the RTX 3060. See the performance targets document.

## Elderboom navigation fix, December 9, 2026

- Recast had no geometry in its octree even though the imported ground supported collision traces. The World Builder now registers the imported meshes' physics triangles for navigation. Commissioning waits for Unreal's asynchronous map-load lock to clear before building and saving the tiles.
- The saved level generated nine active tiles. In a fresh rendered PIE session the Player Start projected directly under its authored XY position. Recast returned a complete 350 cm path to the crossing, and path following brought the grounded pawn within 35 cm of the destination. Keyboard, simulated gamepad, jump, and camera checks also passed.
- Rebuilt the Unreal 5.8.4 Win64 Development package and verified that launching it loads Elderboom with the local game mode.

## Elderboom camera occlusion, December 9, 2026

- Identified 108 wall pieces and 19 roof pieces in the commissioned arrival level. Several imported roof panels have wall mesh names and were identified from their assigned roof materials. Collision responses for the camera trace are saved on the level instances, including gables that inherited their mesh asset profiles.
- The player view hides occluding primitives along the pawn silhouette. PIE confirmed that both the front wall and roof clear the player head and torso, restore on return to the arrival, and retain their collision and world visibility. The navigation, input, jump and camera regression checks also passed.
- Rebuilt the editor and Win64 Development package. The packaged executable loaded the commissioned Elderboom level.

## Elderboom floor visibility, December 9, 2026

- The arrival import lacked a walkable upper floor. Commissioned the two-level Watch Loft with owned Hearthvale meshes, a continuous stair route, and local navigation. The level has 15 active Recast tiles after commissioning.
- The loft's floor visibility volume hides geometry above the player's feet in the local view. The camera sweep uses the same cutaway while the deck and stairs retain physical collision.
- Rendered PIE walked under the deck, climbed 300 cm, descended, and exited the footprint. It verified clear sightlines below, restoration upstairs and outside, and retained collision. The input, jump, camera, wall, roof, and arrival navigation checks also passed.
- Rebuilt the UE 5.8.4 Win64 Development package and verified startup into Elderboom with its local game mode.

## Full Elderboom town

- Imported the rest of the licensed village as a companion level. The arrival and exterior account for all 48,273 source mesh placements. The exterior importer batched 37,993 ground-cover instances. Town commissioning added 52 terrain tiles to the original 12 and generated 225 Recast tiles.
- Matched the 20 source building footprints to 20 named entrances. Furnished nine room types with Hearthvale and ElderBoom meshes, plus native Fantasy Alchemist House props. Four alternate layouts use deterministic assignments keyed by building ID. The doors stream their interiors on request and unload them after return.
- Walked a 132 m route to the east orchard in rendered PIE. Verified keyboard and simulated gamepad input at every building, safe interior and exterior spawns, and reciprocal return. A separate PIE session restored all 20 building visit records and kept the inn lamp's state separate from the brewhouse.
- The town-wide camera audit identified tree branches, hay bales, gables and framing posts along entrance sightlines. The cutaways now cover those pieces, and rendered PIE passed all 40 building approach and return views. Limited dynamic exterior shadows to nearby geometry and removed shadow casting from grass and flowers.
- Rebuilt Win64 Development with the full exterior and all 13 layouts. The package launched into Elderboom and the 1080p stationary capture averaged 7.28 ms per frame after warm-up.

## Elderboom and Whisperwood trailheads

- Adapted the owned birch forest demo into `L_Whisperwood`, enabled Recast around the trailhead, and added signed travel exits and reciprocal Player Starts to both maps.
- In rendered PIE, the pawn followed a 61.2 m route to Elderboom's south gate and an 11.4 m route to the forest return gate. The keyboard outbound interaction and simulated gamepad return both opened the intended map. Both arrivals matched the authored XY coordinates and stayed grounded.
- The round trip preserved visits to the inn and brewhouse, including while in Whisperwood. Reopening the rooms in Elderboom confirmed the inn lamp was off and the brewhouse lamp was on.
- The Elderboom movement, camera, cutaway and navigation regression passed. Rebuilt Win64 Development with both destinations and smoke-tested startup into each map.

## Whisperwood and Faymere trailheads

- Converted the owned Faymere FBX scene and companion textures into a local map. The import retained 10,717 placements and batched 2,622 ground-cover instances. Commissioning generated 352 Recast tiles and placed the reciprocal Faymere entrance on the west riverbank.
- Rendered PIE used keyboard input from Whisperwood to Faymere and simulated gamepad input to return. The full route from Elderboom retained the exact set of two building visits in both destinations. Reopening the rooms in Elderboom confirmed the inn lamp stayed off and the brewhouse lamp stayed on.
- Rebuilt Win64 Development with all three maps and smoke-tested startup in each. The Whisperwood and Faymere startup checks used their new arrival tags.

## Eldervale scaled overworld

- Authored a 202 by 142 metre miniature map, a continuous trade road, a walkable river bridge and labeled landmarks for Elderboom, Whisperwood and Faymere. The overworld uses the shared trailhead interaction and a wider following camera.
- Commissioning generated 306 Recast tiles and checked routes from each entry point to every local destination. Rendered PIE used all six exits, physically crossed the bridge in both directions, and verified grounded arrivals at every named spawn.
- Reopened the Elder Bough Inn and the brewhouse after returning to Elderboom. Both visits persisted and the inn lamp stayed off while the brewhouse lamp stayed on.
- Rebuilt Win64 Development and smoke-tested startup into Elderboom, Whisperwood, Faymere and the overworld.

## Crownfall Cathedral

- Integrated a project copy of the owned native cathedral. Added reciprocal travel from east of Faymere, camera framing in the nave and stair towers, and floor visibility for both galleries. The local Recast build has 88 active tiles.
- Headless PIE entered from the overworld, followed the east spiral up 11 m to the gallery and walked back down. It reached all four sampled elevation bands on the way up and down with zero measured fall distance, then returned to the named overworld arrival.
- The rendered check hit its load timeout on the initial asset build. The direct Elderboom, Whisperwood and Faymere travel regression passed. Rebuilt Win64 Development and smoke-tested startup into Crownfall and its overworld return point.

## Crownfall service landing

- Added a mantle ledge, an 11.2 m maintenance ladder and a two-stop lift with call stations and an upper gate. The service landing connects to the existing east gallery.
- PIE mantled the 120 cm ledge, stopped and resumed on the ladder, climbed and descended, and stayed grounded during both 11.04 m lift trips. The Crownfall exit returned the player to the named overworld arrival with zero horizontal offset.

## Eldervale time and weather

- Added a session clock shared across map travel with regional forecasts, sun and sky lighting, moonlight, mist and rain. Crownfall retains its authored interior lighting.
- Rendered PIE captured day, night, rain and mist in Elderboom, then carried the clock through Whisperwood, Faymere, the overworld and Crownfall. The clock rolled over at midnight. The low and high Effects settings produced 36 and 180 active rain streaks in the same scene.
- Rebuilt and smoke-tested the Win64 Development package in all five maps. Each map loaded its regional environment controller, and the packaged cathedral loaded both traversal actors.

## Reciprocal trailhead editor

- Added paired map drafts and Recast previews to World Builder. Each end records the validated route against the saved map revision. Both arrival markers and departure triggers are created in one transaction.
- The automated editor test rejected an off-mesh arrival and a changed inactive-map draft. It saved both maps, undid and redid the pair, and reached both named arrivals in PIE using keyboard and gamepad interaction.
- The packaged RTX 3060 benchmark walked the same 29.78 m Elderboom route twice in each weather condition at 1080p Epic. Clear averaged 82.94 FPS and rain 81.66 FPS. See [Performance targets](PERFORMANCE_TARGETS.md) for frame-time distributions and warm-up peaks.
