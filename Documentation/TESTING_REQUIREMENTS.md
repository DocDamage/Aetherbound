# Testing requirements

| Check | Evidence to collect |
| --- | --- |
| Toolchain | UE build version, compiler and SDK selection, editor and packaged target result |
| Fab import | Package counts, scene load, valid references, material slots, texture geometry inspection |
| Exploration | Grounded spawn, keyboard and gamepad movement, jump and return to ground |
| Camera | View-target blend in and out, consistent input across the blend and sightline under obstruction |
| Cutaway visibility | Real Elderboom wall and roof pieces leave the local view when they block the pawn. Check the player head and torso sightlines, the restored pieces after returning to the arrival, and unchanged collision. |
| Floor visibility | Walk under the loft and check the upper deck cutaway. Climb to verify the deck restores, descend to verify it hides again, and leave the footprint to verify restoration. |
| Crownfall vertical route | Enter from the Eldervale overworld, walk the original east spiral from the nave to the upper gallery, descend the same stair, and return to the overworld. Check grounded intermediate elevations and the final spawn. Verify the service route separately by mantling the 120 cm ledge, climbing and descending the ladder, calling the lift, and riding both ways while grounded. |
| Navigation | PIE projection at Player Start, a complete path to the crossing, and a grounded pawn reaching the goal via Unreal path following |
| Interiors | Every registered building has a furnished interior, usable entry and exit and stable ID |
| Elderboom town | Verify all 64 terrain tiles and the complete source footprint roster. Follow a town-wide Recast route in rendered PIE. Check framing and clear head and torso sightlines at every approach and return. Enter and exit each building with simulated keyboard or gamepad input. Restart PIE and verify visit state and independent lamp states in rooms that share a template. |
| Travel and persistence | Walk and use both directions of the direct region trails and all six overworld entrances in PIE. Verify named spawns, camera distance and bridge traversal on the scaled map. Retain the exact set of building visits and reopen rooms to confirm their independent lamp settings. Validate world time and discovery state across travel and restart as those systems come online. |
| Environment and performance | Check dawn, noon, midnight rollover, mist and rain in PIE. Walk the regional trailheads to verify a continuous clock, local weather profiles and indoor shelter. Check low and high precipitation budgets, then measure the packaged build on both target machines. |
| Tools | Registry query, safe scan, playtest launch and dry run or undo for future mutating tools |

Use [milestone tracker](MILESTONE_TRACKER.md) for current evidence. The acceptance criteria for a completed region also require optional routes, secrets, vertical exploration and a consistent visual presentation.
