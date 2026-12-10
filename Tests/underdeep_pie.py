"""Walk Underdeep's five maps and fifteen side chambers through ordinary PIE inputs."""

import json
import os
from pathlib import Path
import re
import sys
import time
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import LEVELS, OUTPUT, WORLDS, actors, check_arrival, depart, get_player, require, wait, wait_until
from commission_underdeep import AREAS, OBSERVATORY, OBSERVATORY_GATE, RELAY_CHART_ID, clue_id, links, room_points
from far_side_route_pie import cross_frame, get_gate, travel
from ironreach_industry_pie import clock, discovery, photo, walk


FLAGS = unreal.SystemLibrary.get_command_line().lower().split()
JOURNAL = "-abunderdeepgeometryonly" not in FLAGS
START_WITH_RELAY_CHART = "-abunderdeepfromrelaychart" in FLAGS
WEST = "Gamepad_FaceButton_Left"
SLOT = os.environ.get("AB_BUILDING_PIE_SAVE_SLOT", "")


def arrival(player, site, shared_clock):
    world, pc, pawn = player
    gate = get_gate(world, site)
    info = yield from check_arrival(world, pawn, site.local_tag)
    forward = unreal.MathLibrary.get_forward_vector(unreal.Rotator(yaw=site.yaw))
    actual = unreal.MathLibrary.get_forward_vector(pawn.get_actor_rotation())
    delta = pawn.get_actor_location() - gate.get_actor_location()
    depth = delta.x * forward.x + delta.y * forward.y
    heading = actual.x * forward.x + actual.y * forward.y
    require(349 <= depth <= 393 and heading > .94 and
            pc.find_travel_exit() is None and clock(world) == shared_clock,
            f"{site.local_tag} did not land just inside the proper gate with the shared clock")
    info.update(inward_cm=round(depth, 1), heading_dot=round(heading, 3))
    return info


def west_of_dustgate(player):
    gate, = [gate for gate in actors(player[0], "ABTravelExit")
             if str(gate.get_editor_property("exit_id")) == "dustgate-pass.to-deepway-gate"]
    return str(gate.get_editor_property("destination_start")) == "DeepwayGate.FromDustgatePass"


def side_spaces(player, region, seen):
    visits = {}
    for index, room in enumerate(region.rooms, 1):
        mouth, _, note = room_points(region, room)
        yield from walk(player, unreal.Vector(*mouth), f"main approach to {room.name}")
        entry = clue_id(region, room)
        if JOURNAL:
            visits[room.name] = yield from discovery(player, entry)
            seen.add(entry)
        else:
            visits[room.name] = yield from walk(player, unreal.Vector(*note), room.name)
        if index == 2:
            visits[room.name]["framing"] = yield from photo(player, f"Underdeep{region.folder}")
        if room.second_mouth:
            far = unreal.Vector(room.second_mouth, room.side * (region.half_width - 89), 0)
            visits[room.name]["second_mouth"] = yield from walk(player, far, f"{room.name} shortcut exit")
    return visits


def start_player(level):
    player = yield from wait_until(lambda: get_player(level), 160, f"{level} did not start in PIE")
    world, _, _ = player
    yield from wait_until(lambda: unreal.GameplayStatics.get_time_seconds(world) >= .65,
                          160, f"{level} did not start ticking after its cold asset load")
    return player


