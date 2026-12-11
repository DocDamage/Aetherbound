"""Commission the wreck gate, drowned vestibule, and lantern sanctum."""

import os
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_expedition_party as expedition
import commission_ironreach_industry as industry
import commission_ironreach_story as story
import commission_tidebreak as coast
import commission_tidebreak_chapter as landing
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, tagged_start, travel_exit, wait_for_navigation, world_for

ROOT = "/Game/Aetherbound/World/Nerathis"
VESTIBULE = f"{ROOT}/DrownedVestibule/L_DrownedVestibule"
SANCTUM = f"{ROOT}/LanternSanctum/L_LanternSanctum"
ATLANTIS = landing.ATLANTIS
WRECK = landing.WRECK
OPEN = "nerathis.wreck-landing.gate-sluice"
REGISTER = "nerathis.vestibule.sluice-register"
BOSS = "nerathis.sanctum.abyssal-custodian"
LENS = "nerathis.sanctum.signal-lens"
WRECK_GATE = (2325, 325, -120)
VESTIBULE_RETURN = (-3280, 0, 0)
VESTIBULE_START = (-2860, 0, 0)
REGISTER_AT = (1520, 582, -125)
SANCTUM_GATE = (2690, 365, -125)
SANCTUM_RETURN = (-3200, 0, 0)
SANCTUM_START = (-2780, 0, 0)
BOSS_AT = (1015, 65, 0)
LENS_AT = (3020, 105, 0)
GOLEM = "/Game/StoneGolem"
TEUTHISAN = "/Game/ASCTeuthisan"
BATTLE_COURTS = {
    VESTIBULE: ("Portico Battle Court", (-170, 1320, -125), "nerathis.vestibule.portico"),
    SANCTUM: ("Lantern Pillar Court", (-770, 1160, 0), "nerathis.sanctum.pillar-walk"),
}


def stone():
    return industry.asset("/Game/Crownfall/Assets/AltarAssets/MI_Stone2")


def trim():
    return industry.asset("/Game/Crownfall/Assets/AltarAssets/MI_BrickStone")


def discovery(label, identifier, at, action, title, location, details, *, after=None, cleared=None, single_use=False):
    actor = place(unreal.ABDiscoveryMarker, label, coast.vec(at) + CAPSULE_OFFSET, unreal.Rotator())
    actor.set_editor_property("discovery_id", identifier)
    actor.set_editor_property("interaction_label", unreal.Text(action))
    actor.set_editor_property("entry", story.entry(title, location, details))
    actor.set_editor_property("single_use", single_use)
    if after:
        actor.set_editor_property("required_discovery", after)
    if cleared:
        actor.set_editor_property("required_clear", cleared)
    return actor


def route_exit(label, identifier, name, destination, arrival, at, *, after=None, locked=None):
    gate = travel_exit(label, identifier, name, destination, arrival, coast.vec(at))
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(72, 168, 112))
    if after:
        gate.set_editor_property("required_discovery", after)
        gate.set_editor_property("locked_message", unreal.Text(locked))
    return gate


def arrival(label, tag, point, yaw=0):
    return tagged_start(label, tag, coast.vec(point) + CAPSULE_OFFSET, yaw)


