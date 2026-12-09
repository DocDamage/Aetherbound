"""Bake ground contact onto the retargeted action for explicitly timed hand plants."""

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector


# A small allowance covers interpolation and float precision in the exported skin.
CLEARANCE_M = 0.0020


def contact_windows(entries):
    windows = {"l": [], "r": []}
    for side, spans in entries.items():
        if side not in windows:
            raise ValueError("handPlants sides must be 'l' or 'r'.")
        for start, end in spans:
            if not 0 <= start < end <= 1 or (windows[side] and start <= windows[side][-1][1]):
                raise ValueError("handPlants spans must be ordered, disjoint intervals between 0 and 1.")
            windows[side].append((start, end))
    if not any(windows.values()):
        raise ValueError("handPlants needs at least one support interval.")
    return windows


def smoothstep(value):
    value = min(1.0, max(0.0, value))
    return value * value * (3.0 - 2.0 * value)


def curve_weight(phase, start, end, fade):
    return smoothstep((phase - start + fade) / fade) * smoothstep((end - phase + fade) / fade)


def world_matrix(rotation, position):
    matrix = rotation.to_matrix().to_4x4()
    matrix.translation = position
    return matrix


class SkinProbes:
    """Precompute weighted rest coordinates for the hand and foot skin."""

    def __init__(self, rig, meshes, bones):
        self.names = {}
        vertical = rig.matrix_world.to_3x3().transposed() @ Vector((0, 0, 1))
        self.scale = vertical.length
        self.up = vertical.normalized()
        self.floor = math.inf
        self.regions = {}
        for limb in ("hand", "foot"):
            for side in "lr":
                bone = bones[f"{limb}.{side}"]
                self.names[limb, side] = {bone.name, *(b.name for b in bone.children_recursive)}
        rig_inverse = rig.matrix_world.inverted()
        deforming = {b.name: b.matrix_local.inverted() for b in rig.data.bones if b.use_deform}
        for mesh in meshes:
            groups = {g.index: g.name for g in mesh.vertex_groups if g.name in deforming}
            sets = {tag: {index for index, name in groups.items() if name in names}
                    for tag, names in self.names.items()}
            if not any(sets.values()):
                continue
            modifiers = [mod for mod in mesh.modifiers if mod.show_viewport]
            if len(modifiers) != 1 or modifiers[0].type != "ARMATURE" or (
                modifiers[0].object != rig or modifiers[0].use_deform_preserve_volume
                or not modifiers[0].use_vertex_groups or modifiers[0].vertex_group
                or mesh.data.shape_keys
            ):
                raise ValueError("Hand planting needs a fixed mesh with one linear armature modifier.")
            to_rig = rig_inverse @ mesh.matrix_world
            for vertex in mesh.data.vertices:
                point = to_rig @ vertex.co
                self.floor = min(self.floor, point.dot(self.up))
                weights = {g.group: g.weight for g in vertex.groups if g.group in groups and g.weight > 0}
                for tag, indexes in sets.items():
                    if sum(weights.get(i, 0) for i in indexes) < 0.5:
                        continue
                    positions, influences = self.regions.setdefault(tag, ([], {}))
                    slot = len(positions)
                    positions.append(point)
                    total = sum(weights.values())
                    for i, weight in weights.items():
                        name = groups[i]
                        ids, points = influences.setdefault(name, ([], []))
                        in_bone = deforming[name] @ point
                        ids.append(slot)
                        points.append((*in_bone, 1.0))
                        points[-1] = tuple(component * weight / total for component in points[-1])
        poses = rig.pose.bones
        self.regions = {tag: (len(points), [(poses[name], np.asarray(ids), np.asarray(positions))
                                          for name, (ids, positions) in weights.items()])
                        for tag, (points, weights) in self.regions.items()}
        if any(tag not in self.regions for tag in self.names):
            raise ValueError("Hand planting needs weighted hand and foot surfaces on both sides.")

    def height(self, tag, matrices):
        size, influences = self.regions[tag]
        heights = np.zeros(size)
        for pose, indices, local in influences:
            matrix = matrices[pose.name] if pose.name in matrices else pose.matrix
            axis = np.asarray((*tuple(matrix.to_3x3().transposed() @ self.up), matrix.translation.dot(self.up)))
            heights[indices] += local @ axis
        return float(heights.min()) - self.floor


