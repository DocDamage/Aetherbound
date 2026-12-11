"""Build the Ridgehold Forge and its concealed watch reserve.

The hot wall, working area and separate stores draw on Southwater and Kippen.
https://www.wealddown.co.uk/buildings/smithy-from-southwater/
https://i.rcahms.gov.uk/canmore-pdf/WP00004306.pdf
"""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_bellkeepers_undercroft import discovery, paved_material
from commission_crownfall_ruins import fit
from commission_frostheim import HOLD, HOLD_PASS_START, dialogue
from commission_highcrest_service_wing import block
from commission_ironreach_industry import GAME_MODE, asset, lettering
from commission_nerathis_ruins import rebuild
from commission_tidebreak import ramp_with_landings
from regional_trailheads import ASSETS, CAPSULE_OFFSET, LEVELS, place, tagged_start, travel_exit, world_for


MAP = "/Game/Aetherbound/World/Frostheim/RidgeholdForge/L_RidgeholdForge"
TITLE = "Ridgehold Forge"
MAIN_IN, MAIN_OUT = "ridgehold.to-forge", "ridgehold-forge.to-court"
HATCH_IN, HATCH_OUT = "ridgehold.to-watch-hatch", "ridgehold-forge.to-delivery-walk"
MAIN_TAG, COURT_TAG = "RidgeholdForge.FromCourt", "Ridgehold.FromForge"
RESERVE_TAG, DELIVERY_TAG = "RidgeholdForge.FromDelivery", "Ridgehold.FromWatchHatch"
MAIN_DOOR, MAIN_START = (-818, -644, 0), (-818, -240, 0)
HATCH_DOOR, HATCH_START = (885, 645, 0), (885, 559, 0)
COURT_DOOR, COURT_START = (-25, 532, 64), (-25, 321, 0)
DELIVERY_DOOR, DELIVERY_START = (1420, 532, 64), (1420, 321, 0)
TALLY_AT, ANVIL_AISLE, RESERVE_AT = (-730, 126, 0), (-50, -98, 0), (932, 318, 0)
TALLY, RESERVE = "ridgehold-forge.makers-tally", "ridgehold-forge.watch-reserve"
TOWN = "/Game/Townsmith/Meshes/Props"
VALE = "/Game/Hearthvale/Meshes"
VILLAGE = "/Game/Village/Environment/Asset/Mesh/Prop_V02"
MATERIALS = "/Game/Hearthvale/Material/Instances"


def piece(label, material, at, size, *, wall=False, solid=True, navigation=None):
    return block(f"Ridgehold Forge {label}", material, at, size, cutaway=wall, collision=solid, navigation=navigation)