def dock_gate():
    actors = {actor.get_actor_label(): actor for actor in ACTORS.get_all_level_actors()}
    slab = actors["Sealed Drowned Gate"]
    blocker = actors["Sealed Drowned Gate Collision"]
    coast.NAV.set_component_navigation(blocker.static_mesh_component, False)
    hinge = industry.prop("Drowned Gate Raised Stone", f"{ATLANTIS}/SM_Wall_00",
                          (2410, 325, 235), (136, 644, 370), 90)
    for y in (5, 645):
        industry.box(f"Drowned Gate Lift Rail {y}", (2410, y, 155), (194, 69, 550), trim())
    industry.box("Drowned Gate Lift Lintel", (2410, 325, 444), (208, 704, 64), trim(), collision=False)
    state = place(story.native("ABDiscoveryPresentation"), "Drowned Gate State", coast.vec(WRECK_GATE), unreal.Rotator())
    state.set_editor_property("discovery_id", OPEN)
    state.set_editor_property("before_discovery", [slab])
    state.set_editor_property("after_discovery", [hinge])
    state.set_editor_property("collision_before_discovery", [blocker])
    inscription = actors["The Nerathis Gate Inscription"]
    inscription.set_editor_property("entry", story.entry("The submerged gate", "Nerathis",
        "The seal has five rings. Their markings give the order for releasing the brass sluice beside the arch. "
        "The passage beyond was built to keep the sea outside its upper walkways."))
    at = (2225, 110, -120)
    industry.box("Wreck Gate Sluice Stand", (2258, 42, -64), (99, 74, 112), trim(), collision=False)
    industry.prop("Wreck Gate Sluice Wheel", f"{coast.TOWN}/Meshes/Props/SM_CartWheel_01",
                  (2255, 55, -39), (88, 25, 100))
    discovery("Wreck Gate Sluice", OPEN, at, "Release the gate sluice", "The gate is open", "Wreck Landing",
              "Water drains from the stone gate. The lifted slab exposes the stair into the Drowned Vestibule.",
              after=landing.RUINS, single_use=True)
    route_exit("Enter the Drowned Vestibule", "wreck-landing.to-vestibule", "Drowned Vestibule",
               VESTIBULE, "DrownedVestibule.FromLanding", WRECK_GATE, after=OPEN,
               locked="Read the gate inscription and release the brass sluice beside the arch.")
    arrival("Return from the Drowned Vestibule", "WreckLanding.FromVestibule", (2065, 325, -120), 180)


def ruin_lights(name, bounds):
    surface = industry.asset(f"{coast.DOCKS}/Materials/instances/MI_Water")
    water = place(unreal.StaticMeshActor, f"{name} Floodwater", unreal.Vector(0, 0, -202), unreal.Rotator())
    component = water.static_mesh_component
    component.set_static_mesh(industry.asset("/Engine/BasicShapes/Plane"))
    component.set_material(0, surface)
    component.set_collision_profile_name("NoCollision")
    component.set_editor_property("cast_shadow", False)
    water.set_actor_scale3d(unreal.Vector(160, 120, 1))

    sun = place(unreal.DirectionalLight, f"{name} Filtered Light", unreal.Vector(0, 0, 1200),
                unreal.Rotator(pitch=-58, yaw=24))
    component = sun.get_editor_property("light_component")
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    component.set_editor_property("intensity", 1.75)
    component.set_editor_property("forward_shading_priority", 20)
    component.set_editor_property("light_color", unreal.Color(137, 221, 250, 255))
    caustic = industry.asset(f"/Game/Atlantis_Ruins/Materials/M_Caustic")
    if caustic.get_editor_property("material_domain") == unreal.MaterialDomain.MD_LIGHT_FUNCTION:
        component.set_light_function_material(industry.asset("/Game/Atlantis_Ruins/Material_Instances/MI_Caustic"))
    fog = place(unreal.ExponentialHeightFog, f"{name} Water Haze", unreal.Vector(0, 0, -220), unreal.Rotator())
    component = fog.get_editor_property("component")
    component.set_editor_property("fog_density", 0.022)
    component.set_editor_property("start_distance", 680.0)
    component.set_editor_property("fog_max_opacity", 0.48)
    component.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.045, 0.19, 0.25, 1))
    grade = place(unreal.PostProcessVolume, f"{name} Submerged Color", unreal.Vector(), unreal.Rotator())
    grade.set_editor_property("unbound", True)
    grade.set_editor_property("priority", 50.0)
    settings = grade.get_editor_property("settings")
    settings.set_editor_property("override_color_gain", True)
    settings.set_editor_property("color_gain", unreal.Vector4(.65, .96, 1.24, 1))
    settings.set_editor_property("override_auto_exposure_bias", True)
    settings.set_editor_property("auto_exposure_bias", -.32)
    grade.set_editor_property("settings", settings)
    industry.camera(name, "Ruins Field", (0, 0, 55), bounds, 1, 38, -49, 1210)


def columns(label, x, y, z, *, passage=False):
    for side in (-1, 1):
        at = y + side * (260 if passage else 426)
        industry.prop(f"{label} Column {side}", f"{ATLANTIS}/SM_Column_{'00' if side < 0 else '01'}",
                      (x, at, z), (122, 133, 360), 90)
        industry.box(f"{label} Column Foot {side}", (x, at, z + 34), (101, 111, 68), trim(), visible=False)
    if passage:
        industry.prop(f"{label} Lintel", f"{ATLANTIS}/SM_Arch_00",
                      (x, y, z + 289), (160, 680, 166), 90)


