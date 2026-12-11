"""Place the hometown residents and author their Cometforge dialogue in UE 5.8."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_coastal_hometown import HOMETOWN
from regional_trailheads import ACTORS, ASSETS, LEVELS, place, wait_for_navigation, world_for


SCRIPTS = f"{HOMETOWN.rsplit('/', 1)[0]}/Dialogue"
CHARACTERS = "/Game/Aetherbound/Characters/Townsfolk"
OATH = "oath-sworn"
OATH_CANON = "The Five have sworn their oath at the fountain and may take the inland road to Elderboom."
RESIDENTS = (
    {
        "key": "Mara", "name": "Mara, harbor keeper", "model": "HarborKeeper",
        "at": (-747, 410, 0), "yaw": 18, "height": 164,
        "persona": "You are Mara, the coastal hometown's elderly harbor keeper. Use plain, warm speech. "
                   "Talk like a person who checks tides and repairs moorings. Answer in one or two sentences. "
                   "Answer the question directly from the supplied facts about the quay. Keep the Five and their journey out of small talk.",
        "canon": [
            "Mara checks the tide against notches she cut in a pier post. Shifts of wind change the safe moorings.",
            "Before dawn, fishers mend their nets on the quay, then carry the first catch to the market stalls.",
        ],
        "greet": "Mind the wet boards. I’m Mara. If it ties up at this pier, I know its name.",
        "return": "Good to see you again. There’s a stretch of dry board beside me.",
        "eclipse": "There was a dark curve beside the sun. The old tide books say the planets lined up and "
                   "the eclipse held for three days when the Calamity came.",
        "road_before": "The road runs inland to Elderboom. Meet the others at the fountain before you take it.",
        "road_after": "You’ve sworn the oath. Leave by the inland road to Elderboom, and keep rain off your packs.",
        "ambient": "What is a morning on the quay like?",
        "fallback": "We mend the nets before the boats come in. After that, you can smell the catch all the way to market.",
    },
    {
        "key": "Orren", "name": "Orren, road warden", "model": "RoadWarden",
        "at": (708, -495, 0), "yaw": 150, "height": 176,
        "persona": "You are Orren, the coastal hometown's road warden. You keep trail signs clear and make dry "
                   "jokes about mud. Answer in one or two sentences using the supplied facts about your work. "
                   "Keep the Five and their journey out of small talk.",
        "canon": [
            "Orren checks that the waypost points toward Elderboom and clears fallen pine branches off the road.",
            "Boot prints collect beside the low stone walls after rain. Orren keeps the lane open for handcarts.",
        ],
        "greet": "Orren. I look after the road, which mostly means pulling pine branches out of it.",
        "return": "Back again. The waypost is still standing, if that’s what you came to check.",
        "eclipse": "I saw the light go flat while I was mending the waypost. One sign was enough to send word to the square.",
        "road_before": "You can see Elderboom’s sign from here. The road can wait until the Five have met at the fountain.",
        "road_after": "The Five have sworn their oath. Follow the marked lane past the pines to Elderboom.",
        "ambient": "What work do you do after a rainstorm?",
        "fallback": "I check the waypost first. Then I pull the fallen branches off the lane so the carts can get through.",
    },
)


def asset(path):
    value = ASSETS.load_asset(path)
    if not value:
        raise RuntimeError(f"Missing hometown resident asset {path}")
    return value


def entry(identifier, trigger, line, **properties):
    value = unreal.CometDialogueEntry()
    value.set_editor_property("id", identifier)
    value.set_editor_property("trigger", trigger)
    value.set_editor_property("lines", [line])
    for name, property_value in properties.items():
        value.set_editor_property(name, property_value)
    return value


def dialogue(resident):
    name = f"DA_{resident['key']}Dialogue"
    path = f"{SCRIPTS}/{name}"
    if ASSETS.does_asset_exist(path):
        script = asset(path)
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.CometforgeDialogueScript.static_class())
        script = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, SCRIPTS, unreal.CometforgeDialogueScript.static_class(), factory)
        if not script:
            raise RuntimeError(f"Could not create {path}")
    greet = unreal.CometTrigger.ON_GREET
    keyword = unreal.CometTrigger.ON_KEYWORD
    script.set_editor_property("entries", [
        entry("first-greeting", greet, resident["greet"], priority=10, blocked_by_flag="met", set_flag_on_fire="met"),
        entry("return-greeting", greet, resident["return"], required_flag="met"),
        entry("eclipse", keyword, resident["eclipse"], keywords=["sky"]),
        entry("before-oath", keyword, resident["road_before"], keywords=["Elderboom"], blocked_by_flag=OATH),
        entry("after-oath", keyword, resident["road_after"], keywords=["Elderboom"], required_flag=OATH,
              canon_fact=OATH_CANON, anchor_visibility=unreal.CometAnchorVisibility.WHEN_UNLOCKED),
    ])
    script.set_editor_property("always_canon", resident["canon"])
    banned = []
    for token in ("Calamity Heart", "Abyssal Reaper", "Nerathis"):
        guarded = unreal.CometBannedToken()
        guarded.set_editor_property("token", token)
        banned.append(guarded)
    script.set_editor_property("banned_until_flag", banned)
    script.set_editor_property("banned_phrases", ["as an AI", "language model", "quest complete", "the Five"])
    script.set_editor_property("deflection_lines", [resident["fallback"]])
    if not ASSETS.save_loaded_asset(script):
        raise RuntimeError(f"Could not save {path}")
    return script


def topic(question, *, local_model=False):
    value = unreal.ABResidentTopic()
    value.set_editor_property("question", unreal.Text(question))
    value.set_editor_property("uses_local_model", local_model)
    return value


def commission():
    world = world_for(HOMETOWN)
    resident_class = unreal.load_class(None, "/Script/Aetherbound.ABTownResident")
    existing = {str(actor.get_editor_property("resident_id")): actor for actor in ACTORS.get_all_level_actors()
                if actor.get_class() == resident_class}
    placed = []
    for data in RESIDENTS:
        key = f"hometown.{data['key'].lower()}"
        location = unreal.Vector(*data["at"])
        actor = existing.get(key) or place(resident_class, data["name"], location, unreal.Rotator(yaw=data["yaw"]))
        actor.set_actor_location(location, False, True)
        actor.set_actor_rotation(unreal.Rotator(yaw=data["yaw"]), True)
        actor.set_editor_property("resident_id", key)
        actor.set_editor_property("resident_name", unreal.Text(data["name"]))
        actor.set_editor_property("persona", data["persona"])
        actor.set_editor_property("dialogue", dialogue(data))
        actor.set_editor_property("topics", [topic("What did you see in the sky?"),
                                            topic("How do we get to Elderboom?"),
                                            topic(data["ambient"], local_model=True)])
        actor.set_editor_property("small_talk_fallback", unreal.Text(data["fallback"]))
        folder = f"{CHARACTERS}/{data['model']}"
        model = asset(f"{folder}/SK_{data['model']}")
        mesh = actor.get_editor_property("mesh")
        mesh.set_skeletal_mesh_asset(model)
        bounds = model.get_imported_bounds()
        scale = data["height"] / (2.0 * bounds.box_extent.z)
        mesh.set_relative_scale3d(unreal.Vector(scale, scale, scale))
        mesh.set_relative_location(unreal.Vector(0, 0, scale * (bounds.box_extent.z - bounds.origin.z)), False, True)
        placed.append(actor)

    yield from wait_for_navigation(world)
    extent = unreal.Vector(55, 55, 150)
    start = unreal.WBLevelTools.project_navigation_point(world, unreal.Vector(940, 200, 88), extent)
    if start is None:
        raise RuntimeError("Hometown Player Start did not project onto Recast")
    for actor in placed:
        position = actor.get_actor_location()
        projected = unreal.WBLevelTools.project_navigation_point(world, position, extent)
        path = unreal.WBLevelTools.find_navigation_path(world, start, projected) if projected is not None else None
        if not path or not path.is_valid() or path.is_partial() or (projected - position).length2d() > 48:
            raise RuntimeError(f"No walkable approach for {actor.get_actor_label()}")
        unreal.log(f"AB_HOMETOWN_RESIDENT_NAV {actor.get_actor_label()} {path.get_path_length():.0f} cm")
    if not LEVELS.save_current_level():
        raise RuntimeError("Could not save the hometown residents")
    unreal.log(f"AB_HOMETOWN_RESIDENTS_COMMISSION_OK {len(placed)}")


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
