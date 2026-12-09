"""Keep a hand-planted character's robe and body clear of the floor."""

import math

import bpy
import numpy as np
from mathutils import Quaternion, Vector

from hand_plants import Limb, contact_windows, curve_weight, key_matrix, smoothstep, translated, world_matrix


class GroundSkin:
    """Evaluate the skinned body and robe against the floor, including mixed skin weights."""

    def __init__(self, rig, meshes, bones, probes):
        def limb_names(parts):
            tips = [bones[f"{part}.{side}"] for part in parts for side in "lr"]
            return {bone.name for tip in tips for bone in (tip, *tip.children_recursive)}

        extremities = limb_names(("hand", "foot"))
        arms_and_feet = limb_names(("upper_arm", "foot"))
        to_rig = rig.matrix_world.inverted()
        inverse_bones = {b.name: b.matrix_local.inverted() for b in rig.data.bones if b.use_deform}
        self.up, self.floor = probes.up, probes.floor
        self.meshes = []
        for mesh in meshes:
            groups = {g.index: g.name for g in mesh.vertex_groups if g.name in inverse_bones}
            primary, all_body, influences = [], [], {}
            transform = to_rig @ mesh.matrix_world
            for vertex in mesh.data.vertices:
                own = [(groups[g.group], g.weight) for g in vertex.groups if g.group in groups and g.weight]
                if sum(weight for name, weight in own if name in extremities) >= .5:
                    continue
                slot = len(all_body)
                primary.append(sum(weight for name, weight in own if name in arms_and_feet) < .5)
                point = transform @ vertex.co
                all_body.append(point.dot(self.up) if not own else 0.0)
                total = sum(weight for _, weight in own)
                for name, weight in own:
                    ids, local = influences.setdefault(name, ([], []))
                    ids.append(slot)
                    xyz = inverse_bones[name] @ point
                    local.append(tuple(x * weight / total for x in (*xyz, 1.0)))
            if all_body:
                self.meshes.append((np.asarray(all_body), np.asarray(primary),
                                    [(name, np.asarray(ids), np.asarray(local))
                                     for name, (ids, local) in influences.items()]))
        if not self.meshes:
            raise ValueError("Body floor contact needs a skinned body surface.")

    def height(self, matrices, *, primary=False):
        nearest = math.inf
        for offsets, body, influences in self.meshes:
            heights = offsets.copy()
            for name, ids, local in influences:
                matrix = matrices[name]
                axis = np.asarray((*tuple(matrix.to_3x3().transposed() @ self.up), matrix.translation.dot(self.up)))
                heights[ids] += local @ axis
            nearest = min(nearest, float((heights[body] if primary else heights).min()))
        return nearest - self.floor


def aim_shoulders(matrices, spine, targets):
    """Lean from the lower spine to keep the supporting shoulder within wrist reach."""
    pivot = matrices[spine.name].translation
    rotation = Quaternion()
    for _ in range(10):
        for name, wrist, reach, strength in targets:
            shoulder = rotation @ (matrices[name].translation - pivot)
            destination = wrist - pivot
            length = shoulder.length * destination.length
            if length <= 1e-7 or (shoulder - destination).length <= reach:
                continue
            bound = (shoulder.length_squared + destination.length_squared - reach ** 2) / (2 * length)
            turn = shoulder.angle(destination, 0.0) - math.acos(max(-1.0, min(1.0, bound)))
            axis = shoulder.cross(destination)
            if axis.length > 1e-6 and turn > 0:
                rotation = Quaternion(axis, turn * strength) @ rotation
    limit = math.radians(34)
    if rotation.angle > limit:
        return Quaternion().slerp(rotation, limit / rotation.angle)
    return rotation


def fit_horizontal(matrices, targets, up):
    offset = Vector((0, 0, 0))
    for _ in range(8):
        for name, wrist, reach, strength in targets:
            delta = matrices[name].translation + offset - wrist
            vertical = delta.dot(up)
            planar = delta - up * vertical
            radius_sq = reach * reach - vertical * vertical
            if radius_sq > 0 and planar.length_squared > radius_sq:
                offset -= planar * ((1.0 - math.sqrt(radius_sq) / planar.length) * strength)
    return offset


