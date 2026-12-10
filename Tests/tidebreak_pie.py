"""Read Tidebreak's twenty discoveries and walk the full coast in both directions."""

import json
import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, OUTPUT, check_arrival, depart, get_player, require, wait_until
from commission_tidebreak import COAST, ESTUARY, vec
from ironreach_industry_pie import clock, discovery, walk


def ready_player(map_name):
    player = yield from wait_until(lambda: get_player(f"L_{map_name}"), 120, f"{map_name} did not load in PIE")
    player[2].get_editor_property("character_movement").set_editor_property("max_walk_speed", 860)
    return player


def travel(player, previous, following, exit_id):
    report = yield from depart(*player, exit_id, "E")
    target = yield from ready_player(following)
    world, pc, pawn = target
    arrival = f"{following}.From{previous}"
    report.update((yield from check_arrival(world, pawn, arrival)))
    marker, = [start for start in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PlayerStart)
               if str(start.get_editor_property("player_start_tag")) == arrival]
    yaw_error = (pawn.get_actor_rotation().yaw - marker.get_actor_rotation().yaw + 180) % 360 - 180
    require(abs(yaw_error) < 5 and pc.find_travel_exit() is None, f"{arrival} did not face into the map safely")
    report["yaw_error_degrees"] = abs(yaw_error)
    unreal.log(f"AB_TIDEBREAK_TRAVEL_OK {exit_id} to {arrival}")
    return target, report


def run():
    player = yield from ready_player("EstuaryWatch")
    shared_clock = clock(player[0])
    player, entry = yield from travel(player, "EstuaryWatch", COAST[0].key, "estuary-watch.to-saltwind-approach")
    report = {"arrivals": [entry], "discoveries": {}}
    evidence = OUTPUT / "TidebreakPIE.json"

    for index, area in enumerate(COAST):
        for branch in area.branches:
            yield from walk(player, vec(area.spine[branch.junction]), branch.name + " junction")
            key = f"tidebreak.{area.slug}.{branch.key}"
            visit = yield from discovery(player, key)
            require(visit["walk_cm"] >= 900, f"{branch.name} was not a distinct detour")
            if branch.back >= 0:
                visit["return_walk_cm"] = (yield from walk(
                    player, vec(area.spine[branch.back]), branch.name + " alternate junction"))["walk_cm"]
            report["discoveries"][key] = visit
            unreal.log(f"AB_TIDEBREAK_DISCOVERY_OK {key} {visit}")
            evidence.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if index + 1 < len(COAST):
            next_area = COAST[index + 1]
            player, entry = yield from travel(player, area.key, next_area.key, f"{area.slug}.to-{next_area.slug}")
            report["arrivals"].append(entry)
    for index in range(len(COAST) - 1, 0, -1):
        area, previous = COAST[index], COAST[index - 1]
        player, entry = yield from travel(player, area.key, previous.key, f"{area.slug}.to-{previous.slug}")
        report["arrivals"].append(entry)
    player, entry = yield from travel(player, COAST[0].key, "EstuaryWatch", "saltwind-approach.to-estuary-watch")
    report["arrivals"].append(entry)
    require(len(report["discoveries"]) == 20 and len(report["arrivals"]) == 10, "Tidebreak coverage incomplete")
    require(clock(player[0]) == shared_clock and all(player[1].has_discovered(key) for key in report["discoveries"]),
            "Returning to Estuary Watch lost the global clock or a coastal discovery")
    report["saved_after_return"] = True
    evidence.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log("AB_TIDEBREAK_PIE_OK areas=5 discoveries=20 arrivals=10")


def main():
    require(os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "").startswith("AetherboundTidebreakPIE_"),
            "Use an isolated Tidebreak test save")
    require(LEVELS.load_level(ESTUARY), "Could not open the Estuary Watch gateway")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = run()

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
        LEVELS.editor_request_end_play()
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