def prop(label, mesh, at, size, *, yaw=0, solid=False):
    actor = fit(f"Ridgehold Forge {label}", mesh, at, size, yaw=yaw, uniform=True)
    component = actor.static_mesh_component
    component.set_collision_profile_name("BlockAll" if solid else "NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, solid)
    return actor


def top(actor):
    center, extent, _ = unreal.SystemLibrary.get_component_bounds(actor.static_mesh_component)
    return center.z + extent.z


def light(label, at, rgb, intensity, radius):
    actor = place(unreal.PointLight, f"Ridgehold Forge {label}", unreal.Vector(*at), unreal.Rotator())
    component = actor.get_component_by_class(unreal.PointLightComponent)
    component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    component.set_editor_property("light_color", unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
    component.set_editor_property("intensity", float(intensity))
    component.set_editor_property("attenuation_radius", float(radius))
    component.set_editor_property("cast_shadows", False)
    return actor


def opening(label, x, y, z, trim):
    for side in (-1, 1):
        piece(f"{label} post {side}", trim, (x + side * 137, y, z + 114), (38, 65, 228), wall=True)
    piece(f"{label} lintel", trim, (x, y, z + 250), (311, 71, 44), wall=True)


def door(label, identifier, title, destination, tag, at, *, locked_by=None):
    gate = travel_exit(f"Ridgehold Forge {label}", identifier, title, destination, tag, unreal.Vector(*at))
    gate.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(116, 69, 113))
    if locked_by:
        gate.set_editor_property("required_discovery", locked_by)
        gate.set_editor_property("locked_message", unreal.Text("The delivery bolt only opens from the watch reserve."))
    return gate


def presentation(label, key, *, before=(), after=()):
    state = place(unreal.ABDiscoveryPresentation, f"Ridgehold Forge {label}", unreal.Vector(), unreal.Rotator())
    state.set_editor_property("discovery_id", key)
    state.set_editor_property("before_discovery", list(before))
    state.set_editor_property("collision_before_discovery", [actor for actor in before if actor.get_actor_enable_collision()])
    state.set_editor_property("after_discovery", list(after))
    return state


def framing():
    for name, at, extent, priority in (
        ("shop", (-738, 1, 137), (377, 560, 393), 3),
        ("work floor", (140, 0, 139), (565, 550, 393), 3),
        ("reserve", (875, 333, 139), (299, 218, 393), 5),
    ):
        zone = place(unreal.ABCameraZone, f"Ridgehold Forge {name} camera", unreal.Vector(*at), unreal.Rotator())
        zone.set_editor_property("zone_id", f"ridgehold-forge.{name.replace(' ', '-')}")
        zone.set_editor_property("priority", priority)
        zone.get_editor_property("bounds").set_box_extent(unreal.Vector(*extent))
        settings = zone.get_editor_property("local_settings")
        settings.set_editor_property("follow_rotation", unreal.Rotator(yaw=82, pitch=-51 if name == "work floor" else -53))
        settings.set_editor_property("distance", {"shop": 855.0, "work floor": 1000.0, "reserve": 810.0}[name])
        settings.set_editor_property("fov", 48.0)
        settings.set_editor_property("focus_height", 53.0)
        settings.set_editor_property("check_collision", False)
        zone.set_editor_property("local_settings", settings)


def vestibule(label, stage, inner_wall, floor, stone, wood):
    x, edge, _ = stage
    outward = 1 if edge > inner_wall else -1
    end = edge + outward * 65
    center = (inner_wall + end) * .5
    depth = abs(end - inner_wall)
    piece(f"{label} stone threshold", floor, (x, center, -55), (284, depth, 110))
    for side in (-1, 1):
        piece(f"{label} jamb return {side}", stone, (x + side*143, center, 144), (46, depth, 288), wall=True)
    piece(f"{label} external door", wood, (x, end, 112), (246, 32, 224), wall=True, navigation=False)
    opening(f"{label} external frame", x, end, 0, wood)
    light(f"{label} threshold lantern", (x, center, 230), (213, 227, 247), 75, 330)


def shell(stone, wood):
    flags = paved_material("Slabs", 280)
    cobbles = paved_material("Cobble", 135)
    piece("repair bay paving", flags, (-809, 0, -55), (582, 1040, 110))
    piece("fireproof working floor", cobbles, (10, 0, -55), (1058, 1040, 110))
    piece("stock bay paving", flags, (843, 0, -55), (612, 1040, 110))
    for name, at, size in (
        ("west wall", (-1100, 0, 157), (48, 1095, 314)),
        ("east wall", (1152, 0, 157), (48, 1095, 314)),
        ("north shop wall", (-180, 520, 157), (1840, 49, 314)),
        ("north delivery return", (1095, 520, 157), (114, 49, 314)),
        ("south entrance return", (-1021, -520, 157), (159, 49, 314)),
        ("front wall", (229, -520, 157), (1847, 49, 314)),
        ("reserve firebreak", (538, 326, 157), (54, 385, 314)),
        ("north bench fire screen", (-500, 401, 157), (55, 243, 314)),
        ("rack partition left", (652, 131, 157), (228, 49, 314)),
        ("rack partition right", (1079, 131, 157), (146, 49, 314)),
    ):
        piece(name, stone, at, size, wall=True)
    opening("court entrance", MAIN_DOOR[0], -520, 0, wood)
    opening("cold store door", 885, 131, 0, wood)
    opening("delivery hatch", 885, 520, 0, wood)
    vestibule("court", MAIN_DOOR, -520, flags, stone, wood)
    vestibule("delivery", HATCH_DOOR, 520, flags, stone, wood)
    for x in (-875, -471, 400):
        piece(f"rear rafter {x}", wood, (x, 374, 317), (32, 304, 41), solid=False)
    piece("front tie beam", wood, (20, -496, 303), (2240, 37, 44), solid=False)


def furnish(stone, wood):
    bench = prop("intake counter", f"{VALE}/Furniture/SM_Table_A", (-728, 278, 0), (257, 117, 105), solid=True)
    bench_z = top(bench)
    for label, mesh, at, size, yaw, solid in (
        ("smith's paperwork", f"{TOWN}/SM_Prop_Paper_A", (-751, 263, bench_z), (54, 35, 10), -13, False),
        ("maker's stamp", f"{TOWN}/SM_Prop_Stamp_A", (-692, 288, bench_z), (19, 18, 30), 13, False),
        ("bench lantern", f"{VALE}/Details/SM_Lantern_b", (-650, 288, bench_z), (28, 28, 47), 0, False),
        ("repaired tools rack", f"{VILLAGE}/SM_WeaponRack_01a", (-1011, -38, 0), (98, 173, 151), 90, True),
        ("waiting bench", f"{VALE}/Furniture/SM_Bench_A", (-1001, 274, 0), (63, 195, 57), 90, True),
        ("charcoal sack", f"{VILLAGE}/SM_Grain_Sack_03a", (-291, 400, 0), (74, 77, 84), 0, True),
        ("charcoal scoop", f"{TOWN}/SM_Prop-Bucket-A", (-222, 358, 0), (49, 49, 50), 0, True),
        ("tool stand", f"{VALE}/Furniture/SM_Rack_A", (446, 423, 0), (117, 93, 216), 0, True),
        ("water bucket", f"{VILLAGE}/SM_Bucket_01a", (408, 186, 0), (54, 54, 62), 0, True),
        ("quenching trough", f"{VILLAGE}/SM_Trough_01a", (299, 193, 0), (178, 96, 83), 0, True),
        ("cold iron stock", f"{TOWN}/SM_Crate_B_01", (1049, -327, 0), (123, 88, 97), 8, True),
        ("outgoing tools", f"{VILLAGE}/SM_WoodTable_01a", (718, -371, 0), (180, 92, 96), 0, True),
        ("courier sack", f"{TOWN}/SM_Sack_01", (1112, -174, 0), (61, 64, 80), -12, True),
    ):
        prop(label, mesh, at, size, yaw=yaw, solid=solid)

    toolbench = prop("hammering tool bench", f"{VALE}/Furniture/SM_Table_F", (-275, 271, 0), (186, 101, 93), yaw=90, solid=True)
    tool_z = top(toolbench)
    prop("repair hammer on bench", f"{TOWN}/SM_Hammer", (-288, 253, tool_z), (46, 26, 16), yaw=-32)
    prop("unfinished horseshoes", f"{TOWN}/SM_Horse_Shoe", (-256, 297, tool_z), (30, 30, 8), yaw=21)
    prop("quench scoop beside trough", f"{VILLAGE}/SM_Bucket_01a", (340, 229, 62), (30, 31, 26))
    prop("split kindling", f"{TOWN}/SM_firewoodSet_A", (266, 431, 0), (112, 78, 72), yaw=14, solid=True)
    piece("hearth plinth", stone, (50, 429, 16), (287, 174, 32))
    piece("chimney breast", stone, (50, 501, 174), (291, 46, 310), wall=True)
    prop("working furnace", f"{TOWN}/SM_furnaceA_a1", (42, 404, 32), (242, 177, 221), solid=True)
    piece("anvil stump", wood, (-90, 123, 26), (91, 70, 52))
    anvil = prop("forging anvil", f"{VILLAGE}/SM_Anvil_01a", (-90, 123, 52), (126, 80, 111))
    prop("sizing hammer", f"{TOWN}/SM_Hammer", (-98, 112, top(anvil)), (50, 24, 19), yaw=12)
    fire = place(unreal.NiagaraActor, "Ridgehold Forge hearth embers", unreal.Vector(41, 358, 60), unreal.Rotator())
    fire.get_component_by_class(unreal.NiagaraComponent).set_asset(asset("/Game/Crownfall/VFX/Systems/NS_Fire_System"))
    fire.set_actor_scale3d(unreal.Vector(.23, .23, .23))
    for label, at, rgb, intensity, radius in (
        ("counter fill", (-755, -61, 259), (255, 228, 195), 168, 730),
        ("hearth glow", (47, 344, 119), (255, 123, 42), 113, 465),
        ("smithing overhead", (35, 48, 267), (255, 215, 172), 117, 650),
        ("cold window", (1010, -260, 273), (195, 218, 253), 145, 617),
        ("reserve lamp", (940, 343, 204), (255, 199, 132), 115, 418),
    ):
        light(label, at, rgb, intensity, radius)


def secret(wood):
    rack = piece("false oak rack back", wood, (885, 131, 112), (238, 24, 224), navigation=False)
    fascia = prop("reserve shutter iron brace", f"{VILLAGE}/SM_WeaponRack_01a", (887, 103, 0),
                  (235, 39, 205))
    canopy = piece("reserve ceiling", wood, (849, 330, 304), (613, 365, 31), solid=False)
    chest = prop("watch reserve coffer", f"{VALE}/Boxes/SM_Box_Wooden_A", (1053, 397, 0),
                 (114, 84, 87), solid=True)
    mail_rack = prop("reserve armour rack", f"{VILLAGE}/SM_WeaponRack_01a", (626, 388, 0),
                    (97, 164, 167), yaw=90, solid=True)
    shield = prop("reserve watch shield", f"{VILLAGE}/SM_Shield_01a", (631, 382, 92), (88, 59, 88), yaw=90)
    supplies = prop("sealed reserve oil", f"{VALE}/Barrels/SM_Barrel_A", (1075, 222, 0), (84, 80, 104), solid=True)
    paper = prop("watch inventory", f"{TOWN}/SM_Prop_Paper_A", (1047, 393, top(chest)), (48, 31, 5), yaw=14)
    presentation("maker's tally reveal", TALLY, before=(rack, fascia, canopy),
                 after=(chest, mail_rack, shield, supplies, paper))

    hatch = piece("inner delivery bolt", wood, (885, 522, 111), (241, 28, 222), navigation=False)
    presentation("delivery bolt release", RESERVE, before=(hatch,))
    tally = discovery("Forge maker's tally", TALLY, TALLY_AT, "The maker's tally", "Read the maker's tally",
                      "The watch kept a spare coat of mail behind the cold rack. The maker's mark shows which "
                      "iron pin to lift. The delivery bolt can be reached from inside the reserve.", TITLE)
    tally.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(61, 50, 110))
    reserve = dialogue("Forge watch reserve inventory", RESERVE_AT, RESERVE, "Open the watch reserve", TITLE,
                       "Recovered the watch's reserve mail and released the delivery bolt into Ridgehold.",
                       (("Watch inventory", "One coat of oathguard mail. If the watch has fallen, take it up "
                         "and keep the mountain road open."),), required=TALLY)
    reserve.set_editor_property("reward_gear", "frostheim.oathguard")
    reserve.get_editor_property("interaction_bounds").set_box_extent(unreal.Vector(63, 58, 110))


