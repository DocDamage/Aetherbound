"""Cook the Niagara systems used by combat along with their dependencies."""

from pathlib import Path
import re
import traceback

import unreal


DIRECTORY = "/Game/Aetherbound/Art/BattleEffects"
NAME = "DA_BattleEffectCookAssets"


def commission():
    source = Path(unreal.Paths.project_dir()) / "Source/Aetherbound/Party/ABPartyBattleEffects.cpp"
    paths = sorted(set(re.findall(r'TEXT\("(/Game/[^"]+)"\)', source.read_text(encoding="utf-8"))))
    if not paths:
        raise RuntimeError("No Niagara system references in the battle effects source")
    systems = [unreal.load_asset(path) for path in paths]
    missing = [path for path, system in zip(paths, systems) if not isinstance(system, unreal.NiagaraSystem)]
    if missing:
        raise RuntimeError(f"Missing Niagara systems: {missing}")

    assets = unreal.EditorAssetLibrary
    asset_path = f"{DIRECTORY}/{NAME}"
    manifest = assets.load_asset(asset_path) if assets.does_asset_exist(asset_path) else None
    if not manifest:
        kind = unreal.load_class(None, "/Script/Aetherbound.ABBattleEffectCookAssets")
        if not kind:
            raise RuntimeError("The Aetherbound editor module needs a rebuild before creating the cook asset")
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", kind)
        tools = unreal.AssetToolsHelpers.get_asset_tools()
        manifest = tools.create_asset(NAME, DIRECTORY, kind, factory)
    manifest.set_editor_property("systems", systems)
    if not assets.save_loaded_asset(manifest, False):
        raise RuntimeError(f"Could not save {asset_path}")
    unreal.log(f"AB_BATTLE_EFFECTS_COOK_ASSET_OK {len(systems)} Niagara systems")


if __name__ == "__main__":
    try:
        commission()
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.SystemLibrary.quit_editor()
