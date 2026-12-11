# Handoff

Open the local `Aetherbound.uproject` with Unreal Engine 5.8.4. On the initial machine the engine is under `C:/Program Files/UE_5.8`. The local `Config/UserEngine.ini` opens Elderboom in the editor and starts the packaged game in the coastal hometown. In the editor, use **Tools → Aetherbound World Builder → Play open level** or press Play. Move with the left stick, WASD or arrows. Jump with the south button or Space. Use E or the west face button at building entrances, exit doors and interior lamps.

## Beginning in the coastal hometown

With the local Elderboom and the Hivemind Medieval Docks, Docks VOL2 Powell, Townsmith and Village packs installed, run the following through `Scripts/Run-EditorPython.ps1` in order.

1. `Scripts/commission_coastal_hometown.py` places the harbor square and both inland trailheads.
2. `Scripts/commission_opening_gathering.py` puts the reunion at the fountain and configures the existing Furious Five rigs.
3. `Scripts/commission_coastal_party_encounter.py` places the Tideglass Sentinel on the pier using Crownfall and Fantasy Crystal Cave assets.

Set the local `GameDefaultMap` to `/Game/Aetherbound/World/Eldervale/CoastalHometown/L_CoastalHometown` for normal packaged startup. A fresh save starts with the field-leader selection. Use **Up / Down** or **D-pad**, then **Enter / south button**. **Tab / Menu** reopens the same selection after the opening. The exploration save persists the selected field model, the completed reunion and the cleared encounter.

Use **E / west button** at the fountain to begin and advance the reunion. The inland departure opens when the gathering finishes. Interact with the Sentinel at the pier to enter the optional battle. Use **Up / Down** or **D-pad** to choose commands and **Enter / south button** to confirm. The current party starts each attempt at full health.

For an isolated PIE run, set `AB_BUILDING_PIE_SAVE_SLOT` to `'AetherboundCoastalPIE_' + [guid]::NewGuid().ToString('N')` and run `Tests/coastal_party_pie.py`. Reuse the slot with `AB_COASTAL_PARTY_RELOAD=1` to verify its saved state in a new editor process. `Tests/coastal_hometown_pie.py` covers the reciprocal road, and `Aetherbound.Party.Battle.RoundsAndResults` covers the battle outcomes.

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

After commissioning Crownfall, run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_forgotten_catacombs.py` with the same Crownfall and Hearthvale assets installed. The script saves the catacombs and builds a stair and doorway in Crownfall's west aisle. Use E or the west face button at that doorway. Descend the vestibule stairs and follow the slope to the Keepers' Rest, then take the service passage to the ladder shortcut. The vestibule door leads back to the same west-aisle stair.

Run `Scripts/Run-EditorPython.ps1 -Script Tests/forgotten_catacombs_pie.py -Render` to verify the west-aisle and vestibule stairs, the Ward Stair, both ladder directions and the original exit to Eldervale. The report and captures go to `Saved/FabImport`.

### The Silent Watch

After commissioning Highcrest Keep and the discovery trail, run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_catacombs_quest.py`. Read the request at the Royal Archive, then go to Keepers' Rest through Crownfall. Press **E** or the **west face button** at the Ward Seal to wake the Hollow Sentinel. Choose Strike, Guard or Mend with the **arrow keys / D-pad** and confirm with **E / Enter / west**. The enemy intent names the warrior in danger, or the whole party when Burial Chime is next. Confirm the defeat result to retry from the lower hall. Victory opens the Ward Stair back to Crownfall. Return to the archivist's request to complete the quest.

For PIE, launch the editor with `-ExecutePythonScript=<absolute path to Tests/catacombs_quest_pie.py>` and `-ABCatacombsTest=Run`. For packaged Development testing, launch the game with the Highcrest Keep package path and the same test flag. Use a fresh `-UserDir` for each run. Both use the dedicated `AetherboundCatacombsAutomation` save slot. Rerun with the same user directory and `-ABCatacombsTest=Reload`, using the Catacombs package path for the packaged game. Use `-ABCatacombsCapture` in a rendered run to save the battle and completed journal screenshots.