def reef(label, x, y, h, index):
    industry.prop(label, f"{ATLANTIS}/SM_Rocks_Large_0{(2, 6, 7)[index % 3]}",
                  (x, y, -390), (1180 + index * 31, 870, h), (index % 4) * 90)
    industry.prop(f"{label} Kelp", f"{ATLANTIS}/SM_Seaweed_0{(0, 3)[index % 2]}",
                  (x + 285, y * .91, -215), (211, 125, 250))


def lit_stage(label, stage, approach):
    landing.arena(label, stage, approach, stone())
    x, y, z = stage
    for side in (-1, 1):
        industry.prop(f"{label} Coral {side}", f"{WRECK}/Corals/SM_coral_0{2 if side < 0 else 5}",
                      (x + 500 * side, y + 634, z - 155), (216, 151, 190))
        industry.prop(f"{label} Ruined Pier {side}", f"{ATLANTIS}/SM_Column_Upperpart_{'00' if side < 0 else '01'}",
                      (x + 377 * side, y + 732, z - 220), (152, 142, 350), 90)
    industry.light(f"{label} Rear Light", (x - 160, y + 340, z + 365), 24, 700)


def frame_battle_court(label, stage, group):
    x, y, z = stage
    light = industry.light(f"{label} Enemy Fill", (x + 286, y - 350, z + 330), 36, 720)
    light.get_editor_property("light_component").set_editor_property("light_color", unreal.Color(197, 226, 242, 255))
    eye = unreal.Vector(x - 10, y - 1060, z + 645)
    target = unreal.Vector(x + 34, y + 70, z + 38)
    rotation = unreal.MathLibrary.find_look_at_rotation(eye, target)
    encounters = [actor for actor in ACTORS.get_all_level_actors()
                  if isinstance(actor, unreal.ABPartyBattleEncounter) and
                  str(actor.get_editor_property("random_group")) == group]
    if not encounters:
        raise RuntimeError(f"Could not find the ambushes for {label}")
    for encounter in encounters:
        camera = encounter.get_editor_property("battle_camera")
        camera.set_world_location_and_rotation(eye, rotation, False, True)
        camera.set_field_of_view(53.0)
    unreal.log(f"AB_NERATHIS_BATTLE_COURT {label} {len(encounters)} encounters")


def update_battle_courts():
    for package, court in BATTLE_COURTS.items():
        world_for(package)
        yield
        frame_battle_court(*court)
        if not LEVELS.save_current_level():
            raise RuntimeError(f"Could not save {package}")
        yield


def native_foe(encounter, label, stage, mesh_path, height, yaw, clips):
    mesh = industry.asset(mesh_path)
    for field, path in clips.items():
        take = industry.asset(path)
        if not isinstance(take, unreal.AnimSequence) or take.get_editor_property("skeleton") != mesh.get_editor_property("skeleton"):
            raise RuntimeError(f"The {field} take {path} does not use the skeleton for {mesh_path}")
        encounter.set_editor_property(field, take)
    x, y, z = stage
    enemy_at = coast.vec((x + 247, y + 73, z))
    enemy = place(unreal.SkeletalMeshActor, f"{label} Enemy", enemy_at, unreal.Rotator(yaw=yaw))
    component = enemy.get_component_by_class(unreal.SkeletalMeshComponent)
    component.set_skeletal_mesh_asset(mesh)
    component.set_collision_profile_name("NoCollision")
    pose = mesh.get_imported_bounds()
    scale = height / (2 * pose.box_extent.z)
    enemy.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    enemy.set_actor_location(enemy_at - unreal.Vector(0, 0, scale * (pose.origin.z - pose.box_extent.z)), False, True)
    enemy.set_actor_hidden_in_game(encounter.get_editor_property("random_encounter"))
    encounter.set_editor_property("enemy_visual", enemy)
    origin = encounter.get_actor_location()
    marks = ((-361, -94), (-313, 158), (-124, 190), (-172, -143), (-27, 6))
    if not encounter.configure_party_stage([coast.vec((x + dx, y + dy, z)) - origin for dx, dy in marks],
                                           enemy_at - origin):
        raise RuntimeError(f"Could not stage {label}")
    camera = encounter.get_editor_property("battle_camera")
    at = coast.vec((x - 14, y - 985, z + 616))
    focal = coast.vec((x + 35, y + 36, z + 85))
    camera.set_relative_location_and_rotation(at - origin, unreal.MathLibrary.find_look_at_rotation(at, focal), False, True)
    camera.set_field_of_view(53.0)


