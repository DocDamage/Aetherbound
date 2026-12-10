"""Start the same input-driven quest scenario used by the Development package."""

from pathlib import Path
import sys
import time

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
from commission_eldervale_discoveries import KEEP
from commission_forgotten_catacombs import CATACOMBS

command = unreal.SystemLibrary.get_command_line().lower()
assert "-abcatacombstest=run" in command or "-abcatacombstest=reload" in command
mode = "Reload" if "-abcatacombstest=reload" in command else "Run"
result = Path(unreal.Paths.project_saved_dir()).resolve() / "CatacombsTests" / f"{mode}.result"
if result.is_file():
    result.unlink()
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert levels.load_level(CATACOMBS if mode == "Reload" else KEEP)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
levels.editor_request_begin_play()
deadline = time.monotonic() + 360.0


def finish(_):
    if not result.is_file() and time.monotonic() < deadline:
        return
    if not result.is_file() or result.read_text(encoding="utf-8-sig").strip() != "OK":
        unreal.log_error("The Catacombs scenario failed or timed out. Check the AB_CATACOMBS_QUEST log entries.")
    unreal.unregister_slate_post_tick_callback(handle)
    levels.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()


handle = unreal.register_slate_post_tick_callback(finish)
