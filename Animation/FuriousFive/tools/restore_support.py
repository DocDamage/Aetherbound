"""Restore an intended floor support when the corrected torso puts the wrist out of reach."""

import math

import bpy
from mathutils import Quaternion

from body_floor import bend_direction, set_frame, translated
from hand_plants import Limb, key_matrix, smoothstep, world_matrix


def restore_left_support(rig, bones, probes, frames, plant_start=.608):
    """Anticipate DragonMaster's second left-hand support in Au To Role."""
    scene = bpy.context.scene
    limb = Limb(rig,bones,"hand","l")
    clavicle = limb.top.parent
    up = probes.up
    set_frame(scene, frames[0]+(plant_start+.017)*(frames[-1]-frames[0]))
    locked = limb.tip.matrix.copy()
    anchor = locked.translation.copy()
    roll = locked.to_quaternion()
    keyed = set()
    count = 0
    originals=[]
    for frame in frames:
        phase=(frame-frames[0])/(frames[-1]-frames[0])
        if plant_start-.024 <= phase <= plant_start+.013:
            set_frame(scene,frame)
            originals.append((frame,phase,{pose.name:pose.matrix.copy() for pose in rig.pose.bones}))
    for frame,phase,base in originals:
        amt=smoothstep((phase-plant_start+.023)/.023)*(1-smoothstep((phase-plant_start-.004)/.008))
        set_frame(scene,frame)
        if amt < .0001:
            clavicle.location=(0,0,0)
            clavicle.keyframe_insert(data_path="location",frame=frame,group=clavicle.name)
            continue
        current=base[limb.tip.name]
        delta=anchor-current.translation
        side_shift=delta-up*delta.dot(up)
        if phase >= plant_start and side_shift.length*probes.scale < .001:
            original_height=probes.height(("hand","l"),base)*probes.scale
            if .0007 <= original_height <= .0034:
                clavicle.location=(0,0,0)
                clavicle.keyframe_insert(data_path="location",frame=frame,group=clavicle.name)
                continue
        goal=current.translation.lerp(anchor,amt)
        rotation=current.to_quaternion().slerp(roll,amt)
        pivot=base[clavicle.name].translation
        shoulder, elbow=(base[pose.name].translation for pose in (limb.top,limb.middle))
        reach=(shoulder-elbow).length+(elbow-current.translation).length-.002
        source=shoulder-pivot
        towards=goal-pivot
        if (shoulder-goal).length > reach and source.length*towards.length>1e-6:
            limit=(source.length_squared+towards.length_squared-reach*reach)/(2*source.length*towards.length)
            angle=source.angle(towards,0.)
            delta=max(0.,angle-math.acos(max(-1.,min(1.,limit))))
            full=source.rotation_difference(towards)
            turn=full if angle < 1e-7 else Quaternion().slerp(full,min(1.,delta/angle))
            transform=world_matrix(turn,pivot-turn@pivot)
            for pose in (clavicle,*clavicle.children_recursive):
                base[pose.name]=transform@base[pose.name]
        if amt > 0:
            arm_offset=goal-base[limb.top.name].translation
            extra=min(.035/probes.scale,max(0.,arm_offset.length-reach))
            shift=arm_offset.normalized()*(extra*amt)
            for pose in (clavicle,*clavicle.children_recursive):
                base[pose.name]=translated(base[pose.name],shift)
        pole=bend_direction(base,limb)
        expected=probes.height(("hand","l"),base)*(1-amt)+amt*.0025/probes.scale
        for _ in range(7):
            replacement=base|limb.solve(base,goal,rotation,up,pole)
            err=expected-probes.height(("hand","l"),replacement)
            if abs(err)<.00002:
                break
            goal+=up*err
        for pose in (clavicle,limb.top,limb.middle,limb.tip):
            keyed.add(pose.path_from_id("rotation_quaternion"))
            key_matrix(pose,replacement[pose.name],replacement[pose.parent.name],
                       {pose.name:pose.rotation_quaternion.copy()},frame)
        keyed.add(clavicle.path_from_id("location"))
        key_matrix(clavicle,replacement[clavicle.name],replacement[clavicle.parent.name],{},frame,"location")
        count+=1
    step = (frames[-1]-frames[0]) / (len(frames)-1)
    for phase in (plant_start-.024, plant_start+.013):
        frame = frames[0] + round((frames[-1]-frames[0])*phase/step)*step
        set_frame(scene,frame)
        clavicle.location=(0,0,0)
        clavicle.keyframe_insert(data_path="location",frame=frame,group=clavicle.name)
    action=rig.animation_data.action
    for layer in action.layers:
        for strip in layer.strips:
            bag=strip.channelbag(rig.animation_data.action_slot)
            if bag:
                for curve in bag.fcurves:
                    if curve.data_path in keyed:
                        for point in curve.keyframe_points:
                            point.interpolation="LINEAR"
    return count