def native_random(label, identifier, group, center, extent, stage, health, power, gold):
    encounter = place(story.native("ABPartyBattleEncounter"), label, coast.vec(center), unreal.Rotator())
    for key, value in {
        "encounter_id": identifier, "random_group": group, "random_encounter": True, "use_battle_camera": True,
        "enemy_name": unreal.Text(label), "enemy_health": health, "enemy_power": power, "gold_reward": gold,
        "focused_attack_name": unreal.Text("Coral fist"), "party_attack_name": unreal.Text("Stonewash"),
        "minimum_travel": 620.0, "maximum_travel": 970.0,
    }.items():
        encounter.set_editor_property(key, value)
    encounter.get_editor_property("bounds").set_box_extent(coast.vec(extent))
    paths = {f"enemy_{key}": f"{GOLEM}/Animations/AS_StoneGolem_{take}"
             for key, take in (("idle", "idle1"), ("attack", "attack1"), ("hit", "gethit1"))}
    native_foe(encounter, label, stage, f"{GOLEM}/Mesh/SKM_StoneGolem", 239, 90, paths)


def ambush(label, identifier, group, center, extent, stage, model, height, attacks, health, power, gold):
    encounter = expedition.random_zone(label, identifier, center, extent, stage, model, height,
                                       label, attacks, health, power, gold, 620, 970)
    encounter.set_editor_property("random_group", group)


def vestibule():
    name = "Drowned Vestibule"
    ruin_lights(name, (3980, 2360, 1200))
    floor = stone()
    for label, point, size in (
        ("Sea Door Landing", (-2820, 0, 0), (1320, 910)),
        ("Flooded Portico", (-195, 0, -125), (2280, 1120)),
        ("Counterweight Gallery", (1720, 365, -125), (1500, 950)),
        ("Inner Sluice Door Landing", (2535, 365, -125), (690, 700)),
    ):
        coast.deck(label, point, size, floor, guard=False)
    coast.link("Sea Door Descent", (-2230, 0, 0), (-1260, 0, -125), 635, floor)
    coast.link("Portico to the Counterweights", (740, 0, -125), (1530, 365, -125), 635, floor)
    columns("Sea Door", -3280, 0, 0, passage=True)
    columns("Portico Restored", -1030, 0, -125)
    columns("Portico Far Side", 705, 0, -125)
    columns("Inner Sluice", 2700, 365, -125, passage=True)
    for index, (x, y, h) in enumerate(((-3430, -880, 620), (-2030, 1100, 1000), (-730, -1000, 570),
                                      (370, -970, 530), (1320, 1190, 850), (2910, 1390, 930))):
        reef(f"Portico Reef {index}", x, y, h, index)
    for index, (x, y, z) in enumerate(((-2770, 0, 290), (-1090, -270, 246), (390, 230, 258),
                                      (1560, 489, 248), (2550, 250, 218))):
        industry.light(f"Vestibule Walk Lamp {index}", (x, y, z), 30, 810)

    court, stage, group = BATTLE_COURTS[VESTIBULE]
    center, extent = (-295, 0, -35), (870, 465, 128)
    lit_stage(court, stage, (-220, 385, -125))
    ambush("Silt marauder", f"{group}.marauder", group, center, extent, stage, "Cogpilgrim", 195,
           ("Silt jab", "Sluice wake"), 76, 11, 39)
    ambush("Reef lurker", f"{group}.lurker", group, center, extent, stage, "RoadTroll", 220,
           ("Reef strike", "Backwash"), 83, 12, 44)
    frame_battle_court(court, stage, group)

    industry.box("Counterweight Register Table", (1530, 697, -80), (183, 80, 90), trim(), collision=False)
    discovery("Read the Inner Sluice Register", REGISTER, REGISTER_AT, "Read the sluice register",
              "The lantern keepers' register", name,
              "The keepers opened the inner door when the offshore beacon flashed. The prism in the Lantern Sanctum "
              "was built to answer a signal beyond the sea floor. The last keeper assigned a custodian to guard it.")
    route_exit("Climb back to the wreck gate", "vestibule.to-wreck-landing", "Nerathis Wreck Landing",
               landing.LANDING, "WreckLanding.FromVestibule", VESTIBULE_RETURN)
    route_exit("Pass the inner sluice", "vestibule.to-sanctum", "Lantern Sanctum", SANCTUM,
               "LanternSanctum.FromVestibule", SANCTUM_GATE, after=REGISTER,
               locked="The sluice sequence is recorded in the counterweight gallery.")
    arrival("Vestibule Default", "DefaultArrival", VESTIBULE_START)
    arrival("Arrival down the wreck stair", "DrownedVestibule.FromLanding", VESTIBULE_START)
    arrival("Arrival from the Lantern Sanctum", "DrownedVestibule.FromSanctum", (2260, 365, -125), 180)