## Exploring Highcrest and its branches

Restore the owned Fantasy Kingdom Capital Kit at `Content/Kingdom_Capital` and the owned Steampunk Zeppelin Station pack at `Content/Steampunk_Zepline_Station`. With Faymere, Crownfall and the overworld commissioned, run `Scripts/commission_highcrest.py` through `Scripts/Run-EditorPython.ps1`. Then commission `Scripts/commission_highcrest_castle.py` and `Scripts/commission_zeppelin_station.py`. Rerun the capital commission to add the exits to the castle and station after their maps exist.

Take the Highcrest road from Faymere or select Highcrest on the overworld. The Marble Stair links the gate market to Terrace Plaza. Signs on the upper promenade lead to the Castle, Crownfall Cathedral and Zeppelin Station. The castle's royal court and rampart form a walkable loop, and the station's upper boarding gallery overlooks the berth.

Run `Scripts/Run-EditorPython.ps1 -Script Tests/highcrest_pie.py -Render` to verify the stairs, the shared clock, and the five round trips. See `Saved/FabImport/HighcrestPIE.json` for the travel measurements.

## Walking Eldervale's side routes

With Whisperwood, Faymere and Highcrest already commissioned, use the following scripts. Each route has paired thresholds and named arrivals. Run the rendered PIE scripts through `Scripts/Run-EditorPython.ps1`.

| Route | Commissioning script | PIE script |
| --- | --- | --- |
| Splitbank through Whisperwood's two hamlet trailheads | `Scripts/commission_whisperwood_hamlet.py` | `Tests/whisperwood_hamlet_pie.py` |
| Faymere's west-bank trail to the river docks | `Scripts/commission_faymere_docks.py` | `Tests/faymere_docks_pie.py` |
| Highcrest's lower market to the upper terrace through the Service Tunnels | `Scripts/commission_highcrest_tunnels.py` | `Tests/highcrest_tunnels_pie.py` |

Commission Whisperwood and Faymere through `Scripts/Run-EditorPython.ps1`. For Highcrest, preload the affected map by passing its package path to Unreal Editor after the project path. Run `commission_highcrest_tunnels.py` first with `L_HighcrestServiceTunnels` preloaded and `-HighcrestEntranceMap=tunnels`, then with `L_Highcrest` preloaded and `-HighcrestEntranceMap=street`. Pass the script's absolute path to `-ExecutePythonScript` on both launches. Create the empty tunnel level at `/Game/Aetherbound/World/Eldervale/Highcrest/ServiceTunnels/L_HighcrestServiceTunnels` first when restoring a workspace without the local map.

### Crownfall ruins

At Crownfall Cathedral, take the east-aisle stairs to the door marked Crownfall Ruins. The paired door in the ruined cloister leads back to those stairs. Either arm of the cloister leads to the First Eclipse Tablet.

With `Content/AncientRuins` and `Content/Abandonned_Temple` available, run `Scripts/commission_crownfall_ruins.py` first with `L_CrownfallRuins` preloaded, then with `L_Crownfall` preloaded. Pass the package path after the project path and the script path to `-ExecutePythonScript` on each editor launch. Create an empty `/Game/Aetherbound/World/Eldervale/Crownfall/Ruins/L_CrownfallRuins` first when restoring the local maps.

Set `AB_BUILDING_PIE_SAVE_SLOT` to `AetherboundCrownfallRuinsPIE` and run `Scripts/Run-EditorPython.ps1 -Script Tests/crownfall_ruins_pie.py -Render` to verify the doorway, cloister loop and tablet. The test uses a fresh save when the isolated slot is empty.

### Boarding for Ironreach

Climb Zeppelin Station's original stairs to the upper gallery and continue past the passenger cabin to Berth 02. Use E or the west face button at the Brassport gate to cross. The arrival gantry leads down to the workers' concourse and Boiler Room Café. Read the boiler log there for a journal entry, then return to the same boarding gate to travel back to the station.