class Limb:
    def __init__(self, rig, bones, part, side):
        roles = ("upper_arm", "forearm", "hand") if part == "hand" else ("thigh", "shin", "foot")
        self.top, self.middle, self.tip = (rig.pose.bones[bones[f"{role}.{side}"].name] for role in roles)
        self.descendants = self.tip.children_recursive
        if self.middle.parent != self.top or self.tip.parent != self.middle:
            raise ValueError(f"Hand planting needs a direct two-bone chain for {self.tip.name}.")
        rest = self.tip.bone.matrix_local.to_quaternion()
        self.palm_forward = Vector((0, 1, 0))
        # Each pack rig models its hands with the underside oriented down in the rest pose.
        down = rest.inverted() @ (rig.matrix_world.to_quaternion().inverted() @ Vector((0, 0, -1)))
        down.y = 0
        self.palm_down = down.normalized()

    def flat_rotation(self, original, up):
        forward = original @ self.palm_forward
        forward -= up * forward.dot(up)
        if forward.length < 1e-4:
            forward = up.cross(original @ self.palm_forward.cross(self.palm_down))
        forward.normalize()
        down = -up
        local = Matrix((self.palm_forward.cross(self.palm_down), self.palm_forward, self.palm_down)).transposed()
        ground = Matrix((forward.cross(down), forward, down)).transposed()
        return (ground @ local.transposed()).to_quaternion()

    def elbow_poles(self, samples, fps):
        """Smooth the bend angle in a frame transported along the source limb."""
        axes, references, angles = [], [], []
        for matrices in samples:
            shoulder, elbow, wrist = (matrices[p.name].translation for p in (self.top, self.middle, self.tip))
            axis = (wrist - shoulder).normalized()
            bend = elbow - shoulder
            bend -= axis * axis.dot(bend)
            if axes:
                reference = axes[-1].rotation_difference(axis) @ references[-1]
            else:
                reference = bend.normalized() if bend.length > 1e-4 else axis.orthogonal().normalized()
            angle = math.atan2(axis.dot(reference.cross(bend)), reference.dot(bend)) if bend.length > 1e-4 else (
                angles[-1] if angles else 0.0
            )
            axes.append(axis)
            references.append(reference)
            angles.append(angle)
        filtered = smooth_samples(np.unwrap(angles), max(1, round(fps * .115)))
        return [math.cos(a) * ref + math.sin(a) * axis.cross(ref) for a, ref, axis in zip(filtered, references, axes)]

    def solve(self, matrices, position, rotation, up, pole):
        upper, lower, distal = (matrices[p.name] for p in (self.top, self.middle, self.tip))
        shoulder, elbow, wrist = (m.translation for m in (upper, lower, distal))
        first, second = elbow - shoulder, wrist - elbow
        reach = first.length + second.length - 0.0005
        offset = position - shoulder

        # Preserve the requested height if the wrist can reach it. Slide the
        # horizontal target toward the joint when the alternative is a stretched arm.
        vertical = max(-reach, min(reach, offset.dot(up)))
        horizontal = offset - up * offset.dot(up)
        radius = math.sqrt(max(0, reach * reach - vertical * vertical))
        if horizontal.length > radius:
            horizontal.length = radius
        displacement = horizontal + up * vertical
        if displacement.length < 1e-6:
            displacement = (wrist - shoulder).normalized() * 1e-6
        direction = displacement.normalized()
        distance = max(abs(first.length - second.length) + 1e-6, displacement.length)
        at = (first.length ** 2 - second.length ** 2 + distance ** 2) / (2 * distance)
        natural = (wrist - shoulder).normalized()
        bend = natural.rotation_difference(direction) @ pole
        elbow_target = shoulder + direction * at + bend.normalized() * math.sqrt(max(0, first.length ** 2 - at ** 2))
        tip_target = shoulder + direction * distance
        upper_rotation = first.rotation_difference(elbow_target - shoulder) @ upper.to_quaternion()
        lower_rotation = second.rotation_difference(tip_target - elbow_target) @ lower.to_quaternion()
        tip = world_matrix(rotation, tip_target)
        result = {self.top.name: world_matrix(upper_rotation, shoulder),
                  self.middle.name: world_matrix(lower_rotation, elbow_target), self.tip.name: tip}
        delta = tip @ distal.inverted()
        result.update((child.name, delta @ matrices[child.name]) for child in self.descendants)
        return result