def set_frame(scene, frame):
    base = math.floor(frame)
    scene.frame_set(base, subframe=frame - base)


def spread_contact(depths, radius):
    """Ease the lift around contact without lowering a required corrective value."""
    result = depths.copy()
    for offset in range(1, min(radius, len(depths) - 1) + 1):
        taper = 1.0 - smoothstep(offset / (radius + 1))
        result[:-offset] = np.maximum(result[:-offset], taper * depths[offset:])
        result[offset:] = np.maximum(result[offset:], taper * depths[:-offset])
    return result


def bend_direction(matrices, limb):
    shoulder, elbow, wrist = (matrices[p.name].translation for p in (limb.top, limb.middle, limb.tip))
    axis = (wrist - shoulder).normalized()
    bend = elbow - shoulder
    bend -= axis * axis.dot(bend)
    if bend.length < .0001:
        bend = matrices[limb.top.name].to_quaternion() @ Vector((0, 0, -1))
        bend -= axis * axis.dot(bend)
    return bend.normalized()


def solve_pose(base, contact, support, amount, spine, descendants, hands, feet, probes):
    up = probes.up
    moved = {name: translated(matrix, up * amount) for name, matrix in base.items()}
    hand_targets = []
    for side, hand in hands.items():
        strength = support[side]
        if strength:
            shoulder, elbow, wrist = (base[p.name].translation for p in (hand.top, hand.middle, hand.tip))
            reach = ((shoulder - elbow).length + (elbow - wrist).length) * .992
            hand_targets.append((hand.top.name, wrist.lerp(moved[hand.tip.name].translation, 1 - strength), reach, strength))
    horizontal = fit_horizontal(moved, hand_targets, up)
    moved = {name: translated(matrix, horizontal) for name, matrix in moved.items()}
    lean = aim_shoulders(moved, spine, hand_targets)
    pivot = moved[spine.name].translation
    lean_matrix = world_matrix(lean, pivot - lean @ pivot)
    for pose in descendants:
        moved[pose.name] = lean_matrix @ moved[pose.name]
    solved = dict(moved)
    for part, limbs in (("hand", hands), ("foot", feet)):
        for side, limb in limbs.items():
            tip = limb.tip.name
            original, shifted = base[tip], moved[tip]
            height = contact[part, side]
            strength = (support[side] if part == "hand"
                        else 1.0 - smoothstep((height * probes.scale - .015) / .16))
            goal = shifted.translation.lerp(original.translation, strength)
            rotation = shifted.to_quaternion().slerp(original.to_quaternion(), strength)
            minimum = (.0025 if part == "hand" else .004) / probes.scale
            floor_goal = max(minimum, height) if strength > .999 else minimum
            pole = bend_direction(moved, limb)
            for _ in range(7):
                solved.update(limb.solve(moved, goal, rotation, up, pole))
                error = floor_goal - probes.height((part, side), solved)
                if error <= .00002 and (strength < .999 or abs(error) <= .00002):
                    break
                goal += up * error
    return solved, lean.angle


