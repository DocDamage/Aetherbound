"""Rebuild the owned Unity Magic Circle textures as Unreal 5.8 effect materials.

Run inside Unreal Editor with AB_MAGIC_CIRCLE_PACKAGE set to the local
game_vfx_magiccircle.unitypackage and AB_MAGIC_CIRCLE_STAGE set to an output
directory. Only the textures used by the four source prefabs are converted.
"""

from pathlib import Path
import os
import tarfile
import traceback

import unreal


ROOT = "/Game/Aetherbound/Marketplace/VFX/MagicCircle"
TEXTURES = {
    "S_C_DAVINT_02-3.png": ("Glyph", True),
    "circle2.PNG": ("Rim", True),
    "m10_1.png": ("Runes", False),
    "eye_lwy_t_sun_29_single.png": ("Seal", False),
    "Default-Particle.png": ("Spark", False),
    "FX_smoke_02.png": ("Mist", True),
    "Env_Fx_Storm.tga": ("Storm", False),
}
ASSETS = unreal.EditorAssetLibrary
EDIT = unreal.MaterialEditingLibrary


def stage_textures(package, stage):
    stage.mkdir(parents=True, exist_ok=True)
    paths = {}
    with tarfile.open(package, mode="r:gz") as source:
        for item in source.getmembers():
            if not item.name.endswith("/pathname"):
                continue
            path = source.extractfile(item).read().decode("utf-8").strip()
            source_name = path.rsplit("/", 1)[-1]
            if source_name in TEXTURES:
                name, _ = TEXTURES[source_name]
                staged = stage / f"T_{name}{Path(source_name).suffix.lower()}"
                staged.write_bytes(source.extractfile(item.name.split("/", 1)[0]+"/asset").read())
                paths[name] = staged
    if set(paths) != {name for name, _ in TEXTURES.values()}:
        raise RuntimeError("One or more of the Magic Circle source textures are missing")
    return paths


def import_textures(paths):
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    assets = {}
    for name, path in paths.items():
        destination = f"{ROOT}/Textures/T_{name}"
        if not ASSETS.does_asset_exist(destination):
            task = unreal.AssetImportTask()
            task.set_editor_property("filename", str(path))
            task.set_editor_property("destination_path", f"{ROOT}/Textures")
            task.set_editor_property("automated", True)
            task.set_editor_property("replace_existing", True)
            task.set_editor_property("save", True)
            tools.import_asset_tasks([task])
        texture = ASSETS.load_asset(destination)
        if not texture:
            raise RuntimeError(f"Unreal did not import {path.name}")
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        texture.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
        ASSETS.save_loaded_asset(texture, False)
        assets[name] = texture
    return assets


def make_material(name, texture, use_alpha):
    path = f"{ROOT}/M_{name}"
    if ASSETS.does_asset_exist(path):
        return
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    material = tools.create_asset(f"M_{name}", ROOT, unreal.Material, unreal.MaterialFactoryNew())
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", True)

    mask = EDIT.create_material_expression(material, unreal.MaterialExpressionTextureSample, -560, 10)
    mask.set_editor_property("texture", texture)
    mask.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    tint = EDIT.create_material_expression(material, unreal.MaterialExpressionVectorParameter, -560, 240)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", unreal.LinearColor(.35, .73, 1.4, 1))
    color = EDIT.create_material_expression(material, unreal.MaterialExpressionMultiply, -300, 80)
    EDIT.connect_material_expressions(mask, "A" if use_alpha else "R", color, "A")
    EDIT.connect_material_expressions(tint, "RGB", color, "B")
    EDIT.connect_material_property(color, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    fade = EDIT.create_material_expression(material, unreal.MaterialExpressionScalarParameter, -300, 235)
    fade.set_editor_property("parameter_name", "Fade")
    fade.set_editor_property("default_value", 1.0)
    EDIT.connect_material_property(fade, "", unreal.MaterialProperty.MP_OPACITY)
    EDIT.recompile_material(material)
    if not ASSETS.save_loaded_asset(material, False):
        raise RuntimeError(f"Could not save {path}")


if __name__ == "__main__":
    try:
        textures = import_textures(stage_textures(Path(os.environ["AB_MAGIC_CIRCLE_PACKAGE"]),
                                                  Path(os.environ["AB_MAGIC_CIRCLE_STAGE"])))
        for name, use_alpha in TEXTURES.values():
            make_material(name, textures[name], use_alpha)
        unreal.log(f"AB_MAGIC_CIRCLE_IMPORTED {len(textures)} Unreal materials")
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.SystemLibrary.quit_editor()