def indoor():
    if not ASSETS.does_asset_exist(MAP) and not LEVELS.new_level(MAP, False):
        raise RuntimeError("Could not create Ridgehold Forge")
    world = world_for(MAP)
    world.get_world_settings().set_editor_property("default_game_mode", asset(GAME_MODE).generated_class())
    stone = asset("/Game/Aetherbound/Art/WorkshopSurfaces/M_HighcrestServiceStone")
    wood = asset("/Game/Aetherbound/Art/WorkshopSurfaces/M_WorkshopWeatheredOak")
    shell(stone, wood)
    furnish(stone, wood)
    framing()
    secret(wood)
    shelter = place(unreal.ABEnvironmentController, "Ridgehold Forge sheltered clock", unreal.Vector(), unreal.Rotator())
    profile = unreal.ABRegionalEnvironment()
    profile.set_editor_property("sheltered", True)
    shelter.set_editor_property("use_custom_profile", True)
    shelter.set_editor_property("profile", profile)
    grade = place(unreal.PostProcessVolume, "Ridgehold Forge interior exposure", unreal.Vector(), unreal.Rotator())
    grade.set_editor_property("unbound", True)
    settings = grade.get_editor_property("settings")
    settings.set_editor_property("override_auto_exposure_bias", True)
    settings.set_editor_property("auto_exposure_bias", -.85)
    grade.set_editor_property("settings", settings)

    for label, tag, at, yaw in (("default", "DefaultArrival", MAIN_START, 90), ("court", MAIN_TAG, MAIN_START, 90),
                                ("delivery", RESERVE_TAG, HATCH_START, -90)):
        tagged_start(f"Ridgehold Forge {label} arrival", tag, unreal.Vector(*at) + CAPSULE_OFFSET, yaw)
    door("court return", MAIN_OUT, "Ridgehold Court", HOLD, COURT_TAG, MAIN_DOOR)
    door("watch delivery return", HATCH_OUT, "Ridgehold Delivery Walk", HOLD, DELIVERY_TAG, HATCH_DOOR, locked_by=RESERVE)
    return world