def smooth_samples(values, radius):
    weights = np.arange(1, radius + 2)
    kernel = np.r_[weights, weights[-2::-1]]
    return np.convolve(np.pad(values, radius, mode="edge"), kernel / kernel.sum(), mode="valid")


def fit_reach(shift, limits):
    """Keep the body close to the source pose while giving each planted wrist room to reach."""
    shift = shift.copy()
    for _ in range(16):
        for center, radius, strength in limits:
            delta = shift - center
            distance = delta.length
            if distance > radius:
                shift -= delta * ((1.0 - radius / distance) * strength)
    return shift


def translated(matrix, shift):
    result = matrix.copy()
    result.translation += shift
    return result


def key_matrix(pose, desired, parent, previous, frame, path="rotation_quaternion"):
    local = pose.bone.convert_local_to_pose(
        desired, pose.bone.matrix_local, parent_matrix=parent,
        parent_matrix_local=pose.parent.bone.matrix_local, invert=True,
    ) if pose.parent else pose.bone.convert_local_to_pose(desired, pose.bone.matrix_local, invert=True)
    if path == "location":
        pose.location = local.translation
    else:
        rotation = local.to_quaternion()
        if pose.name in previous:
            rotation.make_compatible(previous[pose.name])
        previous[pose.name] = rotation.copy()
        pose.rotation_mode = "QUATERNION"
        pose.rotation_quaternion = rotation
    pose.keyframe_insert(data_path=path, frame=frame, group=pose.name)


