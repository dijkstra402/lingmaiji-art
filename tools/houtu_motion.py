"""保留原生静态衣褶，按真实腿部包络制作后土标准动作修形。"""
import hashlib
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import barycentric_transform,convex_hull_2d,intersect_line_line_2d
from mathutils.bvhtree import BVHTree

from emei_drape import coat_signature,load_drape
from guardian_playback import play_action
from human_topology import normalized

DATA=Path(__file__).resolve().parents[1]/'assets/sculpts/后土动作褶裙.npz'
POSES=[(label,frame) for label in ['行走','奔跑','关节检查'] for frame in range(2,25)]+[('倒地',frame) for frame in range(2,20)]


def skirt_triangles(skirt):
    return [triangle for face in skirt.data.polygons for triangle in [(face.vertices[0],face.vertices[1],face.vertices[2]),(face.vertices[0],face.vertices[2],face.vertices[3])]]


def pose_shape(skirt,body,rig,scene,label,frame,base):
    play_action(rig,[],label,'source')
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    delta=rig.pose.bones['root_motion'].matrix@rig.data.bones['root_motion'].matrix_local.inverted()
    mesh=body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    coords=np.array([delta.inverted()@v.co for v in mesh.vertices])
    leg_groups={group.index for group in body.vertex_groups if group.name.startswith(('root','pelvis','upperleg','lowerleg','foot','toe'))}
    legs=np.array([point for vertex,point in zip(mesh.vertices,coords) if sum(group.weight for group in vertex.groups if group.group in leg_groups)>.3])
    result=base.copy()
    for j in range(3,49):
        z=base[j*192:(j+1)*192,2].mean()
        section=[Vector((0,0)),*[Vector(p[:2]) for p in legs[abs(legs[:,2]-z)<.03]]]
        hull=[section[i] for i in convex_hull_2d(section)]
        expanded=[point+Vector((math.cos(k*math.tau/32),math.sin(k*math.tau/32)))*.025 for point in hull for k in range(32)]
        hull=[expanded[i] for i in convex_hull_2d(expanded)]
        for i in range(j*192,(j+1)*192):
            direction=Vector(base[i,:2]).normalized()
            hits=[hit for k in range(len(hull)) if (hit:=intersect_line_line_2d(Vector((0,0)),direction*1.5,hull[k],hull[(k+1)%len(hull)])) is not None]
            radius=max(Vector(base[i,:2]).length,max(hit.length for hit in hits))
            result[i,:2]=direction*radius
    mesh.calc_loop_triangles()
    skin=BVHTree.FromPolygons(coords,[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    faces=skirt_triangles(skirt)
    tree=BVHTree.FromPolygons(result,faces,all_triangles=True)
    crossings=sum(a<b and set(faces[a]).isdisjoint(faces[b]) for a,b in tree.overlap(tree))
    overlap=tree.overlap(skin)
    if overlap:
        records=[{'衣面':result[list(faces[a])].tolist(),'身体面':coords[list(mesh.loop_triangles[b].vertices)].tolist()} for a,b in overlap]
        Path('/private/tmp/houtu-pose-shape-failure.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
    assert not overlap and crossings==0,'姿态褶裙修形未通过：'+str((label,frame,len(overlap),crossings))
    print('姿态褶裙修形通过：'+label+' 第'+str(frame)+'帧。',flush=True)
    return result


def apply_motion(c,rig,body,scene,sculpt):
    skirt=c.objects['后土衣_地母长褶裙']
    base,signature=coat_signature(skirt)
    signature=hashlib.sha256(signature.encode()+np.array([v.co[:] for v in body.data.vertices],dtype=np.float32).tobytes()).hexdigest()
    masks=[m for m in body.modifiers if m.type=='MASK']
    for modifier in masks:
        modifier.show_viewport=False
    if sculpt:
        positions=np.concatenate([pose_shape(skirt,body,rig,scene,label,frame,base) for label,frame in POSES])
        metadata={'来源':'原生静态布料褶形与真实腿部凸包姿态修形；Blender标准形态动画，无游戏实时求解',
                  '基础SHA256':signature,'结果SHA256':hashlib.sha256(positions.tobytes()).hexdigest(),'姿态':POSES,
                  '顶点数':len(base),'姿态数':len(POSES)}
        np.savez_compressed(DATA,positions=positions,metadata=np.array(json.dumps(metadata,ensure_ascii=False)))
    positions,metadata=load_drape(DATA)
    assert metadata['基础SHA256']==signature and metadata['姿态']==[list(p) for p in POSES] and positions.shape==(len(POSES)*len(base),3),'动作褶裙与当前人体或裁片不匹配'
    targets=positions.reshape(len(POSES),len(base),3)
    for modifier in masks:
        modifier.show_viewport=True
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    scene.frame_set(1)
    bpy.context.view_layer.update()
    triangles=skirt_triangles(skirt)
    tree=BVHTree.FromPolygons([Vector(p) for p in base],triangles,all_triangles=True)
    objects=[skirt,c.objects['后土衣_连山纹裙缘细绣'],*[c.objects['后土衣_双垂帛.'+side] for side in ['L','R']]]
    names=['裙态_'+label+'_'+str(frame) for label,frame in POSES]
    for name in names:
        rig[name]=0.
    for obj in objects:
        for modifier in list(obj.modifiers):
            if modifier.type=='BEVEL':
                obj.modifiers.remove(modifier)
                continue
            if modifier.type=='TRIANGULATE':
                modifier.quad_method='FIXED'
            if modifier.type=='SOLIDIFY':
                modifier.use_quality_normals=True
        for modifier in obj.modifiers:
            if modifier.type!='TRIANGULATE':
                continue
            bpy.context.view_layer.objects.active=obj
            while obj.modifiers.find(modifier.name)>0:
                bpy.ops.object.modifier_move_up(modifier=modifier.name)
            break
        original=np.array([v.co[:] for v in obj.data.vertices],dtype=np.float32)
        bindings=[]
        if obj!=skirt:
            for vertex in obj.data.vertices:
                hit,_,index,_=tree.find_nearest(vertex.co)
                a,b,d=triangles[index]
                factors=barycentric_transform(hit-Vector(base[a]),Vector(),Vector(base[b]-base[a]),Vector(base[d]-base[a]),Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
                bindings.append((a,b,d,factors,max(0,min(1,(.97-vertex.co.z)/.04)) if '双垂帛' in obj.name else 1))
        obj.shape_key_add(name='基形',from_mix=False)
        for name,target in zip(names,targets):
            key=obj.shape_key_add(name=name,from_mix=False)
            coords=target if obj==skirt else original+np.array([(target[a]-base[a])*f.x*hold+(target[b]-base[b])*f.y*hold+(target[d]-base[d])*f.z*hold for a,b,d,f,hold in bindings],dtype=np.float32)
            key.data.foreach_set('co',coords.ravel())
            driver=key.driver_add('value').driver
            driver.type='SUM'
            variable=driver.variables.new()
            variable.type='SINGLE_PROP'
            variable.targets[0].id=rig
            variable.targets[0].data_path='["'+name+'"]'
        motion_group=obj.vertex_groups.get('root_motion') or obj.vertex_groups.new(name='root_motion')
        for vertex in obj.data.vertices:
            hold=max(0,min(1,(.99-vertex.co.z)/.06)) if '双垂帛' in obj.name else 1
            row={obj.vertex_groups[group.group].name:group.weight*(1-hold) for group in vertex.groups}
            row['root_motion']=row.get('root_motion',0)+hold
            row=normalized(row)
            for index in [group.group for group in vertex.groups]:
                obj.vertex_groups[index].remove([vertex.index])
            for name,weight in row.items():
                if weight>0:
                    obj.vertex_groups[name].add([vertex.index],weight,'REPLACE')
        obj['动作修形来源']=metadata['来源']
    for action in [a for a in bpy.data.actions if a.name.startswith(rig.name+'_')]:
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        label=action.name.rsplit('_',1)[1]
        for frame in range(1,26):
            active=(label,min(frame,19) if label=='倒地' else frame)
            values=[float(pose==active) for pose in POSES]
            for name,value in zip(names,values):
                rig[name]=value
                rig.keyframe_insert('["'+name+'"]',frame=frame,group='褶裙动作修形')
    rig.animation_data_clear()
    for name in names:
        rig[name]=0.
    scene.frame_set(1)
