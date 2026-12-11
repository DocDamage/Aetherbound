"""Verify the Scaleborn loadout displays equipped meshes in exploration and battle."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, WORLDS, actors, get_player, require, wait_until


MAP = "/Game/Aetherbound/World/Ironreach/FarSideRoute/L_FarSideRoute"
ENTRY = "ironreach.far-side-route.pilgrim-ambush"
EXPECTED = {
    "Panda": "PlagueHunter_CaneSword",
    "ArmedTurtle": "Berserker_Greataxe",
    "DragonMaster": "VolcanicTemple_StatueSpear",
    "GalanMonster": "Hyper_ForgingHammer",
    "GodBeing": "NecromancerStaff",
}
SHIELD = "Shieldmaiden_RoundShield_L"
CHARACTER_WEAPONS = (
    "Berserker_Greataxe",
    "Hellknight_Greatsword",
    "PlagueHunter_CaneSword",
    "Revenant_RustedSword",
    SHIELD,
    "Troll_Club",
)
SUPPLEMENTAL_MESHES = (
    "Medieval_Castle_WeaponBow_01a",
    "Viking_Village_ArrowSac_01a",
    "MutableSampleRifle",
    "Hearthvale_ThrowingKnifeA",
    "Hearthvale_ThrowingKnifeB",
    "Hyper_Arrow90Degrees",
)


def equipment_ids():
    required = SUPPLEMENTAL_MESHES + CHARACTER_WEAPONS
    intake = os.environ.get("AB_EQUIPMENT_INTAKE")
    if not intake:
        return required
    manifest = Path(intake) / "EquipmentSources.json"
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    identifiers = tuple(entry["id"] for entry in entries)
    require(identifiers and len({item.casefold() for item in identifiers}) == len(identifiers),
            f"Missing or duplicate equipment IDs in {manifest}")
    require(set(required).issubset(identifiers), f"Incomplete equipment manifest {manifest}")
    return identifiers


def check_mesh(actor, component_name, expected):
    component = next((mesh for mesh in actor.get_components_by_class(unreal.StaticMeshComponent)
                      if mesh.get_name() == component_name), None)
    require(component and component.is_visible(), f"{component_name} is not visible")
    mesh = component.get_editor_property("static_mesh")
    require(mesh and mesh.get_name() == f"SM_{expected}", f"{component_name} should show {expected}")
    require(str(component.get_attach_socket_name()) != "None", f"{component_name} is not attached to the rig")


def verify():
    world, controller, pawn = yield from wait_until(lambda: get_player("L_FarSideRoute"), 90, "Could not start the route")
    yield from wait_until(lambda: str(controller.get_field_representative()) == "Panda", 8, "Could not load the fixture")
    identifiers = equipment_ids()
    failures = []
    for index, identifier in enumerate(identifiers):
        path = f"/Game/Aetherbound/Marketplace/Equipment/{identifier}/SM_{identifier}"
        mesh = unreal.load_asset(path)
        if not isinstance(mesh, unreal.StaticMesh):
            failures.append(f"{identifier} is missing")
        elif mesh.get_num_sections(0) == 0 or mesh.get_bounds().sphere_radius <= 0 or mesh.get_material(0) is None:
            failures.append(f"{identifier} is missing geometry or a material")
        if index % 8 == 7:
            yield
    require(not failures, "Equipment import failures: " + ", ".join(failures))
    check_mesh(pawn, "FieldPrimaryWeapon", EXPECTED["Panda"])
    check_mesh(pawn, "FieldOffHand", SHIELD)
    encounter = next(actor for actor in actors(world, "ABPartyBattleEncounter")
                     if str(actor.get_editor_property("encounter_id")) == ENTRY)
    battle = controller.get_party_battle()
    require(battle.start_encounter(encounter), "Could not start the pilgrim ambush")
    require(battle.get_visible_party_count() == len(EXPECTED), "The battle is missing a warrior")
    for member, item in EXPECTED.items():
        check_mesh(encounter, f"{member}BattleWeapon", item)
    check_mesh(encounter, "PandaBattleOffHand", SHIELD)
    unreal.log(
        f"AB_SCALEBORN_EQUIPMENT_PIE_OK {len(identifiers)} equipment meshes, "
        "five equipped weapons and Panda's shield"
    )


def tick(_):
    if operation.gi_running:
        return
    try:
        next(operation)
        return
    except StopIteration:
        pass
    except Exception:
        unreal.log_error(traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(callback)
    LEVELS.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


slot = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT")
require(slot == "AetherboundGearAppearancePIE", "Use the dedicated gear appearance test slot")
unreal.SystemLibrary.execute_console_command(
    WORLDS.get_editor_world(), "Aetherbound.TestGearAppearanceFixture scaleborn-character-weapons"
)
require(unreal.GameplayStatics.does_save_game_exist(slot, 0), "Could not save the loadout fixture")
require(LEVELS.load_level(MAP), "Could not open Far Side Route")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
operation = verify()
callback = unreal.register_slate_post_tick_callback(tick)
LEVELS.editor_request_begin_play()
