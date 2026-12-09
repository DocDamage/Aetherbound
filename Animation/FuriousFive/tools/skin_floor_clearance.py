"""Bake small local skin corrections for costume and armour contacts."""

import math

import bpy
import numpy as np

from body_floor import set_frame
from hand_plants import smoothstep


class SkinFloorClearance:
    def __init__(self, rig, meshes, bones, probes):
        self.rig, self.probes = rig, probes
        self.meshes = meshes
        self.hands = {b.name for side in "lr" for b in
                      (bones[f"hand.{side}"], *bones[f"hand.{side}"].children_recursive)}
        self.feet = {b.name for side in "lr" for b in
                     (bones[f"foot.{side}"], *bones[f"foot.{side}"].children_recursive)}
        self.skins = []
        for mesh in meshes:
            blend = rig.matrix_world.inverted() @ mesh.matrix_world
            axis = np.asarray(tuple(blend.to_3x3().transposed() @ probes.up))
            offset = blend.translation.dot(probes.up) - probes.floor
            rows = [tuple((mesh.vertex_groups[w.group].name,w.weight) for w in v.groups if w.weight > 0)
                    for v in mesh.data.vertices]
            self.skins.append((mesh,axis,offset,rows,np.empty(len(rows)*3,np.float32)))

    def heights(self):
        deps=bpy.context.evaluated_depsgraph_get()
        outputs=[]
        for mesh,axis,offset,_,buf in self.skins:
            vertices=mesh.evaluated_get(deps).data.vertices
            vertices.foreach_get("co",buf)
            outputs.append(buf.reshape(-1,3)@axis+offset)
        return outputs

    def prepare(self, actions):
        scene=bpy.context.scene
        actor=self.rig.animation_data
        selected=set()
        for action in actions:
            actor.action=action
            actor.action_slot=action.slots[0]
            begin,end=action.frame_range
            for step in range(round((end-begin)*8)+1):
                set_frame(scene,begin+step/8)
                for surface,(_,_,_,rows,_) in zip(self.heights(),self.skins):
                    for index in np.flatnonzero(surface < -.00015/self.probes.scale):
                        selected.update(name for name,weight in rows[index] if weight>.001)
        valid={b.name for b in self.rig.data.bones if b.use_deform}
        skinned={name for _,_,_,rows,_ in self.skins for row in rows for name,_ in row}
        chosen=sorted((selected | self.hands | self.feet) & valid & skinned)
        keys = [(name,part) for name in chosen for part in (("palm","cuff") if name in self.hands else ("body",))]
        paths = {key:key[0]+(".CuffFloor" if key[1]=="cuff" else ".Floor") for key in keys}
        self.sources=keys
        if not keys:
            return 0
        bpy.context.view_layer.objects.active=self.rig
        self.rig.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        for key in keys:
            parent=self.rig.data.edit_bones[key[0]]
            helper=self.rig.data.edit_bones.new(paths[key])
            helper.length=parent.length
            helper.matrix=parent.matrix.copy()
            helper.parent=parent
            helper.use_connect=False
            helper.use_deform=True
        bpy.ops.object.mode_set(mode="OBJECT")
        self.helpers=[self.rig.pose.bones[paths[key]] for key in keys]
        self.response=[]
        self.clearance=[]
        indices={key:i for i,key in enumerate(keys)}
        for mesh,_,_,rows,_ in self.skins:
            old={g.name:g for g in mesh.vertex_groups}
            new={key:mesh.vertex_groups.new(name=paths[key]) for key in keys if key[0] in old}
            response=np.zeros((len(rows),len(keys)),dtype=np.float32)
            hands=np.asarray([sum(w for name,w in row if name in self.hands) for row in rows])
            self.clearance.append(np.where(hands>=.5,.00125,.0028)/self.probes.scale)
            for vertex,row in enumerate(rows):
                hand_fraction=hands[vertex]
                for name,weight in row:
                    if name in self.hands:
                        palm=1.0 if hand_fraction >= .5 else 0.0
                        portions=[("palm",palm),("cuff",1-palm)]
                    else:
                        portions=[("body",1-smoothstep((hand_fraction-.12)/.38))]
                    moved=0.
                    for part,share in portions:
                        key=(name,part)
                        if key not in new or share*weight<1e-7:
                            continue
                        fraction=share*weight
                        new[key].add([vertex],fraction,"REPLACE")
                        response[vertex,indices[key]]=fraction
                        moved+=fraction
                    if moved>=weight-1e-7:
                        old[name].remove([vertex])
                    elif moved>1e-7:
                        old[name].add([vertex],weight-moved,"REPLACE")
            self.response.append(response)
        self.clearance=np.concatenate(self.clearance)
        self.response=np.concatenate(self.response)
        self.eligible=np.sum(self.response,axis=1)>.04
        return len(keys)

    def bake(self, action, density):
        if not self.sources:
            return 0.0
        scene=bpy.context.scene
        actor=self.rig.animation_data
        actor.action=action
        actor.action_slot=action.slots[0]
        for helper in self.helpers:
            helper.location=(0,0,0)
        begin,end=action.frame_range
        frames=[begin+i/density for i in range(round((end-begin)*density)+1)]
        offsets=np.zeros((len(frames),len(self.helpers)),dtype=np.float32)
        previous_midpoint=None
        for i,(frame,lift) in enumerate(zip(frames,offsets)):
            set_frame(scene,frame)
            heights=np.concatenate(self.heights())
            if previous_midpoint is not None:
                heights=np.minimum(heights,previous_midpoint)
            if i+1<len(frames):
                set_frame(scene,(frame+frames[i+1])/2)
                previous_midpoint=np.concatenate(self.heights())
                heights=np.minimum(heights,previous_midpoint)
            needed=self.clearance - heights
            use=(needed>.00002) & self.eligible
            shortage=needed[use]
            weights=self.response[use]
            for _ in range(35):
                if not len(shortage):
                    break
                deficit=shortage-weights@lift
                point=int(deficit.argmax())
                if deficit[point]<.00002:
                    break
                row=weights[point]
                lift+=row*(deficit[point]/np.dot(row,row))
            np.minimum(lift,.10/self.probes.scale,out=lift)
        spread=offsets.copy()
        for offset,taper in ((1,.71),(2,.46),(3,.25)):
            spread[:-offset]=np.maximum(spread[:-offset],taper*offsets[offset:])
            spread[offset:]=np.maximum(spread[offset:],taper*offsets[:-offset])
        active=np.any(spread>.00001,axis=1)
        active[:-1] |= active[1:]
        active[1:] |= active[:-1]
        active[0] = active[-1] = True
        for frame,lifts,enable in zip(frames,spread,active):
            if not enable:
                continue
            set_frame(scene,frame)
            for helper,depth in zip(self.helpers,lifts):
                helper.location=helper.parent.matrix.to_3x3().inverted() @ (self.probes.up*float(depth))
                helper.keyframe_insert(data_path="location",frame=frame,group=helper.name)
        paths={p.path_from_id("location") for p in self.helpers}
        for layer in action.layers:
            for strip in layer.strips:
                bag=strip.channelbag(actor.action_slot)
                if bag:
                    for curve in bag.fcurves:
                        if curve.data_path in paths:
                            for point in curve.keyframe_points:
                                point.interpolation="LINEAR"
        return float(offsets.max())*self.probes.scale


