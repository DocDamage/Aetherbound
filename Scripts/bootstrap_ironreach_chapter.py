"""Create the map packages before commissioning Ironreach's reciprocal links."""

import unreal


MAPS = (
    "/Game/Aetherbound/World/Ironreach/RivetMarket/L_RivetMarket",
    "/Game/Aetherbound/World/Ironreach/Foundry/L_IronreachFoundry",
    "/Game/Aetherbound/World/Ironreach/BoilerTunnels/L_BoilerTunnels",
    "/Game/Aetherbound/World/Ironreach/Stormrail/L_StormrailStation",
    "/Game/Aetherbound/World/Ironreach/Meridian/L_MeridianObservatory",
)


def main():
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    try:
        for path in MAPS:
            if not assets.does_asset_exist(path):
                if not levels.new_level(path, False) or not levels.save_current_level():
                    raise RuntimeError(f"Could not create {path}")
        unreal.log("AB_IRONREACH_CHAPTER_MAPS_READY")
    except RuntimeError as error:
        unreal.log_error(str(error))
    finally:
        unreal.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
