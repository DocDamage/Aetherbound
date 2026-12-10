"""Verify the shared clock, active lights and regional forecasts during regular PIE travel."""

import json
from pathlib import Path
import sys
import traceback

import unreal


sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_pie_helpers import (LEVELS, OUTPUT, OVERWORLD_LEVEL, actors, capture, check_arrival, command, depart,
                               get_player, require, wait, wait_until)

ELDERBOOM = "/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom"
RENDERED = "-nullrhi" not in unreal.SystemLibrary.get_command_line().lower().split()


def environment(world):
    matches = actors(world, "ABEnvironmentController")
    require(len(matches) == 1, f"Expected one environment controller, found {len(matches)}")
    return matches[0]


def samples(controller):
    sun = controller.get_editor_property("sun")
    light = sun.get_editor_property("light_component")
    sky = controller.get_editor_property("skylight").get_editor_property("light_component")
    fog = controller.get_editor_property("fog").get_editor_property("component")
    rain = controller.get_editor_property("rain")
    return {"pitch_degrees": sun.get_actor_rotation().pitch, "sun_intensity": light.get_editor_property("intensity"),
            "sky_intensity": sky.get_editor_property("intensity"), "fog_density": fog.get_editor_property("fog_density"),
            "rain_instances": rain.get_instance_count()}


def capture_if_rendered(world, pc, name):
    if RENDERED:
        yield from capture(world, pc, f"EldervaleEnvironment{name}.png")


def travel(player, exit_id, destination, arrival, clock, expected):
    before = clock.get_hour()
    yield from depart(*player, exit_id, "E")
    world, pc, pawn = yield from wait_until(lambda: get_player(destination), 150, f"Could not enter {destination}")
    yield from check_arrival(world, pawn, arrival)
    controller = environment(world)
    require(str(controller.get_region()) == destination, f"Wrong environment profile in {destination}")
    require(controller.get_world_clock() == clock, f"Travel to {destination} replaced the shared clock")
    now = clock.get_hour()
    require(before <= now < before + 0.65, f"Time jumped from {before:.3f} to {now:.3f} on travel")
    require(controller.get_weather() == expected, f"{destination} came up with {controller.get_weather()}")
    return (world, pc, pawn), {"map": destination, "hour": now, "weather": expected.name}


def play():
    world, pc, pawn = yield from wait_until(lambda: get_player("L_Elderboom"), 150, "Elderboom did not start")
    yield from check_arrival(world, pawn, "DefaultArrival")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    controller = environment(world)
    clock = controller.get_world_clock()
    require(9.5 <= clock.get_hour() < 10 and clock.get_day() == 0, "The first day did not open in the morning")
    Weather = unreal.ABWeather
    require(controller.get_weather() == Weather.CLEAR, "Elderboom's initial forecast was not clear")

    controller.preview_weather(Weather.CLEAR)
    clock.set_hour(12)
    yield from wait(world, 1.0)
    day = samples(controller)
    require(day["pitch_degrees"] < -48 and day["sun_intensity"] > 1 and day["rain_instances"] == 0,
            f"No clear daytime lighting: {day}")
    yield from capture_if_rendered(world, pc, "Day")

    clock.set_hour(0)
    yield from wait(world, 0.6)
    night = samples(controller)
    require(night["pitch_degrees"] > 45 and night["sun_intensity"] < day["sun_intensity"] * .03 and
            night["sky_intensity"] < day["sky_intensity"] * .4, f"No dark nighttime lighting: {night}")
    yield from capture_if_rendered(world, pc, "Night")

    clock.set_hour(6.02)
    yield from wait(world, 0.6)
    dawn = samples(controller)
    require(abs(dawn["pitch_degrees"]) < 5 and night["sun_intensity"] < dawn["sun_intensity"] < day["sun_intensity"],
            f"The sun did not return at dawn: {dawn}")

    clock.set_hour(9.5)
    controller.preview_weather(Weather.RAIN)
    yield from wait_until(lambda: controller.get_rain_amount() >= .99, 45, "Rain did not blend in")
    yield from wait(world, 0.35)
    rain = samples(controller)
    require(rain["rain_instances"] > 30 and rain["fog_density"] > day["fog_density"] + .025 and
            rain["sun_intensity"] < day["sun_intensity"] * .65, f"Rain did not change the scene: {rain}")
    yield from capture_if_rendered(world, pc, "Rain")

    original_tier = unreal.SystemLibrary.get_console_variable_int_value("sg.EffectsQuality")
    try:
        command(world, pc, "sg.EffectsQuality 0")
        yield from wait(world, 0.4)
        low = samples(controller)["rain_instances"]
        command(world, pc, "sg.EffectsQuality 3")
        yield from wait(world, 0.4)
        high = samples(controller)["rain_instances"]
        require(30 <= low < high <= 180, f"Expected distinct low and high rain budgets, got {low} and {high}")
    finally:
        command(world, pc, f"sg.EffectsQuality {original_tier}")

    controller.preview_weather(Weather.MIST)
    yield from wait_until(lambda: controller.get_rain_amount() <= .01, 45, "Rain did not blend out")
    yield from wait(world, 0.35)
    mist = samples(controller)
    require(mist["rain_instances"] == 0 and mist["fog_density"] > rain["fog_density"], f"Mist did not replace rain: {mist}")
    yield from capture_if_rendered(world, pc, "Mist")

    controller.resume_forecast()
    yield from wait_until(lambda: controller.get_weather() == Weather.CLEAR, 12, "The local forecast did not resume")
    legs = (
        ("elderboom.to-whisperwood", "L_Whisperwood", "Whisperwood.FromElderboom", Weather.MIST),
        ("whisperwood.to-faymere", "L_Faymere", "Faymere.FromWhisperwood", Weather.RAIN),
        ("faymere.to-overworld", OVERWORLD_LEVEL, "Overworld.FromFaymere", Weather.CLEAR),
        ("overworld.to-crownfall", "L_Crownfall", "Crownfall.FromOverworld", Weather.CLEAR),
    )
    player = world, pc, pawn
    regions = []
    for leg in legs:
        player, report = yield from travel(player, *leg[:3], clock, leg[3])
        regions.append(report)
        current = environment(player[0])
        if leg[1] == "L_Faymere":
            yield from wait_until(lambda: current.get_editor_property("rain").get_instance_count() > 0,
                                  20, "Faymere's natural rain did not render any instances")
        if leg[1] == "L_Crownfall":
            require(current.get_editor_property("sun") is None and current.get_rain_amount() == 0,
                    "Exterior weather replaced Crownfall's native interior lighting")

    clock.set_hour(23.99)
    day_index = clock.get_day()
    yield from wait_until(lambda: clock.get_day() == day_index + 1, 30, "The clock did not roll over at midnight")
    require(0 <= clock.get_hour() < .12, f"Midnight rollover skipped ahead to {clock.get_hour():.3f}")
    report = {"rendered": RENDERED, "day": day, "night": night, "dawn": dawn, "rain": rain, "mist": mist,
              "rain_budgets": [low, high], "regions": regions, "midnight": {"day": clock.get_day(), "hour": clock.get_hour()}}
    (OUTPUT / ("EldervaleEnvironmentRenderedPIE.json" if RENDERED else "EldervaleEnvironmentPIE.json")).write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    unreal.log(f"AB_ELDERVALE_ENVIRONMENT_PIE_OK {report}")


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


require(LEVELS.load_level(ELDERBOOM), "Could not open the Elderboom map")
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
LEVELS.editor_request_begin_play()
operation = play()
handle = unreal.register_slate_post_tick_callback(tick)
