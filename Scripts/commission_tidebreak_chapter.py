"""Stage the Driftmarket inquiry, coastal battles and first Nerathis crossing."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_expedition_party as expedition
import commission_ironreach_industry as industry
import commission_ironreach_story as story
import commission_tidebreak as coast
from regional_trailheads import (
    ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, tagged_start, travel_exit,
    wait_for_navigation, world_for,
)

_, MARKET, MARSH, COVE, CITADEL = coast.COAST
LANDING = "/Game/Aetherbound/World/Nerathis/WreckLanding/L_WreckLanding"
ATLANTIS = "/Game/Atlantis_Ruins/Meshes"
WRECK = "/Game/Underwater_shipwreck/Meshes"
BOAT = f"{coast.POWELL}/SM_Boat_NN_17a"
BRIEFING = "tidebreak.driftmarket.tidekeeper"
BEACON = "tidebreak.breakwater-citadel.signal"
SIGNALS = "tidebreak.breakwater-citadel.matched-signals"
BOSS = "tidebreak.breakwater-citadel.breakwater-warden"
PASSAGE = "tidebreak.breakwater-citadel.passage"
RUINS = "nerathis.wreck-landing.submerged-gate"
BOARD = (6650, -750, 0)
RETURN = (-2530, 0, 0)
MARKET_PROMPT = (1450, -1670, 0)
SIGNAL_PROMPT = (3990, 1500, 84)
MARKET_STATION = (898, -2210, 0)
MARKET_SHOP = (1980, -2110, 0)
BOSS_PROMPT = (4730, -750, 0)
PASSAGE_PROMPT = (6020, -740, 0)
RUINS_PROMPT = (1880, 325, -120)


def station(label, identifier, point, spawn):
    actor = place(story.native("ABWaystation"), label, coast.vec(point) + CAPSULE_OFFSET, unreal.Rotator())
    tag = f"Waystation.{identifier}"
    actor.set_editor_property("station_id", identifier)
    actor.set_editor_property("station_name", unreal.Text(label))
    actor.set_editor_property("arrival_tag", tag)
    tagged_start(f"{label} Checkpoint", tag, coast.vec(spawn) + CAPSULE_OFFSET, 0)


def market():
    wood = coast.timber()
    expedition.rig("Tidekeeper Sera", "Townsfolk", "Pell", (1438, -1530, 0), 90, 170, prop=True)
    industry.box("Sera's chart table", (1552, -1532, 40), (104, 79, 80), wood, collision=False)
    industry.lettering("Driftmarket Tidekeeper Sign", "Tidekeeper", (1450, -1575, 218), 270, 25)
    marks = ((-264, -95, 0), (-146, 23, 0), (0, -155, 0), (143, -133, 0), (268, 12, 0))
    story.dialogue("Driftmarket Tidekeeper Inquiry", MARKET_PROMPT, MARKET_PROMPT, marks, (-12, 140, 0),
        (15, -770, 473), (0, 15, 85), 51, BRIEFING, "Ask Tidekeeper Sera about the eclipse",
        story.entry("Two lights at high tide", "Driftmarket",
                    "Sera found two signal marks in the record of the last three-day eclipse. Follow the causeway "
                    "through Tideglass Marsh and Wreckwater Cove, then take the north walk inside Breakwater Citadel "
                    "to compare the marks with the Beacon Observatory log."),
        (("Tidekeeper Sera", "Three nights ago our tide bell rang twice on a single rise. Two lights answered."),
         (3, "The day the eclipse was sighted. Has that happened here before?"),
         ("Tidekeeper Sera", "Once in this book. Every planet lined up and the sun stayed dark for three days. "
          "One light stood offshore. The other came from somewhere beneath it."),
         (4, "Five generations ago. Someone in Breakwater watched the same sky our families waited for."),
         (0, "We'll cross the marsh and check the Beacon Observatory log before we put out to sea.")))

    station("Driftmarket Pilots' Rest", "driftmarket", MARKET_STATION, (878, -1910, 0))
    industry.lettering("Pilots' Rest Sign", "Pilots' Rest", (898, -2340, 165), 270, 26)
    industry.box("Pilots' Rest Bench", (895, -2345, 29), (214, 43, 58), wood, collision=False)
    industry.light("Pilots' Rest Lantern", (860, -2330, 222), 17, 360)
    expedition.rig("Driftmarket Outfitter", "Townsfolk", "Shopkeeper", (2000, -2250, 0), 270, 166, prop=True)
    industry.box("Driftmarket Outfitter Counter", (2000, -2196, 43), (236, 55, 86), wood)
    industry.lettering("Driftmarket Outfitter Sign", "Outfitter", (1990, -2190, 208), 270, 25)
    shop = place(story.native("ABPartyShop"), "Driftmarket Outfitter Shop",
                 coast.vec(MARKET_SHOP) + CAPSULE_OFFSET, unreal.Rotator())
    shop.get_editor_property("bounds").set_box_extent(unreal.Vector(82, 80, 105))
    for index, item in enumerate(("WorkLeather", "WayfarerSword", "RailMail")):
        mesh = industry.asset(f"{expedition.GEAR}/{item}/SM_{item}")
        display = expedition.stock_display(f"Driftmarket Stock {item}", mesh,
                                           (1910 + index * 83, -2195, 87), 67, 90)
        display.static_mesh_component.set_editor_property("disallow_nanite", True)


def coastal_sun(name):
    sun = next(actor for actor in ACTORS.get_all_level_actors()
               if actor.get_actor_label() == f"{name} Morning Sun")
    sun.get_editor_property("light_component").set_editor_property("forward_shading_priority", 10)


def arena(label, stage, approach, finish):
    x, y, z = stage
    coast.deck(label, stage, (1440, 1060), finish, guard=False)
    coast.link(f"{label} Approach", approach, stage, 598, finish)
    for offset in (-475, 475):
        industry.box(f"{label} Far Rail {offset}", (x + offset, y + 487, z + 43),
                     (426, 38, 86), finish)
    industry.light(f"{label} Field Light", (x - 55, y - 296, z + 461), 25, 745)


def ambush(stage, center, extent, group, profiles):
    for key, model, size, title, attacks, health, power, gold in profiles:
        encounter = expedition.random_zone(title, f"{group}.{key}", center, extent, stage, model, size,
                                           title, attacks, health, power, gold, 720, 1090)
        encounter.set_editor_property("random_group", group)


def marsh():
    stage = (1080, 2375, 54)
    arena("Heron Sluice Platform", stage, (18, 2210, 54), coast.timber())
    for index, x in enumerate((695, 1060, 1490)):
        industry.prop(f"Sluice Platform Shoregrass {index}", f"{coast.POWELL}/SM_Grass_Dry_Tall_01a",
                      (x, 2880, 54), (182, 82, 110))
    ambush(stage, (-1380, 693, 93), (945, 254, 130), "tidebreak.marsh", (
        ("lurker", "RoadTroll", 222, "Sluice lurker", ("Mud fist", "Reed sweep"), 71, 10, 29),
        ("pilgrim", "Cogpilgrim", 188, "Drowned pilgrim", ("Pole jab", "Silt wake"), 89, 12, 35),
    ))


def cove():
    stage = (-295, 1930, 145)
    arena("Wreckwater Foredeck", stage, (-1100, 1815, 145), coast.timber())
    industry.prop("Wreckwater Foredeck Splintered Hull", f"{WRECK}/Ship_modules/SM_middle_ship_04",
                  (-220, 2470, 3), (810, 282, 363))
    ambush(stage, (-1350, -676, 93), (1060, 318, 130), "tidebreak.cove", (
        ("hulker", "RoadTroll", 254, "Wreckwater hulker", ("Keel strike", "Wrecking sweep"), 92, 13, 38),
        ("construct", "ForgeGuardian", 234, "Salvage construct", ("Rivet strike", "Bilge sweep"), 111, 14, 43),
    ))


def dock(label, gate, shore, yaw):
    industry.prop(f"{label} Ferry", BOAT, (gate[0], gate[1] + 313, gate[2] - 99), (745, 257, 223))
    for index, x in enumerate((gate[0] - 239, gate[0] + 238), 1):
        industry.box(f"{label} Mooring Post {index}", (x, gate[1] + 134, gate[2] + 53),
                     (32, 32, 112), coast.timber(), collision=False)
        industry.light(f"{label} Dock Lamp {index}", (x, gate[1] + 132, gate[2] + 144), 21, 300)
    industry.lettering(f"{label} Sailing Board", shore, (gate[0], gate[1] + 138, gate[2] + 225), yaw, 25)


def citadel():
    wood, stone = coast.timber(), coast.stone()
    coast.deck("Warden's Bastion", (5090, -750, 0), (1620, 1300), stone, guard=False)
    coast.deck("Breakwater Pilots' Quay", (6280, -750, 0), (1510, 790), wood, guard=False)
    coast.link("Harbor Gangway", BOARD, (BOARD[0], BOARD[1] + 219, 0), 320, wood, rail_collision=False)
    for index, x in enumerate((4500, 4950, 5400, 5780), 1):
        industry.box(f"Bastion Sea Wall {index}", (x, -135, 100), (448, 95, 200), stone)
        industry.box(f"Bastion Coping {index}", (x, -135, 211), (422, 114, 32), stone)
    for x in (4460, 5840):
        for y in (-1015, -485):
            industry.box(f"Bastion Gate Column {x}/{y}", (x, y, 177), (135, 125, 355), stone)
        industry.box(f"Bastion Gate Lintel {x}", (x, -750, 342), (121, 547, 66), stone)
    industry.lettering("Warden's Bastion Sign", "Warden's Bastion", (4420, -750, 406), 180, 29)

    ledger = next(a for a in ACTORS.get_all_level_actors() if a.get_actor_label() == "Beacon Observatory Discovery")
    ledger.set_editor_property("entry", story.entry("Beacon Observatory log", "Breakwater Citadel",
        "Two answering lights rose on a single tide. One bore east from the wreck shoal, the other read below "
        "the waterline. The keeper left both bearings scratched into the chart table."))
    marks = ((-195, -172, 0), (29, -173, 0), (-143, 64, 0), (98, -83, 0), (253, -65, 0))
    comparison = story.dialogue("Read the Two Bearings", SIGNAL_PROMPT, SIGNAL_PROMPT, marks, (-31, 61, 0),
        (25, -660, 432), (13, -45, 101), 47, SIGNALS, "Compare the eclipse records",
        story.entry("The light below Nerathis", "Beacon Observatory",
            "The same two bearings appeared in both eclipse records. Follow the Warden's Bastion east to "
            "the pilots' quay. The Warden has seized the harbor pennant and is holding all boats."),
        ((2, "The wreck shoal matches Sera's outer bearing. Her second light is here, below the chart datum."),
         (1, "That's the old Nerathis gate. It's still in the tidekeeper's book."),
         (4, "It answered after five generations. We should see who, or what, lit it."),
         (0, "First we get a pilot past the Warden. The boats are behind the bastion.")), BRIEFING)
    comparison.set_editor_property("additional_required_discoveries", [BEACON])

    encounter = place(story.native("ABPartyBattleEncounter"), "Breakwater Warden Challenge",
                      coast.vec(BOSS_PROMPT) + CAPSULE_OFFSET, unreal.Rotator())
    for field, value in {
        "encounter_id": BOSS, "required_discovery": SIGNALS, "enemy_name": unreal.Text("Breakwater Warden"),
        "focused_attack_name": unreal.Text("Anchor blow"), "party_attack_name": unreal.Text("Harbor surge"),
        "locked_message": unreal.Text("Find the signal bearings at the Beacon Observatory."),
        "defeat_exit_text": unreal.Text("Regroup at the bastion approach"), "enemy_health": 148,
        "enemy_power": 14, "gold_reward": 90, "use_battle_camera": True, "use_surge_cycle": True,
    }.items():
        encounter.set_editor_property(field, value)
    encounter.get_editor_property("bounds").set_box_extent(unreal.Vector(112, 160, 116))
    expedition.encounter_stage(encounter, "Breakwater Warden", (5125, -753, 0), "ForgeGuardian", 288,
                               ("FoundryHammer", 108))
    industry.prop("Warden Harbor Pennant Stand", f"{coast.TOWN}/Meshes/Props/SM_Crate_A_01",
                  (6055, -480, 0), (94, 91, 106))
    passage = place(story.native("ABDiscoveryMarker"), "Pilots' Passage Ledger",
                    coast.vec(PASSAGE_PROMPT) + CAPSULE_OFFSET, unreal.Rotator())
    passage.set_editor_property("discovery_id", PASSAGE)
    passage.set_editor_property("required_clear", BOSS)
    passage.set_editor_property("interaction_label", unreal.Text("Claim passage from the pilot"))
    passage.set_editor_property("entry", story.entry("Pennant for Nerathis", "Pilots' Quay",
        "With the Warden gone, the pilot will sail to the wreck shoal in Nerathis and wait there for the return crossing."))
    expedition.rig("Nerathis Ferry Pilot", "Townsfolk", "Shopkeeper", (6070, -578, 0), 90, 167, prop=True)

    dock("Breakwater", BOARD, "Nerathis packet", 270)
    ferry = travel_exit("Board the Nerathis Packet", "breakwater-citadel.to-nerathis", "Nerathis Wreck Landing",
                       LANDING, "WreckLanding.FromBreakwater", coast.vec(BOARD))
    ferry.set_editor_property("required_discovery", PASSAGE)
    ferry.set_editor_property("locked_message", unreal.Text("Clear the Warden and claim passage from the pilot."))
    tagged_start("Return from Nerathis", "BreakwaterCitadel.FromNerathis",
                 coast.vec((6290, -750, 0)) + CAPSULE_OFFSET, 180)


def landing():
    name = "Nerathis Wreck Landing"
    stone, wood = coast.stone(), coast.timber()
    industry.daylight(name)
    coastal_sun(name)
    industry.camera(name, "Wreck Shelf", (0, 0, 72), (3850, 2150, 730), 1, 32, -43, 1260)
    water = place(unreal.StaticMeshActor, "Nerathis Water", unreal.Vector(0, 0, -184), unreal.Rotator())
    water.static_mesh_component.set_static_mesh(industry.asset("/Engine/BasicShapes/Plane"))
    water.static_mesh_component.set_material(0, industry.asset(f"{coast.DOCKS}/Materials/instances/MI_Water"))
    water.static_mesh_component.set_collision_profile_name("NoCollision")
    water.static_mesh_component.set_editor_property("cast_shadow", False)
    water.set_actor_scale3d(unreal.Vector(140, 150, 1))
    route = ((-2380, 0, 0), (-1400, 0, 0), (-390, -340, 0), (720, -45, -120), (1650, 325, -120), (2150, 325, -120))
    for index, at in enumerate(route):
        width = {2: 430, 3: 460}.get(index, 910)
        coast.deck(f"Wreck Shelf {index}", at, (width, 745), wood if index < 2 else stone, guard=False)
        if index:
            first, last = ((-250, -302, 0), (540, -92, -120)) if index == 3 else (route[index - 1], at)
            coast.link(f"Wreck Shore Walk {index}", first, last, 595, wood if index < 2 else stone)
    coast.link("Landing Gangway", RETURN, (RETURN[0], 218, 0), 332, wood, rail_collision=False)
    dock("Wreck Landing", RETURN, "Return packet", 270)
    for index, (x, y, width, height) in enumerate(
            ((-3150, -590, 970, 650), (-1400, 1140, 1150, 690), (-200, 1090, 1080, 630),
             (910, 1440, 1370, 770), (1970, 1180, 1610, 980), (2780, -220, 1250, 670),
             (1910, -1020, 1100, 434), (90, -1100, 700, 220))):
        industry.prop(f"Nerathis Reef Wall {index}", f"{ATLANTIS}/SM_Rocks_Large_0{(2, 6, 7)[index % 3]}",
                      (x, y, -390), (width, 1060, height), 90 * (index % 4))
    for index, (x, y, module, size) in enumerate((
        (-1500, 711, "SM_ship_module_front", (1170, 600, 397)),
        (-460, 660, "SM_middle_ship_02", (980, 570, 337)),
        (178, 700, "SM_middle_ship_04", (650, 507, 289)),
        (-735, 670, "SM_broken_mast", (870, 345, 397)),
        (-1050, 255, "SM_broken_planks_04", (240, 128, 121)),
    )):
        industry.prop(f"Survey Wreck {index}", f"{WRECK}/Ship_modules/{module}", (x, y, -146), size)
    for index, (x, y, z) in enumerate(((-1780, -345, -155), (-739, 38, -160), (-180, -883, -162),
                                      (583, -522, -160), (1100, 452, -143), (1850, -38, -142))):
        industry.prop(f"Nerathis Coral Patch {index}", f"{WRECK}/Corals/SM_coral_0{1 + index}",
                      (x, y, z), (135 + index * 11, 120, 98 + index * 11))
    for index, x in enumerate((1470, 2005, 2335)):
        for side in (-1, 1):
            y = 325 + side * 259
            industry.prop(f"Drowned Gate Pier {index}/{side}", f"{ATLANTIS}/SM_Column_0{index}",
                          (x, y, -120), (134, 119, 341), 90)
            industry.box(f"Drowned Gate Pier Collision {index}/{side}", (x, y, 52), (90, 92, 344),
                         stone, visible=False)
    industry.prop("Drowned Gate Arch", f"{ATLANTIS}/SM_Arch_00", (2160, 325, 177), (175, 680, 170), 90)
    industry.prop("Sealed Drowned Gate", f"{ATLANTIS}/SM_Wall_00", (2410, 325, -120), (136, 644, 370), 90)
    industry.box("Sealed Drowned Gate Collision", (2410, 325, 64), (123, 580, 366), stone, visible=False)
    industry.light("Gate Bearing Light", (2160, 325, 124), 22, 487)
    industry.discovery("The Nerathis Gate Inscription", RUINS, RUINS_PROMPT, "The submerged gate", "Nerathis",
        "The wreck carried the same five-ring seal as the chart at Breakwater. A thin light shows through the "
        "gate's central seam. The inner passage is flooded, and the outer gate is still sealed.")
    industry.discovery("Wreck Survey Marker", "nerathis.wreck-landing.survey", (-390, -340, 0),
        "The fifth survey vessel", "Wreck Landing",
        "One of the vessel's frames bears a tide office mark from the last eclipse. It was sent to chart the light.")
    station("Nerathis Survey Camp", "nerathis", (-1430, -210, 0), (-1210, 5, 0))
    industry.box("Survey Camp Supply Bench", (-1460, -307, 35), (172, 56, 69), wood, collision=False)
    industry.lettering("Survey Camp Sign", "Survey camp", (-1440, -278, 159), 270, 22)
    travel_exit("Board the Breakwater Packet", "wreck-landing.to-breakwater", "Breakwater Citadel",
                CITADEL.package, "BreakwaterCitadel.FromNerathis", coast.vec(RETURN))
    tagged_start("Arrival from Breakwater", "WreckLanding.FromBreakwater",
                 coast.vec((-2110, 0, 0)) + CAPSULE_OFFSET, 0)
    tagged_start("Wreck Landing Default", "DefaultArrival", coast.vec((-2110, -125, 0)) + CAPSULE_OFFSET, 0)


def verify_routes(world, name, routes, *, rebuild=False):
    if rebuild:
        reaches = {"Breakwater": ((200, -150, 125), (14300, 7040, 1310)),
                   "Nerathis": ((-50, 0, 70), (6200, 3100, 1100))}
        center, bounds = reaches[name]
        label = "Breakwater Citadel Navigation" if name == "Breakwater" else "Nerathis Navigation"
        volume = place(unreal.NavMeshBoundsVolume, label, coast.vec(center), unreal.Rotator())
        if not coast.NAV.configure_navigation_volume(volume, coast.vec(bounds)):
            raise RuntimeError(f"Could not size {name} navigation volume")
        yield from wait_for_navigation(world)
        tiles, projected = coast.NAV.build_navigation_for_start(volume, coast.vec(routes[0][0]) + CAPSULE_OFFSET)
        if not tiles or not projected:
            raise RuntimeError(f"Could not build {name} Recast")
    yield from wait_for_navigation(world)
    for start, finish in routes:
        unreal.log(f"AB_TIDEBREAK_CHAPTER_RECAST {name} {start} -> {finish} {coast.route_length(world, start, finish)} m")
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save {name}")


def commission():
    if not ASSETS.does_asset_exist(LANDING):
        if not LEVELS.new_level(LANDING, False) or not LEVELS.save_current_level():
            raise RuntimeError("Could not create the Nerathis landing")
    world = world_for(LANDING)
    world.get_world_settings().set_editor_property("default_game_mode", industry.asset(industry.GAME_MODE).generated_class())
    landing()
    yield from verify_routes(world, "Nerathis", (
        ((-2110, 0, 0), RUINS_PROMPT), (RUINS_PROMPT, RETURN), ((-1210, 5, 0), (-1430, -210, 0))), rebuild=True)
    for area, build in ((MARKET, market), (MARSH, marsh), (COVE, cove)):
        world = world_for(area.package)
        yield from wait_for_navigation(world)
        build()
        coastal_sun(area.name)
        routes = {
            MARKET.key: ((area.spine[4], MARKET_PROMPT), (MARKET_PROMPT, MARKET_STATION), (MARKET_STATION, MARKET_SHOP)),
            MARSH.key: ((area.spine[2], area.spine[3]), (area.branches[1].at, (1080, 2375, 54))),
            COVE.key: ((area.spine[2], area.spine[3]), (area.branches[0].at, (-295, 1930, 145))),
        }
        yield from verify_routes(world, area.name, routes[area.key])
    world = world_for(CITADEL.package)
    yield from wait_for_navigation(world)
    citadel()
    coastal_sun(CITADEL.name)
    yield from verify_routes(world, "Breakwater", (
        ((3840, -750, 0), SIGNAL_PROMPT), (SIGNAL_PROMPT, BOSS_PROMPT), (BOSS_PROMPT, PASSAGE_PROMPT),
        (PASSAGE_PROMPT, BOARD), ((6290, -750, 0), BOSS_PROMPT)), rebuild=True)
    unreal.log("AB_TIDEBREAK_CHAPTER_COMMISSION_OK")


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
