# Plugin compatibility

The installed engine is 5.8.4, changelist 58902052, with editor BuildId 55116800. The Aetherbound project uses the built-in Enhanced Input and its own editor-only World Builder.

| Asset | Local result | Integration |
| --- | --- | --- |
| Loomle Bridge 0.7.16 | Descriptor targets 5.8.0 and BuildId matches. Module loaded in the 5.8.4 import session and reported its local bridge ready. | Optional authoring tool. SAL patch behavior has a separate verification step. |
| Lightweight Day and Night Manager 1.0 | Installed as DayNightSystem in UE 5.8.4. Descriptor targets 5.8.0, BuildId matches, and the editor loaded the module during import. The plugin contains runtime source and Blueprint-facing interfaces. | Eldervale uses the native Aetherbound clock and environment controller. Test a Win64 packaged build with the plugin enabled before adding it as a runtime dependency. |
| Door Interaction System | Downloaded as a Blueprint project with EngineAssociation 5.6. Demo map and package tree are present. | Test source-derived packages in Aetherbound before building overlapping door behaviors. |
| Cometforge NPC | 5.8.0 descriptor and the 5.8.4 editor's compatible BuildId match. | Deferred with NPC gameplay. |
| jRPG Template | Downloaded Blueprint project with EngineAssociation 5.8. Its world and battle modes/controllers, custom game instance, SaveManager, party and inventory components, data tables and battle maps define a modular RPG layer. | Candidate for later game systems. Prototype compatibility with the native exploration controller and location persistence before adopting its game instance or camera. |
| ULAT, Hyper Cave Building Toolkit v4, Dungeon Forge, Material Assignment Tool, Landscape Mesh Builder, AdaptivePathfindingSystem, Good SKY, Climb | Ownership verified in the Fab export. Compatible UE 5.8.4 installations and runtime behavior remain unverified. | Evaluate each when the corresponding milestone requires it. |

Keep one system in charge of the camera, one in charge of time and one in charge of persisted exploration state.
