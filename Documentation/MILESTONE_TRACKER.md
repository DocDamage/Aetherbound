# Milestone tracker

| Milestone | Status | Evidence or remaining acceptance |
| --- | --- | --- |
| AB-WORLD-001 Project initialization | Verified | UE 5.8.4, MSVC 14.44.35227 and Windows SDK 10.0.26100.0. Editor and Win64 Development targets built. The editor opened the project, and Unreal AutomationTool produced a Development package that launched directly into Elderboom. |
| AB-WORLD-002 Asset and plugin inspection | Initial pass complete | Indexed 1,217 unique Fab entries, inspected vault payloads and jRPG Template's Blueprint structure, loaded Loomle and DayNightSystem, and saved the first bounded ElderBoom GLB scene with its meshes, materials and textures. See [plugin compatibility](PLUGIN_COMPATIBILITY.md) for outstanding per-plugin checks. |
| AB-WORLD-003 Exploration foundation | In progress | The level starts with the temporary Manny Blueprint. PIE verified a grounded spawn, keyboard and simulated gamepad movement, jumping and fixed-to-follow camera blends. Recast generates nine active tiles. The Player Start projects onto the mesh and the pawn follows a complete 3.5 m route to the crossing in PIE. Full-sized village integration and a physical controller run are open. |
| AB-WORLD-004 Environment adaptation | In progress | Elderboom arrival wall and roof cutaways preserve player visibility and restore geometry when the sightline clears. Rendered PIE verified both cases. Floor visibility, building detection and wider scene adaptation remain open. |
| AB-WORLD-005 Interior foundation | Pending | Furnished templates, persistent state, and validated entry and exit for every original village building. |
| AB-WORLD-006 Regional connectivity | Pending | Whisperwood and Faymere, scaled overworld and validated reciprocal transitions. |
| AB-WORLD-007 Vertical exploration | Pending | Ledges, climbing, ladders, elevators and multilevel Crownfall checks. |
| AB-WORLD-008 Environmental simulation | Pending | Time, weather, regional profiles and measurable desktop and laptop scalability. |
| AB-WORLD-009 World Builder | Foundation started | Dockable catalog search and a read-only level audit compile. Editor playtest and navigation staging entry points are implemented. Thumbnail previews, guided batch operations and the remaining authoring tools are open. |
| AB-WORLD-010 Regional vertical slice | Pending | Full connected Eldervale acceptance and device benchmarks. |

The local map is an arrival slice of the licensed scene. Its known issues and manual asset operations are tracked in [blockers](BLOCKERS.md).
