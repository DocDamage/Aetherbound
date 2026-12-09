# Testing requirements

| Check | Evidence to collect |
| --- | --- |
| Toolchain | UE build version, compiler and SDK selection, editor and packaged target result |
| Fab import | Package counts, scene load, valid references, material slots, texture geometry inspection |
| Exploration | Grounded spawn, keyboard and gamepad movement, jump and return to ground |
| Camera | View-target blend in and out, consistent input across the blend and sightline under obstruction |
| Navigation | Runtime navmesh projection at player start and a route across the intended test area |
| Interiors | Every registered building has a furnished interior, usable entry and exit and stable ID |
| Travel and persistence | Reciprocal transition routes, spawn, world time and discovery state across travel and restart |
| Environment and performance | Day/night and weather, run notes and measured results on both target machines |
| Tools | Registry query, safe scan, playtest launch and dry run or undo for future mutating tools |

Use [milestone tracker](MILESTONE_TRACKER.md) for current evidence. The acceptance criteria for a completed region also require optional routes, secrets, vertical exploration and a consistent visual presentation.
