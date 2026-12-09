"""Let long hair and tails turn along the floor before lifting the whole character."""

import math
import bpy
import numpy as np
from mathutils import Vector

from hand_plants import key_matrix, world_matrix


class FloorRegion:
    """Cache the bind positions used to evaluate a selected set of skin vertices."""

    def __init__(self, rig, meshes, names, threshold=.3):
        self.names = set(names)
        self.count = 0
        self.groups = []
        inv = rig.matrix_world.inverted()
        rest = {bone.name: bone.matrix_local.inverted() for bone in rig.data.bones if bone.use_deform}
        for mesh in meshes:
            names = {group.index: group.name for group in mesh.vertex_groups if group.name in rest}
            to_rig = inv @ mesh.matrix_world
            groups = {}
            for vertex in mesh.data.vertices:
                influences = [(names[w.group], w.weight) for w in vertex.groups if w.group in names and w.weight]
                if sum(w for name, w in influences if name in self.names) < threshold:
                    continue
                point = to_rig @ vertex.co
                total = sum(w for _, w in influences)
                for name, weight in influences:
                    ids, coords = groups.setdefault(name, ([], []))
                    ids.append(self.count)
                    coords.append(np.array((*tuple(rest[name] @ point), 1.0)) * (weight / total))
                self.count += 1
            self.groups.extend((name,np.asarray(ids),np.asarray(coords)) for name,(ids,coords) in groups.items())

    def separation(self, matrices, pivot):
        """Express each vertex as a fixed contribution plus its weighted rotating offset."""
        fixed = np.zeros((self.count,3))
        moving = np.zeros((self.count,3))
        for name, ids, coords in self.groups:
            xyz = coords @ np.array(matrices[name], dtype=float)[:3].T
            if name in self.names:
                movement = coords[:,3,None] * pivot
                fixed[ids] += movement
                moving[ids] += xyz - movement
            else:
                fixed[ids] += xyz
        return fixed, moving

    def height(self, matrices, up, floor):
        if not self.count:
            return math.inf
        values = np.zeros(self.count)
        for name, ids, coords in self.groups:
            matrix=matrices[name]
            axis=np.asarray((*tuple(matrix.to_3x3().transposed()@up), matrix.translation.dot(up)))
            values[ids] += coords@axis
        return float(values.min()) - floor


def _floor_normal(offsets, required, expected):
    """Find a plane normal close to up while giving the deepest strands room."""
    lengths = np.linalg.norm(offsets, axis=1)
    n = expected.copy()
    # An anchored skin edge can be unable to reach the plane by pivoting alone.
    # Give the body solve any residual from such vertices.
    feasible = np.minimum(required, lengths * .995)
    for _ in range(16):
        short = feasible - offsets@np.asarray(n)
        i = int(short.argmax())
        if short[i] < .0001 or lengths[i] < .0001:
            break
        towards = Vector(offsets[i]/lengths[i])
        current_angle = n.angle(towards, 0.)
        allowed_angle = math.acos(max(-1., min(1., feasible[i]/lengths[i])))
        if current_angle - allowed_angle < .00001:
            break
        n = n.slerp(towards, (current_angle-allowed_angle) / current_angle)
    return n.normalized()


def clear_long_accessories(rig, meshes, probes, frames):
    """Preview and bake floor turns at the roots of long flexible appendages."""
    scene = bpy.context.scene
    roots = [rig.pose.bones[name] for name in ("Hair.1", "Tail.1") if name in rig.pose.bones]
    if not roots:
        return 0
    up = probes.up
    up_array = np.asarray(up)
    changed = 0
    for root in roots:
        region = FloorRegion(rig, meshes, [root.name, *(b.name for b in root.children_recursive)])
        if not region.count:
            continue
        solved = []
        previous_normal = up.copy()
        for frame in frames:
            n = math.floor(frame)
            scene.frame_set(n, subframe=frame-n)
            matrices = {pose.name:pose.matrix for pose in rig.pose.bones}
            pivot = matrices[root.name].translation
            fixed, offsets = region.separation(matrices, np.asarray(pivot))
            need = probes.floor + .014/probes.scale - fixed@up_array
            if (need - offsets@up_array).max() < .0001:
                solved.append(up.copy())
                previous_normal = up.copy()
                continue
            desired = _floor_normal(offsets, need, up)
            if previous_normal.dot(desired) < .9:
                alternate = _floor_normal(offsets, need, previous_normal)
                if float((need-offsets@np.asarray(alternate)).max()) <= .006/probes.scale:
                    desired=alternate
            solved.append(desired)
            previous_normal = desired
        radius = min(12, max(1,len(frames)//80))
        weights = np.r_[np.arange(1, radius+2), np.arange(radius,0,-1)]
        smooth = np.array([np.convolve(np.pad(axis,radius,mode="edge"), weights/weights.sum(), mode="valid")
                           for axis in np.asarray(solved).T]).T
        previous = {}
        for frame, immediate, eased in zip(frames, solved, smooth):
            if (immediate - up).length < 1e-7 and (Vector(eased)-up).length < 1e-7:
                continue
            n = math.floor(frame)
            scene.frame_set(n, subframe=frame-n)
            matrices = {pose.name:pose.matrix.copy() for pose in rig.pose.bones}
            pivot = matrices[root.name].translation
            fixed, offsets = region.separation(matrices,np.asarray(pivot))
            need = probes.floor + .012/probes.scale - fixed@up_array
            normal = _floor_normal(offsets,need,Vector(eased).normalized())
            turn = normal.rotation_difference(up)
            if turn.angle < 1e-6:
                continue
            matrix = world_matrix(turn, pivot-turn@pivot) @ matrices[root.name]
            if root.name not in previous:
                previous[root.name] = root.rotation_quaternion.copy()
            key_matrix(root,matrix,matrices[root.parent.name],previous,frame)
            changed += 1
    for layer in rig.animation_data.action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(rig.animation_data.action_slot)
            if bag:
                for curve in bag.fcurves:
                    if curve.data_path in {root.path_from_id("rotation_quaternion") for root in roots}:
                        for point in curve.keyframe_points:
                            point.interpolation = "LINEAR"
    return changed
