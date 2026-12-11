"""Import the staged equipment meshes with their materials in Unreal 5.8."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_encounter_intake import normalize


ROOT = "/Game/Aetherbound/Marketplace/Equipment"
ASSETS = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
STATIC_MESHES = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def import_glb(path, folder):
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    mesh = pipeline.get_editor_property("mesh_pipeline")
    mesh.set_editor_property("import_static_meshes", True)
    mesh.set_editor_property("import_skeletal_meshes", False)
    mesh.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    mesh.set_editor_property("collision", False)
    pipeline.get_editor_property("animation_pipeline").set_editor_property("import_animations", False)
    parameters = unreal.ImportAssetParameters()
    parameters.set_editor_property("is_automated", True)
    parameters.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipeline.get_path_name())])
    source = unreal.InterchangeManager.create_source_data(str(path))
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    if not manager.can_translate_source_data(source) or not manager.import_asset(folder, source, parameters):
        raise RuntimeError(f"Could not import {path.name}")


def import_fbx(path, folder, name):
    options = unreal.FbxImportUI()
    options.set_editor_property("import_as_skeletal", False)
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_animations", False)
    options.set_editor_property("import_materials", True)
    options.set_editor_property("import_textures", True)
    options.get_editor_property("static_mesh_import_data").set_editor_property("combine_meshes", True)
    task = unreal.AssetImportTask()
    for field, value in (
        ("filename", str(path)), ("destination_path", folder), ("destination_name", name),
        ("automated", True), ("replace_existing", False), ("save", True), ("options", options),
    ):
        task.set_editor_property(field, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    if not any(isinstance(asset, unreal.StaticMesh) for asset in task.get_objects()):
        raise RuntimeError(f"Could not import {path.name}")


def import_item(item, sources):
    identifier = item["id"]
    name = f"SM_{identifier}"
    folder = f"{ROOT}/{identifier}"
    package = f"{folder}/{name}"
    asset = ASSETS.load_asset(package) if ASSETS.does_asset_exist(package) else None
    if asset is None:
        paths = ASSETS.list_assets(folder, True, False) if ASSETS.does_directory_exist(folder) else []
        meshes = [ASSETS.find_asset_data(path) for path in paths]
        meshes = [data for data in meshes if data.asset_class_path.asset_name == "StaticMesh"]
        if not meshes:
            path = sources / item["file"]
            if path.suffix == ".fbx":
                import_fbx(path, folder, name)
            else:
                import_glb(path, folder)
            meshes = [ASSETS.find_asset_data(path) for path in ASSETS.list_assets(folder, True, False)]
            meshes = [data for data in meshes if data.asset_class_path.asset_name == "StaticMesh"]
        if len(meshes) != 1:
            raise RuntimeError(f"Expected one static mesh for {identifier}, found {len(meshes)}")
        asset = normalize(meshes[0].get_asset(), folder, name)
    if not isinstance(asset, unreal.StaticMesh):
        raise RuntimeError(f"{package} is not a static mesh")
    material_slots = asset.get_editor_property("static_materials")
    if not material_slots:
        raise RuntimeError(f"{package} has no material slots")
    vertices = STATIC_MESHES.get_number_verts(asset, 0)
    if vertices < 3:
        raise RuntimeError(f"{package} has an empty LOD 0")
    if not ASSETS.save_directory(folder, True, True):
        raise RuntimeError(f"Could not save {folder}")
    return {
        "asset": asset.get_path_name(),
        "material_slots": len(material_slots),
        "bound_materials": sum(bool(slot.material_interface) for slot in material_slots),
        "lod0_vertices": vertices,
        "source": item["source"],
    }


def main():
    sources = Path(os.environ["AB_EQUIPMENT_INTAKE"]).resolve()
    selected = {value for value in os.environ.get("AB_EQUIPMENT_IDS", "").split(",") if value}
    entries = json.loads((sources / "EquipmentSources.json").read_text(encoding="utf-8"))
    report = sources / "EquipmentImport.json"
    results = json.loads(report.read_text(encoding="utf-8")) if selected and report.exists() else {}
    failures = []
    for index, item in enumerate(entries):
        identifier = item["id"]
        if selected and identifier not in selected:
            continue
        try:
            results[identifier] = import_item(item, sources)
            unreal.log(f"AB_EQUIPMENT_IMPORTED {identifier}")
        except Exception:
            failures.append(identifier)
            unreal.log_error(traceback.format_exc())
        if (index + 1) % 10 == 0:
            report.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
            unreal.SystemLibrary.collect_garbage()
    report.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if failures:
        raise RuntimeError(f"Equipment import failed for {', '.join(failures)}")
    missing = {item["id"] for item in entries} - results.keys()
    if missing:
        unreal.log(f"AB_EQUIPMENT_IMPORT_PENDING {len(missing)}")
        return
    unreal.log(f"AB_EQUIPMENT_IMPORT_OK {len(results)}")


if __name__ == "__main__":
    try:
        main()
    finally:
        unreal.SystemLibrary.quit_editor()
