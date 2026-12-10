"""Commission the Eldervale trail clues and optional journal discoveries."""

from dataclasses import dataclass
import json
from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional_trailheads import ACTORS, ASSETS, CAPSULE_OFFSET, LEVELS, place, world_for

REGION = "/Game/Aetherbound/World/Eldervale"
KEEP = f"{REGION}/HighcrestCastle/Keep/L_HighcrestKeep"
CABIN = f"{REGION}/ZeppelinStation/Cabin/L_ZeppelinCabin"


@dataclass(frozen=True)
class Discovery:
    id: str
    level: str
    title: str
    location: str
    details: str
    sites: tuple[tuple[int, int, int], ...]
    anchor: str = ""
    podium: bool = True
    sign_yaw: int = 125


LANDMARKS = (
    Discovery(
        "eldervale.elderboom.roadstone", f"{REGION}/Elderboom/L_Elderboom",
        "Elderboom roadstone", "Elderboom Village",
        "The lowest scratches mark the highest spring flood. Each year the village adds a notch "
        "for the day the road to Whisperwood dries enough for the first cart.",
        ((-500, 340, 0), (-600, 530, 0), (-465, 610, 0), (-320, 480, 0)),
        "elderboom.to-whisperwood",
    ),
    Discovery(
        "eldervale.whisperwood.birch-trail", f"{REGION}/Whisperwood/L_Whisperwood",
        "Birch trail marker", "Whisperwood Forest",
        "Two crossed branches mark the old walking road. Foresters left the wider gaps for carts "
        "and kept the narrow path open for travellers when the river flooded.",
        ((690, 250, 0), (630, 45, 0), (600, 450, 0), (485, 380, 0)),
        "Whisperwood.FromElderboom",
    ),
    Discovery(
        "eldervale.faymere.ferry", f"{REGION}/Faymere/L_Faymere",
        "Ferry tally", "Faymere River Village",
        "The ferry keeper carved one line for each crossing and crossed out the unpaid fares. "
        "The last three lines record the stones ferried here for the bridge.",
        ((-190, -530, 0), (380, -440, 0), (-430, -245, 0), (365, 339, 0)),
        "faymere.to-highcrest",
    ),
    Discovery(
        "eldervale.highcrest.terrace", f"{REGION}/Highcrest/L_Highcrest",
        "Terrace inscription", "Highcrest Capital",
        "The terrace inscription names the river masons and forest carpenters who built the Marble "
        "Stair. It asks travellers to leave a space at the fountain for anyone who climbed on foot.",
        ((-17700, 11370, 7794), (-17560, 11130, 7794), (-17725, 10645, 7794)),
        sign_yaw=42,
    ),
    Discovery(
        "eldervale.catacombs.keepers", f"{REGION}/Crownfall/ForgottenCatacombs/L_ForgottenCatacombs",
        "Keepers' ledger", "Forgotten Catacombs",
        "The book lists the names of the Keepers who tended the burial lamps. One last note asks "
        "the next Keeper to use the service ladder and leave the processional clear.",
        ((3650, -90, -266), (3565, 108, -266)), podium=False, sign_yaw=90,
    ),
    Discovery(
        "eldervale.keep.archive", KEEP, "Garrison roll", "Highcrest Keep",
        "An old roll names the watch assigned to the river road. The final entry sends two guards "
        "to Crownfall and asks them to bring the missing roadstone rubbing home.",
        ((1510, 835, 94),), podium=False, sign_yaw=90,
    ),
    Discovery(
        "eldervale.zeppelin.chart", CABIN, "Pilot's chart", "Zeppelin Cabin",
        "The chart marks the bridge, Highcrest's ridge and the Crownfall tower as bearings. "
        "Beyond the eastern edge, the pilot has written a single word: Ironreach.",
        ((555, -35, 94),), podium=False, sign_yaw=90,
    ),
)


def native_actors(kind):
    return [actor for actor in ACTORS.get_all_level_actors() if actor.get_class().get_name() == kind]


def at_start(tag):
    start, = [actor for actor in ACTORS.get_all_level_actors() if isinstance(actor, unreal.PlayerStart)
              and str(actor.get_editor_property("player_start_tag")) == tag]
    return start.get_actor_location()