def outdoor():
    world = world_for(HOLD)
    stone = asset("/Game/Aetherbound/Art/WorkshopSurfaces/M_HighcrestServiceStone")
    wood = asset(f"{MATERIALS}/MI_WoodPlanks_A_Dark")
    floor = paved_material("Slabs", 280)
    for key, title, at, start, entry, inner, returned, required in (
        ("front", TITLE, COURT_DOOR, COURT_START, MAIN_IN, MAIN_TAG, COURT_TAG, None),
        ("delivery", "Watch Delivery Hatch", DELIVERY_DOOR, DELIVERY_START, HATCH_IN, RESERVE_TAG, DELIVERY_TAG, RESERVE),
    ):
        x, y, z = at
        ramp_with_landings(f"Ridgehold Forge {key} stone approach", (x, 366, 0), (x, 508, 64), 258, floor)
        opening(f"{key} street frame", x, y + 20, z, stone)
        panel = piece(f"{key} street door", wood, (x, y + 38, z + 112), (239, 27, 224), navigation=False)
        if required:
            presentation("court delivery bolt", required, before=(panel,))
        lettering(f"Ridgehold Forge {key} sign", "Forge" if not required else "Watch deliveries",
                  (x, y + 3, z + 267), -90, 22)
        door(f"{key} entrance", entry, title, MAP, inner, at, locked_by=required)
        tagged_start(f"Ridgehold Forge {key} court arrival", returned, unreal.Vector(*start) + CAPSULE_OFFSET, -90)
    return world


def commission():
    world = indoor()
    yield from rebuild(world, "Ridgehold Forge Navigation", (20, 0, 128), (2620, 1670, 710),
                       ((MAIN_START, MAIN_DOOR), (MAIN_START, TALLY_AT), (MAIN_START, ANVIL_AISLE),
                        (ANVIL_AISLE, RESERVE_AT), (RESERVE_AT, HATCH_DOOR), (HATCH_START, MAIN_DOOR)))
    world = outdoor()
    yield from rebuild(world, "L_Ridgehold Navigation", (0, 65, 113), (6340, 2860, 1290),
                       ((HOLD_PASS_START, COURT_START), (COURT_START, COURT_DOOR), (DELIVERY_START, DELIVERY_DOOR),
                        (COURT_START, DELIVERY_START)))
    unreal.log("AB_RIDGEHOLD_FORGE_AUTHORED both streetside approaches, forge and watch reserve")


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
