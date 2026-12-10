"""Add Ironreach's dialogue, investigation loop and reopened rail service to the commissioned maps."""

from pathlib import Path
import math
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_boiler_stormrail as rail
import commission_ironreach_industry as industry
import commission_meridian_observatory as meridian
from regional_trailheads import ACTORS, LEVELS, WORLDS, place, wait_for_navigation, world_for

BRIEFING = "ironreach.rivet-market.worker-briefing"
RETURN_LINE = "ironreach.foundry.return-line"
INSPECTION = "ironreach.boiler-tunnels.inspection-ledger"
COUNCIL = "ironreach.meridian.alignment-council"
QUEST = "quest.ironreach.last-train"
MARKET_PROMPT = (538, 330, 0)
GAUGE = (685, -2, 0)
BRANCH_WEST = (250, -405, 0)
BRANCH_STAIR = (250, -962, -54)
BRANCH_LEDGER = (528, -1201, -54)
BRANCH_RAMP = (870, -847, -26)
BRANCH_EAST = (870, -405, 0)
COUNCIL_PROMPT = (898, -210, 126)
STATION_STATUS = "Stormrail Service State"
NAV = unreal.WBLevelTools
EXTENT = unreal.Vector(80, 80, 160)


def vec(values):
    return unreal.Vector(*values)


def native(name):
    kind = unreal.load_class(None, f"/Script/Aetherbound.{name}")
    if not kind:
        raise RuntimeError(f"Build the editor with {name} before commissioning Ironreach.")
    return kind


def entry(title, location, details):
    page = unreal.ABDiscoveryEntry()
    for name, value in (("title", title), ("location", location), ("details", details)):
        page.set_editor_property(name, unreal.Text(value))
    return page


def dialogue(name, origin, prompt, marks, facing, camera, aim, fov, identifier, action, journal, lines, required="None"):
    actor = place(native("ABOpeningGathering"), name, vec(origin), unreal.Rotator())
    actor.set_editor_property("story_discovery", identifier)
    actor.set_editor_property("required_discovery", required)
    actor.set_editor_property("story_entry", journal)
    actor.set_editor_property("interaction_prompt", unreal.Text(action))
    pages = []
    for speaker, line in lines:
        page = unreal.ABPartyDialoguePage()
        if isinstance(speaker, int):
            page.set_editor_property("warrior_index", speaker)
        else:
            page.set_editor_property("guest_speaker", unreal.Text(speaker))
        page.set_editor_property("line", unreal.Text(line))
        pages.append(page)
    actor.set_editor_property("dialogue", pages)
    bounds = actor.get_editor_property("interaction_bounds")
    bounds.set_relative_location(vec(prompt) - vec(origin) + unreal.Vector(0, 0, 88), False, True)
    bounds.set_box_extent(unreal.Vector(70, 73, 100))
    if not actor.configure_cast() or not actor.configure_stage([vec(mark) for mark in marks], vec(facing),
                                                               vec(camera), vec(aim), fov):
        raise RuntimeError(f"{name} needs all five warriors and five stage marks.")
    return actor


def market():
    bronze = industry.material("Bronze_01")
    steel = industry.material("Metal_03")
    industry.box("Riveter Dispatch Tube Foundation", (566, 601, 25), (101, 73, 50), steel, collision=False)
    industry.prop("Riveter Brass Dispatch Pipe", f"{industry.STATION_MESH}/interior_Set/SM_Pipe_05_A",
                  (565, 597, 45), (59, 58, 157))
    industry.box("Riveter Speaking Tube Bell", (565, 576, 153), (63, 37, 61), bronze, collision=False)
    industry.lettering("Riveter Dispatch Sign", "Dispatch speaking tube", (565, 589, 218), -90, 21)
    industry.light("Riveter Dispatch Lamp", (569, 533, 243), 5.0, 235)
    cast = ((-255, -130, 0), (213, -76, 0), (-175, 121, 0), (47, 175, 0), (292, 152, 0))
    dialogue("Rivet Market Dispatch Conversation", (535, 330, 0), MARKET_PROMPT, cast, (9, 118, 0),
             (558, -741, 571), (34, 70, 105), 49.0, BRIEFING, "Speak to riveter Pell",
             entry("Pell's request", "Rivet Market", "Rail workers and passengers are stranded. Pell asked the five to "
                   "take the pressure report from the foundry's raised dispatch walk and trace the fault below."),
             (("Riveter Pell", "Anyone there? I've got a crew stranded at the far platform. We can't send a single car "
                               "until the foundry clears the line."),
              (3, "How long have they been waiting?"),
              ("Riveter Pell", "Since the first whistle. The needle jumped twice and held. You'll find the report on "
                               "the foundry catwalk, above the shop floor."),
              (1, "Then we trace it from the gauge to the tunnels. Leave the train where it is until we've checked."),
              (0, "Tell your crew we're on our way.")))
    return (MARKET_PROMPT,)