def calibrate_palm_contacts(rig,meshes,bones,probes,clip,action,density):
    """Remove a small residual palm gap without moving the wrist or depressing skin through the floor."""
    scene=bpy.context.scene
    actor=rig.animation_data
    actor.action=action
    actor.action_slot=action.slots[0]
    skins=[]
    inverse=rig.matrix_world.inverted()
    for mesh in meshes:
        transform=inverse@mesh.matrix_world
        axis=np.asarray(tuple(transform.to_3x3().transposed()@probes.up))
        offset=transform.translation.dot(probes.up)-probes.floor
        skins.append((mesh,axis,offset,np.empty(len(mesh.data.vertices)*3,np.float32)))
    begin,end=action.frame_range
    steps=round((end-begin)*density)
    applied=0
    for side, spans in clip["handPlants"].items():
        hand=rig.pose.bones[bones["hand."+side].name]
        names={hand.name,*(b.name for b in hand.children_recursive)}
        helpers=[b for b in hand.children_recursive if b.name.endswith(".Floor")]
        if not helpers:
            continue
        helper_names={b.name for b in helpers}
        regions=[]
        for mesh,_,_,_ in skins:
            indices={g.index for g in mesh.vertex_groups if g.name in names}
            helper_indices={g.index for g in mesh.vertex_groups if g.name in helper_names}
            hands = np.asarray([sum(g.weight for g in v.groups if g.group in indices) >=.5 for v in mesh.data.vertices])
            weights=np.asarray([sum(g.weight for g in v.groups if g.group in helper_indices) for v in mesh.data.vertices])
            regions.append((hands,weights))
        targets={}
        for start,finish in spans:
            for index in range(math.ceil(start*steps),math.floor(finish*steps)+1):
                frame=begin+index/density
                set_frame(scene,frame)
                deps=bpy.context.evaluated_depsgraph_get()
                gap=math.inf
                possible=math.inf
                for (mesh,axis,offset,buf),(hand_mask,weights) in zip(skins,regions):
                    mesh.evaluated_get(deps).data.vertices.foreach_get("co",buf)
                    z=buf.reshape(-1,3)@axis+offset
                    if hand_mask.any():
                        gap=min(gap,float(z[hand_mask].min()))
                    affected=weights>.0001
                    if affected.any():
                        possible=min(possible,float(np.min((z[affected]-.0026/probes.scale)/weights[affected])))
                required=min(possible,.009/probes.scale)
                if gap>.0031/probes.scale and required>.00007:
                    for neighbor in (frame-.5/density,frame+.5/density):
                        if not begin <= neighbor <= end:
                            continue
                        set_frame(scene,neighbor)
                        deps=bpy.context.evaluated_depsgraph_get()
                        for (mesh,axis,offset,buf),(_,weights) in zip(skins,regions):
                            affected=weights>.0001
                            if not affected.any():
                                continue
                            mesh.evaluated_get(deps).data.vertices.foreach_get("co",buf)
                            z=buf.reshape(-1,3)@axis+offset
                            required=min(required,float(np.min((z[affected]-.0010/probes.scale)/weights[affected])))
                    if required>.00007:
                        targets[index]=required
        if not targets:
            continue
        keys=sorted(set(targets)|{i+d for i in targets for d in (-1,1) if 0<=i+d<=steps})
        poses=[]
        for index in keys:
            frame=begin+index/density
            set_frame(scene,frame)
            hint=targets.get(index,0.)
            local={helper.name:helper.location.copy()-hint*(helper.parent.matrix.to_3x3().inverted()@probes.up)
                   for helper in helpers}
            poses.append((frame,local))
        for frame,local in poses:
            set_frame(scene,frame)
            for helper in helpers:
                helper.location=local[helper.name]
                helper.keyframe_insert(data_path="location",frame=frame,group=helper.name)
        applied+=len(targets)
        paths={p.path_from_id("location") for p in helpers}
        for layer in action.layers:
            for strip in layer.strips:
                bag=strip.channelbag(actor.action_slot)
                if bag:
                    for curve in bag.fcurves:
                        if curve.data_path in paths:
                            for point in curve.keyframe_points:
                                point.interpolation="LINEAR"
    return applied