With `Content/Steampunk_Cafe` and `Content/Steampunk_Zepline_Station` available, run `Scripts/commission_brassport_landing.py` and `Scripts/commission_zeppelin_ironreach.py` through `Scripts/Run-EditorPython.ps1`, in that order. Set `AB_BUILDING_PIE_SAVE_SLOT` to `'AetherboundZeppelinIronreachPIE_' + [guid]::NewGuid().ToString('N')` and run `Scripts/Run-EditorPython.ps1 -Script Tests/zeppelin_ironreach_pie.py -Render`. The test checks both travel directions, the cabin, both journal entries and the field model used by that slot.

### From Brassport to Meridian

Take the freight gate off Brassport's lower concourse to Rivet Market. Talk to Pell at the dispatch speaking tube and follow The Last Train to Meridian in the journal. In the foundry, read the raised dispatch report and trace the gauge on the shop floor to the Boiler Tunnels. Take the optional inspection stairs and ramp to find the night-shift log. Use E or the west face button at the pressure valve to restore service. The Brassport shortcut opens and Stormrail displays the reopened train service. At Meridian, examine the eclipse chart and gather all five at the telescope.

Run `Scripts/bootstrap_ironreach_chapter.py` through `Scripts/Run-EditorPython.ps1` to create any missing local map packages. Run these commissioners sequentially so each editor releases its map references before the next save.

| Maps | Commissioner |
| --- | --- |
| Brassport's freight and maintenance gates | `Scripts/commission_brassport_landing.py` |
| Rivet Market and Ironreach Foundry | `Scripts/commission_ironreach_industry.py` |
| Boiler Tunnels and Stormrail Station | `Scripts/commission_boiler_stormrail.py` with each map preloaded in a separate editor launch |
| Meridian Observatory | `Scripts/commission_meridian_observatory.py` |

Apply `Scripts/commission_ironreach_story.py` after the base maps have been created. With any of the five maps preloaded, the commissioner updates that map. Start from another map to update all five.

Set `AB_BUILDING_PIE_SAVE_SLOT` to `'AetherboundIronreachChapterPIE_' + [guid]::NewGuid().ToString('N')` and run `Scripts/Run-EditorPython.ps1 -Script Tests/ironreach_chapter_pie.py -Render` to walk the chapter, play both scenes and verify the inspection loop, rail state and locked routes. To verify the saved discoveries and the opened shortcut in a fresh editor process, pass `-ABIronreachChapterReload` with the same user directory, slot, and Python script.

### Beyond Meridian and the railway shop

Walk the road out of the coastal hometown to reach the first repeatable encounter. Restoring boiler pressure opens the railway supply shop in Rivet Market. Bring the optional night-shift log back to Pell for gold and the inspector's vest. Use I or the gamepad right-stick button to open equipment in the field. Shop and equipment menus use left and right to choose a warrior and up and down to choose gear.

Complete the telescope council and take Meridian's service gallery. Cross the bridge and ridge to the outpost, read the crew directions and enter the abandoned observatory. Winning the guardian fight opens the relay grille and allows the journal to record the chart.

Prepare the enemy and townfolk sources with `Scripts/prepare_encounter_intake.py` and import them with `Scripts/import_encounter_intake.py`. `Scripts/rig_static_forge_guardian.py` reproduces the Forge Guardian rig and battle takes from the owned GLB. Commission the route with `Scripts/commission_far_side_route.py`, the ruin with `Scripts/commission_far_side_observatory.py`, and the random battle stages and shop with `Scripts/commission_expedition_party.py`. The expedition commissioner accepts the hometown, market or ridge as its startup map.

Use `Tests/far_side_route_pie.py` for the six paired transfers and `Tests/far_side_observatory_pie.py` for the guardian, relay grille and saved clear. `Tests/expedition_party_pie.py` accepts the `AB_EXPEDITION_TEST_MODE` values `Road`, `Ridge`, `Market`, `MarketReload` and `MarketLocked`. Use dedicated slots prefixed `AetherboundExpeditionPIE_`. Start `Market` with a copied clear from the earlier Ironreach chapter and use the same slot for `MarketReload`.