def anchor_position(anchor):
    if not anchor:
        return unreal.Vector()
    if "." in anchor and anchor.split(".", 1)[1].startswith("From"):
        return at_start(anchor)
    gate, = [actor for actor in native_actors("ABTravelExit")
             if str(actor.get_editor_property("exit_id")) == anchor]
    return gate.get_actor_location()


def choose_site(world, landmark):
    nav = unreal.WBLevelTools
    extent = unreal.Vector(75, 75, 210)
    origin = anchor_position(landmark.anchor)
    default = nav.project_navigation_point(world, at_start("DefaultArrival"), extent)
    if default is None:
        raise RuntimeError(f"No Recast navigation at the default arrival in {landmark.location}")
    interactions = native_actors("ABTravelExit") + native_actors("ABBuildingDoor")
    for xyz in landmark.sites:
        candidate = origin + unreal.Vector(*xyz)
        point = nav.project_navigation_point(world, candidate, extent)
        if point is None or (point - candidate).length2d() > 65:
            continue
        if any((point - actor.get_actor_location()).length() < 315 for actor in interactions):
            continue
        route = nav.find_navigation_path(world, default, point)
        if route and route.is_valid() and not route.is_partial():
            return point, round(route.get_path_length(), 1)
    raise RuntimeError(f"No reachable, clear marker site for {landmark.id} near {origin}")


def prop(label, mesh, material, position, scale):
    actor = place(unreal.StaticMeshActor, label, position, unreal.Rotator())
    component = actor.static_mesh_component
    component.set_static_mesh(mesh)
    component.set_material(0, material)
    component.set_collision_profile_name("NoCollision")
    unreal.WBLevelTools.set_component_navigation(component, False)
    actor.set_actor_scale3d(scale)


def build_marker(world, landmark):
    point, path_cm = choose_site(world, landmark)
    label = f"Discovery {landmark.title}"
    kind = unreal.load_class(None, "/Script/Aetherbound.ABDiscoveryMarker")
    marker = place(kind, label, point + CAPSULE_OFFSET, unreal.Rotator())
    marker.set_editor_property("discovery_id", landmark.id)
    entry = unreal.ABDiscoveryEntry()
    entry.set_editor_property("title", unreal.Text(landmark.title))
    entry.set_editor_property("location", unreal.Text(landmark.location))
    entry.set_editor_property("details", unreal.Text(landmark.details))
    marker.set_editor_property("entry", entry)
    stone = unreal.load_asset("/Game/Crownfall/Assets/AltarAssets/MI_BrickStone")
    trim = unreal.load_asset("/Game/Crownfall/Assets/AltarAssets/MI_Gold")
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    if landmark.podium:
        prop(f"{label} Plinth", cube, stone, point + unreal.Vector(0, 0, 32), unreal.Vector(.52, .52, .64))
        prop(f"{label} Cap", cube, trim, point + unreal.Vector(0, 0, 68), unreal.Vector(.45, .45, .09))
    sign_height = 117 if landmark.podium else 140
    sign = place(unreal.TextRenderActor, f"{label} Label", point + unreal.Vector(0, 0, sign_height),
                 unreal.Rotator(pitch=36, yaw=landmark.sign_yaw))
    lettering = sign.get_editor_property("text_render")
    lettering.set_text(unreal.Text(landmark.title))
    lettering.set_world_size(17.0)
    lettering.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
    lettering.set_text_render_color(unreal.Color(237, 220, 156, 255))
    if not LEVELS.save_current_level():
        raise RuntimeError(f"Could not save the discovery in {landmark.location}")
    return {"floor_cm": [point.x, point.y, point.z], "path_from_default_cm": path_cm}


def commission():
    report = {}
    for landmark in LANDMARKS:
        if not ASSETS.does_asset_exist(landmark.level):
            raise RuntimeError(f"Commission {landmark.level} before its landmark")
        world = world_for(landmark.level)
        yield
        report[landmark.id] = build_marker(world, landmark)
        unreal.log(f"AB_ELDERVALE_DISCOVERY_SITE {landmark.id} {report[landmark.id]}")
    output = Path(unreal.Paths.project_saved_dir()) / "FabImport"
    output.mkdir(parents=True, exist_ok=True)
    (output / "EldervaleDiscoveryCommission.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    unreal.log(f"AB_ELDERVALE_DISCOVERY_COMMISSION_OK {len(report)} landmarks")


def main():
    operation = commission()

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

    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    handle = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    main()
