"""Export the Scaleborn weapon meshes without portable source copies."""

import json
import os
from pathlib import Path
import re

import unreal


WEAPONS = "/Game/Scaleborn/Rider/Weapons"
RIDER_WEAPONS = {
    "AnimalSkinBow": "AnimalSkinBow/SM_AnimalSkinBow",
    "DarkBow": "DarkBow/Assembled/SM_DarkBow",
    "EtherealBow": "EtherealBow/ethereal_recurve_bow/StaticMeshes/SM_EtherealBow",
    "AnimalSkinBowFlex": "BowFlex/SM_AnimalSkinBow",
    "DarkBowFlex": "BowFlex/SM_DarkBow",
    "EtherealBowFlex": "BowFlex/SM_EtherealBow",
    "AnimalSkinBowstring": "Bowstrings/SM_AnimalSkinBow",
    "DarkBowstring": "Bowstrings/SM_DarkBow",
    "EtherealBowstring": "Bowstrings/SM_EtherealBow",
    "LeatherQuiver": "LeatherQuiver/historic_medieval_weapon_quiver_leather_full_01_xiwkfdk_high/StaticMeshes/SM_LeatherQuiver",
    "WoodArrow": "WoodArrow/historic_medieval_weapon_arrow_wood_03_xjsjfcp_high/StaticMeshes/SM_WoodArrow",
}
PACK_WEAPONS = {
    **{f"AtrisAxe{suffix}": f"/Game/Atris_axes/Meshes/SM_axe{suffix}" for suffix in ("2", "3", "4", "5", "6", "7a", "8")},
    "DualSwordKatana": "/Game/DualSwordKit/Mesh/Katana_export_Katana_blade",
    "SpearPackSpear": "/Game/SpearAnimationsV2/Mesh/SM_Spear_01",
    "SaberWarriorSaber": "/Game/Close_Combat_Bundle/Saber_Warrior_Pack/Meshes/Saber/SM_Saber",
    "SwordPackSword": "/Game/Close_Combat_Bundle/SwordAnimationPack/Sword/Sword",
    "WarraxWarAxe": "/Game/Close_Combat_Bundle/Warrax_Pack/Axe/SKM_War_Axe",
    "MoonSword": "/Game/SoulslikeStatsSystem/Demo/Fab/Moon_Sword/SM_moon_sword",
    "MessengerSword": "/Game/TheMessenger/Meshes/HeroProps/SM_Sword_01",
}

ARMORY_PROPS = {
    "CastleTown/Static_Mesh/Props": (
        "Axe_01", "Hammer", "Shield_01", "Sledge_Hammer", "Sword_01"
    ),
    "Demonic_Village/Meshes/Props": ("Axe",),
    "DwarvenCitadel/Meshes": (
        "Bow", "Mace", "PB_Shield_A", "PB_Shield_B", "Shield01", "Shield02",
        "Spear", "Sword_01", "Sword_02", "Sword_03"
    ),
    "Gladiator_Arena/Mesh": ("Shield", "Sword_A"),
    "NativeAmericanVillage/StaticMesh/Props": ("Axe_01", "Buchers_Knife", "Knife_03", "Knife"),
    "Viking_Village/Meshes/Props/WeaponBow": ("WeaponBow_01a",),
    "Viking_Village/Meshes/Props/WeaponKnife": (
        "WeaponKnife_01a", "WeaponKnife_01b", "WeaponKnife_01c", "WeaponKnife_01d"
    ),
}

SUPPLEMENTAL_PROPS = {
    "PitchBlackTemple/StaticMeshes/Props/General": ("Sword", "Sledge_Hammer", "Shield", "Knife", "Hammer"),
    "PitchBlackTemple/StaticMeshes/Props/TortureChamber": ("Dagger_01", "Dagger_02"),
    "Medieval_Castle/CastleKit/Props/Meshes/Props/VikingShield": (
        "VikingShield_01a", "VikingShield_01b", "VikingShield_01c"
    ),
    "Medieval_Castle/CastleKit/Props/Meshes/Props/HammerThor": ("ThorHammer_01a",),
    "Medieval_Castle/CastleKit/Props/Meshes/Props/WeaponBow": (
        "Arrow_01a", "Arrow_01b", "Arrow_01c", "ArrowSac_01a"
    ),
    "Hearthvale/Meshes/Wpn": tuple(f"Shield_{suffix}" for suffix in "abcdef"),
    "Bitpart-Medieval/Props/Meshes": ("Blacksmith_Sword", "Blacksmith_Hammer"),
}

