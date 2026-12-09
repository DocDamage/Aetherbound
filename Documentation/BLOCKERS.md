# Blockers and open checks

- ElderBoom is locally available as a GLB. The import covers the arrival area. Keep the rest of the source scene out of this map until the playable area, collision and asset performance are understood.
- The GLB terrain has no exported layer textures or Unreal landscape material graph. The arrival map applies an owned Gravel Road material. A full terrain paint pass needs native assets or commissioned surface treatments.
- Castle Forge, CryptForge and Medieval Furniture Props have manifests with no verified local Unreal payload. See [Fab asset integration](FAB_ASSET_INTEGRATION.md) for the exact Launcher operation.
- Door Interaction System and jRPG Template are locally available Blueprint projects. Their authoring and runtime integration checks remain open.
- The rest of the village needs an audited building roster, reciprocal entrances, furnished interiors and occlusion work. Regional travel, vertical traversal, environmental simulation and saved exploration state are later milestones.
- A physical controller playthrough and a ThinkPad performance capture require access to those devices.
- The editor Recast build reports zero active tiles inside the Elderboom arrival bounds. PIE cannot project the player start onto a navigation mesh. Collision and direct player movement were verified separately.
