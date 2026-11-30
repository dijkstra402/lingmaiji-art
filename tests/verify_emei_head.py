"""检查眼睑遮挡、口腔关节、长发变形以及表情切换复位。"""
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from eye_surface import eye_sampler

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
scene=bpy.context.scene
c=bpy.data.collections['CHR_M01_EM01']
rig=next(o for o in c.objects if o.type=='ARMATURE')
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
assert len([a for a in bpy.data.actions if a.name.startswith(rig.name+'_')])==11,'缺少基础动作或三种表情'
assert len(rig.data.bones)==185,'发束关节不完整'
upper=bpy.data.objects['剑修口腔_上颌牙列']
lower=bpy.data.objects['剑修口腔_下颌牙列']
assert upper['牙齿数量']==16 and lower['牙齿数量']==16,'上下牙列不完整'
for name in ['剑修口腔_上颌牙龈','剑修口腔_下颌牙龈']:
    mesh=bmesh.new()
    mesh.from_mesh(bpy.data.objects[name].data)
    assert mesh.calc_volume(signed=True)>0,name+'表面法线朝内'
    mesh.free()
assert all(p.normal.y<0 for p in bpy.data.objects['剑修眉形_底色'].data.polygons),'眉形表面法线没有朝向脸部外侧'
graph=bpy.context.evaluated_depsgraph_get()


def reset():
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.rotation_quaternion=(1,0,0,0)
        bone.location=(0,0,0)
    bpy.context.view_layer.update()


def coordinates(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    result=np.array([v.co[:] for v in mesh.vertices])
    evaluated.to_mesh_clear()
    return result


def visible_eyes():
    sample_eye=eye_sampler(eyes,graph)
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    skin_tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    evaluated.to_mesh_clear()
    result={}
    for side in ['L','R']:
        eye=rig.data.bones['eye.'+side].head_local
        visible=0
        for j in range(25):
            for i in range(41):
                origin=Vector((eye.x-.022+.044*i/40,-.35,eye.z-.018+.034*j/24))
                skin,normal,index,distance=skin_tree.ray_cast(origin,Vector((0,1,0)),.6)
                hit=sample_eye(origin)
                visible+=hit is not None and (skin is None or hit.y<skin.y-.0001)
        result[side]=visible
    return result


reset()
evaluated=body.evaluated_get(graph)
mesh=evaluated.to_mesh()
mesh.calc_loop_triangles()
neck_tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
for x in [-.02,0,.02]:
    assert neck_tree.ray_cast(Vector((x,-.35,rig.data.bones['neck01'].head_local.z-.002)),Vector((0,1,0)),.6)[0] is not None,'领口内的颈部皮肤被遮挡裁切，留下空洞'
evaluated.to_mesh_clear()
original_upper=coordinates(upper)
original_lower=coordinates(lower)
rotate_world(rig,'jaw',(1,0,0),math.radians(10))
bpy.context.view_layer.update()
assert np.max(np.abs(coordinates(upper)-original_upper))<.00001,'下颌动作错误带动上牙列'
lower_delta=float(np.max(np.linalg.norm(coordinates(lower)-original_lower,axis=1)))
assert lower_delta>.008,'下牙列没有跟随下颌动作'
reset()
assert np.max(np.abs(coordinates(lower)-original_lower))<.00001,'下牙列复位不完整'
hair_motion={}
for name,mesh_name in [('hair_tail1','剑修束发_分束长发'),('hair_fringe0.L','剑修束发_侧扫前发')]:
    obj=bpy.data.objects[mesh_name]
    original=coordinates(obj)
    rotate_world(rig,name,(1,0,0),math.radians(15))
    bpy.context.view_layer.update()
    changed=coordinates(obj)
    delta=float(np.max(np.linalg.norm(changed-original,axis=1)))
    assert delta>.008,name+'未驱动对应发束'
    assert np.all(np.isfinite(changed)),name+'变形产生无效坐标'
    reset()
    assert np.max(np.abs(coordinates(obj)-original))<.00001,name+'复位不完整'
    hair_motion[name]=round(delta,6)

expressions={}
eye_samples={}
for label in ['眨眼','微笑','凝神']:
    action=bpy.data.actions[rig.name+'_'+label]
    rig.animation_data_create()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    scene.frame_set(1)
    original=coordinates(body)
    opened=visible_eyes() if label=='眨眼' else {}
    scene.frame_set(13)
    changed=coordinates(body)
    delta=float(np.max(np.linalg.norm(changed-original,axis=1)))
    assert np.all(np.isfinite(changed)),label+'产生无效数值'
    assert delta>.0005,label+'没有产生可见面部变化'
    if label=='眨眼':
        closed=visible_eyes()
        assert all(opened[side]>60 for side in ['L','R']),'睁眼时眼球已被遮住，闭合检查失去意义'
        assert all(closed[side]/opened[side]<.10 for side in ['L','R']),'闭眼时仍露出过多眼球'
        eye_samples={'睁眼':opened,'闭眼':closed}
    oral_trees=[]
    for obj in [body,*[o for o in c.objects if o.name.startswith('剑修口腔_')]]:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        oral_trees.append((obj.name,BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)))
        evaluated.to_mesh_clear()
    for j in range(12):
        for i in range(17):
            origin=Vector((-.02+.04*i/16,-.4,1.59+.021*j/11))
            hits=[]
            for name,tree in oral_trees:
                point,normal,index,distance=tree.ray_cast(origin,Vector((0,1,0)),.8)
                if point is not None:
                    hits.append((distance,name))
            assert min(hits)[1]==body.name,label+'时口腔组件从下唇或下巴穿出'
    scene.frame_set(25)
    assert np.max(np.abs(coordinates(body)-original))<.00001,label+'结束时没有恢复'
    scene.frame_set(13)
    rig.animation_data.action=bpy.data.actions[rig.name+'_站立']
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    scene.frame_set(1)
    assert np.max(np.abs(coordinates(body)-original))<.00001,'切回站立后残留了'+label+'表情'
    expressions[label]=round(delta,6)
report={'骨骼数':185,'下牙列位移米':round(lower_delta,6),'发束位移米':hair_motion,'表情位移米':expressions,
        '眼球可见采样数':eye_samples,'下唇与下巴口腔遮挡':'三种表情均通过','检查结果':'通过','美术状态':'待继续打磨'}
(ROOT/'docs/峨嵋头脸检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('口腔、发束、三种表情、闭眼遮挡与切换复位检查通过。')
