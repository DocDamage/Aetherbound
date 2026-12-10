# Technical architecture

| Responsibility | Current owner |
| --- | --- |
| Runtime and rules | `Aetherbound` C++ game module |
| Exploration controls | `AABExplorer` and Enhanced Input on the local player |
| View selection and interpolation | `AABCameraManager`, `AABCameraZone` and optional `UABCameraProfile` data assets |
| Editor UI and level audit | Editor-only `AetherboundWorldBuilder` plugin |
| Fab ownership and cache evidence | Private JSON registry built by `Scripts/fab_registry.py` |
| First local map and asset adaptation | Interchange import and commission scripts |
| Binary dependencies | Project content roots matching original native asset package paths when supplied |

The exploration game mode owns the player controller and default pawn class. A local Blueprint gives the native explorer its temporary mesh, and a local game-mode Blueprint selects that pawn. Movement holds the view yaw until the input returns to neutral. The camera selects overlapping zones by priority and stable ID. A camera collision sweep shortens the view around ordinary obstacles. A separate trace channel samples the player silhouette and identifies authored walls and roofs. The player controller supplies those primitives to the local view hidden list each frame, so geometry returns as the sightline clears and world collision stays intact. A floor visibility volume owns a building footprint and the geometry assigned to its walkable elevations. Inside that footprint, the camera and local view skip the storeys above the player's feet. The current storey still supplies its normal collision. Named scripted camera cuts can use the controller's native view-target mechanism.

The trailhead actor stores a soft map reference and the destination's Player Start tag. The exploration controller saves the current clock and progress before opening the destination with that tag. The destination game mode selects the tagged start and the new controller reloads the same exploration save. The commissioning script verifies both local routes before saving the maps. The coach exits also require the saved River Dispatch delivery state.

The game-instance clock restores once per session and drives each map's environmental profile. Waystations save a map path and named Player Start instead of raw pawn coordinates. The normal Elderboom startup opens the saved arrival when one is available. A waystation check-in updates the checkpoint and any courier handoff in the existing exploration save.

The Hollow Sentinel runs a local encounter state machine for charge, pulse, recovery, defeat and victory. Its health resets with the Catacombs world. The exploration save records accepting and completing The Silent Watch and opening the Ward Stair. Retry reloads the same map at a named lower-hall start. A Development scenario drives the normal input bindings and travel in both PIE and packaged builds.

Elderboom's persistent map mounts the rest of the source terrain as an exterior sublevel. Building doors have stable IDs and validated exterior return points. The player controller streams the selected furnished room, places the pawn at its exit marker, and unloads the room after returning outside. A local SaveGame keys visits and lamp states by the exterior building ID, including when two buildings share a room template. PIE uses a dedicated save slot.
