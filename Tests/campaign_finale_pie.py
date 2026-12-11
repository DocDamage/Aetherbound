"""Run the input-driven Nerathis-to-Ashlands finale scenario in PIE."""

from pathlib import Path
import time

import unreal


command = unreal.SystemLibrary.get_command_line().casefold()
mode = next(mode for mode in ("Run", "Finish", "Reload") if f"-abfinaletest={mode.casefold()}" in command)
world = "/Game/Aetherbound/World"
starting_map = (f"{world}/Nerathis/LanternSanctum/L_LanternSanctum" if mode == "Run"
                else f"{world}/Ashlands/EclipseCrucible/L_EclipseCrucible")
result = Path(unreal.Paths.project_saved_dir()).resolve() / "FinaleTests" / f"{mode}.result"
result.unlink(missing_ok=True)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert levels.load_level(starting_map)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
levels.editor_request_begin_play()
deadline = time.monotonic() + {"Run": 1800, "Finish": 750, "Reload": 60}[mode]


def finish(_):
    if not result.is_file() and time.monotonic() < deadline:
        return
    if not result.is_file() or result.read_text(encoding="utf-8-sig").strip() != "OK":
        unreal.log_error("Campaign finale verification failed. See the AB_CAMPAIGN_FINALE events.")
    unreal.unregister_slate_post_tick_callback(handle)
    levels.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(finish)