def bake_body_floor(rig, meshes, bones, probes, entries, frames, fps):
    scene = bpy.context.scene
    hips = rig.pose.bones[bones["hips"].name]
    spine = rig.pose.bones[bones["spine"].name]
    surface = GroundSkin(rig, meshes, bones, probes)
    windows = contact_windows(entries)
    hands = {side: Limb(rig, bones, "hand", side) for side in "lr"}
    feet = {side: Limb(rig, bones, "foot", side) for side in "lr"}
    descendants = [spine, *spine.children_recursive]
    snapshots, samples, contacts, supports = [], [], [], []
    for i, frame in enumerate(frames):
        set_frame(scene, frame)
        matrices = {p.name: p.matrix.copy() for p in rig.pose.bones}
        snapshots.append(matrices)
        samples.append(surface.height(matrices, primary=True))
        contacts.append({(part, side): probes.height((part, side), matrices)
                         for part in ("hand", "foot") for side in "lr"})
        phase = i / (len(frames) - 1)
        supports.append({side: max((curve_weight(phase, a, b, .018) for a, b in intervals), default=0.0)
                         for side, intervals in windows.items()})
        if i + 1 < len(frames):
            set_frame(scene, (frame + frames[i + 1]) / 2)
            sample = surface.height({p.name: p.matrix for p in rig.pose.bones}, primary=True)
            samples[-1] = min(samples[-1], sample)
    safe = .012 / probes.scale
    lift = spread_contact(np.maximum(0, safe - np.asarray(samples)), max(1, round(fps * .065)))
    maximum_lean = 0.0
    for repeat in range(4):
        solved, residual = [], []
        for base, contact, support, amount in zip(snapshots, contacts, supports, lift):
            if amount > 1e-8:
                matrices, angle = solve_pose(base, contact, support, amount, spine, descendants, hands, feet, probes)
                maximum_lean = max(maximum_lean, angle)
            else:
                matrices = base
            solved.append(matrices)
            residual.append(max(0.0, .005 / probes.scale - surface.height(matrices)))
        if max(residual) < .0002:
            break
        if repeat < 3:
            lift += spread_contact(np.asarray(residual), max(1, round(fps * .04)))

    previous = {}
    joints = [spine, *(pose for limb in (*hands.values(), *feet.values()) for pose in (limb.top, limb.middle, limb.tip))]
    keyed = {hips.path_from_id("location"), *(pose.path_from_id("rotation_quaternion") for pose in joints)}
    for frame, matrices in zip(frames, solved):
        set_frame(scene, frame)
        key_matrix(hips, matrices[hips.name], matrices[hips.parent.name] if hips.parent else None,
                   previous, frame, "location")
        for pose in joints:
            key_matrix(pose, matrices[pose.name], matrices[pose.parent.name], previous, frame)
    animation = rig.animation_data
    for layer in animation.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(animation.action_slot)
            if bag:
                for curve in bag.fcurves:
                    if curve.data_path in keyed:
                        for point in curve.keyframe_points:
                            point.interpolation = "LINEAR"
    return {"largestLiftM": round(float(lift.max()) * probes.scale, 4),
            "largestSpineLeanDeg": round(math.degrees(maximum_lean), 2)}


def refine_floor_subframes(rig, bones, probes, frames):
    """Split an interval where quaternion interpolation briefly drops a planted limb under the floor."""
    scene = bpy.context.scene
    up = probes.up
    limbs = {(part, side): Limb(rig, bones, part, side) for part in ("hand", "foot") for side in "lr"}
    corrections = []
    for low, high in zip(frames, frames[1:]):
        middle = (low + high) / 2
        set_frame(scene, middle)
        matrices = {p.name: p.matrix.copy() for p in rig.pose.bones}
        heights = {key: probes.height(key, matrices) for key in limbs}
        needs = [key for key, height in heights.items() if height * probes.scale < .0009]
        if not needs:
            continue
        for key in needs:
            limb = limbs[key]
            wrist = matrices[limb.tip.name]
            position = wrist.translation.copy()
            pole = bend_direction(matrices, limb)
            target = (.0025 if key[0] == "hand" else .004) / probes.scale
            position += up * (target - heights[key])
            for _ in range(7):
                solved = matrices | limb.solve(matrices, position, wrist.to_quaternion(), up, pole)
                difference = target - probes.height(key, solved)
                if abs(difference) < .000015:
                    break
                position += up * difference
            corrections.append((middle, limb, solved))
    for frame, limb, matrices in corrections:
        set_frame(scene, frame)
        for pose in (limb.top, limb.middle, limb.tip):
            # Keep the inserted midpoint in the same quaternion hemisphere as the evaluated track.
            reference = {pose.name: pose.rotation_quaternion.copy()}
            key_matrix(pose, matrices[pose.name], matrices[pose.parent.name], reference, frame)
    animation = rig.animation_data
    for layer in animation.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(animation.action_slot)
            if bag:
                for curve in bag.fcurves:
                    for point in curve.keyframe_points:
                        point.interpolation = "LINEAR"
    return len(corrections)