def foundry():
    steel = industry.material("Metal_03")
    bronze = industry.material("Bronze_01")
    industry.prop("Foundry Return Gauge Cabinet", f"{industry.STATION_MESH}/interior_Set/SM_Gear_Machine_01",
                  (685, 84, 0), (126, 63, 116), yaw=90)
    industry.lettering("Foundry Lower Gauge Sign", "Boiler return line", (685, 46, 162), -90, 18)
    for number, x in enumerate((694, 899, 1104, 1309, 1503), 1):
        industry.box(f"Foundry Marked Return Pipe {number}", (x, -286, 12), (196, 24, 18), steel, collision=False)
        industry.box(f"Foundry Return Line Brass Joint {number}", (x+91, -286, 13), (16, 31, 23),
                     bronze, collision=False)
    industry.lettering("Foundry Return Line Exit Sign", "Return line to Boiler Tunnels →", (1455, -316, 159), -90, 20)
    industry.discovery("Foundry Return Line Gauge Discovery", RETURN_LINE, GAUGE, "The return-line gauge",
                       "Ironreach Foundry", "The feed side still holds pressure. The return line beyond the marked "
                       "pipe does not. Follow it to the regulator in the Boiler Tunnels.")
    return (industry.PRESSURE_REPORT, GAUGE, industry.FOUNDRY_GATES[1].arrival)


