# Handoff

Open the local `Aetherbound.uproject` with Unreal Engine 5.8.4. On the initial machine the engine is under `C:/Program Files/UE_5.8`. The local `Config/UserEngine.ini` opens the Elderboom map and specifies it as the default game map. In the editor, use **Tools → Aetherbound World Builder → Play open level** or press Play. Move with the left stick, WASD or arrows. Jump with the south button or Space. Use E or the west face button at building entrances, exit doors and interior lamps.

The GitHub repository is public. A clean clone opens with the UE default template world. Restore the licensed local content, the private Fab export and the local startup config from the asset snapshot before trying the local Elderboom map. Leave runtime marketplace plugins disabled until their packaging checks are complete.

## Updating the private registry

Run `python Scripts/fab_registry.py import <export.json> --vault <VaultCache>` from the project. The current installation also uses `--legacy AssetRegistry/Local/native-cache.json` for confirmed native payload/demo paths. Use `python Scripts/fab_registry.py search ElderBoom` or reload the World Builder panel.

## Replaying the first import

Use `Scripts/prepare_elderboom.py` with the local listing GLB and a new file under `Saved/FabImport`. Set `AB_ELDERBOOM_GLB` to that file and run `Scripts/Run-EditorPython.ps1 -Script Scripts/import_elderboom.py`. The import expects fresh asset and map paths.

Copy `Characters/UE5_Mannequins` and `Characters/UEFN_Mannequin/Meshes/Character_LodSettings.uasset` into their matching project Content paths from the installed Game Animation Sample. Set `AB_ELDERBOOM_GROUND_TEXTURES` to a JSON object with local `BaseColor` and `Roughness` paths from Gravel Road. Run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_elderboom.py` to build the local test map configuration.

To rebuild navigation on the initial arrival-only level, rerun `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_elderboom.py`. Use town mode for the connected exterior. The level is saved once Recast can project the Player Start. Run `Scripts/Run-EditorPython.ps1 -Script Tests/elderboom_pie.py -Render` to verify the path from that start to the crossing.

The commissioning pass also assigns the wall and roof cutaway tags on the local level. Apply `AB.Occlusion.KeepVisible` to a component before commissioning to keep a particular mesh visible. The rendered PIE test checks both cutaways and captures their views in `Saved/FabImport`.

The Watch Loft uses owned Hearthvale meshes. Restore the pack's `Hearthvale/Meshes`, `Hearthvale/Material` and `Hearthvale/Textures` folders at the same paths under project Content, then run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_elderboom_loft.py`. The script authors the loft and regenerates its local navigation. Existing level users can edit the Watch Loft Visibility actor's footprint, surface heights and per-floor geometry in the Details panel.

## Replaying the full town

1. Generate the second GLB with `Scripts/prepare_elderboom.py <source.glb> <town.glb> --outside-arrival --vegetation-texture-size 512`. Pillow supplies the vegetation texture resampling. Run `Scripts/audit_elderboom_source.py <source.glb> Saved/FabImport/ElderboomSourceInventory.json` to inventory the terrain, roof footprints and door candidates.
2. Set `AB_ELDERBOOM_GLB` to the new town GLB, set `AB_ELDERBOOM_IMPORT=town` and run `Scripts/Run-EditorPython.ps1 -Script Scripts/import_elderboom.py` with a fresh town asset and level destination. The importer batches the grass and flowers into spatial instances.
3. Set `AB_ELDERBOOM_COMMISSION=town` and run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_elderboom.py`. This saves the exterior as an always-loaded sublevel of the existing arrival and builds town-wide navigation.
4. Restore the owned Fantasy Alchemist House props and dependencies at `/Game/Alchemy_Hut` from the private asset snapshot. Run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_elderboom_interiors.py`, then run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_elderboom_buildings.py`. The latter writes the local entrance manifest to `Saved/FabImport/ElderboomBuildingManifest.json`.
5. Run the source audit with `--manifest Saved/FabImport/ElderboomBuildingManifest.json` to confirm the roster covers every source footprint. Run `Scripts/Run-EditorPython.ps1 -Script Tests/elderboom_town_pie.py -Render`. Set `AB_ELDERBOOM_VERIFY_BUILDING_SAVES=1` for a second PIE run that reloads visit and lamp state.

## Replaying the Whisperwood connection

Restore the owned Free Stylized Birch Forest pack at `Content/StyleHex_Studio` with its original folder structure. With the full town and its interiors commissioned, run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_whisperwood_travel.py` to create the local forest map and author both trailheads. Take Elderboom's south road toward the Whisperwood Forest sign, then use E or the west face button. Use the Elderboom sign at the forest trailhead to return.

Set `$env:AB_BUILDING_PIE_SAVE_SLOT = 'AetherboundTravelPIE_' + [guid]::NewGuid().ToString('N')` and run `Scripts/Run-EditorPython.ps1 -Script Tests/whisperwood_travel_pie.py -Render`. The test uses its own save slot and writes the arrival views and `WhisperwoodTravelPIE.json` under `Saved/FabImport`.