## Continuing from the Far-Side Observatory

Read the relay chart beyond the guardian to unlock the Underdeep stair. Underdeep, Ashara, Verdanth and Tidebreak have five maps each. Each border uses a physical gate and a matching Player Start. Approach a side ledger or landmark and press **E** to add it to the journal.

The four authoring passes are `Scripts/commission_underdeep.py`, `Scripts/commission_ashara.py`, `Scripts/commission_verdanth.py`, and `Scripts/commission_tidebreak.py`. They use the authored packages and require the owned Content mounts in the dependency report. Keep the private asset snapshot alongside the project. The UE 5.8 Win64 packaging runner includes all four regions.

Run `Scripts/bake_party_foot_contacts.py` from Unreal Editor Python to regenerate the contacts on the ten field animation sequences. It saves their originals in the isolated Saved directory and writes `PartyFootContactCurves.json`. Run `Scripts/commission_contact_stages.py` after the enemy models, rest of the encounter sequences and original encounters are commissioned. It updates the physical combat staging and equipment in the hometown, Catacombs and Far-Side Observatory.

### Hyper Footsteps

Open the owned Hyper Footstep System v4 project in UE 5.8. Set `AB_HYPER_DESTINATION` to the Aetherbound project directory and run `Scripts/install_hyper_footsteps.py` in that editor. After building AetherboundEditor, run `Scripts/commission_hyper_footsteps.py` in Aetherbound to attach the foot sockets and assign the collision surfaces. The shared field pawn sends contact-curve transitions to Hyper's footstep component after the rig pose finishes updating. Keep the licensed `/Game/Hyper` packages in the local asset snapshot.

Run `Tests/hyper_footsteps_pie.py` with `AB_BUILDING_PIE_SAVE_SLOT` set to `AetherboundHyperFootstepsPIE` and `AB_HYPER_PIE_LOG` set to the absolute path passed to the editor's `-abslog`. Use a rendered PIE session with audio enabled and `LogABFootsteps` set to `Verbose`. The test walks the hometown court with all five warriors, crosses onto the pier, checks the active rock and wood sound cues, and verifies that stopping ends the footfalls.

### Melee Trace

Install Melee Trace 1.4.3 for UE 5.8 through Fab or under the project's `Plugins` directory, then build AetherboundEditor. The staged humanoid attack pose drives the trace through the held weapon or hand. During the swing, only the selected combatant receives melee traces. The selected target takes damage once at the impact frame when the trace has reached it.

Set `AB_PARTY_CONTACT_MELEE_TRACE=1` when running `Tests/party_contact_pie.py` with its isolated market save fixture. The test checks detected strikes, then disables the receiver for one swing to verify that a miss still advances the turn. Set `AB_PARTY_CONTACT_ALL_ARMED=1` to check the five purchased weapons.

### Advanced Modular Inventory

Install Advanced Modular Inventory 1.1 for UE 5.8 through Fab or under the project's `Plugins` directory and build AetherboundEditor. The party shares one inventory for shop purchases, quest gear, and battle rewards. Saves use the existing item IDs, which rebuild the plugin inventory on load and keep the save portable across installations.

Set `AB_CHECK_ADVANCED_INVENTORY=1` for the `Market` and `MarketReload` scenarios in `Tests/expedition_party_pie.py` and the guardian reward scenarios in `Tests/guardian_vaults_pie.py`. These tests check the plugin's inventory through purchases, equipment changes, battles, and reloads. Run `Aetherbound.Party.Inventory.Catalog` in the Automation panel to check the full gear catalogue and inventory rollback.

### Advanced Interaction System

Install Advanced Interaction System 2.1 for UE 5.8 before compiling or packaging Aetherbound. The field pawn uses the plugin's ground-level sphere trace to focus doors and lamps. The authored interaction volumes also support approaching a doorway from the side. The HUD and the interact button use the same target. The controller verifies the pawn is still within reach before opening a door or toggling a lamp.