def boiler():
    floor = rail.material("Concreate_Floor_02")
    brick = rail.material("Brick_01")
    steel = rail.material("Metal_03")
    bronze = rail.material("Bronze_01")
    base_rim = next((actor for actor in ACTORS.get_all_level_actors()
                     if actor.get_actor_label() == "Ironreach East South Rim"), None)
    if base_rim:
        ACTORS.destroy_actor(base_rim)
    for left, right in ((-504, 92), (408, 712), (1028, 2540)):
        rail.block(f"Inspection Rim {left}", ((left+right)/2, -664, 33.5), (right-left, 46, 107), brick)

    rail.slab("Inspection Stair Head", 92, 408, -718, -643, 0, floor)
    for index in range(1, 4):
        y, top = -718-(index-.5)*58, -18*index
        rail.block(f"Inspection Stair Tread {index}", (250, y, top-42), (316, 58.7, 84), floor)
        rail.block(f"Inspection Stair Nosing {index}", (250, y-24, top+.8), (281, 4, 2),
                   bronze, collision=False)
    rail.slab("Inspection Stair Foot", 92, 408, -1070, -890, -54, floor)
    rail.slab("Inspection Annex", 92, 1028, -1407, -1051, -54, floor)
    rail.slab("Inspection Ramp Foot", 712, 1028, -1070, -1003, -54, floor)
    angle = math.atan2(54, 360)
    depth = 52
    rail.block("Inspection Return Ramp", (870, -830+math.sin(angle)*depth/2, -27-math.cos(angle)*depth/2),
               (316, math.hypot(54, 360)+8, depth), floor, roll=-math.degrees(angle))
    for x in (91, 411, 709, 1029):
        rail.block(f"Inspection Wing {x}", (x, -866, 33), (33, 402, 168), brick)
    rail.block("Inspection Annex North Wall", (560, -1069, 54), (300, 37, 215), brick)
    rail.block("Inspection Annex Back Wall", (560, -1405, 1), (970, 38, 110), brick)
    rail.block("Inspection Annex Wall Coping", (560, -1405, 59), (987, 51, 12), steel, collision=False)
    for x in (93, 1027):
        rail.block(f"Inspection Annex Sidewall {x}", (x, -1244, 42), (34, 315, 192), brick)
    for x in (105, 394, 726, 1014):
        rail.block(f"Inspection Portal Upright {x}", (x, -665, 127), (24, 64, 254), steel)
    for x in (250, 870):
        rail.block(f"Inspection Portal Lintel {x}", (x, -665, 254), (302, 63, 23), steel)
        rail.plaque(f"Inspection Sign {x}", "Inspection passage" if x == 250 else "Inspection return",
                    (x, -653, 274), 90, 270, size=20)
    rail.fit("Inspection Records Desk", f"{rail.CAFE}/Meshes/Props/SM_Table_01_A", (528, -1116, -54),
             (164, 68, 87))
    rail.fit("Inspection Records", f"{rail.CAFE}/Meshes/Props/SM_Book_Opened_01_A", (528, -1120, 32),
             (56, 47, 10))
    rail.plaque("Inspection Records Sign", "Night shift log", (528, -1092, 104), -90, 196, size=19)
    rail.light("Inspection Log Light", (542, -1170, 157), 47, 466, (220, 187, 139))
    rail.light("Inspection Stair Light", (260, -917, 162), 39, 330, (195, 205, 222))
    rail.light("Inspection Return Light", (863, -899, 159), 42, 347, (195, 205, 222))
    rail.camera_zone("Inspection Annex", (550, -1104, -2), (582, 400, 382), 56,
                     distance=890, pitch=-48, priority=9)
    industry.discovery("Boiler Night Shift Log", INSPECTION, BRANCH_LEDGER, "The missing minute", "Boiler Tunnels",
                       "Pell's night-shift log lists clocks that stopped one minute apart even with steady pressure. "
                       "The last one to stop was nearest the old Meridian line.")
    rail.plaque("Boiler Return Line Trail", "Regulator walk →", (662, 600, 210), -90, 246, size=19)
    return (BRANCH_WEST, BRANCH_STAIR, BRANCH_LEDGER, BRANCH_RAMP, BRANCH_EAST)


def station():
    state = place(native("ABDiscoveryPresentation"), STATION_STATUS, unreal.Vector(), unreal.Rotator())
    state.set_editor_property("discovery_id", rail.PRESSURE_ID)
    by_label = lambda label: next(actor for actor in ACTORS.get_all_level_actors()
                                  if actor.get_actor_label() == f"Ironreach {label}")
    for x, y, z in ((-94, 425, 167), (2077, 224, 290)):
        rail.block(f"Meridian Service Signal Body {x}", (x, y, z-15), (76, 31, 82),
                   rail.material("Metal_03"), collision=False)
        rail.light(f"Meridian Suspended Beacon {x}", (x, y-20, z), 77, 210, (241, 104, 61))
        rail.light(f"Meridian Active Beacon {x}", (x, y-20, z), 145, 240, (106, 246, 172))
    rail.plaque("Meridian Suspended Board", "Meridian service suspended", (-94, 398, 218), -90, 364, size=24)
    rail.plaque("Meridian Active Board", "Meridian service boarding", (-94, 398, 218), -90, 364, size=24)
    rail.plaque("Meridian Suspended Gate Board", "Awaiting boiler pressure", (2220, 238, 289), -90, 302)
    rail.plaque("Meridian Active Gate Board", "Meridian train boarding", (2220, 238, 289), -90, 302)
    rail.light("Meridian Active Vestibule Light", (2295, -31, 350), 98, 366, (247, 226, 171))
    pressure = place(unreal.NiagaraActor, "Meridian Locomotive Steam", unreal.Vector(2469, 123, 239),
                     unreal.Rotator(pitch=76))
    pressure.set_actor_scale3d(unreal.Vector(.34, .34, .34))
    steam = pressure.get_component_by_class(unreal.NiagaraComponent)
    steam.set_asset(industry.asset(f"{industry.STATION}/Particles/NS_Smoke_02"))
    steam.set_editor_property("auto_activate", False)
    for prop, word in (("before_discovery", "Suspended"), ("after_discovery", "Active")):
        actors = [by_label(f"Meridian {word} {suffix}") for suffix in (
            "Beacon -94", "Beacon 2077", "Board", "Board Plate", "Gate Board", "Gate Board Plate")]
        if word == "Active":
            actors.append(by_label("Meridian Active Vestibule Light"))
        state.set_editor_property(prop, actors)
    state.set_editor_property("effects_after_discovery", [pressure])
    return (rail.TICKET_HALL, rail.RAMP_MID, rail.TRAIN_DOOR.arrival)


