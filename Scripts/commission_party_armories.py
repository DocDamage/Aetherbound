"""Update the gear merchants in the existing hometown, Rivet Market and Ridgehold maps."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_coastal_hometown as coast
import commission_frostheim as frost
import commission_ironreach_industry as industry
from regional_trailheads import ACTORS, LEVELS, wait_for_navigation, world_for


def commission():
    for package, label, minimum, maximum in (
        (coast.HOMETOWN, "Harbor Armorer", 1, 2),
        (industry.MARKET, "Railway Supply Shop", 2, 5),
        (frost.HOLD, "Ridgehold Outfitter", 4, 8),
    ):
        world = world_for(package)
        yield
        actor = next((candidate for candidate in ACTORS.get_all_level_actors() if candidate.get_actor_label() == label), None)
        changed = actor is None
        if package == coast.HOMETOWN and actor is None:
            actor = coast.place_armorer()
            yield from wait_for_navigation(world)
            floor = actor.get_actor_location() - unreal.Vector(0, 0, 94)
            coast.path_length(world, unreal.Vector(*coast.INITIAL), floor)
        elif actor is None:
            raise RuntimeError(f"Commission {label} in {package} before stocking equipment")
        if (actor.get_editor_property("imported_min_rank"), actor.get_editor_property("imported_max_rank")) != (
            minimum, maximum
        ):
            actor.modify()
            actor.set_editor_property("imported_min_rank", minimum)
            actor.set_editor_property("imported_max_rank", maximum)
            changed = True
        if package == frost.HOLD and [str(item) for item in actor.get_editor_property("stock_ids")] != frost.RIDGEHOLD_STOCK:
            actor.modify()
            actor.set_editor_property("stock_ids", frost.RIDGEHOLD_STOCK)
            changed = True
        if changed and not LEVELS.save_current_level():
            raise RuntimeError(f"Could not save {label} in {package}")
        unreal.log(f"AB_GEAR_MERCHANT_OK {label} ranks={minimum}-{maximum}")


def main():
    operation = commission()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        if operation.gi_running:
            return
        try:
            next(operation)
            return
        except StopIteration:
            unreal.log("AB_GEAR_MERCHANTS_OK")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