def sanctum():
    name = "Lantern Sanctum"
    ruin_lights(name, (4420, 2030, 1200))
    floor = stone()
    for label, point, size in (
        ("Inner Sluice Landing", (-2725, 0, 0), (1410, 875)),
        ("Sanctum Pillar Walk", (-865, 0, 0), (2510, 900)),
        ("Custodian's Court", (1490, 65, 0), (2080, 1330)),
        ("Lantern Processional Bridge", (2625, 105, 0), (940, 586)),
        ("Lens Dais", (3040, 105, 0), (790, 850)),
    ):
        coast.deck(label, point, size, floor, guard=False)
    coast.link("Pillar Walk to Custodian's Court", (195, 0, 0), (740, 65, 0), 640, floor)
    columns("Sanctum Outer Sluice", -3200, 0, 0, passage=True)
    columns("Sanctum Pillar Pair", -1810, 0, 0)
    columns("Custodian's Arch", 905, 65, 0, passage=True)
    columns("Lens Vestibule Arch", 2815, 105, 0, passage=True)
    for index, (x, y, h) in enumerate(((-3050, -960, 700), (-1970, 950, 880), (-720, -945, 405),
                                      (720, -1155, 505), (1650, 1300, 1010), (2930, 955, 840))):
        reef(f"Sanctum Reef {index}", x, y, h, index)
    for index, (x, y) in enumerate(((-2620, -270), (-1430, 225), (325, 256), (1100, -295),
                                  (1690, -255), (2830, -111), (3170, 325))):
        industry.light(f"Sanctum Lamp {index}", (x, y, 370), 32, 755)
    for index, x in enumerate((715, 1460, 2120)):
        industry.prop(f"Keeper Statue {index}", f"{ATLANTIS}/SM_Statue_0{index % 2}",
                      (x, 620, 0), (178, 176, 303), 180)

    court, stage, group = BATTLE_COURTS[SANCTUM]
    center, extent = (-1480, 0, 94), (865, 410, 125)
    lit_stage(court, stage, (-860, 342, 0))
    native_random("Coral golem", f"{group}.coral-golem", group, center, extent, stage, 101, 13, 48)
    ambush("Sunken automaton", f"{group}.automaton", group, center, extent, stage, "ForgeGuardian", 225,
           ("Pressure jab", "Sluice burst"), 106, 13, 53)
    frame_battle_court(court, stage, group)

    chest = industry.box("Custodian's Sluice Gate", (2570, 105, 137), (112, 580, 274), trim())
    coast.NAV.set_component_navigation(chest.static_mesh_component, False)
    boss = place(story.native("ABPartyBattleEncounter"), "Abyssal Custodian Challenge",
                 coast.vec(BOSS_AT) + CAPSULE_OFFSET, unreal.Rotator())
    boss.get_editor_property("bounds").set_box_extent(unreal.Vector(114, 185, 112))
    for key, value in {
        "encounter_id": BOSS, "enemy_name": unreal.Text("Abyssal Custodian"), "enemy_health": 166,
        "enemy_power": 14, "gold_reward": 135, "use_battle_camera": True, "use_surge_cycle": True,
        "focused_attack_name": unreal.Text("Tentacle lash"), "party_attack_name": unreal.Text("Pressure break"),
        "defeat_exit_text": unreal.Text("Regroup at the custodian's arch"), "completion_gate": chest,
    }.items():
        boss.set_editor_property(key, value)
    native_foe(boss, "Abyssal Custodian", (1550, 65, 0),
               f"{TEUTHISAN}/Characters/Teuthisan/Rig/SKM_Teuthisan_rig_v001", 300, 90,
               {f"enemy_{key}": f"{TEUTHISAN}/anim/{take}"
                for key, take in (("idle", "idle"), ("run", "crawl"), ("attack", "stand"))})

    industry.box("Signal Lens Pedestal", (3190, 105, 57), (114, 114, 114), trim())
    industry.prop("Sanctum Signal Lens", "/Game/Fantasy_Crystal_Cave/Meshes/Crystals/SM_crystal_01",
                  (3190, 105, 107), (102, 102, 148))
    industry.light("Signal Lens Lamp", (3177, 105, 196), 42, 646)
    discovery("Recover the Lantern Lens", LENS, LENS_AT, "Examine the signal lens",
              "The lantern below", name,
              "The recovered lens bears the five-generation seal. The beacon at the wreck was a reflection of "
              "its signal. Beneath the prism, a second beam points farther down. Take the record back to the survey camp.",
              cleared=BOSS)
    route_exit("Return through the inner sluice", "sanctum.to-vestibule", "Drowned Vestibule",
               VESTIBULE, "DrownedVestibule.FromSanctum", SANCTUM_RETURN)
    arrival("Sanctum Default", "DefaultArrival", SANCTUM_START)
    arrival("Arrival from the Drowned Vestibule", "LanternSanctum.FromVestibule", SANCTUM_START)


