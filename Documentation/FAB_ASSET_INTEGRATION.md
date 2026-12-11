# Fab asset integration

The supplied Fab export contains 1,217 unique listing IDs and URLs. The registry preserves the export fields and archives the original under `AssetRegistry/Local/Exports`. Cache evidence and author-assigned locations are stored in separate fields. Empty ownership fields remain empty. Cache presence establishes a download only when payload files are present.

## ElderBoom Hollow

The verified source was the Fab vault's 936,886,692-byte GLB. The GLB contains one scene and no native Unreal demonstration map was found in the vault entry. The local import used an X/Z selection centered at (45 m, 15 m), with a 21 m half-width. Interchange saved 71 static meshes, 71 materials and 210 textures. It retained the selected hierarchy and emitted mesh-name and LOD pattern warnings. An Unreal landscape material graph was not available in the export. The landscape material in the GLB is solid black, so the local commissioning pass uses the owned Gravel Road texture set on terrain components.

## Additional Eldervale packages

| Listing | Evidence |
| --- | --- |
| FREE Stylized Birch Forest Environment | Native content and `World_Demo.umap` in the vault |
| Faymere River Village | Owned `Village2.fbx` geometry and companion OBJ textures converted into a local Unreal scene |
| Fantasy Kingdom Capital Kit | Native `Kingdom_Capital` content and `L_showcase_map.umap` |
| Crownfall | Native `Crownfall` content and `L_Crownfall.umap` |
| Hearthvale | Native `Hearthvale` content and `LV_Hearthvale.umap` |
| Fantasy Alchemist House | Native `Alchemy_Hut` content and `L_Alchemy_Hut.umap` |
| Dungeon Builder | Native `MysticDungeon` content and `MysticDungeon.umap` |
| Steampunk Zeppelin Station | Native `Steampunk_Zepline_Station` content and the exterior showcase map |
| CryptForge | The Scaleborn project on F: contains the 7.14 GiB native `/Game/AncientCrypt` pack. An Unreal 5.8 Asset Registry scan found 2.18 GiB of dependencies for nine representative modules and props. The tomb, torch, and stair alone require 136.6 MiB. Migration into Aetherbound is pending. |
| Castle Forge, Medieval Furniture Props | The corresponding Fab entries contain manifests. Local Unreal payloads are still pending. |

For Castle Forge and Medieval Furniture Props, open Epic Games Launcher → Unreal Engine → Fab Library and use **Add to Project** on each exact listing. Choose Aetherbound and the offered compatible Unreal version. If the launcher exposes **Download** as the format action instead, choose the *Unreal Engine* format and finish the package download before checking the vault again.

Preserve original native package paths. Scan dependencies before enabling optional plugins. See [asset dependency report](ASSET_DEPENDENCIES.md).
