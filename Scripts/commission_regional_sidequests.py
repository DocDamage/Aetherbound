"""Author regional errands, the Pressure Vault, and reciprocal service passages."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_ashara as ashara
import commission_expedition_party as expedition
import commission_ironreach_industry as industry
import commission_ironreach_story as story
import commission_nerathis_ruins as ruins
import commission_tidebreak as tidebreak
import commission_underdeep as underdeep
from commission_far_side_route import Passage, gateway
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, wait_for_navigation, world_for
from verdanth_layout import MARKET, WATCH


VAULT = f"{underdeep.UNDERDEEP}/PressureVault/L_PressureVault"
CAMP = underdeep.AREAS[1]
DEEPWAY = underdeep.AREAS[-1]
BAZAAR, SUNSPIRE = ashara.REGIONS[1].map, ashara.REGIONS[4].map

VAULT_REQUEST = "underdeep.lantern-camp.pressure-vault-request"
VAULT_BOSS = "underdeep.pressure-vault.gauge-keeper"
VAULT_LOG = "underdeep.pressure-vault.shift-register"
VAULT_DONE = "underdeep.lantern-camp.pressure-vault-cleared"
WATER_REQUEST = "ashara.saffron-bazaar.relief-water-request"
WATER_OUTLET = "ashara.sunspire-crossing.relief-outlet"
WATER_DONE = "ashara.saffron-bazaar.relief-water-restored"
FLOOD_REQUEST = "verdanth.rainmarket.flood-warning-request"
FLOOD_SIGNAL = "verdanth.estuary-watch.flood-warning-signal"
FLOOD_DONE = "verdanth.estuary-watch.flood-warning-restored"

CAMP_REQUEST_AT, CAMP_DONE_AT = (-1630, 1045, 0), (-1410, 1045, 0)
CAMP_VAULT_GATE, CAMP_VAULT_ARRIVAL = (230, -1470, 0), (230, -1100, 0)
VAULT_GATE, VAULT_ARRIVAL = (-2380, 0, 0), (-2010, 0, 0)
VAULT_BOSS_AT, VAULT_LOG_AT = (584, 0, 0), (2220, 0, 0)
CAMP_BYPASS_GATE, CAMP_BYPASS_ARRIVAL = (1580, 1375, 0), (1580, 1005, 0)
DEEP_BYPASS_GATE, DEEP_BYPASS_ARRIVAL = (95, -1465, 0), (95, -1095, 0)
BAZAAR_REQUEST_AT, BAZAAR_DONE_AT = (-1675, -1130, 0), (-1280, -1130, 0)
BAZAAR_GATE, BAZAAR_ARRIVAL = (-280, -1475, 0), (-280, -1105, 0)
SUNSPIRE_GATE, SUNSPIRE_ARRIVAL = (2180, -1470, 94), (2180, -1100, 94)
OUTLET_AT = (1680, 1030, 94)
MARKET_REQUEST_AT = (20, 1720, 40)
WATCH_SIGNAL_AT, WATCH_DONE_AT = (-2275, -1755, 36), (-2018, -1520, 36)
MARKET_GATE, MARKET_ARRIVAL = (589, 2050, 40), (589, 1680, 40)
WATCH_GATE, WATCH_ARRIVAL = (-1976, -1860, 36), (-1976, -1490, 36)


def npc(name, mesh, position):
    expedition.rig(name, "Townsfolk", mesh, position, -90, 171, prop=True)


def talk(label, prompt, guest, chapter, title, identifier, action, details, lines,
         *, after=(), gold=0, gear=None):
    cast = ((-225, -27, 0), (-119, -80, 0), (0, -110, 0), (121, -80, 0), (228, -29, 0))
    actor = story.dialogue(label, prompt, prompt, cast, (0, 155, 0), (18, -660, 363), (0, 19, 96),
                           57.0, identifier, action, story.entry(title, chapter, details),
                           tuple((guest if speaker is None else speaker, line) for speaker, line in lines),
                           required=after[0] if after else "None")
    actor.set_editor_property("additional_required_discoveries", list(after[1:]))
    actor.set_editor_property("reward_gold", gold)
    if gear:
        actor.set_editor_property("reward_gear", gear)
    return actor


def threshold(label, identifier, origin, inward, yaw, local_name, remote_name, remote_map, local_tag,
              remote_tag, *, unlocked_by=None, locked=None):
    authored = Passage(label, origin, inward, yaw, identifier, remote_map, remote_name, remote_tag, local_tag)
    _, gate, _ = gateway(authored, local_name)
    if unlocked_by:
        gate.set_editor_property("required_discovery", unlocked_by)
        gate.set_editor_property("locked_message", unreal.Text(locked))


def validate(world, routes, *, new_volume=False):
    nav = unreal.WBLevelTools
    yield from wait_for_navigation(world)
    if new_volume:
        volume = place(unreal.NavMeshBoundsVolume, "Pressure Vault Recast", unreal.Vector(0, 0, 160), unreal.Rotator())
        if not nav.configure_navigation_volume(volume, unreal.Vector(5900, 2550, 1020)):
            raise RuntimeError("Could not configure the Pressure Vault Recast bounds")
        yield from wait_for_navigation(world)
    else:
        volume = next((actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.NavMeshBoundsVolume)), None)
        if volume is None:
            raise RuntimeError(f"Missing the authored Recast bounds in {world.get_name()}")
    tiles, projected = nav.build_navigation_for_start(volume, unreal.Vector(*routes[0][0]) + CAPSULE_OFFSET)
    if not tiles or not projected:
        raise RuntimeError(f"Recast missed the initial side quest check in {world.get_name()}")
    yield from wait_for_navigation(world)
    for a, b in routes:
        outward = tidebreak.route_length(world, a, b)
        returning = tidebreak.route_length(world, b, a)
        unreal.log(f"AB_SIDEQUEST_RECAST {world.get_name()} {a} <-> {b}: {outward:.2f}/{returning:.2f} m")
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save the verified {world.get_name()}")


def pressure_vault():
    underdeep.shot_light(CAMP)
    industry.camera("Pressure Vault", "Pump Walk", (0, 0, 120), (2870, 1060, 560), 1, 86, -45, 1165)
    stone = underdeep.understone(CAMP)
    iron, bronze = industry.material("Metal_03"), industry.material("Bronze_01")
    underdeep.floor("Pressure Vault Entry Deck", (-2060, 0, 0), (1320, 740), stone)
    underdeep.floor("Retaining Channel Catwalk", (-884, 0, 0), (1120, 480), iron)
    underdeep.floor("Pressure Vault Pump Hall", (715, 0, 0), (2200, 1350), stone)
    underdeep.floor("Shift Register Dais", (2140, 0, 0), (820, 700), stone)
    industry.box("Pressure Vault Wellbed", (0, 0, -598), (5880, 3230, 100),
                 industry.material("Cliff_02_A"), collision=False)
    for side in (-1, 1):
        for name, x, y, width in (("Entry", -2060, 350, 1320), ("Channel", -883, 222, 1110),
                                 ("Pump Hall", 722, 656, 2170), ("Dais", 2150, 333, 800)):
            underdeep.clearance_guard(f"Vault {name} rail {side}", (x, side * y, 0), (width, 24), 104)
        for i, x in enumerate((-2270, -1330, -350, 682, 1740, 2320), 1):
            if side < 0 and i in (4, 5):
                continue
            industry.prop(f"Vault Rock Rib {side}/{i}", f"{underdeep.ROCKS}/SM_Rock_0{1 + i % 5}",
                          (x, side * (875 if side < 0 else 910), -500),
                          (890, 574, 982 + 74 * (i % 3)), 90 * (i % 4))
        for i, x in enumerate((5, 1134), 1):
            industry.box(f"Vault Pressure Pump Plinth {side}/{i}", (x, side * 477, 29),
                         (285, 212, 58), iron)
            industry.prop(f"Vault Pressure Pump {side}/{i}", f"{industry.STATION_MESH}/interior_Set/SM_Gear_Machine_0{i}",
                          (x, side * 477, 58), (257, 199, 256), 90)
            underdeep.glow(f"Vault Pump Lamp {side}/{i}", (x, side * 402, 247),
                           (255, 164, 85) if side < 0 else (124, 174, 230), 23, 665)
    for label, x, y in (("Entry Stop", -2670, 357), ("Archive Stop", 2525, 339)):
        underdeep.clearance_guard(label, (x, 0, 0), (27, 2 * y), 104)
    for side in (-1, 1):
        for label, x, y_start, y_end in (("West Chamber Wing", -369, 244, 645),
                                         ("East Chamber Wing", 1787, 348, 645)):
            underdeep.clearance_guard(f"Vault {label} {side}", (x, side * (y_start + y_end) / 2, 0),
                                      (25, y_end - y_start), 104)
    industry.prop("Pressure Vault Entry Arch", f"{underdeep.RUINS}/SM_Medium_Arch_01_A",
                  (-1490, 0, 0), (96, 610, 390))
    industry.prop("Pressure Vault Register Arch", f"{underdeep.RUINS}/SM_Medium_Arch_01_A",
                  (1810, 0, 0), (115, 580, 363))
    industry.box("Vault Register Lectern", (2405, 0, 48), (143, 173, 96), bronze)
    industry.prop("Vault Shift Ledger", f"{industry.STATION_MESH}/interior_Set/SM_Papers_Folded_01",
                  (2405, 0, 96), (101, 82, 8))
    underdeep.glow("Vault Register Lamp", (2400, 42, 206), (255, 196, 127), 32, 681)
    underdeep.glow("Vault Inspection Lamp", (-2110, -147, 270), (255, 193, 107), 32, 675)

    boss = place(story.native("ABPartyBattleEncounter"), "The Gauge Keeper Challenge",
                 unreal.Vector(*VAULT_BOSS_AT) + CAPSULE_OFFSET, unreal.Rotator())
    boss.get_editor_property("bounds").set_box_extent(unreal.Vector(133, 244, 114))
    for name, value in {
        "encounter_id": VAULT_BOSS, "enemy_name": unreal.Text("Gauge Keeper"),
        "enemy_health": 139, "enemy_power": 13, "gold_reward": 92,
        "use_battle_camera": True, "use_surge_cycle": True,
        "focused_attack_name": unreal.Text("Piston drive"), "party_attack_name": unreal.Text("Pressure vent"),
        "defeat_exit_text": unreal.Text("Regroup at the pressure gauges"),
    }.items():
        boss.set_editor_property(name, value)
    clips = {f"enemy_{field}": f"{ruins.GOLEM}/Animations/AS_StoneGolem_{take}"
             for field, take in (("idle", "idle1"), ("attack", "attack1"), ("hit", "gethit1"))}
    ruins.native_foe(boss, "Gauge Keeper", (1120, 0, 0), f"{ruins.GOLEM}/Mesh/SKM_StoneGolem", 235, 90, clips)
    ruins.discovery("Pressure Vault Shift Register", VAULT_LOG, VAULT_LOG_AT, "Read the shift register",
                    "Pressure Vault shift register", "Pressure Vault",
                    "The vault doors failed when the lamps fell dark in the last eclipse. The register gives the "
                    "sequence for the independent relief line to Deepway. Return it to Lysa in Lantern Camp.",
                    after=VAULT_REQUEST, cleared=VAULT_BOSS, single_use=True)
    ruins.arrival("Pressure Vault Default Arrival", "DefaultArrival", VAULT_ARRIVAL)
    threshold("Lantern Camp Return Sluice", "pressure-vault.to-lantern-camp", VAULT_GATE, VAULT_ARRIVAL,
              0, "Pressure Vault", "Lantern Camp", CAMP.package, "PressureVault.FromLanternCamp",
              "LanternCamp.FromPressureVault")


def lantern_camp():
    npc("Lamplighter Lysa", "Pell", (-1510, 1215, 0))
    talk("Lysa's request", CAMP_REQUEST_AT, "Lysa", "Lantern Camp", "The lamps below", VAULT_REQUEST,
         "Speak to Lamplighter Lysa", "Find the shift register in the Pressure Vault below Cookfire Hollow. "
         "The pressure keeper is still moving. Bring the register back to Lysa.", (
             (None, "My great-grandmother kept this camp open in the last eclipse. The relief vault was shut after she died."),
             (0, "You have an independent line all the way to Deepway. Can it still carry people?"),
             (None, "If I have the old shift register. Take the sluice behind the cookfire and watch for the gauge keeper."),
         ))
    talk("Lysa's turn-in", CAMP_DONE_AT, "Lysa", "Lantern Camp", "The relief passage", VAULT_DONE,
         "Give Lysa the register", "Lysa reopened the relief passage between Watchman's Traverse and Deepway's "
         "Closed Toll Hall. She paid the company and gave them a reinforced vest.", (
             (None, "They put the relief gate on a separate spring so another eclipse couldn't trap both roads."),
             (2, "Keep a lamp at each end. If the main walk floods, the camp still has a way out."),
             (None, "Take the relief crew's vest. Watchman's Traverse is open from this side and from the old toll hall."),
         ), after=(VAULT_REQUEST, VAULT_LOG), gold=110, gear="ironreach.inspector-vest")
    threshold("Lantern Camp Pressure Sluice", "lantern-camp.to-pressure-vault", CAMP_VAULT_GATE, CAMP_VAULT_ARRIVAL,
              90, "Lantern Camp", "Pressure Vault", VAULT, "LanternCamp.FromPressureVault",
              "PressureVault.FromLanternCamp", unlocked_by=VAULT_REQUEST, locked="Lysa in the Resting Bay has the sluice key.")
    threshold("Watchman's Relief Passage", "lantern-camp.relief-to-deepway", CAMP_BYPASS_GATE, CAMP_BYPASS_ARRIVAL,
              270, "Lantern Camp", "Deepway Gate", DEEPWAY.package, "LanternCamp.FromDeepwayRelief",
              "DeepwayGate.FromLanternRelief", unlocked_by=VAULT_DONE, locked="Bring Lysa the Pressure Vault register.")


def deepway_gate():
    threshold("Closed Toll Hall Relief Passage", "deepway-gate.relief-to-lantern", DEEP_BYPASS_GATE,
              DEEP_BYPASS_ARRIVAL, 90, "Deepway Gate", "Lantern Camp", CAMP.package,
              "DeepwayGate.FromLanternRelief", "LanternCamp.FromDeepwayRelief", unlocked_by=VAULT_DONE,
              locked="Lysa at Lantern Camp needs the Pressure Vault register to reopen this passage.")


def saffron_bazaar():
    npc("Water Factor Nim", "Shopkeeper", (-1478, -986, 0))
    talk("Nim's request", BAZAAR_REQUEST_AT, "Nim", "Saffron Bazaar", "Three days of water", WATER_REQUEST,
         "Speak to Water Factor Nim", "Compare the Drawworks tally and Flood Archive in the Sunken Cistern. "
         "Find the marked relief outlet at Sunspire's Last Reservoir and bring Nim the route.", (
             (None, "We need three days of drinking water in the square. The old relief channel could fill the jars."),
             (3, "How can we tell the drinking line from the floodways?"),
             (None, "Read the Drawworks tally and the Flood Archive below. Follow their markings to the outlet at Sunspire's reservoir."),
         ))
    talk("Nim's turn-in", BAZAAR_DONE_AT, "Nim", "Saffron Bazaar", "The water road reopened", WATER_DONE,
         "Show Nim the marked outlet", "Nim opened the relief road from Saffron Bazaar to the west face of Sunspire's "
         "reservoir embankment. The water carriers can use it in both directions.", (
             (None, "That is our drinking line. I'll send the water crews before the first jars are empty."),
             (4, "Keep the road clear beyond the bridge. People in the trees will need the same water."),
             (None, "The road gate is behind the market stalls. Use it whenever you have to come this way again."),
         ), after=(WATER_REQUEST, WATER_OUTLET), gold=120, gear="ironreach.conductor-staff")
    threshold("Bazaar Relief Water Road", "saffron-bazaar.relief-to-sunspire", BAZAAR_GATE, BAZAAR_ARRIVAL,
              90, "Saffron Bazaar", "Sunspire Crossing", SUNSPIRE, "SaffronBazaar.FromSunspireRelief",
              "SunspireCrossing.FromBazaarRelief", unlocked_by=WATER_DONE, locked="Speak to Nim at the Spice Yard.")


def sunspire_reservoir():
    threshold("Sunspire Relief Water Road", "sunspire-crossing.relief-to-bazaar", SUNSPIRE_GATE, SUNSPIRE_ARRIVAL,
              90, "Sunspire Crossing", "Saffron Bazaar", BAZAAR, "SunspireCrossing.FromBazaarRelief",
              "SaffronBazaar.FromSunspireRelief", unlocked_by=WATER_DONE, locked="Nim needs the marked outlet before reopening the water road.")
    talk("Relief Outlet Sequence", OUTLET_AT, "", "Sunspire Crossing", "The drinking-water outlet", WATER_OUTLET,
         "Copy the relief outlet markings", "The old tallies pick this gate for drinking water. It supplies the cistern "
         "separately from the flood drains, with a road for carrying jars back west. Report to Nim in the Bazaar.", (
             (1, "The Drawworks tally gives us the three brass marks. That matches the outlet the archivist drew."),
             (3, "Copy the marks and the way back. Nim can get the water crews here by the service road."),
         ), after=(WATER_REQUEST, "ashara.sunken-cistern.drawworks", "ashara.sunken-cistern.flood-archive"))
    industry.prop("Sunspire Relief Outlet Plate", f"{industry.STATION_MESH}/Modular/SM_Large_Gear_01_A",
                  (1600, 1145, 94), (106, 54, 153), 180)


def rainmarket():
    npc("Seed Keeper Rill", "Shopkeeper", (44, 1885, 40))
    talk("Rill's request", MARKET_REQUEST_AT, "Rill", "Rainmarket", "A warning before the river turns", FLOOD_REQUEST,
         "Speak to Seed Keeper Rill", "Read the Flood Gauge in Vinewater Basin and the Root Archive at Root Temple. "
         "Take the warning sequence to Estuary Watch and hand it to Warden Eda.", (
             (None, "We have seed for one replanting. If the river turns while the boats are coming in, we'll lose it all."),
             (1, "We can carry the warning downriver, if you know when the water will turn."),
             (None, "The basin gauge shows how high it reached, and the root archive has the old eclipse warning. Take both to Eda."),
         ))
    threshold("Rainmarket Seed Landing", "rainmarket.ferry-to-estuary", MARKET_GATE, MARKET_ARRIVAL,
              270, "Rainmarket", "Estuary Watch", WATCH.path, "Rainmarket.FromEstuaryFerry",
              "EstuaryWatch.FromRainmarketFerry", unlocked_by=FLOOD_DONE, locked="Warden Eda must reopen the seed ferry.")
    industry.prop("Rainmarket Ferry Landing Crates", "/Game/Townsmith/Meshes/Props/SM_Crate_A_02",
                  (340, 2072, 40), (102, 82, 94))
    industry.prop("Rainmarket Seed Boat", f"{tidebreak.POWELL}/SM_Boat_NN_17a",
                  (560, 2335, -72), (392, 148, 123), 180)


def estuary_watch():
    npc("Warden Eda", "Pell", (-2025, -1360, 36))
    talk("Estuary Warning Table", WATCH_SIGNAL_AT, "", "Estuary Watch", "The seed ferry warning", FLOOD_SIGNAL,
         "Set the warning flags", "The gauge and old warning together call for an early crossing. Tell Eda the first flag is set.", (
             (4, "The gauge marks a reversal as high as the old ferry steps. The archive calls for a warning before the first bell."),
             (0, "Raise the flag now. Eda can send the seed boat while it still has a clear channel."),
         ), after=(FLOOD_REQUEST, "verdanth.vinewater-basin.flood-gauge", "verdanth.root-temple.root-archive"))
    industry.prop("Estuary Warning Chart", f"{industry.STATION_MESH}/interior_Set/SM_Papers_Folded_01",
                  (-2414, -1840, 117), (99, 91, 7))
    industry.box("Estuary Warning Chart Box", (-2414, -1840, 76), (116, 118, 80), industry.material("Wooden_01"))
    talk("Eda's turn-in", WATCH_DONE_AT, "Eda", "Estuary Watch", "The seed ferry sails", FLOOD_DONE,
         "Report the flags to Warden Eda", "Eda reopened the seed ferry between the Pilot Landing and Rainmarket's "
         "Seed Exchange. The seed chests are moving ahead of the river reversal.", (
             (None, "I have the warning. The crew can make one trip before the river pulls the other way."),
             (2, "Load the seed chests first. We'll handle the road if anyone gets left behind."),
             (None, "I've opened both landings for your company. Take a mail vest from the wardens' lockers."),
         ), after=(FLOOD_SIGNAL,), gold=140, gear="ironreach.rail-mail")
    threshold("Estuary Pilot Seed Ferry", "estuary-watch.ferry-to-rainmarket", WATCH_GATE, WATCH_ARRIVAL,
              90, "Estuary Watch", "Rainmarket", MARKET.path, "EstuaryWatch.FromRainmarketFerry",
              "Rainmarket.FromEstuaryFerry", unlocked_by=FLOOD_DONE,
              locked="Set the warning flags and speak to Warden Eda before boarding.")
    industry.prop("Estuary Seed Boat", f"{tidebreak.POWELL}/SM_Boat_NN_17a",
                  (-1990, -2030, -72), (392, 148, 123), 0)


def commission():
    if not ASSETS.does_asset_exist(VAULT) and (not LEVELS.new_level(VAULT, False) or not LEVELS.save_current_level()):
        raise RuntimeError(f"Could not create {VAULT}")
    routes = (
        (VAULT, pressure_vault, ((VAULT_ARRIVAL, VAULT_GATE), (VAULT_ARRIVAL, VAULT_BOSS_AT), (VAULT_BOSS_AT, VAULT_LOG_AT))),
        (CAMP.package, lantern_camp, (((-1540, 330, 0), CAMP_REQUEST_AT), (CAMP_REQUEST_AT, CAMP_DONE_AT),
                                     (CAMP_REQUEST_AT, CAMP_VAULT_ARRIVAL), (CAMP_VAULT_ARRIVAL, CAMP_VAULT_GATE),
                                     (CAMP_DONE_AT, CAMP_BYPASS_ARRIVAL), (CAMP_BYPASS_ARRIVAL, CAMP_BYPASS_GATE))),
        (DEEPWAY.package, deepway_gate, (((-230, 0, 0), DEEP_BYPASS_ARRIVAL), (DEEP_BYPASS_ARRIVAL, DEEP_BYPASS_GATE))),
        (BAZAAR, saffron_bazaar, (((-970, 122, 0), BAZAAR_REQUEST_AT), (BAZAAR_REQUEST_AT, BAZAAR_DONE_AT),
                                (BAZAAR_DONE_AT, BAZAAR_ARRIVAL), (BAZAAR_ARRIVAL, BAZAAR_GATE))),
        (SUNSPIRE, sunspire_reservoir, (((2210, 0, 94), SUNSPIRE_ARRIVAL), (SUNSPIRE_ARRIVAL, SUNSPIRE_GATE),
                                      (SUNSPIRE_ARRIVAL, OUTLET_AT))),
        (MARKET.path, rainmarket, (((140, -185, 40), MARKET_REQUEST_AT), (MARKET_REQUEST_AT, MARKET_ARRIVAL),
                                   (MARKET_ARRIVAL, MARKET_GATE))),
        (WATCH.path, estuary_watch, (((-1620, -200, 50), WATCH_SIGNAL_AT), (WATCH_SIGNAL_AT, WATCH_DONE_AT),
                                     (WATCH_DONE_AT, WATCH_ARRIVAL), (WATCH_ARRIVAL, WATCH_GATE))),
    )
    for package, build, checks in routes:
        world = world_for(package)
        yield from wait_for_navigation(world)
        if package == VAULT:
            world.get_world_settings().set_editor_property("default_game_mode", industry.asset(industry.GAME_MODE).generated_class())
        build()
        yield from validate(world, checks, new_volume=package == VAULT)
    unreal.log("AB_REGIONAL_SIDEQUESTS_COMMISSION_OK")


if __name__ == "__main__":
    operation = commission()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_delta):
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