def guard_hand_phases(rig, meshes, bones, probes, action, hints, density):
    """Keep the palm surface clear at the last interpolation dips observed in the export."""
    scene = bpy.context.scene
    actor = rig.animation_data
    actor.action = action
    actor.action_slot = action.slots[0]
    begin, end = action.frame_range
    inverse=rig.matrix_world.inverted()
    for side, peaks in hints.items():
        wrist = rig.pose.bones[bones["hand."+side].name]
        helpers = [b for b in wrist.children_recursive if b.name.endswith(".Floor")]
        names = {b.name for b in helpers}
        measure = []
        for mesh in meshes:
            groups = {g.index for g in mesh.vertex_groups if g.name in names}
            weights = np.asarray([sum(g.weight for g in v.groups if g.group in groups) for v in mesh.data.vertices])
            ids = np.flatnonzero(weights>.08)
            if len(ids):
                mat=inverse@mesh.matrix_world
                measure.append((mesh,ids,weights[ids],np.asarray(tuple(mat.to_3x3().transposed()@probes.up)),
                                mat.translation.dot(probes.up)-probes.floor,np.empty(len(weights)*3,np.float32)))
        correction={}
        frame_count=round((end-begin)*density)
        for phase in peaks:
            centre=round(phase*frame_count)
            for half in range(2*(centre-2),2*(centre+2)+1):
                if not 0 <= half <= 2*frame_count:
                    continue
                f=begin+half/(2*density)
                set_frame(scene,f)
                deps=bpy.context.evaluated_depsgraph_get()
                need=0.
                for mesh,ids,weights,axis,offset,buf in measure:
                    mesh.evaluated_get(deps).data.vertices.foreach_get("co",buf)
                    z=buf.reshape(-1,3)[ids]@axis+offset
                    need=max(need,float(np.max((.00115/probes.scale-z)/weights)))
                if need > 0:
                    for key in {half//2,(half+1)//2}:
                        correction[key]=max(correction.get(key,0.0),min(need,.005/probes.scale))
        indices=sorted(set(correction)|{i+d for i in correction for d in (-1,1) if 0<=i+d<=frame_count})
        snapshot=[]
        for key in indices:
            frame=begin+key/density
            set_frame(scene,frame)
            spring=correction.get(key,0.)
            snapshot.append((frame,{h.name:h.location.copy()+spring*(h.parent.matrix.to_3x3().inverted()@probes.up)
                                    for h in helpers}))
        for frame,local in snapshot:
            set_frame(scene,frame)
            for helper in helpers:
                helper.location=local[helper.name]
                helper.keyframe_insert(data_path="location",frame=frame,group=helper.name)
        paths={h.path_from_id("location") for h in helpers}
        for layer in action.layers:
            for strip in layer.strips:
                bag=strip.channelbag(actor.action_slot)
                if bag:
                    for curve in bag.fcurves:
                        if curve.data_path in paths:
                            for point in curve.keyframe_points:
                                point.interpolation="LINEAR"