def bake_hand_plants(rig, bones, probes, entries, frames, fps):
    """Pin the wrists in the timed supports and bake length-preserving limb rotations."""
    windows = contact_windows(entries)
    up = probes.up
    clearance = CLEARANCE_M / probes.scale
    scene = bpy.context.scene
    hips = rig.pose.bones[bones["hips"].name]
    hands = {side: Limb(rig, bones, "hand", side) for side in "lr"}
    feet = {side: Limb(rig, bones, "foot", side) for side in "lr"}
    poses = rig.pose.bones
    samples = []
    phases = np.linspace(0.0, 1.0, frames)
    for frame in range(1, frames + 1):
        scene.frame_set(frame)
        samples.append({pose.name: pose.matrix.copy() for pose in poses})
    poles = {limb.tip.name: limb.elbow_poles(samples, fps) for limb in (*hands.values(), *feet.values())}
    supports = {}
    for side, spans in windows.items():
        name = hands[side].tip.name
        supports[side] = []
        for start, end in spans:
            inside = [samples[i][name] for i, phase in enumerate(phases) if start <= phase <= end]
            if not inside:
                raise ValueError("A hand support interval is shorter than one bake frame.")
            middle = inside[len(inside) // 2]
            anchor = Vector(np.median([list(m.translation) for m in inside], axis=0))
            anchor -= up * anchor.dot(up)
            supports[side].append((start, end, anchor, hands[side].flat_rotation(middle.to_quaternion(), up)))

    fade = min(0.048, 0.16 * fps / (frames - 1))
    adjustments = []
    intentions = []
    for phase, matrices in zip(phases, samples):
        vertical_wants = []
        targets = {}
        limits = []
        for side, hand in hands.items():
            candidates = [(curve_weight(phase, span[0], span[1], fade), span) for span in supports[side]]
            strength, support = max(candidates, default=(0.0, None), key=lambda pair: pair[0])
            original = matrices[hand.tip.name]
            rotation = original.to_quaternion()
            if strength:
                _, _, anchor, planted_rotation = support
                rotation = rotation.slerp(planted_rotation, strength)
                palm = world_matrix(rotation, original.translation)
                delta = palm @ original.inverted()
                changed = dict(matrices)
                changed[hand.tip.name] = palm
                changed.update((child.name, delta @ matrices[child.name]) for child in hand.descendants)
                height = probes.height(("hand", side), changed)
                raise_by = clearance - height
                vertical_wants.append((strength, raise_by))
                vertical = original.translation.dot(up) + raise_by
                root = matrices[hand.top.name].translation
                elbow = matrices[hand.middle.name].translation
                reach = ((root - elbow).length + (elbow - original.translation).length) * .955
                limits.append((anchor + up * vertical - root, reach, strength))
                targets[side] = (strength, anchor, rotation)
            else:
                targets[side] = (0.0, None, rotation)
        intentions.append((targets, limits))
        total = sum(strength for strength, _ in vertical_wants)
        vertical = sum(strength * value for strength, value in vertical_wants) / max(1.0, total)
        adjustments.append(fit_reach(up * vertical, limits))
    radius = max(1, round(fps * .062))
    smoothed = np.array([smooth_samples(axis, radius) for axis in np.asarray(adjustments).T]).T
    lift = [fit_reach(Vector(shift), limits) for shift, (_, limits) in zip(smoothed, intentions)]

    previous = {}
    keyed = {hips.path_from_id("location")}
    for frame, (original, (targets, _), shift) in enumerate(zip(samples, intentions, lift), 1):
        scene.frame_set(frame)
        moved = {name: translated(matrix, shift) for name, matrix in original.items()}
        key_matrix(hips, moved[hips.name], original[hips.parent.name] if hips.parent else None,
                   previous, frame, "location")
        for part, limbs in (("hand", hands), ("foot", feet)):
            for side, limb in limbs.items():
                strength, anchor, rotation = targets[side] if part == "hand" else (0.0, None, moved[limb.tip.name].to_quaternion())
                wrist = moved[limb.tip.name]
                start = wrist.translation
                goal = start.copy()
                if strength:
                    goal = start.lerp(anchor + up * start.dot(up), strength)
                # Evaluate the knuckles and fingers as well as the palm. Wrist height alone
                # can leave a hovering glove or push fingertips through the plane.
                palm = world_matrix(rotation, start)
                delta = palm @ wrist.inverted()
                test = dict(moved)
                test[limb.tip.name] = palm
                test.update((child.name, delta @ moved[child.name]) for child in limb.descendants)
                height = probes.height((part, side), test)
                minimum = clearance if part == "hand" else 0.004 / probes.scale
                correction = minimum - height
                goal += up * max(correction, strength * correction)
                result = moved
                if (goal - start).length >= 1e-6 or strength:
                    for _ in range(8):
                        solve = limb.solve(moved, goal, rotation, up, poles[limb.tip.name][frame - 1])
                        result = moved | solve
                        error = minimum - probes.height((part, side), result)
                        if error <= 0.00003 and (strength < .999 or abs(error) <= 0.00003):
                            break
                        goal += up * error
                for pose in (limb.top, limb.middle, limb.tip):
                    keyed.add(pose.path_from_id("rotation_quaternion"))
                    key_matrix(pose, result[pose.name], result[pose.parent.name], previous, frame)

    animation = rig.animation_data
    for layer in animation.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(animation.action_slot)
            if bag:
                for curve in bag.fcurves:
                    if curve.data_path in keyed:
                        for point in curve.keyframe_points:
                            point.interpolation = "LINEAR"
    return {"supports": sum(map(len, windows.values())), "peakHipAdjustmentM": round(max(shift.length for shift in lift) * probes.scale, 3)}
