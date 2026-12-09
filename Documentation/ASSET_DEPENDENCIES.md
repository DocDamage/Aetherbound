# Asset dependency report

| Local package or class | Dependency |
| --- | --- |
| `L_Elderboom` | Imported meshes, material instances and textures at `/Game/ElderBoomHollow`; AB exploration mode, camera zones and Unreal lighting actors |
| `BP_ElderboomGameMode` | `AABExplorationMode` and `BP_ExplorationMannequin` |
| `BP_ExplorationMannequin` | `AABExplorer`, Manny, its skeleton and materials at `/Game/Characters/UE5_Mannequins`, and `/Game/Characters/UEFN_Mannequin/Meshes/Character_LodSettings` |
| `M_ElderboomGravel` | Base color and roughness from the owned Gravel Road surface |
| Elderboom Watch Loft | Meshes, materials and textures at `/Game/Hearthvale`, with local collision-enabled deck and stair copies at `/Game/Aetherbound/Local/HearthvaleLoft` |
| World Builder catalog | `AssetRegistry/Local/catalog.json`, created from the ownership export and local cache evidence |

Interchange generated assets from a standalone GLB. Native marketplace packages use their existing mount paths when copied. Before adding another environment, resolve dependencies recursively through the Unreal asset registry and verify the dependent package's availability and license.
