# Handoff

Open the local `Aetherbound.uproject` with Unreal Engine 5.8.4. On the initial machine the engine is under `C:/Program Files/UE_5.8`. The local `Config/UserEngine.ini` opens the Elderboom arrival map and specifies it as the default game map. In the editor, use **Tools → Aetherbound World Builder → Play open level** or press Play. Move with the left stick, WASD or arrows. Jump with the south button or Space.

The GitHub repository is public. A clean clone opens with the UE default template world. Restore the licensed local content, the private Fab export and the local startup config from the asset snapshot before trying the local Elderboom map. Leave runtime marketplace plugins disabled until their packaging checks are complete.

## Updating the private registry

Run `python Scripts/fab_registry.py import <export.json> --vault <VaultCache>` from the project. The current installation also uses `--legacy AssetRegistry/Local/native-cache.json` for confirmed native payload/demo paths. Use `python Scripts/fab_registry.py search ElderBoom` or reload the World Builder panel.

## Replaying the first import

Use `Scripts/prepare_elderboom.py` with the local listing GLB and a new file under `Saved/FabImport`. Set `AB_ELDERBOOM_GLB` to that file and run `Scripts/Run-EditorPython.ps1 -Script Scripts/import_elderboom.py`. The import expects fresh asset and map paths.

Copy `Characters/UE5_Mannequins` and `Characters/UEFN_Mannequin/Meshes/Character_LodSettings.uasset` into their matching project Content paths from the installed Game Animation Sample. Set `AB_ELDERBOOM_GROUND_TEXTURES` to a JSON object with local `BaseColor` and `Roughness` paths from Gravel Road. Run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_elderboom.py` to build the local test map configuration.

To rebuild navigation on an existing local copy of the arrival level, rerun `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_elderboom.py`. The level is saved once Recast can project the Player Start. Run `Scripts/Run-EditorPython.ps1 -Script Tests/elderboom_pie.py -Render` to verify the path from that start to the crossing.

The commissioning pass also assigns the wall and roof cutaway tags on the local level. Apply `AB.Occlusion.KeepVisible` to a component before commissioning to keep a particular mesh visible. The rendered PIE test checks both cutaways and captures their views in `Saved/FabImport`.

The Watch Loft uses owned Hearthvale meshes. Restore the pack's `Hearthvale/Meshes`, `Hearthvale/Material` and `Hearthvale/Textures` folders at the same paths under project Content, then run `Scripts/Run-EditorPython.ps1 -Script Scripts/commission_elderboom_loft.py`. The script authors the loft and regenerates its local navigation. Existing level users can edit the Watch Loft Visibility actor's footprint, surface heights and per-floor geometry in the Details panel.

Use `Scripts/Package-Elderboom.ps1` to create the local Win64 Development package under `Artifacts/Elderboom-Development`.

Refresh the asset snapshot with `Scripts/Backup-SourceAssets.ps1 -BackupRoot <private-backup-folder>`. The snapshot includes source, content, the private catalog and the local startup configuration.