## Replaying the Faymere connection

Use the owned `Village2.fbx` and the folder containing the companion `Village2.mtl` and texture files. Run `blender --background --factory-startup --python-exit-code 1 --python Scripts/prepare_faymere.py -- <Village2.fbx> <OBJ-texture-folder> <Faymere.glb>` with Blender 4.5 LTS. Set `AB_FAYMERE_GLB` to the generated GLB. Run `Scripts/Run-EditorPython.ps1 -Script Scripts/import_faymere.py` against fresh map and asset paths, then run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_faymere_travel.py` with Elderboom and Whisperwood restored. The forest trail to Faymere leads to the village's west bank.

Set `AB_PIE_FAYMERE_TRAVEL=1` and supply a new `AB_BUILDING_PIE_SAVE_SLOT` as above. Run `Scripts/Run-EditorPython.ps1 -Script Tests/whisperwood_travel_pie.py -Render` for the full round trip. The test writes `Saved/FabImport/FaymereTravelPIE.json` and captures both new arrival views.

## Replaying the scaled overworld

With the three local maps commissioned, run `blender --background --factory-startup --python-exit-code 1 --python Scripts/prepare_eldervale_overworld.py -- Saved/FabImport/EldervaleOverworld.glb` using Blender 4.5 LTS. Set `AB_ELDERVALE_OVERWORLD_GLB` to the generated file's absolute path and run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_eldervale_overworld.py`. Follow the **Eldervale Overworld** waypost from a local map. Walk to any labeled settlement marker on the overworld and interact with E or the west face button.

Set `AB_PIE_OVERWORLD_TRAVEL=1` and supply a fresh `AB_BUILDING_PIE_SAVE_SLOT` as above. Run `Scripts/Run-EditorPython.ps1 -Script Tests/whisperwood_travel_pie.py -Render`. The test uses all six travel exits, checks both crossings of the river bridge, and writes `Saved/FabImport/OverworldTravelPIE.json`.

## Replaying the Crownfall connection

Restore the owned Crownfall pack at `Content/Crownfall`. Keep its packed level actors at `Content/__ExternalActors__/Crownfall`. With the Eldervale overworld commissioned, run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_crownfall.py`. The script creates a local copy of the native cathedral, supplies exploration navigation and camera framing, and signs its reciprocal entrance on the east side of the overworld beyond Faymere.

Run `Scripts/Run-EditorPython.ps1 -Script Tests/crownfall_pie.py`. The test enters from the overworld, uses the east spiral stair to reach the upper gallery and descend to the nave, then returns to the overworld. The report is `Saved/FabImport/CrownfallPIE.json`. Use `-Render` for scene captures after the cathedral's assets have compiled.

The east side of the nave has a maintenance ledge, a ladder and a call lift to the service landing. Face the ledge and press Space or the south face button to mantle. Use E or the west face button to mount the ladder, then climb with W/S or the left stick. The ladder releases onto the floor at either end. Use the same interact button at an empty call station or aboard the platform. The upper gate opens when the lift reaches the landing.

Run `Scripts/Run-EditorPython.ps1 -Script Tests/crownfall_vertical_pie.py` for the mantle, both ladder and lift directions, and the return to Eldervale. The report is `Saved/FabImport/CrownfallVerticalPIE.json`. Set `AB_CROWNFALL_CATHEDRAL_ONLY=1` for a cathedral-only commissioning pass when the overworld already has its Crownfall entrance.

## Exploring the Forgotten Catacombs

After commissioning Crownfall, run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_forgotten_catacombs.py` with the same Crownfall and Hearthvale assets installed. The script saves the catacombs and adds a signed entrance in Crownfall's west aisle. Use E or the west face button at the sign to enter. Follow the slope to the Keepers' Rest, then take the service passage to the ladder shortcut. The return door leads back to Crownfall's west aisle.

Run `Scripts/Run-EditorPython.ps1 -Script Tests/forgotten_catacombs_pie.py -Render` to verify the round trip, the grounded descent, both ladder directions and the original exit to Eldervale. The report and captures go to `Saved/FabImport`.

### The Silent Watch

