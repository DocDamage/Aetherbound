# Asset dependency report

| Local package or class | Dependency |
| --- | --- |
| `L_Elderboom` | Arrival meshes and materials at `/Game/ElderBoomHollow`, plus the always-loaded `L_ElderboomTownExterior` sublevel sourced from `/Game/ElderBoomHollowTown` |
| `L_Whisperwood` | Local copy of `World_Demo` from the owned Free Stylized Birch Forest pack at `/Game/StyleHex_Studio`, with local navigation and trailheads |
| `L_Faymere` | Both riverbanks and village meshes from the owned Faymere FBX, with companion textures converted into `/Game/FaymereRiverVillage` and alder materials shared with Elderboom |
| Regional trailheads | The Hearthvale beam in `/Game/Hearthvale/Meshes/Planks` and a soft reference to the destination level |
| `BP_ElderboomGameMode` | `AABExplorationMode` and `BP_ExplorationMannequin` |
| `BP_ExplorationMannequin` | `AABExplorer`, Manny, its skeleton and materials at `/Game/Characters/UE5_Mannequins`, and `/Game/Characters/UEFN_Mannequin/Meshes/Character_LodSettings` |
| `M_ElderboomGravel` | Base color and roughness from the owned Gravel Road surface |
| Elderboom Watch Loft | Meshes, materials and textures at `/Game/Hearthvale`, with local collision-enabled deck and stair copies at `/Game/Aetherbound/Local/HearthvaleLoft` |
| Streamed Elderboom interiors | Hearthvale room kit, ElderBoom source anvil for the smithy, and the native Fantasy Alchemist House furnishings under `/Game/Alchemy_Hut` |
| World Builder catalog | `AssetRegistry/Local/catalog.json`, created from the ownership export and local cache evidence |

Interchange generated assets from a standalone GLB. Native marketplace packages use their existing mount paths when copied. Before adding another environment, resolve dependencies recursively through the Unreal asset registry and verify the dependent package's availability and license.
