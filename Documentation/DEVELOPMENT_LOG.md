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

## Forgotten Catacombs

- Added a dungeon branch from Crownfall's west aisle with a sloped processional, the Keepers' Rest burial chamber, and a service passage that loops back to a two-way ladder.
- Rendered PIE followed the descent with no measured fall, climbed the 3.6 m ladder both ways, and returned to the named west-aisle arrival before taking Crownfall's original exit to Eldervale. The regional clock advanced underground while the catacombs kept their authored lighting.

## Highcrest Capital, Castle and Zeppelin Station

- Built the first Highcrest district around the gate market, the 6 m Marble Stair and the upper promenade. Added reciprocal travel with Faymere, Crownfall's east aisle, the scaled overworld, Highcrest Castle and Zeppelin Station.
- Local PIE walked the castle's 3.3 m rampart loop and the station's 8.3 m climb from the ticket hall to the boarding gallery without a measured fall. The integrated run used all ten Highcrest travel legs with grounded arrivals at the exact named markers and kept the same Eldervale clock throughout.
- Brought Highcrest's gate camera closer and reduced the paving pattern scale. The same 176 cm player capsule projects to 23% of the 16:9 frame at the gate and 21% in Terrace Plaza. Revised station cameras keep the whole player in view at the ticket hall, stair landing, and boarding gallery.
- Rebuilt the Win64 package, launched Elderboom and each of the three new maps, and captured the revised station entrance from the packaged game.

## Eldervale discovery trail, Highcrest Keep and Zeppelin Cabin

- Added the Wayfarer's Journal and a four-stop discovery trail from Elderboom through Whisperwood and Faymere to Highcrest. The journal also records the Keepers' ledger in the Catacombs, the garrison roll in the Keep and the pilot's chart in the Cabin.
- Opened the Castle's upper terrace to a playable keep and archive. Opened the Station's boarding gallery to the moored zeppelin's passenger cabin. Both branches have return doors to named arrivals.
- Integrated PIE walked all seven discoveries, reread a landmark without duplicating it, and took fourteen travel legs with grounded arrivals at the exact named markers. The recorded inn visit survived every transition.
- A fresh editor process reopened the same save, restored all seven journal entries and confirmed the inn lamp was still off. The test exercised keyboard and simulated gamepad journal controls.
- Rebuilt the editor and Win64 Development targets. The packaged build launched into Elderboom, Highcrest Keep and Zeppelin Cabin, and rendered the Cabin on the RTX 3060.

## Waystations and the River Dispatch

- Added four Recast-validated waystations. Checking in saves a named return point and resting advances to the next 06:00. Existing exploration saves also record the day and hour, which drive the weather forecast on restart.
- Added the River Dispatch from Elderboom through Faymere to Highcrest. Its three handoffs update the journal. Delivery opens the two-way coach route between the village and Terrace Plaza.
- PIE walked the whole quest, tested both rest controls and verified the coach lock before delivery. The five departures reached their named starts with zero horizontal offset. Rendered PIE restarted at Terrace Waystation with the saved day, afternoon hour, mist forecast and completed dispatch.
- Rebuilt Win64 Development and verified fresh startup in Elderboom, saved startup at the Terrace Waystation and the explicit Elderboom startup override.
- Reloaded a save from the previous build. All seven discoveries, the inn visit and the unlit lamp were preserved.

## The Silent Watch

- Added an archivist's request in Highcrest Keep and journal objectives for the Hollow Sentinel in the Forgotten Catacombs. The owned jRPG template started its sample battle with a dedicated game instance, mode and controller. The Catacombs encounter uses Aetherbound's exploration controller and save.
- Commissioned a visible pulse ring, a timed dodge, one counterstrike per recovery, and a grounded retry in the lower hall. Victory opens the Ward Stair into Crownfall's west aisle. Reporting to Highcrest completes the journal entry.
- Rendered PIE and the Win64 Development package each walked the full route with ten named arrivals. Both confirmed the locked stair, defeat and reset, discovery retention, a successful in-range dodge, the three counterstrikes, and completion at the archive.
- Restarted PIE and the packaged game from their completed saves and used the unlocked Ward Stair again. The Sentinel stayed defeated and the Garrison Roll stayed recorded.
- Replayed the original Catacombs traversal, including both directions on the 3.6 m ladder and the return through Crownfall to the overworld.
