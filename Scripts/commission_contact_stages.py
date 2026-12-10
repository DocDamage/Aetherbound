"""Add physical combat stages to the coastal and Catacombs encounters."""

import sys
from pathlib import Path
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_coastal_party_encounter import HOMETOWN, ENCOUNTER_ID
from commission_expedition_party import FAR_ROUTE, RIDGE_ZONE, TROLL_ZONE, contact_foe, encounter_stage
from commission_far_side_observatory import ENCOUNTER_ID as OBSERVATORY_ENCOUNTER, OBSERVATORY
from regional_trailheads import ACTORS, LEVELS, wait_for_navigation, world_for


CATACOMBS = "/Game/Aetherbound/World/Eldervale/Crownfall/ForgottenCatacombs/L_ForgottenCatacombs"
WARD = "catacombs.hollow-sentinel"


def find_encounter(identifier):
    matches = [actor for actor in ACTORS.get_all_level_actors()
               if actor.get_class().get_name() == "ABPartyBattleEncounter"
               and str(actor.get_editor_property("encounter_id")) == identifier]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one encounter named {identifier}, found {len(matches)}.")
    return matches[0]


def configure():
    for package in (HOMETOWN, CATACOMBS, FAR_ROUTE, OBSERVATORY):
        world = world_for(package)
        yield from wait_for_navigation(world)
        if package == HOMETOWN:
            encounter_stage(find_encounter(ENCOUNTER_ID), "Tideglass Sentinel", (-1848, 273, -96),
                            "ForgeGuardian", 193)
            contact_foe(find_encounter(TROLL_ZONE), "RoadTroll", ("FoundryHammer", 102))
        elif package == CATACOMBS:
            ward = find_encounter(WARD)
            encounter_stage(ward, "Hollow Sentinel Battle", (3090, 100, -360), "Cogpilgrim", 210, ("RailSpear", 115))
            stand_in = next(actor for actor in ACTORS.get_all_level_actors()
                            if actor.get_class().get_name() == "ABCatacombsWard")
            stand_in.get_editor_property("sentinel").set_hidden_in_game(True)
            camera = ward.get_editor_property("battle_camera")
            at = unreal.Vector(3040, -618, 80)
            focus = unreal.Vector(3120, 125, -280)
            camera.set_relative_location_and_rotation(at - ward.get_actor_location(),
                unreal.MathLibrary.find_look_at_rotation(at, focus), False, True)
        elif package == FAR_ROUTE:
            contact_foe(find_encounter(RIDGE_ZONE), "ForgeGuardian")
        else:
            contact_foe(find_encounter(OBSERVATORY_ENCOUNTER), "Cogpilgrim", ("FoundryHammer", 105))
        if not LEVELS.save_current_level():
            raise RuntimeError(f"Could not save the contact stages in {package}")
        unreal.log(f"AB_CONTACT_STAGE_SAVED {package}")
    unreal.log("AB_CONTACT_STAGE_OK")


if __name__ == "__main__":
    operation = configure()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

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
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)
