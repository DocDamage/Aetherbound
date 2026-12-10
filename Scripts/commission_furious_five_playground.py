"""Build the level where the Furious Five party is played with its acrobatics.

Run through Scripts/Run-EditorPython.ps1 after Scripts/import_furious_five.py. Set
AB_REBUILD_FURIOUS_PLAYGROUND=1 to replace an existing level.
"""

import os

import unreal

MAP = "/Game/Aetherbound/Characters/FuriousFive/L_FuriousFivePlayground"
CAPTURE_TAG = "FuriousFivePlayCapture"
GAME_MODE = "/Script/Aetherbound.ABFuriousFiveMode"
LEVELS = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def place(kind, label, location, rotation=None):
    actor = ACTORS.spawn_actor_from_class(kind, location, rotation or unreal.Rotator())
    require(actor is not None, f"Could not place {label}")
    actor.set_actor_label(label)
    actor.set_editor_property("tags", [label])
    return actor


def block(label, location, scale, material):
    actor = place(unreal.StaticMeshActor, label, location)
    mesh = actor.get_component_by_class(unreal.StaticMeshComponent)
    require(mesh.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube.Cube")), f"Could not shape {label}")
    mesh.set_collision_profile_name("BlockAll")
    mesh.set_material(0, material)
    actor.set_actor_scale3d(scale)
    return actor


def build_playground():
    """Create the playground level and leave it open in the editor."""
    require(LEVELS.new_level(MAP, False), f"Could not create {MAP}")
    grid = unreal.load_asset("/Engine/EngineMaterials/WorldGridMaterial.WorldGridMaterial")
    require(grid is not None, "The engine grid material is missing")

    # An 80 m floor with its top at z = 0, and a few posts so the camera has something to move against.
    block("Playground floor", unreal.Vector(0, 0, -10), unreal.Vector(80, 80, .2), grid)
    for index, (x, y) in enumerate(((1200, 1200), (1200, -1200), (-1200, 1200), (-1200, -1200))):
        block(f"Playground post {index + 1}", unreal.Vector(x, y, 150), unreal.Vector(.6, .6, 3), grid)

    sun = place(unreal.DirectionalLight, "Playground sun", unreal.Vector(0, 0, 800), unreal.Rotator(pitch=-48, yaw=-35))
    light = sun.get_component_by_class(unreal.DirectionalLightComponent)
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("intensity", 6.0)
    light.set_editor_property("atmosphere_sun_light", True)
    sky = place(unreal.SkyLight, "Playground sky light", unreal.Vector(0, 0, 600))
    sky_light = sky.get_component_by_class(unreal.SkyLightComponent)
    sky_light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky_light.set_editor_property("real_time_capture", True)
    place(unreal.SkyAtmosphere, "Playground atmosphere", unreal.Vector(0, 0, 0))
    place(unreal.ExponentialHeightFog, "Playground fog", unreal.Vector(0, 0, 0))

    place(unreal.PlayerStart, "Furious Five arrival", unreal.Vector(0, 0, 92))

    # Used by Tests/furious_five_playable_pie.py for preview frames. It never captures on its own.
    capture = place(unreal.SceneCapture2D, CAPTURE_TAG, unreal.Vector(-600, -600, 300))
    camera = capture.get_component_by_class(unreal.SceneCaptureComponent2D)
    camera.set_editor_property("capture_every_frame", False)
    camera.set_editor_property("capture_on_movement", False)

    mode = unreal.load_class(None, GAME_MODE)
    require(mode is not None, f"{GAME_MODE} is not compiled into the editor")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world.get_world_settings().set_editor_property("default_game_mode", mode)
    require(LEVELS.save_current_level(), f"Could not save {MAP}")
    unreal.log(f"FURIOUS_PLAYGROUND_BUILT {MAP}")


def open_playground():
    exists = unreal.EditorAssetLibrary.does_asset_exist(MAP)
    if exists and os.environ.get("AB_REBUILD_FURIOUS_PLAYGROUND") != "1":
        require(LEVELS.load_level(MAP), f"Could not open {MAP}")
        return
    if exists:
        require(unreal.EditorAssetLibrary.delete_asset(MAP), f"Could not replace {MAP}")
    build_playground()


if __name__ == "__main__":
    try:
        open_playground()
    finally:
        unreal.SystemLibrary.quit_editor()