Run `Tests/elderboom_town_pie.py` with a dedicated `AB_BUILDING_PIE_SAVE_SLOT` and a copy of `ElderboomBuildingManifest.json` in that editor user's `Saved/FabImport`. Run it again with `AB_ELDERBOOM_VERIFY_BUILDING_SAVES=1` and the same slot to check that visits and lamp settings survive an editor restart.

### Cometforge hometown residents

Install Cometforge NPC 1.1 for UE 5.8 before building. Aetherbound stages the plugin's llama.cpp libraries beside the project editor module. Mara and Orren use authored dialogue for the eclipse and the road to Elderboom. Their daily-life topics load the bundled local model on demand and generate replies using the resident's canon. The campaign save stores each resident's memory and flags alongside the reunion state.

Stage `HarborKeeper` and `RoadWarden` with `Scripts/prepare_encounter_intake.py`, import them with `Scripts/import_encounter_intake.py`, and run `Scripts/commission_hometown_residents.py` after the coastal hometown has been commissioned. The residents use their skeletal meshes' reference poses. The source takes translate both rigs below the walkable floor after Interchange import. Run `Tests/hometown_residents_pie.py` with an isolated `AetherboundResidentPIE` save slot, then run it again with `AB_RESIDENT_PIE_MODE=Reload` and the same slot.

## Continuing from Nerathis

After recovering the Lantern Sanctum's signal lens, take the side causeway from the dais to Frostheim. Follow The Fivefold Oath in the journal from Ridgehold through Skyreach, Solkaris, and Kenzora to the Ashlands. Finish the relay at the Dawn Beacon after defeating the Calamity Heart.

Restore the licensed Dragon, Dragon Cave, Village, City of Height, God City, Alien Biomass, Feudal Japan and Crystal Cave content mounts along with the earlier campaign dependencies. Run `commission_frostheim.py` before `commission_campaign_finale.py` to regenerate this route. Run `commission_regional_sidequests.py` before `commission_regional_sidequests_ext.py` to regenerate the regional quests and shortcuts. Launch each script in a separate editor process.

The input-driven finale test uses `Tests/campaign_finale_pie.py` with `-ABFinaleTest=Run`. It starts in the Lantern Sanctum and uses its own save slot. Run again with `-ABFinaleTest=Reload` and the same user directory to verify the finale save. In the Win64 Development build, use the same arguments with the Lantern Sanctum and Eclipse Crucible map URLs respectively.

Use `Tests/frostheim_progression_pie.py` in a fresh `AetherboundCampaignProgression_` slot for the winter stores quest, repeatable encounters, party rank and Ridgehold shop. For the other regional quests, use `Tests/regional_sidequests_pie.py` in a fresh `AetherboundRegionalSidequestPIE_` slot with `AB_REGIONAL_SIDEQUEST_MODE` set to Underdeep, Ashara, Verdanth, Eldervale, Ironreach, or Tidebreak.

### Late-game gear guardians

The Glacier Vault's lower gallery branches to the Rime Reliquary, where Bloodfrost Revenant guards Frostbound Leg Armor. Cloudhaven's Watch Balcony leads to Vaelith and the Celestial Cleaver on Starwatch Terrace. Ash Pass Shelter leads to the Cinder Foundry, where the Infernal Dragon Demon guards the Molten-face hammer.

Run `Scripts/prepare_fab_guardian_foes.py` through Blender 5.3 with `--characters BloodfrostRevenant Vaelith InfernalDragonDemon`. Import those three names with `Scripts/import_encounter_intake.py`, then run `Scripts/commission_late_guardian_vaults.py` after the campaign maps exist. The commissioner measures the skinned idle poses and targets Vaelith's and the demon's lower torso for melee. Set `AB_LATE_GUARDIAN_PIE=1` and `AB_BUILDING_PIE_SAVE_SLOT=AetherboundLateGuardianVaultsPIE` for `Tests/guardian_vaults_pie.py`. Use a rendered editor session with `-LogCmds="LogABBattleEffects Verbose,LogABMeleeTrace Verbose"` and set `AB_GUARDIAN_PIE_LOG` to its log to verify the frost, lightning, and fire projectiles.