def play():
    if START_WITH_RELAY_CHART:
        far_side = yield from start_player("L_FarSideObservatory")
        require(far_side[1].has_discovered(RELAY_CHART_ID), "The seeded relay-chart slot did not load its discovery")
        shared = clock(far_side[0])
        player, entry = yield from travel(far_side, OBSERVATORY_GATE.exit_id, "L_RelayDescent", "E")
        entry["arrival"] = yield from arrival(player, links(0)[0], shared)
    else:
        player = yield from start_player("L_RelayDescent")
        shared = clock(player[0])
        entry = yield from check_arrival(player[0], player[2], "DefaultArrival")
    require("UEDPIE_" in player[0].get_path_name(), "Expected real PIE")
    seen = set()
    forward, reverse, branches = {}, {}, {}
    for index, region in enumerate(AREAS):
        branches[region.key] = yield from side_spaces(player, region, seen)
        if JOURNAL:
            require(all(player[1].has_discovered(entry_id) for entry_id in seen),
                    f"Journal lost earlier discoveries on entering {region.name}")
        destination = AREAS[index + 1] if index + 1 < len(AREAS) else None
        gate = links(index)[1]
        if destination:
            player, forward[gate.exit_id] = yield from travel(player, gate.exit_id, f"L_{destination.folder}", "E")
            forward[gate.exit_id]["arrival"] = yield from arrival(player, links(index + 1)[0], shared)
        elif JOURNAL:
            player, forward[gate.exit_id] = yield from travel(player, gate.exit_id, "L_DustgatePass", "E")
            forward[gate.exit_id]["arrival"] = yield from check_arrival(player[0], player[2], "DustgatePass.FromDeepwayGate")
            require(west_of_dustgate(player) and clock(player[0]) == shared,
                    "Dustgate did not retain its return gate and the shared world clock")
            player, reverse["dustgate-pass.to-deepway-gate"] = yield from travel(
                player, "dustgate-pass.to-deepway-gate", "L_DeepwayGate", WEST)
            reverse["dustgate-pass.to-deepway-gate"]["arrival"] = yield from arrival(player, gate, shared)
        else:
            yield from walk(player, unreal.Vector(*gate.arrival), "Deepway Gate inward apron")
            forward[gate.exit_id] = yield from cross_frame(player, gate)

    for index in range(len(AREAS) - 1, -1, -1):
        gate = links(index)[0]
        previous = AREAS[index - 1] if index else None
        level = f"L_{previous.folder}" if previous else "L_FarSideObservatory"
        player, reverse[gate.exit_id] = yield from travel(player, gate.exit_id, level, WEST)
        matching = links(index - 1)[1] if previous else OBSERVATORY_GATE
        reverse[gate.exit_id]["arrival"] = yield from arrival(player, matching, shared)
    finale, controller, _ = player
    anchored = get_gate(finale, OBSERVATORY_GATE)
    require(str(anchored.get_editor_property("required_discovery")) == RELAY_CHART_ID, "The relay gate lost its chart lock")
    if JOURNAL:
        require(len(seen) == 15 and all(controller.has_discovered(mark) for mark in seen),
                "The Observatory return lost one of Underdeep's fifteen journal entries")
    if not START_WITH_RELAY_CHART:
        yield from depart(*player, OBSERVATORY_GATE.exit_id, "E")
        yield from wait(finale, .35)
        require(get_player("L_FarSideObservatory") and not controller.has_discovered(RELAY_CHART_ID),
                "The Observatory let a fresh slot descend without the chart")
    report = {"initial": entry, "journal_checked": JOURNAL, "relay_chart_seeded": START_WITH_RELAY_CHART,
              "new_journal_entries": sorted(seen), "eastward": forward, "westward": reverse, "side_spaces": branches}
    (OUTPUT / "UnderdeepPIE.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    unreal.log(f"AB_UNDERDEEP_PIE_OK areas={len(branches)} side_rooms={sum(map(len, branches.values()))} clues={len(seen)}")


def main():
    require(re.fullmatch(r"AetherboundUnderdeepPIE_[0-9a-f]{32}", SLOT), "Provide an isolated Underdeep GUID test slot")
    require(LEVELS.load_level(OBSERVATORY if START_WITH_RELAY_CHART else AREAS[0].package), "Could not load Underdeep entry")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVELS.editor_request_begin_play()
    operation = play()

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
        after = time.monotonic() + 2.0

        def close(_):
            if WORLDS.get_game_world() or time.monotonic() < after:
                return
            unreal.unregister_slate_post_tick_callback(closer)
            unreal.SystemLibrary.quit_editor()

        closer = unreal.register_slate_post_tick_callback(close)

    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
