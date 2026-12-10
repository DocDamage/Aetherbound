# World Builder specification

Open **Tools → Aetherbound World Builder**. The dockable tab reads the local Fab catalog, searches by listing name, Fab ID, region or location, links to the listing, and reloads after new imports. **Scan open level** counts starts, meshes, disabled collision and unassigned slots without editing the level. **Play open level** starts an in-process editor play session.

## Authoring reciprocal trailheads

Open **Trailhead editor** from the World Builder tab and enter a route ID. Open the first saved project map under `Content/Aetherbound/World`. Set that end's arrival and departure from selected actors or enter coordinates in centimetres. Keep arrivals at least 3 m from their departures. Save the map and its streaming levels, then select **Validate in open map**. Repeat for the second end.

**Preview route** shows both Recast paths, snapped positions and walking distances. Validation checks the open map's live Recast data and the saved revision for the other end. If a saved map changes, reopen it and validate its end again. This workflow supports maps with embedded actors.

**Create both ends** adds the two departure actors and named arrival starts in one editor transaction. **Save both maps** writes both maps to disk. Use the editor's Undo or Redo while the transaction is in the current session, then save both maps again to persist that change. Play either map and interact with the departure using E or the west face button. Run `Scripts/Run-EditorPython.ps1 -Script Tests/trailhead_editor_pie.py` to repeat the workflow on two isolated test maps.

| Area | Next useful operation |
| --- | --- |
| Asset registry and environment scanning | Thumbnail previews and dependency, lighting, material and collision evidence |
| Environment adapter and location builder | Review a change list and apply it transactionally to a project-owned map |
| Camera designer and occlusion manager | Frame and validate cameras and review candidate foreground occluders |
| Building detector and interior builder | Review possible boundaries and pair furnished templates with validated entrances |
| Traversal and navigation | Preview reachable routes, vertical links and navigation gaps |
| World connector and dungeon builder | Validate destinations, reciprocal returns and multi-floor branches |
| Weather manager | Assign regional profiles and preview local lighting states |
| Secret designer | Author stable reward and discovery IDs |
| NPC and encounter placement | Author metadata and markers once gameplay contracts exist |
| Performance and validation | Report measured frame cost and location acceptance checks |
| Playtest manager | Launch location-specific scenarios from bookmarks |

Batch edits should preview their scope, preserve licensed source packages and support undo. Geometry-based detection should emit suggestions with evidence. Keep runtime data structures independent of the editor UI.
