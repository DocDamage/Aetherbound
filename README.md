# The Sun We Owe

The Sun We Owe is a controller-first, fixed-camera 3D JRPG. Five warriors take the Fivefold Oath and set out from a coastal hometown. As they uncover what earlier generations sacrificed, they learn why the oath exists and what they owe for the world they inherited.

- **Five lives, one price.** All five warriors fight together as they grapple with who pays for the oath.
- **Readable turns.** Enemy tells, party techniques, and equipment give players information to make each turn count.
- **Handmade places.** Composed cameras frame towns, ruins, and routes built around exploration and discovery.

Start a new campaign, continue your checkpoint, or load a manual save from the title screen. Begin in Eldervale and follow the inland road to Elderboom. Open the campaign menu with **M** or the controller **Menu** button to inspect Inventory, Equipment, Status, and Skills. Use the D-pad to move, **A** to confirm, **B** to go back, and the shoulders to switch party members inside character screens. Text size and high contrast are available under **Settings → Accessibility**.

## Build locally

The repository requires licensed local content to build. See [asset dependencies](Documentation/ASSET_DEPENDENCIES.md) and the [handoff](Documentation/HANDOFF.md) for the required files and the local Elderboom map.

Build the `AetherboundEditor Win64 Development` target and open `Aetherbound.uproject` in Unreal Engine 5.8.4. The internal Unreal names preserve existing asset and save references. See the [project overview](Documentation/PROJECT_OVERVIEW.md) and [milestone tracker](Documentation/MILESTONE_TRACKER.md) for implementation and verification notes.