ADDITIONAL_WEAPONS = {
    "AncientCrypt_RitualAxe": "/Game/AncientCrypt/Meshes/Props/SM_RitualProps_Axe",
    "AncientCrypt_RitualKnife": "/Game/AncientCrypt/Meshes/Props/SM_RitualProps_Knife",
    "CastleTown_Cannon": "/Game/CastleTown/Static_Mesh/Props/Castle/SM_Cannon",
    "DemonicVillage_Scythe": "/Game/Demonic_Village/Meshes/Props/SM_Scythe",
    "Hyper_ForgingHammer": "/Game/Hyper/ResourcePack/Tools/Hammer/SM_Hammer",
    "Hyper_HarvestingScythe": "/Game/Hyper/ResourcePack/Tools/Scythe/Mesh/SM_Scythe",
    "Hyper_Arrow90Degrees": "/Game/Hyper/ResourcePack/Props/Hyper/Arrow/SM_Arrow_90degrees",
    "Hearthvale_ThrowingKnifeA": "/Game/Hearthvale/Meshes/Details/SM_Throwing_Knive_A",
    "Hearthvale_ThrowingKnifeB": "/Game/Hearthvale/Meshes/Details/SM_Throwing_Knive_B",
    "MedievalMegapack_WoodKnife": "/Game/Medieval_Megapack/Diner_Colection/Props/SM_WoodKnife/Meshes/FBX/SM_WoodKnife",
    "PirateIsland_DemoRifle": "/Game/PIrateIsland/Demo/FPWeapon/Mesh/SK_FPGun",
    "PirateIsland_Cannon": "/Game/PIrateIsland/StaticMeshes/Props/Cannon/SM_Cannon_01",
    "PirateIsland_Cannonball": "/Game/PIrateIsland/StaticMeshes/Props/Cannon/SM_Cannonball_01",
    "PirateIsland_CannonBarrel": "/Game/PIrateIsland/StaticMeshes/Props/Cannon/SM_CannonBarrel_01",
    "PirateIsland_CannonCarriage01": "/Game/PIrateIsland/StaticMeshes/Props/Cannon/SM_CannonCarriage_01",
    "PirateIsland_CannonCarriage02": "/Game/PIrateIsland/StaticMeshes/Props/Cannon/SM_CannonCarriage_02",
    "PirateIsland_CannonWedge": "/Game/PIrateIsland/StaticMeshes/Props/Cannon/SM_CannonWedge_01",
    "PirateIsland_ToolHammer": "/Game/PIrateIsland/StaticMeshes/Props/ToolKit/SM_ToolHammer_01a",
    "PirateIsland_ToolHatchet": "/Game/PIrateIsland/StaticMeshes/Props/ToolKit/SM_ToolHatchet_01a",
    "RamsterZ_OneHandSword": "/Game/RamsterZ_FreeAnims_Volume1/Demo/Props/OneHandSword_Mesh",
    "Soulslike_DecorativeShield": "/Game/SoulslikeStatsSystem/Demo/Fab/Decorative_shield/decorative_shield_SM",
    "Soulslike_WoodenSword": "/Game/SoulslikeStatsSystem/Demo/Fab/Wooden_Sword/wooden_sword_SM",
    "Statue_GuardSword": "/Game/TA_Sample_Statue/Models/SM_TA_Sample_Sword_01",
    "VikingVillage_ToolHammer": "/Game/Viking_Village/Meshes/Props/ToolKit/SM_ToolHammer_01a",
    "VikingVillage_ToolHatchet": "/Game/Viking_Village/Meshes/Props/ToolKit/SM_ToolHatchet_01a",
    "VolcanicTemple_StatueSpear": "/Game/Volcanic_temple/Meshes/SM_Main_Statue_Spear",
}

WEAPON_VARIANTS = {
    "SpearPackRiggedSpear": "/Game/SpearAnimationsV2/Mesh/SK_Spear",
    "MutableSampleRifle": "/Game/Weapon/WeaponContent/SK_Weapon_Reference",
}

VARIANT_PROPS = {
    "Hivemind/Medieval_Docks/Static_Meshes/Props": (
        "Axe_01", "Hammer", "Shield_01", "Sledge_Hammer", "Sword_01"
    ),
    "Medieval_Castle/CastleKit/Props/Meshes/Props/ToolKit": ("ToolHammer_01a", "ToolHatchet_01a"),
    "Medieval_Castle/CastleKit/Props/Meshes/Props/WeaponBow": ("WeaponBow_01a",),
    "Medieval_Castle/CastleKit/Props/Meshes/Props/WeaponKnife": tuple(f"WeaponKnife_01{suffix}" for suffix in "abcd"),
    "Viking_Village/Meshes/Props/HammerThor": ("ThorHammer_01a",),
    "Viking_Village/Meshes/Props/VikingShield": tuple(f"VikingShield_01{suffix}" for suffix in "abc"),
    "Viking_Village/Meshes/Props/WeaponBow": ("Arrow_01a", "Arrow_01b", "Arrow_01c", "ArrowSac_01a"),
}