The path off Sunspire Crossing's east shelf leads to the Stone Yard, where Elasmotherium Saxosum guards the Gilded filigree cuirass. The southern walkway off Solkaris's Diagnostic Gallery leads to the Relay Reliquary, where Clastomechanus Angelus guards the Mechanical Relic Blade. Run `Scripts/rig_standalone_guardians.py` through Blender with the local Fab Library and an output directory on F: as its arguments. Import the resulting `ElasmotheriumSaxosum` and `ClastomechanusAngelus` intakes, then run `Scripts/commission_standalone_guardians.py` after commissioning Sunspire and Solkaris. Set `AB_GUARDIAN_SELECTION=ElasmotheriumSaxosum,ClastomechanusAngelus` to run just these two cases in the guardian PIE fixture.

## Using the exploration compass

Install Solid Compass and Ping System for Unreal 5.8 from Fab. Run `Scripts/Install-SolidCompass.ps1 -PluginSource <folder-containing-SolidCompassSystem.uplugin>` to build a local copy in the project. The project can launch without the plugin.

Press **P** or **left trigger** during exploration to mark the nearest unlocked route reachable on Recast. Press it again to clear the ping. The compass hides while the journal, menus, cutscenes, or battles are open. A route ping clears when you cross to another map.

For a PIE check, use a fresh `AB_BUILDING_PIE_SAVE_SLOT` beginning with `AetherboundSolidCompassPIE_` and run `Scripts/Run-EditorPython.ps1 -Script Tests/solid_compass_pie.py -Render`. The test walks the Estuary Watch gate from Saltwind Approach. The Windows package includes the compass when the local plugin is installed.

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

Use `Scripts/Package-Elderboom.ps1` to create the local Win64 Development package under `Artifacts/Elderboom-Development`. It includes the commissioned Eldervale maps and Brassport Landing when present.

Refresh the asset snapshot with `Scripts/Backup-SourceAssets.ps1 -BackupRoot <private-backup-folder>`. The snapshot includes source, content, the private catalog and the local startup configuration.

## Two Lights at High Tide

Speak to Sera at Netmakers' Square in Driftmarket. Use **R** at the nearby pilots' rest or check in with **E**. The ambushes start on foot in the marsh and cove. At Breakwater, read the Beacon Observatory log and compare it with Sera's chart. Guard when the Warden announces Harbor Surge, then strike during its recovery. Claim passage from the pilot and use the quay to board. The return packet and the survey camp checkpoint both remain available in Nerathis.

Run `Scripts/commission_tidebreak_chapter.py` after the original Tidebreak maps and local marketplace dependencies are installed. It places the chapter actors and creates the Nerathis landing, then validates the approach, named arrivals and return route on Recast.

Use `Tests/tidebreak_chapter_pie.py` in Unreal Editor with `-ABTidebreakTest=Run` and an isolated `-UserDir`. In a Win64 Development package, launch Driftmarket with the same flag. Rerun from Elderboom with `-ABTidebreakTest=Reload` and the same user directory to verify normal checkpoint resume and both ferry transfers. Optional `-ABTidebreakCapture` writes battle and field screenshots under the test instance's Saved directory.

## The Lantern Below

At Wreck Landing, examine the five-ring inscription and use the brass sluice to raise the slab. The Drowned Vestibule leads down through the portico to the counterweight gallery. Read the register to open the Lantern Sanctum. Defeat the Custodian, examine the signal lens, then retrace both doorways to the survey camp and the ferry.

Run `Scripts/commission_nerathis_ruins.py` after `Scripts/commission_tidebreak_chapter.py` and restore the owned asset mounts in the dependency table. The ruins script adds both maps, updates the wreck gate and validates approaches in both directions on Recast.

Use `Tests/nerathis_ruins_pie.py` with `-ABNerathisTest=Run` in PIE, or launch Wreck Landing with that flag in a Win64 Development build. Restart from Elderboom with `-ABNerathisTest=Reload` and the same isolated `-UserDir` to verify the survey checkpoint and open gates. Use `-ABNerathisCapture` to save screenshots.
