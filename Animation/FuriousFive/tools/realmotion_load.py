"""Load RealMotion Pro library clips onto its own Mixamo rig in Blender 5.3 and save each as a retarget source.

The Furious Five walk and run come from the add-on's "walking" and "running" clips:

    blender -b --factory-startup --python tools/realmotion_load.py -- realmotion walking running

writes realmotion/walking.blend and realmotion/running.blend, the files retargets/<slug>-locomotion.json read.
It needs the RealMotion Pro add-on (AnimationGen) installed in Blender's user scripts folder.

RealMotion Pro 1.57.6 was written for Blender 3.6-4.x and uses the legacy Action.fcurves API, which Blender 5
removed. LegacyFCurves below maps that API onto the layered action's first slot for this Blender session only;
the add-on itself is not modified.
"""
import json
import sys
from pathlib import Path

import addon_utils
import bpy

ADDON = "AnimationGen"


class LegacyFCurves:
    """Action.fcurves as Blender 4.x had it: the F-curves of the action's first slot."""

    def __init__(self, action):
        self.action = action

    def _bag(self, create):
        action = self.action
        if not action.slots:
            if not create:
                return None
            action.slots.new(id_type="OBJECT", name="Legacy Slot")
        if not action.layers:
            if not create:
                return None
            action.layers.new("Layer")
        layer = action.layers[0]
        if not layer.strips:
            if not create:
                return None
            layer.strips.new(type="KEYFRAME")
        return layer.strips[0].channelbag(action.slots[0], ensure=create)

    def _curves(self):
        bag = self._bag(False)
        return list(bag.fcurves) if bag else []

    def __iter__(self):
        return iter(self._curves())

    def __len__(self):
        return len(self._curves())

    def __bool__(self):
        return bool(self._curves())

    def new(self, data_path, index=0, action_group=""):
        return self._bag(True).fcurves.new(data_path, index=index)

    def find(self, data_path, index=0):
        bag = self._bag(False)
        return bag.fcurves.find(data_path, index=index) if bag else None

    def remove(self, fcurve):
        self._bag(False).fcurves.remove(fcurve)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    output, names = Path(args[0]), args[1:]
    output.mkdir(parents=True, exist_ok=True)
    if not hasattr(bpy.types.Action, "fcurves"):
        bpy.types.Action.fcurves = property(LegacyFCurves)
    if not addon_utils.enable(ADDON, default_set=True, persistent=False):
        raise RuntimeError(f"Could not enable {ADDON}")
    library = Path(bpy.utils.user_resource("SCRIPTS")) / "addons" / ADDON
    report = {}
    for name in names:
        bpy.ops.wm.open_mainfile(filepath=str(library / "AnimationMixamo.blend"), load_ui=False)
        scene, wm = bpy.context.scene, bpy.context.window_manager
        rig = next(obj for obj in scene.objects if obj.type == "ARMATURE")
        for obj in list(scene.objects):
            if obj is not rig:
                bpy.data.objects.remove(obj)
        if rig.animation_data:
            rig.animation_data.action = None
        rig.data.pose_position = "POSE"
        scene.rig_choise1 = "Mixamo"
        scene.target1_rig = rig
        scene.selected_bones_only = False
        scene.additional_scale = 0.0
        scene.frame_current = 1
        wm.my_previews_category = "ALL"
        wm.my_previews = f"{name}.png"
        bpy.context.view_layer.objects.active = rig
        result = bpy.ops.animationgen.load_animation()
        if result != {"FINISHED"}:
            raise RuntimeError(f"RealMotion Pro could not load {name}: {result}")
        action = rig.animation_data.action
        action.name = name
        # The add-on moves its keys without recalculating their handles, leaving every handle a whole frame long.
        # Blender then eases into and out of every key, so the motion jumps between frames instead of flowing.
        for slot in action.slots:
            for layer in action.layers:
                for strip in layer.strips:
                    bag = strip.channelbag(slot)
                    for curve in bag.fcurves if bag else ():
                        curve.update()
        start, end = action.frame_range
        hips = rig.pose.bones["mixamorig:Hips"]

        def hips_at(frame):
            scene.frame_set(int(frame))
            return rig.matrix_world @ hips.head

        first, last = hips_at(start), hips_at(end)
        fps = scene.render.fps / scene.render.fps_base
        report[name] = {
            "rig": rig.name, "fps": fps, "frames": [start, end], "seconds": (end - start) / fps,
            "hips_height_m": first.z, "travel_m": list(last - first),
            "speed_hips_per_s": (last - first).length / first.z / ((end - start) / fps),
        }
        scene.frame_set(1)
        path = output / f"{name.replace(' ', '-')}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True)
        report[name]["file"] = str(path)
        print("REALMOTION", name, json.dumps(report[name]))
    (output / "realmotion.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


main()
