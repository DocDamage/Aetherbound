"""Run the Nerathis ruins' input-driven Development scenario in PIE."""

from pathlib import Path
import time

import unreal


command = unreal.SystemLibrary.get_command_line().casefold()
assert "-abnerathistest=run" in command or "-abnerathistest=reload" in command
mode = "Reload" if "-abnerathistest=reload" in command else "Run"
result = Path(unreal.Paths.project_saved_dir()).resolve() / "NerathisTests" / f"{mode}.result"
result.unlink(missing_ok=True)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
starting_map = ("/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom" if mode == "Reload"
                else "/Game/Aetherbound/World/Nerathis/WreckLanding/L_WreckLanding")
assert levels.load_level(starting_map)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
levels.editor_request_begin_play()
deadline = time.monotonic() + 760


def finish(_):
    if not result.is_file() and time.monotonic() < deadline:
        return
    if not result.is_file() or result.read_text(encoding="utf-8-sig").strip() != "OK":
        unreal.log_error("Nerathis verification failed. See the AB_NERATHIS_RUINS log entries.")
    unreal.unregister_slate_post_tick_callback(handle)
    levels.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(finish)