After commissioning Highcrest Keep and the discovery trail, run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_catacombs_quest.py`. Read the request at the Royal Archive, then go to Keepers' Rest through Crownfall. Press **E** or the **west face button** at the Ward Seal to wake the Hollow Sentinel. Use **Shift / RB** to dodge the amber pulse and **F / east face button** to strike during the blue opening. After a defeat, **E / west** retries from the lower hall. Victory opens the Ward Stair back to Crownfall. Return to the archivist's request to complete the quest.

For PIE, launch the editor with `-ExecutePythonScript=<absolute path to Tests/catacombs_quest_pie.py>` and `-ABCatacombsTest=Run`. For packaged Development testing, launch the game with the Highcrest Keep package path and the same test flag. Use a fresh `-UserDir` for each run. Both use the dedicated `AetherboundCatacombsAutomation` save slot. Rerun with the same user directory and `-ABCatacombsTest=Reload`, using the Catacombs package path for the packaged game. Use `-ABCatacombsCapture` in a rendered run to save the pulse and completed journal screenshots.

## Exploring Highcrest and its branches

Restore the owned Fantasy Kingdom Capital Kit at `Content/Kingdom_Capital` and the owned Steampunk Zeppelin Station pack at `Content/Steampunk_Zepline_Station`. With Faymere, Crownfall and the overworld commissioned, run `Scripts/commission_highcrest.py` through `Scripts/Run-EditorPython.ps1`. Then commission `Scripts/commission_highcrest_castle.py` and `Scripts/commission_zeppelin_station.py`. Rerun the capital commission to add the exits to the castle and station after their maps exist.

Take the Highcrest road from Faymere or select Highcrest on the overworld. The Marble Stair links the gate market to Terrace Plaza. Signs on the upper promenade lead to the Castle, Crownfall Cathedral and Zeppelin Station. The castle's royal court and rampart form a walkable loop, and the station's upper boarding gallery overlooks the berth.

Run `Scripts/Run-EditorPython.ps1 -Script Tests/highcrest_pie.py -Render` to verify the stairs, the shared clock, and the five round trips. See `Saved/FabImport/HighcrestPIE.json` for the travel measurements.

## Walking the Eldervale discovery trail

The Wayfarer's Journal opens with **J** or the controller **View** button. Use **Page Up / Page Down** or **LB / RB** to turn pages. Examine the four trail landmarks with **E** or the west face button to record them. The journal also records the Keepers' ledger, Highcrest's garrison roll and the pilot's chart as optional entries. Records share the existing local save with building visits and lamp settings.

With Highcrest Castle and Zeppelin Station commissioned, run `Scripts/commission_highcrest_keep.py` and `Scripts/commission_zeppelin_cabin.py` through `Scripts/Run-EditorPython.ps1`. The doors to the keep and cabin are on the castle's upper terrace and the station's boarding gallery. Run `Scripts/commission_eldervale_discoveries.py` after all destinations exist.

For a clean route test, set `AB_BUILDING_PIE_SAVE_SLOT` to `'AetherboundDiscoveriesPIE_' + [guid]::NewGuid().ToString('N')` in PowerShell and run `Scripts/Run-EditorPython.ps1 -Script Tests/eldervale_discoveries_pie.py`. Rerun with the same slot and `AB_ELDERVALE_DISCOVERY_RELOAD_ONLY=1` to check the recorded journal after restarting Unreal.

## Checking in at waystations

After commissioning the discovery trail, run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_eldervale_waystations.py`. The script finds clear approaches and return points on Recast for Elderboom near the village arrival, Whisperwood near the Elderboom trail, Faymere near its Whisperwood arrival and Highcrest in Terrace Plaza.

Press **E** or the west face button at a waystation to check in. Press **R** or the north face button to rest until the next 06:00. Both actions set the return point. The standard Elderboom launch resumes there on restart. Use `-ABStayAtStart` to open Elderboom directly while keeping the save.

Check in at Elderboom to start the River Dispatch, Faymere to get the stamp and Terrace Waystation to deliver it. The journal opens to the new objective at each handoff. After delivery, use the coach sign near either endpoint to cross directly between Elderboom and Highcrest.

Set `AB_BUILDING_PIE_SAVE_SLOT` to `'AetherboundWaystationPIE_' + [guid]::NewGuid().ToString('N')` and run `Scripts/Run-EditorPython.ps1 -Script Tests/eldervale_waystations_pie.py`. Rerun using the same slot and `AB_WAYSTATION_RELOAD_ONLY=1` with `-Render` to verify the resumed arrival and capture the completed journal page.

## Previewing time and weather

Eldervale starts at 09:30 and advances through one game day every 48 real-time minutes. Exploration saves record the current day and hour. The regional forecast uses the restored clock when the game restarts. On the first morning Elderboom starts clear, Whisperwood starts misty, Faymere starts rainy and the overworld starts clear. Crownfall keeps its authored interior lighting and follows the shared clock.

The `ABEnvironmentController` actor exposes a region profile, references to the existing sun, skylight and fog, and weather preview functions. Place one controller on a new map to set a custom profile. Use the world clock's `SetHour` and the actor's `PreviewWeather` and `ResumeForecast` in PIE. Day length is configurable as `DayLengthMinutes` under `[/Script/Aetherbound.ABWorldClock]` in Game config.

Run `Scripts/Run-EditorPython.ps1 -Script Tests/eldervale_environment_pie.py -Render` for scene captures, midnight rollover, time across five maps and precipitation scaling. Reports and captures are under `Saved/FabImport`.

Use `Scripts/Package-Elderboom.ps1` to create the local Win64 Development package under `Artifacts/Elderboom-Development`. It includes the commissioned Eldervale maps, including the Highcrest Keep and Zeppelin Cabin branches, when present.

Refresh the asset snapshot with `Scripts/Backup-SourceAssets.ps1 -BackupRoot <private-backup-folder>`. The snapshot includes source, content, the private catalog and the local startup configuration.
