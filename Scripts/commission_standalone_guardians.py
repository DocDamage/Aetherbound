"""Open the Sunspire quarry and Solkaris relay reliquary for two gear challenges."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commission_ashara as ashara
import commission_campaign_finale as finale
import commission_ironreach_industry as industry
from commission_guardian_vaults import Guardian, lamp, relic
from commission_late_guardian_vaults import Site, commission_sites, groundwork


QUARRY = ashara.REGIONS[4]
ELASMOTHERIUM = Guardian(
    QUARRY.map, "ashara.sunspire-crossing.elasmotherium-saxosum", "ElasmotheriumSaxosum",
    "Elasmotherium Saxosum", "Gilded_Filigree_Cuira", (-2420, 83, 0), (3030, -981, 94), (3720, -981, 96),
    (4320, -1010, 96), 265, 314, 17, 318, unreal.ABEnemySpell.STONE,
    "Basalt horn charge", "Quarry tremor", "Regroup at the Sunspire approach",
)
CLASTOMECHANUS = Guardian(
    finale.SOLKARIS, "solkaris.resonance-works.clastomechanus-angelus", "ClastomechanusAngelus",
    "Clastomechanus Angelus", "Mechanical_Relic_Blade", (-3070, 0, 270), (-1160, -1140, 82), (-1160, -1890, 82),
    (-1170, -2270, 82), 332, 374, 19, 202, unreal.ABEnemySpell.LIGHTNING,
    "Relay wheel sweep", "Resonance discharge", "Regroup at the receiving beacon",
)
STONE_YARD = Site(ELASMOTHERIUM, "Sunspire Stone Yard", (3290, -981, 96), (4260, -996, 96), (2010, 1102),
                  (1050, 0, 110), (8800, 3880, 1320), (250, 207, 153),
                  eye_offset=(-220, -1565, 1030), melee_target="Neck", sign_yaw=180)
RELAY = Site(CLASTOMECHANUS, "Relay Reliquary", (-1160, -1710, 82), (-1140, -2295, 82), (2490, 1280),
             (-55, -1020, 60), (7990, 4560, 1400), (132, 207, 234),
             eye_offset=(-200, -1670, 1020), melee_target="Pelvis")


def stone_yard(site):
    area = ashara.Area(QUARRY)
    floor, stone = industry.asset(ashara.SAND), industry.asset(ashara.STONE)
    # Give the quarry a separate approach outside the route from the existing relief gate.
    area.parapet("Far East Ridge Cap", (3227, 389, 94), (40, 2367), high=105)
    area.parapet("Far East Ridge Cap south return", (3227, -1379, 94), (40, 397), high=105)
    finale.bridge("Stone Yard quarry apron", site.guardian.junction, site.bridge_end, 548, floor, stone)
    finale.deck(site.title, site.center, site.size, floor)
    for side in (-1, 1):
        y = site.center[1] + side * 527
        industry.box(f"{site.title} retaining wall {side}", (4260, y, 152), (1990, 46, 112), stone)
    industry.box(f"{site.title} rear retaining wall", (5240, -996, 153), (46, 1050, 114), stone)
    for label, y in ((1950, -1222), (2470, -740)):
        area.prop(f"{site.title} quarry entrance pier {label}", f"{ashara.RUINS}/SM_Column_03",
                  (3285, y, 96), (104, 120, 325))
    industry.box(f"{site.title} entry lintel", (3285, -981, 431), (95, 612, 57), stone)
    industry.lettering(f"{site.title} sign", site.title, (3230, -981, 440), 180, 24)
    for label, y in ((1585, -1385), (2825, -608)):
        industry.box(f"{site.title} northern curb {label}", (3285, y, 145), (45, 278, 98), stone)
    for i, (x, y, size) in enumerate(((3500, -1386, 198), (4920, -1405, 240), (5070, -715, 162)), 1):
        area.prop(f"Unfinished quarry block {i}", f"{ashara.CANYON}/Cliff/SM_rock_02", (x, y, 94),
                  (size, size * .78, size * .62), 35 * i)
    industry.box("Stone Yard assayer pedestal", (5035, -1275, 148), (151, 132, 104), stone)
    lamp("Stone Yard assayer lamp", (5040, -1318, 333), 42, 550, (255, 214, 160))
    lamp("Stone Yard daylight bounce", (4260, -711, 482), 94, 1360, (251, 211, 168))
    industry.camera("Sunspire", site.title, (4260, -986, 237), (1005, 561, 500), 20, 88, -43, 1240)
    return relic("Gilded cuirass on the quarry assayer pedestal", ELASMOTHERIUM, (5035, -1275, 201), (112, 62, 118))


def relay_reliquary(site):
    bronze = industry.material("Bronze_01")
    groundwork(site, industry.material("Metal_03"), bronze, f"{finale.DRAGON}/SM_StoneworksPillar02")
    for index, x in enumerate((-2220, -130), 1):
        industry.prop(f"{site.title} coil cabinet {index}", "/Game/Alien_Biomass/Meshes/Wall_modules/SM_module_wall_04",
                      (x, -2740, 82), (228, 153, 318))
        lamp(f"{site.title} cabinet indicator {index}", (x, -2660, 344), 36, 480, (99, 207, 235))
    for index, x in enumerate((-1920, -370), 1):
        industry.prop(f"{site.title} sealed channel {index}", f"{industry.STATION_MESH}/interior_Set/SM_Pipe_05_A",
                      (x, -2830, 82), (126, 110, 348))
    industry.box("Reliquary insulated blade stand", (-162, -2120, 136), (189, 101, 108), bronze)
    lamp("Reliquary blade inspection light", (-180, -2080, 360), 42, 510, (233, 211, 159))
    return relic("Mechanical Relic Blade on the insulated stand", CLASTOMECHANUS, (-162, -2120, 191), (164, 48, 63))


def commission():
    yield from commission_sites(((STONE_YARD, stone_yard), (RELAY, relay_reliquary)), refresh=True)
    unreal.log("AB_STANDALONE_GUARDIAN_VAULTS_AUTHORED")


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


if __name__ == "__main__":
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    operation = commission()
    handle = unreal.register_slate_post_tick_callback(tick)