# These pack copies share the geometry and materials of an existing equipment mesh.
EQUIVALENT_VARIANTS = {
    "SpearPackRiggedSpear": "SpearPackSpear",
    **{f"Hivemind_{name}": f"CastleTown_{name}" for name in VARIANT_PROPS[
        "Hivemind/Medieval_Docks/Static_Meshes/Props"
    ]},
    "Medieval_Castle_ToolHammer_01a": "VikingVillage_ToolHammer",
    "Medieval_Castle_ToolHatchet_01a": "VikingVillage_ToolHatchet",
    **{f"Medieval_Castle_WeaponKnife_01{s}": f"Viking_Village_WeaponKnife_01{s}" for s in "abcd"},
    "Viking_Village_ThorHammer_01a": "Medieval_Castle_ThorHammer_01a",
    **{f"Viking_Village_VikingShield_01{s}": f"Medieval_Castle_VikingShield_01{s}" for s in "abc"},
    **{f"Viking_Village_Arrow_01{s}": f"Medieval_Castle_Arrow_01{s}" for s in "abc"},
}


def add_props(packages, props):
    for folder, names in props.items():
        prefix = folder.split("/", 1)[0].replace("-", "_")
        packages.update({f"{prefix}_{name}": f"/Game/{folder}/SM_{name}" for name in names})


def weapon_packages():
    if os.environ.get("AB_SCALEBORN_VARIANTS") == "1":
        packages = WEAPON_VARIANTS.copy()
        add_props(packages, VARIANT_PROPS)
        return packages
    if os.environ.get("AB_SCALEBORN_ADDITIONAL") == "1":
        return ADDITIONAL_WEAPONS.copy()
    if os.environ.get("AB_SCALEBORN_SUPPLEMENTAL") == "1":
        registry = unreal.AssetRegistryHelpers.get_asset_registry()
        root = "/Game/Hyper/ResourcePack/Weapons"
        registry.scan_paths_synchronous([root])
        packages = {}
        for asset in sorted(registry.get_assets_by_path(root, True), key=lambda item: str(item.package_name)):
            name = str(asset.asset_name)
            if name.startswith(("SM_", "SKM_")) and str(asset.asset_class_path.asset_name) in (
                "StaticMesh", "SkeletalMesh"
            ):
                relative = str(asset.package_name).removeprefix(root + "/")
                identifier = re.sub(r"[^A-Za-z0-9_]", "_", relative)
                packages[f"Hyper_{identifier}"] = str(asset.package_name)
        if not packages:
            raise RuntimeError("Hyper Resource Pack weapon content is absent")
        add_props(packages, SUPPLEMENTAL_PROPS)
        return packages
    packages = {identifier: f"{WEAPONS}/{source}" for identifier, source in RIDER_WEAPONS.items()}
    packages.update(PACK_WEAPONS)
    add_props(packages, ARMORY_PROPS)
    return packages


def main():
    destination = Path(os.environ["AB_SCALEBORN_WEAPON_EXPORT"]).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    options = unreal.GLTFExportOptions()
    bake = os.environ.get("AB_SCALEBORN_BAKE_MATERIALS") == "1"
    options.set_editor_property(
        "bake_material_inputs", unreal.GLTFMaterialBakeMode.SIMPLE if bake else unreal.GLTFMaterialBakeMode.DISABLED
    )
    options.set_editor_property("export_vertex_skin_weights", False)
    packages = weapon_packages()
    selected = {identifier.strip() for identifier in os.environ.get("AB_SCALEBORN_WEAPON_IDS", "").split(",")
                if identifier.strip()}
    unknown = selected - packages.keys()
    if unknown:
        raise ValueError(f"Unknown weapon export IDs: {', '.join(sorted(unknown))}")
    if selected:
        packages = {identifier: package for identifier, package in packages.items() if identifier in selected}
    results = []
    failures = []
    for identifier, package in packages.items():
        mesh = unreal.load_asset(package)
        filename = f"SM_{identifier}.glb"
        path = destination / filename
        if not isinstance(mesh, (unreal.StaticMesh, unreal.SkeletalMesh)):
            failures.append(identifier)
            continue
        unreal.GLTFExporter.export_to_gltf(mesh, str(path), options, set())
        if not path.is_file() or path.stat().st_size < 20 or not has_glb_header(path):
            failures.append(identifier)
            continue
        entry = {"id": identifier, "package": package, "file": filename}
        if identifier in EQUIVALENT_VARIANTS:
            entry["equivalent_to"] = EQUIVALENT_VARIANTS[identifier]
        results.append(entry)
        unreal.log(f"AB_SCALEBORN_WEAPON_EXPORTED {identifier}")
    (destination / "WeaponExports.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if failures:
        raise RuntimeError(f"Could not export {', '.join(failures)}")
    unreal.log(f"AB_SCALEBORN_WEAPON_EXPORT_OK {len(results)}")


def has_glb_header(path):
    with path.open("rb") as stream:
        return stream.read(4) == b"glTF"


if __name__ == "__main__":
    main()