def rebuild(world, label, center, bounds, routes):
    nav = coast.NAV
    volume = place(unreal.NavMeshBoundsVolume, label, coast.vec(center), unreal.Rotator())
    if not nav.configure_navigation_volume(volume, coast.vec(bounds)):
        raise RuntimeError(f"Could not configure {label}")
    yield from wait_for_navigation(world)
    tiles, projected = nav.build_navigation_for_start(volume, coast.vec(routes[0][0]) + CAPSULE_OFFSET)
    if not tiles or not projected:
        raise RuntimeError(f"Could not build {label}")
    yield from wait_for_navigation(world)
    for start, end in routes:
        distance = coast.route_length(world, start, end)
        reverse = coast.route_length(world, end, start)
        unreal.log(f"AB_NERATHIS_RECAST {label} {start} <-> {end} {distance:.2f}/{reverse:.2f} m")
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save {world.get_name()}")


def commission():
    for package in (VESTIBULE, SANCTUM):
        if not ASSETS.does_asset_exist(package) and (not LEVELS.new_level(package, False) or not LEVELS.save_current_level()):
            raise RuntimeError(f"Could not create {package}")
    for package, build, center, bounds, routes in (
        (VESTIBULE, vestibule, (-180, 235, 40), (7500, 4300, 1350),
         ((VESTIBULE_START, VESTIBULE_RETURN), (VESTIBULE_START, REGISTER_AT),
          (REGISTER_AT, SANCTUM_GATE), ((2260, 365, -125), VESTIBULE_RETURN))),
        (SANCTUM, sanctum, (0, 165, 110), (8050, 4230, 1450),
         ((SANCTUM_START, SANCTUM_RETURN), (SANCTUM_START, BOSS_AT), (BOSS_AT, LENS_AT))),
    ):
        world = world_for(package)
        yield from wait_for_navigation(world)
        world.get_world_settings().set_editor_property("default_game_mode", industry.asset(industry.GAME_MODE).generated_class())
        build()
        yield from rebuild(world, f"{world.get_name()} Navigation", center, bounds, routes)
    world = world_for(landing.LANDING)
    yield from wait_for_navigation(world)
    dock_gate()
    yield from rebuild(world, "Nerathis Navigation", (-50, 0, 70), (6200, 3100, 1100),
                       (((-2110, 0, 0), WRECK_GATE), ((2065, 325, -120), landing.RETURN),
                        (landing.RUINS_PROMPT, (2225, 110, -120))))
    unreal.log("AB_NERATHIS_RUINS_COMMISSION_OK")


if __name__ == "__main__":
    operation = update_battle_courts() if os.environ.get("AB_NERATHIS_BATTLE_COURTS_ONLY") == "1" else commission()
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
