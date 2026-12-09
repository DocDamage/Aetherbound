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

The exploration game mode owns the player controller and default pawn class. A local Blueprint gives the native explorer its temporary mesh, and a local game-mode Blueprint selects that pawn. Movement holds the view yaw until the input returns to neutral. The camera selects overlapping zones by priority and stable ID. A visibility channel sweep shortens an obstructed view. Named scripted camera cuts can use the controller's native view-target mechanism.

Next architecture seams are primary data assets for location and transition definitions, soft map references, an exploration state subsystem backed by SaveGame and editor validation for reciprocal connections. Treat world time as game-instance state and apply per-location presentation from environmental profiles. Keep streaming, authoring and persisted identifiers separate from pawn movement.
