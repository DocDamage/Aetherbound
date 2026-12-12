"""Commission the second half of Aetherbound's campaign."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_expedition_party as expedition
import commission_ironreach_industry as industry
import commission_ironreach_story as story
import commission_nerathis_ruins as ruins
import commission_tidebreak as coast
import commission_tidebreak_chapter as chapter
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, wait_for_navigation, world_for


WORLD = "/Game/Aetherbound/World"
FROSTHEIM = f"{WORLD}/Frostheim/GlacierVault/L_GlacierVault"
SKYREACH = f"{WORLD}/Skyreach/Cloudhaven/L_Cloudhaven"
SOLKARIS = f"{WORLD}/Solkaris/ResonanceWorks/L_ResonanceWorks"
KENZORA = f"{WORLD}/Kenzora/BellRoad/L_BellRoad"
ASHLANDS = f"{WORLD}/Ashlands/EclipseCrucible/L_EclipseCrucible"
PACKAGES = (SKYREACH, SOLKARIS, KENZORA, ASHLANDS)

FIRST_OATH = "frostheim.glacier-vault.first-oath"
WINDWARD_OATH = "skyreach.windward-oath"
LEDGER = "solkaris.resonance-ledger"
FIVE_VOWS = "kenzora.five-vows"
HEART = "ashlands.eclipse-crucible.calamity-heart"
HEART_STILLED = "ashlands.eclipse-crucible.heart-stilled"
ENDING = "ashlands.calamity-resolved"
FORGE_ACCOUNT = "solkaris.resonance-works.switchboard"
BELLKEEPER_ACCOUNT = "kenzora.bell-road.bellkeeper"
SKY_WARDEN = "skyreach.cloudhaven.storm-warden"
ENGINE = "solkaris.resonance-works.resonance-engine"
OATHKEEPER = "kenzora.bell-road.oathkeeper"
AUTHORED = "ABCampaignFinale"

SKY_CITY = "/Game/City_of_height/Meshes"
GOD_CITY = "/Game/God_city/Meshes"
JAPAN = "/Game/FeudalJapan_Meshingun/Environment/Mesh"
DRAGON = "/Game/DragonCave/Meshes"
DRAGON_MAT = "/Game/DragonCave/Materials"
CRYSTAL = "/Game/Fantasy_Crystal_Cave/Meshes/Crystals/SM_crystal_01"

FORMATIONS = {
    SKY_WARDEN: (
        ("Stormbound sentry", "ForgeGuardian", 169, 29, 5, "Conducting jab"),
        ("Lightning watch", "Cogpilgrim", 172, 25, 5, "Arc strike"),
    ),
    ENGINE: (("Resonant coil", "Cogpilgrim", 161, 34, 6, "Feedback pulse"),),
    OATHKEEPER: (
        ("Echo of the first vow", "ForgeGuardian", 173, 33, 6, "Bell sweep"),
        ("Echo of the fifth vow", "ForgeGuardian", 173, 31, 6, "Hilt thrust"),
    ),
    HEART: (
        ("Eastern eclipse anchor", "ForgeGuardian", 187, 37, 7, "Cinder lash"),
        ("Western eclipse anchor", "ForgeGuardian", 187, 37, 7, "Ash hammer"),
    ),
}


def deck(name, at, size, finish):
    coast.deck(name, at, size, finish, guard=False)


def bridge(name, start, end, width, floor, rail, *, level_landings=False, guard_height=66):
    start_pos, end_pos = coast.vec(start), coast.vec(end)
    length = (end_pos - start_pos).length()
    rotation = unreal.MathLibrary.find_look_at_rotation(start_pos, end_pos)
    right = unreal.MathLibrary.get_right_vector(rotation)
    midpoint = (start_pos + end_pos) * 0.5
    if level_landings:
        # An uphill extension projects above the deck and catches the explorer returning downhill.
        # Keep the slope between the decks and carry the full width to each deck on a flat landing.
        coast.ramp_with_landings(name, start, end, width, floor)
    else:
        coast.link(name, start, end, width, floor)
    for side in (-1, 1):
        guard_z = guard_height / 2 - (7 if guard_height > 66 else 0)
        edge = midpoint + right * side * (width / 2 - 22) + unreal.Vector(0, 0, guard_z)
        guard = industry.box(f"{name} Parapet {side}", (edge.x, edge.y, edge.z), (length, 36, guard_height), rail)
        guard.set_actor_rotation(rotation, True)


def portal(label, identifier, destination_name, destination, tag, at, mesh, finish, *, after=None, locked=None, yaw=0):
    x, y, z = at
    for side in (-1, 1):
        industry.prop(f"{label} Upright {side}", mesh, (x, y + side * 193, z), (91, 106, 346), yaw)
    industry.box(f"{label} Lintel", (x, y, z + 336), (94, 489, 66), finish, collision=False)
    industry.box(f"{label} Threshold", (x, y, z + 2), (186, 447, 4), finish, collision=False)
    heading = -1 if after else 1
    industry.lettering(f"{label} Sign", destination_name, (x + heading * 50, y, z + 329),
                       180 if heading < 0 else 0, 23)
    return ruins.route_exit(label, identifier, destination_name, destination, tag, at, after=after, locked=locked)


def route_entries(name, start, next_arrival, previous_tag, next_tag):
    ruins.arrival(f"{name} Default", "DefaultArrival", start)
    ruins.arrival(f"{name} Arrival from Previous Region", previous_tag, start)
    if next_tag:
        ruins.arrival(f"{name} Arrival from Next Region", next_tag, next_arrival, 180)


def chapter_checkpoint(name, identifier, spot, spawn):
    chapter.station(name, identifier, spot, spawn)
    x, y, z = spot
    industry.prop(f"{name} Beacon", f"{DRAGON}/SM_StoneworksLantern01", (x, y + 62, z), (57, 57, 125))
    industry.light(f"{name} Lamp", (x, y + 62, z + 142), 30, 460)


def conversation(label, point, guest, title, location, identifier, journal, lines, *, required):
    x, y, z = point
    if guest:
        name, model = guest
        expedition.rig(name, "Townsfolk", model, (x + 198, y + 117, z), 180, 173, prop=True)
    marks = tuple((x + dx, y + dy, z) for dx, dy in ((-288, -23), (-201, 124), (-89, 85), (72, 101), (91, -61)))
    return story.dialogue(label, point, point, marks, (x + 170, y + 72, z), (x - 15, y - 670, z + 386),
                          (x - 9, y + 21, z + 113), 54.0, identifier, title,
                          story.entry(label, location, journal), lines, required=required)


def stage_formation(actor, stage, members):
    x, y, z = stage
    profiles = []
    for index, (name, model, height, health, power, attack) in enumerate(members):
        dx, dy = ((378, -128), (420, 242))[index]
        visual = expedition.rig(f"{actor.get_actor_label()} {name}", "Enemies", model,
                                (x + dx, y + dy, z), 90, height)
        visual.set_actor_hidden_in_game(actor.get_editor_property("random_encounter"))
        profile = unreal.ABPartyEnemy()
        for key, value in (("name", unreal.Text(name)), ("focused_attack_name", unreal.Text(attack)),
                           ("health", health), ("power", power), ("visual", visual)):
            profile.set_editor_property(key, value)
        for field in ("idle", "attack", "hit", "run"):
            path = f"{expedition.CHARACTERS}/Enemies/{model}/A_{model}_{field.capitalize()}"
            if ASSETS.does_asset_exist(path):
                profile.set_editor_property(field, industry.asset(path))
        profiles.append(profile)
    actor.set_editor_property("additional_enemies", profiles)
    actor.set_editor_property("enable_techniques", True)
    origin = actor.get_actor_location()
    at, focus = coast.vec((x + 75, y - 1080, z + 650)), coast.vec((x + 75, y + 40, z + 87))
    camera = actor.get_editor_property("battle_camera")
    camera.set_relative_location_and_rotation(at - origin, unreal.MathLibrary.find_look_at_rotation(at, focus), False, True)
    camera.set_field_of_view(56)


def battle(label, identifier, trigger, stage, gate_at, width, trim, model, height, health, power, gold, attacks, *, required):
    x, y, z = gate_at
    gate = industry.box(f"{label} Sealed Grille", (x, y, z + 116), (60, width, 232), trim)
    coast.NAV.set_component_navigation(gate.static_mesh_component, False)
    actor = place(story.native("ABPartyBattleEncounter"), label, coast.vec(trigger) + CAPSULE_OFFSET, unreal.Rotator())
    actor.get_editor_property("bounds").set_box_extent(unreal.Vector(108, 200, 110))
    for key, value in {
        "encounter_id": identifier, "enemy_name": unreal.Text(label), "enemy_health": health,
        "enemy_power": power, "gold_reward": gold, "use_battle_camera": True, "use_surge_cycle": True,
        "focused_attack_name": unreal.Text(attacks[0]), "party_attack_name": unreal.Text(attacks[1]),
        "defeat_exit_text": unreal.Text("Regroup at the passage"), "completion_gate": gate,
        "required_discovery": required,
    }.items():
        actor.set_editor_property(key, value)
    if model == "StoneGolem":
        clips = {f"enemy_{key}": f"{ruins.GOLEM}/Animations/AS_StoneGolem_{take}"
                 for key, take in (("idle", "idle1"), ("attack", "attack1"), ("hit", "gethit1"))}
        ruins.native_foe(actor, label, stage, f"{ruins.GOLEM}/Mesh/SKM_StoneGolem", height, 90, clips)
    else:
        expedition.encounter_stage(actor, label, stage, model, height)
    stage_formation(actor, stage, FORMATIONS[identifier])
    return actor


def discovery_pedestal(label, mesh, point, finish, height=136):
    x, y, z = point
    industry.box(f"{label} Plinth", (x, y, z + 28), (112, 112, 56), finish, collision=False)
    industry.prop(label, mesh, (x, y, z + 52), (102, 100, height))
    industry.light(f"{label} Lamp", (x, y, z + 95), 34, 540)


def sky_palette(name, sun_intensity, fill, tint, haze):
    actors = {actor.get_actor_label(): actor for actor in ACTORS.get_all_level_actors()}
    sun = actors[f"{name} Morning Sun"].get_editor_property("light_component")
    sun.set_editor_property("intensity", sun_intensity)
    ambient = actors[f"{name} Sky Fill"].get_editor_property("light_component")
    ambient.set_editor_property("intensity", fill)
    weather = actors[f"{name} Regional Weather"]
    profile = weather.get_editor_property("profile")
    profile.set_editor_property("day_tint", unreal.LinearColor(*tint, 1.0))
    profile.set_editor_property("clear_fog", haze)
    weather.set_editor_property("profile", profile)


def crucible_lighting(name):
    sky_palette(name, .045, .28, (.65, .75, 1.0), .026)
    weather = next(actor for actor in ACTORS.get_all_level_actors()
                   if actor.get_actor_label() == f"{name} Regional Weather")
    profile = weather.get_editor_property("profile")
    profile.set_editor_property("rain_chance", 0.0)
    profile.set_editor_property("mist_chance", 0.0)
    weather.set_editor_property("profile", profile)
    weather.set_editor_property("use_custom_profile", True)
    grade = place(unreal.PostProcessVolume, f"{name} Eclipse Exposure", unreal.Vector(), unreal.Rotator())
    grade.set_editor_property("unbound", True)
    settings = grade.get_editor_property("settings")
    settings.set_editor_property("override_auto_exposure_bias", True)
    settings.set_editor_property("auto_exposure_bias", -.85)
    grade.set_editor_property("settings", settings)


def cloudhaven_slopes(floor, rail):
    bridge("Rising Gondola Ramp", (-2450, 32, 0), (-1820, 505, 208), 602, floor, rail,
           level_landings=True, guard_height=138)
    bridge("Belfry Windbridge", (-557, 525, 208), (12, 173, 416), 620, floor, rail,
           level_landings=True, guard_height=138)


def cloudhaven_parapets(rail):
    # Each break in a terrace edge lines up with its adjoining bridge.
    intervals = (
        ("Gondola Landing", 0, (-3795, -2405, -450, 450), {"east": (-340, 450)}),
        ("Belfry Island", 208, (-1850, -510, 40, 1190),
         {"west": (100, 907), "east": (110, 900), "north": (-1440, -821)}),
        ("Spire Court", 416, (-35, 1355, -490, 740),
         {"west": (-210, 595), "east": (-214, 464)}),
        ("Record Terrace", 416, (2250, 3470, -340, 590), {"west": (-214, 464)}),
        ("Watch Balcony", 208, (-1550, -690, 1210, 1930), {"south": (-1440, -821)}),
    )
    for label, height, (west, east, south, north), openings in intervals:
        for side, line, span, lengthwise in (
            ("west", west+15, (south, north), False), ("east", east-15, (south, north), False),
            ("south", south+15, (west, east), True), ("north", north-15, (west, east), True),
        ):
            low, high = span
            gap = openings.get(side)
            segments = ((low, max(low, gap[0])), (min(high, gap[1]), high)) if gap else (span,)
            for index, (begin, end) in enumerate(segments):
                if end - begin <= 20:
                    continue
                middle, length = (begin + end) / 2, end - begin + 18
                x, y, width, depth = (middle, line, length, 48) if lengthwise else (line, middle, 48, length)
                industry.box(f"{label} {side} Parapet {index + 1}", (x, y, height+56),
                             (width, depth, 132), rail)


def skyreach():
    name = "Cloudhaven"
    floor, rail = ruins.stone(), ruins.trim()
    industry.daylight(name)
    sky_palette(name, 4.4, 1.65, (0.84, 0.93, 1.0), 0.011)
    industry.camera("Skyreach", "Windbridge", (0, 155, 220), (4400, 1910, 800), 25, 82, -38, 1140)
    for label, at, size in (
        ("Glacier Gondola Landing", (-3100, 0, 0), (1390, 900)),
        ("Belfry Island", (-1180, 615, 208), (1340, 1150)),
        ("Cloudhaven Spire Court", (660, 125, 416), (1390, 1230)),
        ("Windward Record Terrace", (2860, 125, 416), (1220, 930)),
        ("Cloudhaven Watch Balcony", (-1120, 1570, 208), (860, 720)),
    ):
        deck(label, at, size, floor)
    cloudhaven_slopes(floor, rail)
    bridge("Windward Spire Bridge", (1300, 125, 416), (2295, 125, 416), 620, floor, rail, guard_height=138)
    bridge("Watch Stair Landing", (-1130, 1115, 208), (-1130, 1255, 208), 550, floor, rail, guard_height=138)
    cloudhaven_parapets(rail)
    for i, (x, y, z, sx, sy) in enumerate(((-3100, 0, 0, 1350, 845), (-1180, 615, 208, 1295, 1050),
                                           (660, 125, 416, 1350, 1090), (2860, 125, 416, 1160, 870))):
        industry.prop(f"Floating Island Keel {i + 1}", f"{DRAGON}/SM_LargeRock0{i + 1}",
                      (x, y, z - 980), (sx, sy, 910))
    for i, (x, y, z, h) in enumerate(((-3320, 330, 0, 810), (-1470, 1000, 208, 890),
                                      (-915, 992, 208, 719), (530, 635, 416, 1120), (2890, 484, 416, 740))):
        industry.prop(f"Cloudhaven Belfry {i + 1}", f"{SKY_CITY}/Modules/SM_module_{i + 11:02}",
                      (x, y, z), (285, 242, h))
    industry.prop("Watch Balcony Wind Tree", f"{SKY_CITY}/Tree/SM_tree_02", (-1110, 1675, 208), (485, 523, 524))
    for i, (x, y, z, h) in enumerate(((-3390, 3160, -730, 1350), (-940, 4450, -610, 1320),
                                      (1430, 3900, -880, 1690), (3150, 5280, -1090, 2020))):
        industry.prop(f"Drifting Distant Isle {i + 1}", f"{DRAGON}/SM_LargeRock0{i + 1}",
                      (x, y, z - h), (1340, 1120, h))
        industry.prop(f"Distant Belfry {i + 1}", f"{SKY_CITY}/Modules/SM_module_13",
                      (x, y, z - 74), (395, 390, 820))
    for i, at in enumerate(((-2330, 224, 205), (-1060, 330, 350), (690, 509, 554), (2740, 393, 572))):
        industry.light(f"Windbridge Guide Light {i + 1}", at, 29, 690)

    start, back, fight, record, forward, next_arrival = (
        (-3080, 0, 0), (-3500, 0, 0), (748, 125, 416), (2570, 125, 416), (3290, 125, 416), (2870, 125, 416))
    chapter_checkpoint("Cloudhaven Gondola Beacon", "cloudhaven", (-2850, -271, 0), (-2860, -65, 0))
    ruins.discovery("Read the Watch Record", "skyreach.cloudhaven.watch-record", (-1120, 1510, 208),
                    "Read the weather log", "The three dark mornings", name,
                    "The last eclipse blinded the cloud fleet for three days. One watch crew kept a signal lamp "
                    "lit by splitting its load across five ropes. The note bears a sketch of the Windward Seal.")
    battle("Storm Warden", SKY_WARDEN, fight, (765, 125, 416), (1820, 125, 416), 620, rail,
           "ForgeGuardian", 262, 177, 15, 160, ("Gale strike", "Crosswind"), required=FIRST_OATH)
    discovery_pedestal("Windward Seal", CRYSTAL, (2740, 346, 416), rail)
    ruins.discovery("Record the Windward Oath", WINDWARD_OATH, record, "Read the Windward Seal", "The windward oath", name,
                    "The five founders sent their warning ahead of the eclipse and tried to share its load. "
                    "A note cut into the seal names a recording engine in Solkaris. The engine may explain why "
                    "the sacrifice recorded at Glacier Vault failed to end the cycle.",
                    after=FIRST_OATH, cleared=SKY_WARDEN)
    portal("Glacier Gondola", "skyreach.to-frostheim", "Glacier Vault", FROSTHEIM, "Frostheim.FromSkyreach",
           back, f"{DRAGON}/SM_StoneworksPillar01", rail)
    portal("Solkaris Cloud Ferry", "skyreach.to-solkaris", "Resonance Works", SOLKARIS, "Solkaris.FromSkyreach",
           forward, f"{DRAGON}/SM_StoneworksPillar01", rail, after=WINDWARD_OATH,
           locked="Read the Windward Seal before boarding the ferry.")
    route_entries(name, start, next_arrival, "Skyreach.FromFrostheim", "Skyreach.FromSolkaris")
    return ((start, back), (start, fight), (fight, record), (record, forward), (next_arrival, back),
            (start, (-1120, 1510, 208)))


def solkaris():
    name = "Resonance Works"
    floor, trim = industry.material("Metal_03"), industry.material("Bronze_01")
    industry.daylight(name)
    sky_palette(name, 2.75, 1.12, (0.79, 0.94, 0.98), 0.017)
    industry.camera("Solkaris", "Conduit Galleries", (0, -118, 40), (4500, 1800, 800), 25, 81, -39, 1190)
    for label, at, size in (
        ("Cloud Ferry Receiving Floor", (-3070, 0, 270), (1310, 900)),
        ("Diagnostic Gallery", (-1160, -735, 82), (1430, 1170)),
        ("Resonance Engine Hall", (780, -205, -112), (1620, 1260)),
        ("Five Channel Archive", (2930, -205, -112), (1320, 1100)),
        ("Spare Coil Ramp Landing", (-990, 352, 82), (1050, 875)),
    ):
        deck(label, at, size, floor)
    bridge("Receiving Descent", (-2455, -50, 270), (-1850, -635, 82), 650, floor, trim)
    bridge("Manifold Descent", (-490, -674, 82), (16, -260, -112), 650, floor, trim)
    bridge("Archive Gantry", (1530, -205, -112), (2320, -205, -112), 615, floor, trim)
    bridge("Spare Coil Gangway", (-1030, -230, 82), (-1030, -30, 82), 560, floor, trim)
    industry.box("Shadowed Resonance Trench", (50, 80, -380), (8000, 2930, 140), ruins.trim(), collision=False)
    for i, (x, y, z) in enumerate(((-3380, 351, 270), (-1600, -319, 82), (-950, -309, 82), (250, 330, -112),
                                     (860, 340, -112), (1450, 331, -112), (2780, 230, -112), (3260, 226, -112))):
        industry.prop(f"Resonance Conduit {i + 1}", f"{industry.STATION_MESH}/interior_Set/SM_Pipe_05_A",
                      (x, y, z), (160, 176, 520))
        industry.light(f"Conduit Indicator {i + 1}", (x, y, z + 286), 38, 560)
    for i, x in enumerate((2580, 2740, 2900, 3060, 3220)):
        industry.prop(f"Archive Channel Prism {i + 1}", CRYSTAL, (x, 163, -81), (78, 76, 164))
    for i in range(3):
        industry.prop(f"Works Colonnade {i + 1}", f"{GOD_CITY}/Wall/SM_wall_10x20",
                      (-1560 + i * 420, 721, -330), (415, 116, 828))
    for i, x in enumerate((-2350, -1200, -50, 1100, 2250, 3400)):
        industry.prop(f"Solkaris Capacitor {i + 1}", "/Game/Alien_Biomass/Meshes/Wall_modules/SM_module_wall_04",
                      (x, 1090, -360), (672, 356, 869))

    start, back, switch, fight, record, forward, next_arrival = (
        (-3070, 0, 270), (-3490, 0, 270), (-1190, -735, 82), (781, -205, -112), (2660, -205, -112),
        (3380, -205, -112), (2960, -205, -112))
    chapter_checkpoint("Solkaris Receiving Beacon", "solkaris-receiving", (-2820, -236, 270), (-2840, -52, 270))
    discovery_pedestal("Resonance Switchboard", CRYSTAL, (-1050, -510, 82), trim, 105)
    ruins.discovery("Set the Diagnostic Bypass", FORGE_ACCOUNT, switch, "Open the diagnostic channel",
                    "The works remember", name,
                    "Setting the engine to diagnostics isolates the archive. It can no longer call power from the "
                    "whole grid, but its emergency coils still defend the gantry.", after=WINDWARD_OATH)
    ruins.discovery("Inspect the Spare Coil", "solkaris.resonance-works.spare-coil", (-990, 355, 82),
                    "Inspect the spare coil", "A shared load", name,
                    "The spare coil diagram shows five small paths through the ring. Every repair since the first "
                    "eclipse fused the five into one. The separate paths can still carry a load together.")
    battle("Resonance Engine", ENGINE, fight, (817, -205, -112), (1947, -205, -112), 615, trim,
           "Cogpilgrim", 284, 193, 16, 180, ("Arc bolt", "Feedback"), required=FORGE_ACCOUNT)
    ruins.discovery("Read the Five Channel Ledger", LEDGER, record, "Read the founder's ledger", "A fault in the relay", name,
                    "The fifth generation was a return interval built into the relay. Each sacrifice fed its "
                    "single channel and rearmed it. The founders recorded five separate routes for that charge. "
                    "The last page asks the bellkeepers of Kenzora to preserve the steps to open them.",
                    after=FORGE_ACCOUNT, cleared=ENGINE)
    portal("Cloudhaven Cloud Ferry", "solkaris.to-skyreach", "Cloudhaven", SKYREACH, "Skyreach.FromSolkaris",
           back, f"{DRAGON}/SM_StoneworksPillar02", trim)
    portal("Bell Road Service Gate", "solkaris.to-kenzora", "Bell Road", KENZORA, "Kenzora.FromSolkaris",
           forward, f"{DRAGON}/SM_StoneworksPillar02", trim, after=LEDGER,
           locked="Recover the ledger from the five-channel archive.")
    route_entries(name, start, next_arrival, "Solkaris.FromSkyreach", "Solkaris.FromKenzora")
    return ((start, back), (start, switch), (switch, fight), (fight, record), (record, forward), (next_arrival, back),
            (switch, (-990, 355, 82)))


def kenzora():
    name = "Bell Road"
    floor = industry.asset(f"{DRAGON_MAT}/MI_StoneFloor01")
    trim = coast.timber()
    industry.daylight(name)
    industry.camera("Kenzora", "Temple Road", (0, 340, 80), (4400, 2140, 720), 25, 88, -37, 1070)
    for label, at, size in (
        ("Market West Gate", (-3130, 0, 0), (1350, 985)),
        ("Bellkeeper's Village Green", (-1360, 0, 0), (1630, 1510)),
        ("Pilgrim Procession Terrace", (540, 880, 168), (1540, 1270)),
        ("Five Vow Bell Court", (2760, 880, 168), (1530, 1130)),
        ("Cherry Orchard", (-890, -1125, 0), (1730, 840)),
        ("Eastern Shrine Path", (680, -490, 0), (910, 810)),
    ):
        deck(label, at, size, floor)
    bridge("Market Lane", (-2490, 0, 0), (-2110, 0, 0), 670, floor, trim)
    bridge("Bell Road Processional Slope", (-595, 270, 0), (-187, 788, 168), 658, floor, trim)
    bridge("Five Bells Promenade", (1260, 880, 168), (2035, 880, 168), 660, floor, trim)
    bridge("Orchard Lower Road", (-1260, -708, 0), (-1240, -764, 0), 592, floor, trim)
    bridge("Orchard East Footpath", (-80, -1055, 0), (286, -795, 0), 610, floor, trim)
    bridge("Shrine Path Switchback", (745, -122, 0), (925, 289, 168), 583, floor, trim)

    for i, (x, y, z) in enumerate(((-3270, 384, 0), (-1760, 564, 0), (-1145, 588, 0), (2130, 1251, 168),
                                     (3170, 1210, 168))):
        industry.prop(f"Bell Road Tile Eaves {i + 1}", f"{JAPAN}/Roof/SM_MainRoof_3m_01a",
                      (x, y, z + 278), (460, 322, 180))
        for side in (-1, 1):
            industry.prop(f"Bell Road Porch Post {i + 1}/{side}", f"{JAPAN}/Structure/SM_DecoGatePillar_01a",
                          (x + side * 151, y, z), (39, 48, 289))
        industry.prop(f"Bell Road Porch Lantern {i + 1}", f"{JAPAN}/Prop/SM_Lantern_01a",
                      (x, y - 119, z + 183), (38, 38, 77))
        industry.light(f"Bell Road Porch Light {i + 1}", (x, y - 138, z + 205), 24, 410)
    for i, (x, y) in enumerate(((-1580, -1320), (-925, -1325), (-240, -1300), (-680, -832))):
        industry.prop(f"Cherry Orchard Tree {i + 1}", f"{JAPAN}/Foliage/SM_Cherry_Tree_01", (x, y, 0), (505, 465, 450))
    for i, x in enumerate((2240, 2470, 2700, 2930, 3160)):
        industry.prop(f"Vow Lantern {i + 1}", f"{JAPAN}/Prop/SM_MetalLantern_01a", (x, 1190, 168), (83, 83, 218))
    industry.prop("Pilgrim Beam", f"{JAPAN}/Miscellaneous/SM_ToriGate_01a", (120, 880, 168), (137, 910, 485), 90)

    start, back, keeper, fight, record, forward, next_arrival = (
        (-3095, 0, 0), (-3515, 0, 0), (-1450, 240, 0), (795, 880, 168), (2460, 880, 168),
        (3370, 880, 168), (2950, 880, 168))
    chapter_checkpoint("Bell Road Shrine Beacon", "bell-road", (-2680, -263, 0), (-2730, -40, 0))
    conversation("The Bellkeeper's Account", keeper, ("Bellkeeper Aya", "Shopkeeper"), "Speak to Bellkeeper Aya", name,
                 BELLKEEPER_ACCOUNT, "Aya keeps the tune that opens five separate channels at the old Crucible. "
                 "The five must pass the temple trial before learning it from the bells.",
                 (("Bellkeeper Aya", "I heard the first bell sound by itself during the eclipse. My grandmother heard the same thing."),
                  (4, "We found five channels in Solkaris. Can you open them?"),
                  ("Bellkeeper Aya", "I keep a tune for that. It's five notes held together. The oathkeeper will ask "
                                     "each of you to hold a different note. If anyone lets go, you begin again."),
                  (1, "Show us where to stand.")), required=LEDGER)
    ruins.discovery("Read the Orchard Votive", "kenzora.bell-road.orchard-votive", (-1000, -1070, 0),
                    "Read the orchard votive", "Names in the orchard", name,
                    "People planted a tree here for every party that walked the Bell Road. Every plaque names all five. "
                    "The standing stones in the ash valley name only the warrior who never came home.")
    battle("Oathkeeper", OATHKEEPER, fight, (749, 880, 168), (1610, 880, 168), 660, trim,
           "RoadTroll", 245, 202, 17, 200, ("Ringing blow", "Temple peal"), required=BELLKEEPER_ACCOUNT)
    ruins.discovery("Hear the Five Vows", FIVE_VOWS, record, "Listen to the five vow bells", "Five voices", name,
                    "The five bells mark where every warrior must stand at the Eclipse Crucible. Aya shows how to "
                    "open all five channels at once. Nobody can cross over to take another warrior's share.",
                    after=BELLKEEPER_ACCOUNT, cleared=OATHKEEPER)
    portal("Resonance Service Passage", "kenzora.to-solkaris", "Resonance Works", SOLKARIS, "Solkaris.FromKenzora",
           back, f"{JAPAN}/Structure/SM_DecoGatePillar_01a", trim)
    portal("Ash Road Gate", "kenzora.to-ashlands", "Eclipse Crucible", ASHLANDS, "Ashlands.FromKenzora",
           forward, f"{JAPAN}/Structure/SM_DecoGatePillar_01a", trim, after=FIVE_VOWS,
           locked="Pass the temple trial and listen to the vow bells.")
    route_entries(name, start, next_arrival, "Kenzora.FromSolkaris", "Kenzora.FromAshlands")
    return ((start, back), (start, keeper), (keeper, fight), (fight, record), (record, forward), (next_arrival, back),
            (keeper, (-1000, -1070, 0)), ((-1000, -1070, 0), (680, -490, 0)), ((680, -490, 0), fight))


def ashlands():
    name = "Eclipse Crucible"
    floor = ruins.stone()
    basalt = industry.asset(f"{DRAGON_MAT}/MI_InfernoRock01")
    gold = industry.material("Bronze_01")
    industry.daylight(name)
    crucible_lighting(name)
    industry.camera("Ashlands", "Crucible Rim", (0, 200, 150), (5100, 2200, 1000), 25, 84, -39, 1230)
    for label, at, size in (
        ("Ash Pass Shelter", (-3550, 0, 0), (1480, 970)),
        ("Grey Ford", (-1630, -566, 0), (1510, 1280)),
        ("Calamity Heart Arena", (530, 106, 156), (1850, 1430)),
        ("Five Channel Gallery", (2480, 106, 156), (1110, 1100)),
        ("Dawn Beacon Summit", (3820, 487, 308), (1560, 1480)),
    ):
        deck(label, at, size, floor)
    bridge("Grey Ford Causeway", (-2855, -62, 0), (-2335, -499, 0), 650, floor, basalt)
    bridge("Basalt Arch Bridge", (-915, -490, 0), (-350, 64, 156), 684, floor, basalt)
    bridge("Crucible Seal Bridge", (1402, 106, 156), (1967, 106, 156), 665, floor, basalt)
    bridge("Dawn Sloping Ramp", (2840, -190, 156), (3120, 435, 308), 668, floor, basalt)
    industry.box("Cooling Ash Basin", (120, 80, -295), (10100, 3680, 110), basalt, collision=False)
    for i, (x, y, z, sx, sy, h) in enumerate(((-3690, 787, -285, 1140, 680, 1050), (-2870, 1420, -275, 860, 650, 895),
                                            (-2060, 1310, -285, 1630, 1040, 1260), (-510, 1280, -285, 845, 720, 885),
                                            (560, 1140, -249, 1220, 680, 1140), (2080, 1130, -252, 1250, 795, 1250),
                                            (3410, 1600, -250, 1480, 895, 1610), (4590, 1370, -280, 950, 945, 1200))):
        industry.prop(f"Crucible Basalt Formation {i + 1}", f"{DRAGON}/SM_InfernoRock0{i % 7 + 1}",
                      (x, y, z), (sx, sy, h))
    for i, (x, y, z) in enumerate(((-3675, 362, 0), (-1665, -90, 0), (20, 584, 156), (1180, 618, 156),
                                     (2440, 544, 156), (4145, 995, 308))):
        industry.prop(f"Crucible Brazier {i + 1}", f"{DRAGON}/SM_StoneworksLantern01", (x, y, z), (90, 90, 192))
        industry.light(f"Crucible Ember {i + 1}", (x, y, z + 212), 65, 822)
    for i, (x, z) in enumerate(((2160, 156), (2315, 156), (2470, 156), (2625, 156), (2780, 156))):
        discovery_pedestal(f"Crucible Channel {i + 1}", CRYSTAL, (x, 405, z), gold, 100)

    start, back, fight, relay, ending = (-3580, 0, 0), (-4000, 0, 0), (584, 106, 156), (2430, 106, 156), (3765, 492, 308)
    chapter_checkpoint("Ash Pass Beacon", "ash-pass", (-3180, -274, 0), (-3200, -63, 0))
    cinder = expedition.random_zone("Cinder Sentinel", "ashlands.grey-ford.cinder-sentinel", (-1670, -576, 92),
                                   (551, 473, 105), (-1570, -542, 0), "ForgeGuardian", 198, "Cinder Sentinel",
                                   ("Cinder cut", "Ember spray"), 110, 14, 71, 680, 950)
    cinder.set_editor_property("random_group", "ashlands.grey-ford")
    stage_formation(cinder, (-1570, -542, 0), (("Cinder watch", "Cogpilgrim", 172, 29, 5, "Hot rivet"),))
    battle("Calamity Heart", HEART, fight, (603, 106, 156), (1700, 106, 156), 665, basalt,
           "StoneGolem", 313, 235, 19, 240, ("Crucible fist", "Black noon"), required=FIVE_VOWS)
    ruins.discovery("Set the Heart Relay", HEART_STILLED, relay, "Release the five channel locks", "The heart falls quiet", name,
                    "The Heart has stopped moving, but the relay still holds the eclipse in place. The five channel "
                    "locks are free. All five warriors must hold them open together at the dawn beacon.", after=FIVE_VOWS, cleared=HEART)

    ending_scene = conversation("The Dawn of the Sixth Generation", ending, None, "Gather the five at the dawn beacon", name,
                                ENDING, "The five shared the charge and broke the return relay. The eclipse ended on its "
                                "third day. The dawn beacon signaled Tidebreak that the five were coming home and that the "
                                "next generation would not inherit the oath.",
                                ((0, "Tidebreak has been in the dark for three days. On my mark. First channel open."),
                                 (1, "Second channel ready. I can hold it."),
                                 (2, "Third is open. I can hear the bell through the stone."),
                                 (3, "Fourth ready. Look east. There's a line on the water."),
                                 (4, "Fifth open. The charge is gone. Break the return relay now, while it's empty."),
                                 (0, "It's broken. Lift the beacon. Let's give them time to put five plates on the table."),
                                 (1, "And when they ask which of us did it, tell them to count the plates.")),
                                required=HEART_STILLED)
    ending_scene.set_editor_property("additional_required_discoveries", [FIRST_OATH, WINDWARD_OATH, LEDGER, FIVE_VOWS])
    ending_scene.set_editor_property("reward_gold", 180)
    ending_scene.set_editor_property("reward_gear", "ashlands.oathkeeper-mail")
    industry.prop("Dawn Beacon Mast", f"{DRAGON}/SM_StoneworksPillar04", (4190, 795, 308), (125, 124, 552))
    crystal = industry.prop("Dawn Beacon Prism", CRYSTAL, (4190, 795, 862), (136, 134, 183))
    dawn = place(unreal.PointLight, "Dawn Beacon Glow", unreal.Vector(4190, 770, 902), unreal.Rotator())
    light = dawn.get_component_by_class(unreal.PointLightComponent)
    light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    light.set_editor_property("light_color", unreal.Color(r=255, g=212, b=156, a=255))
    light.set_editor_property("intensity", 900.0)
    light.set_editor_property("attenuation_radius", 2100.0)
    light.set_editor_property("cast_shadows", False)
    sunrise = place(unreal.DirectionalLight, "First Light After the Eclipse", unreal.Vector(4680, -1150, 850),
                    unreal.Rotator(pitch=-21, yaw=153))
    key = sunrise.get_editor_property("light_component")
    key.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    key.set_editor_property("intensity", 3.9)
    key.set_editor_property("light_color", unreal.Color(r=255, g=220, b=187, a=255))
    key.set_editor_property("atmosphere_sun_light", True)
    key.set_editor_property("atmosphere_sun_light_index", 1)
    presentation = place(story.native("ABDiscoveryPresentation"), "Dawn Beacon State", coast.vec(ending), unreal.Rotator())
    presentation.set_editor_property("discovery_id", ENDING)
    presentation.set_editor_property("after_discovery", [crystal, dawn, sunrise])

    portal("Ash Pass Gate", "ashlands.to-kenzora", "Bell Road", KENZORA, "Kenzora.FromAshlands",
           back, f"{DRAGON}/SM_StoneworksPillar03", basalt)
    route_entries(name, start, None, "Ashlands.FromKenzora", None)
    return ((start, back), (start, (-1670, -576, 0)), (start, fight), (fight, relay), (relay, ending), (ending, back))


def commission():
    for package in PACKAGES:
        if not ASSETS.does_asset_exist(package) and (not LEVELS.new_level(package, False) or not LEVELS.save_current_level()):
            raise RuntimeError(f"Could not create {package}")

    for package, build, center, bounds in (
        (SKYREACH, skyreach, (-100, 625, 145), (7970, 2960, 1400)),
        (SOLKARIS, solkaris, (-55, -260, 60), (7990, 2800, 1400)),
        (KENZORA, kenzora, (0, 25, 72), (8130, 3440, 1300)),
        (ASHLANDS, ashlands, (260, 75, 135), (9680, 2990, 1400)),
    ):
        world = world_for(package)
        yield from wait_for_navigation(world)
        world.get_world_settings().set_editor_property("default_game_mode", industry.asset(industry.GAME_MODE).generated_class())
        nav_label = f"{world.get_name()} Navigation"
        for actor in ACTORS.get_all_level_actors():
            tags = actor.get_editor_property("tags")
            if AUTHORED in [str(tag) for tag in tags] or actor.get_actor_label() == nav_label:
                ACTORS.destroy_actor(actor)
        existing = {actor.get_path_name() for actor in ACTORS.get_all_level_actors()}
        routes = build()
        for actor in ACTORS.get_all_level_actors():
            if actor.get_path_name() not in existing:
                actor.set_editor_property("tags", [*actor.get_editor_property("tags"), AUTHORED])
        yield from ruins.rebuild(world, nav_label, center, bounds, routes)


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
            unreal.log("AB_CAMPAIGN_FINALE_COMMISSION_OK")
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)
