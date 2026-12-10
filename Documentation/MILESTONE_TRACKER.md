# Milestone tracker

| Milestone | Status | Evidence or remaining acceptance |
| --- | --- | --- |
| AB-WORLD-001 Project initialization | Verified | UE 5.8.4, MSVC 14.44.35227 and Windows SDK 10.0.26100.0. Editor and Win64 Development targets built. The editor opened the project, and Unreal AutomationTool produced a Development package that launched directly into Elderboom. |
| AB-WORLD-002 Asset and plugin inspection | Initial pass complete | Indexed 1,217 unique Fab entries, inspected vault payloads and jRPG Template's Blueprint structure, loaded Loomle and DayNightSystem, and saved the first bounded ElderBoom GLB scene with its meshes, materials and textures. See [plugin compatibility](PLUGIN_COMPATIBILITY.md) for outstanding per-plugin checks. |
| AB-WORLD-003 Exploration foundation | In progress | The complete 64-tile town exterior is connected to Player Start with 225 active Recast tiles. Rendered PIE followed a 132 m route to the east orchard and verified the arrival movement and camera checks. A physical controller run remains open. |
| AB-WORLD-004 Environment adaptation | In progress | The source audit resolves 20 building footprints. Rendered PIE verified 40 clear building approach and return views, the Watch Loft floor cutaway and room ceiling cutaways. The remaining terrain surface treatments require native materials. |
| AB-WORLD-005 Interior foundation | Elderboom verified in PIE | Every detected building has a reciprocal door and uses one of 13 furnished layouts, including four deterministic variants. Visit and lamp state persist per building across separate PIE sessions. |
| AB-WORLD-006 Regional connectivity | Verified in PIE | Elderboom, Whisperwood and Faymere have direct trails and reciprocal entrances to the scaled overworld. The six-leg overworld trip crossed the river bridge both ways and retained both tavern visits and lamp settings. |
| AB-WORLD-007 Vertical exploration | Crownfall traversal verified in PIE | The east spiral, maintenance ladder and call lift connect the nave to the east gallery. PIE climbed a 120 cm ledge, used the ladder and lift both ways, and returned to the named overworld entrance. |
| AB-WORLD-008 Environmental simulation | Day/night and regional weather verified in PIE | The shared clock advances through travel and midnight. Rendered PIE checked daylight, night, mist and rain, distinct regional profiles, and low and high precipitation budgets. The packaged RTX 3060 course averaged 82.94 FPS clear and 81.66 FPS in rain at 1080p. The Iris Xe laptop run remains open. |
| AB-WORLD-009 World Builder | Reciprocal trailheads verified in PIE | The trailhead editor previews both Recast paths, creates both links in one undoable transaction, and saves both maps. An authored route passed Undo, Redo and travel in both directions. Thumbnail previews, guided batch operations and the remaining authoring tools are open. |
| AB-WORLD-010 Regional vertical slice | Pending | Full connected Eldervale acceptance and device benchmarks. |

Known issues and manual asset operations are tracked in [blockers](BLOCKERS.md).
