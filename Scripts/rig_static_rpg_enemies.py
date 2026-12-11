"""Rig and animate the static models in the two RPG packs using Blender 5.3.

The coordinates in BODY_LAYOUTS are measured from each source pose in units of
model height. They describe joints in Blender's forward -Y view.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import traceback
from zipfile import ZipFile

import bpy
from mathutils import Matrix
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from animate_rigged_rpg_bosses import make_action
from prepare_encounter_intake import read_glb
from prepare_rigged_rpg_enemies import BOSSES, MONSTERS

MODELS = {
    "AbyssLord": (BOSSES, "Abyss_Lord_Demon", "upright"),
    "AzureDeathlord": (BOSSES, "Azure_Deathlord", "shrouded"),
    "IcebladeGuardian": (BOSSES, "Azure_Iceblade_Guardian", "upright"),
    "BloodboundBerserker": (BOSSES, "Bloodbound_Skeleton_Berserker", "bloodbound"),
    "CrimsonKnight": (BOSSES, "Crimson_Dark_Knight", "upright"),
    "CrouchingGoblin": (BOSSES, "Crouching_Goblin", "goblin"),
    "FourArmedWarlord": (BOSSES, "Goraktul_Four_Armed_Warlord", "warlord"),
    "HarvestButcher": (BOSSES, "Halloween_Butcher", "butcher"),
    "HeadlessHorseman": (BOSSES, "Headless_Horseman", "horse"),
    "HollowBoneHorror": (BOSSES, "Hollow_Bone_Horror", "bone"),
    "MutatedStalker": (BOSSES, "Mutated_Humanoid", "stalker"),
    "IronfangTiger": (BOSSES, "Neon_Ironfang_Tiger", "tiger"),
    "ShadowbaneArchon": (BOSSES, "Shadowbane_Archon", "archon"),
    "ShardboundWraith": (BOSSES, "Shardbound_Wraith", "wraith"),
    "SkeletonKnight": (BOSSES, "Skeleton_Knight", "shield"),
    "SkullLich": (BOSSES, "Skull_Lich_Villain", "lich"),
    "WailingHorror": (BOSSES, "The_Wailing_Horror", "wailing"),
    "BlackOrc": (MONSTERS, "Black_orc", "blackorc"),
    "CrimsonHellhound": (MONSTERS, "Crimson_Eyed_hell_hou", "hound"),
    "FireDemon": (MONSTERS, "Fire_demon_hell_ho", "demon"),
    "OrcExecutioner": (MONSTERS, "Orc_monster", "executioner"),
    "GildedMonkeyKing": (MONSTERS, "monkey_king", "monkey"),
}

# Pelvis, chest, neck, crown, the three arm joints, then the hip, knee and ankle.
BODY_LAYOUTS = {
    "upright": (.47, .69, .83, .94, ((.17, -.02, .75), (.20, -.04, .58), (.20, -.09, .45)),
                ((.085, .01, .46), (.09, -.035, .27), (.10, .015, .07))),
    "shrouded": (.40, .62, .74, .90, ((.16, -.04, .66), (.20, -.09, .54), (.21, -.09, .43)), None),
    "bloodbound": (.44, .64, .81, .91, ((.16, -.03, .68), (.235, -.06, .56), (.245, -.19, .55)),
                   ((.10, .0, .44), (.18, -.06, .28), (.18, .06, .08))),
    "goblin": (.36, .64, .77, .94, ((.21, .01, .64), (.29, -.11, .40), (.33, -.21, .24)),
               ((.13, .11, .39), (.23, -.03, .27), (.24, .035, .08))),
    "warlord": (.43, .65, .81, .94, ((.25, .015, .67), (.34, -.04, .47), (.32, -.095, .30)),
                ((.11, .025, .44), (.14, -.05, .24), (.21, .045, .06))),
    "butcher": (.38, .66, .83, .96, ((.22, .01, .76), (.27, -.08, .52), (.26, -.10, .42)),
                ((.10, .02, .39), (.14, -.035, .23), (.155, .01, .075))),
    "bone": (.42, .65, .76, .92, ((.21, -.055, .72), (.29, -.075, .49), (.34, -.10, .30)),
             ((.09, .02, .42), (.14, -.05, .25), (.17, .045, .065))),
    "archon": (.42, .65, .78, .94, ((.17, -.11, .71), (.20, -.13, .52), (.23, -.16, .39)),
               ((.08, -.08, .42), (.12, -.13, .22), (.135, -.08, .06))),
    "wraith": (.35, .60, .76, .95, ((.20, -.10, .66), (.26, -.09, .45), (.29, -.15, .28)), None),
    "shield": (.48, .66, .81, .96, ((.15, .00, .74), (.21, -.05, .55), (.22, -.15, .49)),
               ((.095, .035, .48), (.13, -.045, .28), (.16, .0, .075))),
    "lich": (.42, .65, .81, .96, ((.15, -.09, .73), (.28, -.11, .73), (.38, -.13, .74)), None),
    "wailing": (.46, .66, .82, .97, ((.13, -.05, .82), (.22, -.07, .58), (.33, -.11, .38)),
                ((.08, .015, .45), (.14, -.06, .26), (.16, .01, .065))),
    "blackorc": (.43, .66, .81, .95, ((.24, .0, .73), (.35, -.10, .55), (.28, -.23, .49)),
                 ((.15, .025, .45), (.18, -.08, .23), (.21, .035, .065))),
    "demon": (.41, .65, .80, .96, ((.17, -.03, .74), (.22, -.08, .55), (.23, -.105, .39)),
               ((.095, .025, .43), (.115, -.08, .25), (.15, .02, .075))),
    "executioner": (.42, .64, .78, .93, ((.22, .025, .71), (.28, -.055, .51), (.25, -.15, .39)),
                    ((.12, .03, .42), (.15, -.08, .23), (.19, .035, .075))),
    "monkey": (.34, .57, .70, .87, ((.19, -.015, .59), (.23, -.04, .42), (.264, -.073, .37)),
                ((.08, .04, .36), (.13, -.06, .20), (.13, .02, .065))),
}


def skeleton(shape):
    layout = {"Root": ((0, 0, 0), (0, 0, .09), None)}

    def chain(names, positions, parent):
        for index, name in enumerate(names):
            layout[name] = positions[index], positions[index + 1], parent
            parent = name

    def lateral(points, sign):
        return [(x * sign, y, z) for x, y, z in points]

    def extend(points, delta):
        return [*points, tuple(a + b for a, b in zip(points[-1], delta))]

    if shape == "stalker":
        chain(("Pelvis", "Chest", "Head"), ((0, .23, .56), (0, -.07, .76), (0, -.23, .79), (0, -.38, .90)), "Root")
        arms = {
            "L": ((.163, -.126, .81), (.315, -.105, .53), (.43, -.285, .13), (.49, -.33, .04)),
            "R": ((-.16, -.118, .80), (-.30, -.112, .51), (-.40, -.29, .12), (-.48, -.33, .043)),
        }
        legs = {
            "L": ((.087, .23, .58), (.23, .105, .35), (.37, .42, .26), (.408, .355, .041), (.415, .306, .027)),
            "R": ((-.093, .219, .59), (-.194, -.14, .36), (-.035, .099, .228), (-.08, -.064, .046), (-.18, -.15, .025)),
        }
        for side in ("L", "R"):
            chain((f"UpperArm.{side}", f"Forearm.{side}", f"Hand.{side}"), arms[side], "Chest")
            chain((f"Thigh.{side}", f"Shin.{side}", f"Foot.{side}", f"Toe.{side}"), legs[side], "Pelvis")
        return layout

    if shape in {"horse", "tiger", "hound"}:
        body = {
            "horse": ((0, .20, .52), (0, -.18, .55), (0, -.32, .72), (0, -.45, .63), (0, -.49, .58)),
            "tiger": ((0, .30, .63), (0, -.48, .65), (0, -.68, .69), (0, -.89, .58), (0, -.93, .51)),
            "hound": ((0, .28, .63), (0, -.31, .71), (0, -.47, .77), (0, -.61, .69), (0, -.63, .59)),
        }[shape]
        chain(("Pelvis", "Chest", "Neck", "Jaw"), body, "Root")
        hip, front = body[0], body[1]
        limb_width = {"horse": .115, "tiger": .195, "hound": .145}[shape]
        for side, sign in (("L", 1), ("R", -1)):
            front_leg = ((limb_width, front[1] - .035, front[2]), (limb_width, front[1] - .085, .34),
                         (limb_width, front[1] - .076, .12), (limb_width, front[1] - .12, .04))
            back_leg = ((limb_width, hip[1], hip[2]), (limb_width, hip[1] - .09, .35),
                        (limb_width, hip[1] + .06, .17), (limb_width, hip[1] + .022, .04))
            chain((f"FrontThigh.{side}", f"FrontShin.{side}", f"FrontPaw.{side}"), lateral(front_leg, sign), "Chest")
            chain((f"Thigh.{side}", f"Shin.{side}", f"Foot.{side}"), lateral(back_leg, sign), "Pelvis")
        tail_length = {"horse": .46, "tiger": .90, "hound": .63}[shape]
        chain(("Tail", "TailTip"), ((0, hip[1]+.11, hip[2]), (0, (hip[1]+tail_length)/2, hip[2]-.18),
                                    (0, tail_length, hip[2]-.30)), "Pelvis")
        if shape == "horse":
            chain(("RiderChest", "RiderHead"), ((0, .01, .61), (0, .01, .85), (0, .01, .99)), "Chest")
            for side, sign in (("L", 1), ("R", -1)):
                points = ((.14, .015, .82), (.155, -.045, .71), (.12, -.14, .67), (.12, -.2, .665))
                chain((f"UpperArm.{side}", f"Forearm.{side}", f"Hand.{side}"), lateral(points, sign), "RiderChest")
        return layout

    pelvis, chest, neck, crown, arm, leg = BODY_LAYOUTS[shape]
    lean = -.075 if shape in {"wraith", "lich", "archon"} else 0
    chain(("Pelvis", "Chest", "Head"), ((0, 0, pelvis), (0, lean, chest), (0, lean, neck), (0, lean, crown)), "Root")
    if not leg:
        chain(("Hem",), ((0, .04, pelvis-.12), (0, .08, .09)), "Root")
    for side, sign in (("L", 1), ("R", -1)):
        joints = arm
        if side == "R":
            joints = {
                "bloodbound": ((.18, -.02, .72), (.24, -.045, .82), (.25, -.115, .90)),
                "butcher": ((.19, -.06, .74), (.26, -.14, .50), (.27, -.23, .62)),
                "executioner": ((.20, -.02, .67), (.25, -.06, .47), (.29, -.19, .36)),
            }.get(shape, arm)
        if shape == "monkey" and side == "L":
            joints = ((.15, -.025, .56), (.26, -.055, .53), (.30, -.11, .60))
        chain((f"UpperArm.{side}", f"Forearm.{side}", f"Hand.{side}"),
              lateral(extend(joints, (.025, -.049, -.035)), sign), "Chest")
        if leg:
            chain((f"Thigh.{side}", f"Shin.{side}", f"Foot.{side}"),
                  lateral(extend(leg, (0, -.08, -.045)), sign), "Pelvis")
        if shape == "warlord":
            outer = ((.19, .065, .77), (.31, .03, .67), (.31, -.035, .54), (.35, -.07, .45))
            chain((f"UpperExtra.{side}", f"LowerExtra.{side}", f"ExtraHand.{side}"), lateral(outer, sign), "Chest")
        if shape in {"archon", "demon"}:
            wing = ((.12, .065, .70), (.31, .10, .88), (.49 if shape == "archon" else .65, .15, .76))
            chain((f"Wing.{side}", f"WingTip.{side}"), lateral(wing, sign), "Chest")
    return layout


def skin(mesh, layout, height, shape, body_bias=None):
    data = bpy.data.armatures.new(mesh.name + " Skeleton")
    rig = bpy.data.objects.new(mesh.name + " Rig", data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (head, tail, parent) in layout.items():
        bone = data.edit_bones.new(name)
        bone.head = [component * height for component in head]
        bone.tail = [component * height for component in tail]
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")

    # Smooth weights are restricted to plausible body regions before the four strongest are normalized.
    vertices = np.empty(len(mesh.data.vertices) * 3, dtype=np.float32)
    mesh.data.vertices.foreach_get("co", vertices)
    positions = vertices.reshape((-1, 3)) / height
    x, y, z = positions.T
    joints = [joint for joint in layout if joint != "Root"]
    values = np.empty((len(positions), len(joints)), dtype=np.float32)
    for index, name in enumerate(joints):
        start, end, _ = layout[name]
        start = np.asarray(start, dtype=np.float32)
        span = np.asarray(end, dtype=np.float32) - start
        fraction = np.clip(((positions - start) @ span) / (span @ span), 0, 1)
        distance = np.linalg.norm(positions - start - fraction[:, None] * span, axis=1)
        weight = 1 / (distance + .032) ** 4
        if name.endswith((".L", ".R")):
            near_side = x if name.endswith(".L") else -x
            weight *= np.clip((near_side + .045) / .075, .005, 1)
        if name.startswith(("UpperArm", "Forearm", "Hand", "UpperExtra", "LowerExtra", "ExtraHand")):
            lateral_limit = .04 if shape in {"bloodbound", "blackorc", "monkey", "shield", "horse"} else .08
            weight *= np.clip((np.abs(x) - lateral_limit) / .085, .015, 1)
            if shape in {"upright", "wraith", "lich", "shield", "archon", "shrouded"}:
                weight *= np.clip((.19 - y) / .09, .015, 1)
            if shape == "stalker":
                weight *= np.maximum(np.clip((-.165 - y) / .07, .001, 1), np.clip((z - .20) / .16, 0, 1))
        if shape == "stalker" and name.startswith(("Thigh", "Shin", "Foot", "Toe")):
            weight *= np.clip((y + .25) / .065, .001, 1)
        if name.startswith("Wing"):
            weight *= np.clip((np.abs(x)-.19) / .14, .01, 1) * np.clip((y+.05)/.10, .02, 1)
        if name.startswith(("Head", "RiderHead")):
            weight *= np.clip((z - start[2] + .105) / .11, .003, 1)
        if body_bias:
            weight *= body_bias(name, x, y, z)
        values[:, index] = weight

    groups = [mesh.vertex_groups.new(name=joint) for joint in joints]
    nearest = np.argpartition(values, -4, axis=1)[:, -4:]
    selected = np.take_along_axis(values, nearest, axis=1)
    selected /= selected.sum(axis=1, keepdims=True)
    for index, (indices, weights) in enumerate(zip(nearest, selected)):
        for assignment, weight in zip(indices, weights):
            if weight > .0001:
                groups[assignment].add([index], float(weight), "REPLACE")
    modifier = mesh.modifiers.new("Combat skin", "ARMATURE")
    modifier.object = rig
    mesh.parent = rig
    return rig


def motions(shape):
    strike = {"Chest": (8, 0, 14), "UpperArm.R": (-57, -2, 11), "Forearm.R": (14, 0, -5), "Head": (-3, 0, -10)}
    draw = {"Chest": (-5, -6, -13), "UpperArm.R": (14, -5, -14), "Forearm.R": (-32, 0, 0)}
    guard = {"Chest": (4, 0, -10), "Head": (8, 0, 5), "UpperArm.L": (-24, 4, -12), "Forearm.L": (-40, 0, -8)}
    magic = {"Chest": (-8, 0, 0), "Head": (-9, 0, 0), "UpperArm.L": (-31, -9, -10),
             "UpperArm.R": (-34, 9, 10), "Forearm.L": (-28, 0, 10), "Forearm.R": (-27, 0, -10)}
    if shape in {"hound", "tiger", "horse"}:
        draw = {"Chest": (-9, 0, -4), "Neck": (-23, 0, -5), "Jaw": (21, 0, 0), "Tail": (1, 10, -13)}
        strike = {"Chest": (9, 0, 5), "Neck": (24, 0, 9), "Jaw": (-17, 0, 0), "Tail": (-2, -12, 8)}
        guard = {"Chest": (4, 0, 0), "Neck": (-10, 0, 0), "Tail": (5, 3, -7)}
        magic = {"Neck": (-23, 0, 0), "Jaw": (18, 0, 0), "Chest": (-7, 0, 3), "Tail": (-10, 0, 15)}
        if shape == "horse":
            draw.update({"RiderChest": (-4, -6, -16), "UpperArm.R": (-35, 0, -14), "Forearm.R": (-35, 0, 5)})
            strike.update({"RiderChest": (8, -5, 24), "UpperArm.R": (-43, 7, 18), "Forearm.R": (21, 0, 13)})
    elif shape in {"bloodbound", "butcher", "executioner", "blackorc"}:
        draw.update({"UpperArm.R": (-39, -5, -19), "Forearm.R": (-18, 0, -12)})
        strike.update({"UpperArm.R": (-14 if shape == "bloodbound" else -29, 6, 24), "Forearm.R": (32, 2, 6)})
    elif shape == "goblin":
        draw = {"Chest": (-7, 0, -10), "UpperArm.R": (-20, -7, -8), "Forearm.R": (-33, 0, 1)}
        strike = {"Chest": (-3, 0, 11), "UpperArm.R": (-43, -2, 8), "Forearm.R": (-8, 0, 3), "Head": (4, 0, -6)}
    elif shape == "stalker":
        draw = {"Chest": (-8, 0, -9), "UpperArm.R": (-19, -4, -10), "Forearm.R": (-30, 0, 3),
                "UpperArm.L": (-18, -2, 9), "Forearm.L": (-23, 0, 0)}
        strike = {"Chest": (-3, 0, 9), "UpperArm.R": (-32, 3, 8), "UpperArm.L": (-28, -2, -9),
                  "Forearm.R": (-9, 0, 5), "Forearm.L": (-10, 0, 2)}
    elif shape in {"wailing", "bone"}:
        strike.update({"UpperArm.L": (-52, 1, -19), "Forearm.L": (-10, 0, 9), "Chest": (5, 0, 7)})
        draw.update({"UpperArm.L": (-36, -8, 4), "Forearm.L": (-30, 0, -8)})
    if shape == "warlord":
        strike.update({"UpperExtra.L": (-24, 4, 17), "UpperExtra.R": (-38, -4, -17), "LowerExtra.R": (-29, 0, 3)})
    if shape in {"archon", "demon"}:
        magic.update({"Wing.L": (-6, -19, 19), "Wing.R": (-6, 19, -19), "WingTip.L": (-9, -8, 0), "WingTip.R": (-9, 8, 0)})
    if shape == "monkey":
        draw["UpperArm.L"] = (-46, 2, -15)
        strike["UpperArm.L"] = (-28, 19, 11)
    hit = {"Chest": (-13, 2, -5)}
    if shape not in {"horse", "tiger", "hound"}:
        hit["Head"] = (-10, 0, 8)
    return {
        "Idle": [(1, {}), (22, {"Chest": (-2, 0, 1)}), (43, {"Chest": (1, 0, -1)}), (64, {})],
        "Attack": [(1, {}), (14, draw), (25, strike), (29, strike), (45, {})],
        "Hit": [(1, {}), (7, hit), (27, {})],
        "Guard": [(1, {}), (12, guard), (35, guard)],
        "Cast": [(1, {}), (16, {joint: tuple(a*.55 for a in turn) for joint, turn in magic.items()}), (33, magic), (53, {})],
    }


def stage(root, output, character):
    archive, model, shape = MODELS[character]
    member = f"models_glb/{model}.glb"
    with ZipFile(root / archive) as bundle:
        raw = bundle.read(member)
    scratch = output / "Sources"
    scratch.mkdir(exist_ok=True)
    source = scratch / f"{character}.glb"
    source.write_bytes(raw)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    mesh, = (obj for obj in bpy.context.scene.objects if obj.type == "MESH")
    mesh.name = f"SK_{character}"
    world_matrix = mesh.matrix_world.copy()
    mesh.parent = None
    mesh.matrix_world = Matrix.Identity(4)
    mesh.data.transform(world_matrix)
    floor = min(vertex.co.z for vertex in mesh.data.vertices)
    top = max(vertex.co.z for vertex in mesh.data.vertices)
    height = top - floor
    if not .5 < height < 5:
        raise ValueError(f"Invalid source scale {height:.2f}m for {character}")
    for vertex in mesh.data.vertices:
        vertex.co.z -= floor
    mesh.data.calc_loop_triangles()
    input_triangles = len(mesh.data.loop_triangles)
    if input_triangles > 150000:
        reduction = mesh.modifiers.new("Battle mesh reduction", "DECIMATE")
        reduction.ratio = 150000 / input_triangles
        bpy.context.view_layer.objects.active = mesh
        bpy.ops.object.modifier_apply(modifier=reduction.name)
    rig = skin(mesh, skeleton(shape), height, shape)
    rig.animation_data_create()
    scene = bpy.context.scene
    scene.render.fps = 30
    neutral = {bone.name: Matrix.Identity(4).decompose() for bone in rig.pose.bones}
    tracks = motions(shape)
    actions = {role: make_action(rig, f"A_{character}_{role}", keys, neutral) for role, keys in tracks.items()}

    def posed(action, frame):
        rig.animation_data.action = action
        scene.frame_set(frame)
        surface = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        coordinates = np.empty(len(surface.data.vertices) * 3, dtype=np.float32)
        surface.data.vertices.foreach_get("co", coordinates)
        return coordinates.reshape((-1, 3))

    rest = posed(actions["Idle"], 1)
    measurements = {}
    for role, frames in (("Attack", (14, 25, 29)), ("Hit", (7,)), ("Guard", (12,)), ("Cast", (16, 33))):
        poses = [posed(actions[role], frame) for frame in frames]
        displacement = max(float(np.linalg.norm(positions-rest, axis=1).max()) for positions in poses)
        depth = min(float(positions[:, 2].min()) for positions in poses)
        if not .024 * height < displacement < .95 * height or depth < -.075 * height:
            raise ValueError(f"{character} {role}: motion {displacement:.3f}m, floor {depth:.3f}m, height {height:.2f}m")
        measurements[role] = {"travel_cm": round(100 * displacement, 1), "min_floor_cm": round(100 * depth, 1)}
    rig.animation_data.action = None
    for take in actions.values():
        layer = rig.animation_data.nla_tracks.new()
        layer.name = take.name
        layer.strips.new(take.name, 1, take)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = rig
    path = output / f"{character}.glb"
    result = bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                                       export_animation_mode="NLA_TRACKS", export_frame_range=False,
                                       export_anim_slide_to_zero=True, export_all_influences=False)
    if result != {"FINISHED"}:
        raise RuntimeError(f"Could not export {character}: {result}")
    data, _ = read_glb(path.read_bytes())
    if len(data["skins"]) != 1 or len(data["animations"]) != len(tracks):
        raise ValueError(f"Incomplete skin or clips in {character}")
    clips = {role: {"source": "Aetherbound rig and keyframes", "seconds": (keys[-1][0] - 1) / 30}
             for role, keys in tracks.items()}
    mesh.data.calc_loop_triangles()
    return {"archive": archive, "member": member, "sha256": hashlib.sha256(raw).hexdigest(), "regional": True,
            "clips": clips, "qa": {"height_cm": round(height * 100, 1), "poses": measurements,
                                   "source_triangles": input_triangles, "battle_triangles": len(mesh.data.loop_triangles)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("characters", nargs="*", choices=tuple(MODELS))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(exist_ok=True, parents=True)
    manifest = args.output / "IntakeSources.json"
    catalog = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    failed = []
    for name in args.characters or MODELS:
        try:
            catalog[name] = stage(args.packs, args.output, name)
            manifest.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
            print(f"AB_RPG_STATIC_COMBAT_OK {name} {catalog[name]['qa']}", flush=True)
        except Exception:
            failed.append(name)
            traceback.print_exc()
    if failed:
        raise RuntimeError(f"Rigging failed for {', '.join(failed)}")


if __name__ == "__main__":
    main()