def observatory():
    meridian.fit("Crownfall Rubbing Display", f"{meridian.CAFE}/Props/SM_Book_Opened_01_A",
                 (1376, -369, 220), (53, 50, 3), 90)
    cast = ((-286, -37, 0), (225, -169, 0), (-118, 177, 0), (134, 188, 0), (361, 41, 0))
    dialogue("Meridian Alignment Council", (910, -33, 126), COUNCIL_PROMPT, cast, (77, 18, 0),
             (555, -750, 537), (119, 76, 112), 52.0, COUNCIL, "Gather at the telescope",
             entry("The far-side sighting mark", "Meridian Observatory", "The five compared the eclipse chart with "
                   "the Crownfall rubbing and agreed to search for the far-side observing site beyond Ironreach."),
             ((4, "Look at the Crownfall rubbing beside the chart. Those aren't three eclipses. It's one eclipse that "
                   "lasted three days."),
              (2, "And every planet stayed in line. We saw the first shadow at home. How soon do we see the rest?"),
              (1, "This scope can't answer that. The old observer drew a second sighting line from beyond the range."),
              (3, "Someone took the same measurements from the far side. If their records survived, we'll know what "
                  "to look for next."),
              (0, "Pell has the railway back. We have our direction. The five of us find that second site.")),
             meridian.DISCOVERY_ID)
    return (meridian.CHART, COUNCIL_PROMPT, meridian.TELESCOPE)


STAGES = {industry.MARKET: market, industry.FOUNDRY: foundry, rail.BOILER: boiler,
          rail.STORMRAIL: station, meridian.MERIDIAN: observatory}


def validate(world, points):
    projected = []
    for point in points:
        at = vec(point)
        node = NAV.project_navigation_point(world, at + unreal.Vector(0, 0, 45), EXTENT)
        if node is None or (node-at).length2d() > 55 or abs(node.z-at.z) > 60:
            raise RuntimeError(f"Invalid navigation at {point}: {node}")
        projected.append(node)
    for start, end in zip(projected, projected[1:]):
        path = NAV.find_navigation_path(world, start, end)
        if not path or path.is_partial() or not path.is_valid():
            raise RuntimeError(f"No Ironreach story route from {start} to {end}")


def commission():
    world = WORLDS.get_editor_world()
    current = world.get_path_name().split(".", 1)[0] if world else ""
    targets = (current,) if current in STAGES else STAGES
    for path in targets:
        world = world if path == current else world_for(path)
        yield from wait_for_navigation(world)
        points = STAGES[path]()
        yield
        if path == rail.BOILER:
            volume, = [actor for actor in ACTORS.get_all_level_actors()
                       if isinstance(actor, unreal.NavMeshBoundsVolume)]
            default, = [actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.PlayerStart)
                        and str(actor.get_editor_property("player_start_tag")) == "DefaultArrival"]
            if not NAV.configure_navigation_volume(volume, unreal.Vector(5260, 3100, 1340)):
                raise RuntimeError("Could not expand the Boiler Tunnels navigation volume.")
            yield from wait_for_navigation(world)
            tiles, projected = NAV.build_navigation_for_start(volume, default.get_actor_location())
            if not tiles or not projected:
                raise RuntimeError("Could not rebuild Recast for the inspection passage.")
        validate(world, points)
        if not LEVELS.save_current_level():
            raise RuntimeError(f"Could not save {path}")
        unreal.log(f"AB_IRONREACH_STORY_SAVED {path}")
        yield
    unreal.log("AB_IRONREACH_STORY_COMMISSION_OK")


if __name__ == "__main__":
    operation = commission()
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
