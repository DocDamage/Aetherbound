"""Update spell schools and creature voices on the existing encounter actors."""

from pathlib import Path
import sys
import traceback

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commission_frostheim import VAULT, WARDEN
from commission_regional_encounters import ACTORS, ENCOUNTER, LEVELS, PROFILES, SPELLS, VOICES, WORLD, identifier, profile_id, world_for


def author():
    assignments = []
    for section, template, roster in PROFILES:
        actors = {}
        for model, *_ in roster:
            values = {}
            if spell := SPELLS.get(model):
                values["enemy_spell"] = getattr(unreal.ABEnemySpell, spell)
            if voice := VOICES.get(model):
                values["enemy_voice"] = getattr(unreal.ABEnemyVoice, voice)
            if values:
                actors[profile_id(template, model)] = values
        if actors:
            assignments.append((WORLD + section, actors))
    assignments.append((VAULT, {WARDEN: {"enemy_voice": unreal.ABEnemyVoice.DRACONIC}}))
    counts = {"enemy_spell": 0, "enemy_voice": 0}
    for package, entries in assignments:
        world_for(package)
        yield
        actors = {identifier(actor): actor for actor in ACTORS.get_all_level_actors() if actor.get_class() == ENCOUNTER}
        dirty = False
        for key, values in entries.items():
            actor = actors[key]
            if "enemy_spell" in values and not actor.get_editor_property("enemy_cast"):
                raise RuntimeError(f"No spell animation assigned to {key}")
            for field, value in values.items():
                counts[field] += 1
                if actor.get_editor_property(field) != value:
                    actor.modify()
                    actor.set_editor_property(field, value)
                    dirty = True
        if dirty and not LEVELS.save_current_level():
            raise RuntimeError(f"Could not save {package}")
    unreal.log(f"AB_ENCOUNTER_CUES_AUTHORED spells={counts['enemy_spell']} voices={counts['enemy_voice']}")


if __name__ == "__main__":
    task = author()
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)

    def tick(_):
        if task.gi_running:
            return
        try:
            next(task)
            return
        except StopIteration:
            pass
        except Exception:
            unreal.log_error(traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)
