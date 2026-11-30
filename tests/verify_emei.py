"""检查峨嵋服装分区、独立袍骨、持剑蒙皮和完整动作复位。"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
scene=bpy.data.scenes['峨嵋剑修_编辑']
bpy.context.window.scene=scene
c=bpy.data.collections['CHR_M01_EM01']
sword=bpy.data.collections['WPN_SW_EM01']
rig=next(o for o in c.objects if o.type=='ARMATURE')
assert len(rig.data.bones)==187,'门派骨架缺少袍片、发束或武器挂点'
assert len([o for o in c.objects if o.name.startswith('守脉袍_独立袍片_')])==4,'前后独立袍片不完整'
assert {'上衣','腰带','下装','鞋','武器'}<={o.get('部位') for o in c.objects},'可编辑服装部位缺失'
assert rig.data.bones['weapon_hand.R'].parent.name=='wrist.R','持剑挂点未跟随手腕'
assert rig.data.bones['weapon_back'].parent.name=='spine01','背鞘挂点未跟随躯干'
for side in ['L','R']:
    for region in ['front','back']:
        assert rig.data.bones[f'cloth_{region}1.{side}'].parent.name==f'cloth_{region}0.{side}','袍片关节父链不正确'
for obj in [o for o in c.objects if o.type=='MESH']:
    assert obj.data.vertices and obj.data.polygons,obj.name+'网格不完整'
    assert len(obj.data.uv_layers)==1,obj.name+'没有 UV'
    assert np.all(np.isfinite([v.co[:] for v in obj.data.vertices])),obj.name+'存在无效坐标'
    for vertex in obj.data.vertices:
        groups=[g for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones]
        assert 1<=len(groups)<=4,obj.name+'蒙皮影响不符合预算'
        assert abs(sum(g.weight for g in groups)-1)<.0001,obj.name+'权重未归一化'
for obj in sword.objects:
    assert not obj.modifiers and not obj.parent,'独立武器依赖了角色骨骼'
    assert obj.data.polygons and obj.data.uv_layers,'独立武器没有完整网格和 UV'
weapon_scene=bpy.data.scenes['云岫剑_编辑']
bpy.context.window.scene=weapon_scene
weapon_graph=bpy.context.evaluated_depsgraph_get()
weapon_graph.update()
camera=weapon_scene.camera.evaluated_get(weapon_graph)
# 非活动场景的原始相机矩阵尚未计算，取景必须使用实际依赖图。
bounds=[world_to_camera_view(weapon_scene,camera,obj.evaluated_get(weapon_graph).matrix_world@v.co) for obj in sword.objects for v in obj.data.vertices]
assert all(.025<p.x<.975 and .025<p.y<.975 and p.z>0 for p in bounds),'独立长剑预览裁掉了剑尖或剑首'
bpy.context.window.scene=scene

rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.rotation_mode='QUATERNION'
    bone.rotation_quaternion=(1,0,0,0)
    bone.location=(0,0,0)
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
coat=next(o for o in c.objects if o.name.startswith('守脉袍_交领上衣'))
coat.data.calc_loop_triangles()
coat_tree=BVHTree.FromPolygons([v.co for v in coat.data.vertices],[tuple(t.vertices) for t in coat.data.loop_triangles],all_triangles=True)
belt=next(o for o in c.objects if o.name.startswith('守脉袍_束腰'))
clearances=[]
for vertex in belt.data.vertices:
    point,normal,index,distance=coat_tree.find_nearest(vertex.co)
    clearances.append((vertex.co-point).dot(normal))
assert min(clearances)>.003,'腰带与上衣穿插，必须重新贴合外侧曲面'


def coordinates(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    result=np.array([v.co[:] for v in mesh.vertices])
    evaluated.to_mesh_clear()
    return result


movements={}
for name,obj_name,minimum in [('cloth_front0.L','守脉袍_独立袍片_front.L',.10),('sash0.L','守脉袍_双飘带',.07)]:
    obj=bpy.data.objects[obj_name]
    original=coordinates(obj)
    rotate_world(rig,name,(1,0,0),math.radians(30))
    bpy.context.view_layer.update()
    changed=coordinates(obj)
    distance=float(np.max(np.linalg.norm(changed-original,axis=1)))
    assert distance>minimum,name+'没有驱动服装'
    assert np.all(np.isfinite(changed)),name+'产生无效坐标'
    if name.startswith('cloth'):
        waist=original[:,2]>.982
        assert np.max(np.linalg.norm(changed[waist]-original[waist],axis=1))<.003,'袍片运动拉开了腰部接缝'
    rig.pose.bones[name].rotation_quaternion=(1,0,0,0)
    bpy.context.view_layer.update()
    assert np.max(np.abs(coordinates(obj)-original))<.00001,name+'复位后没有恢复'
    movements[name]=round(distance,6)

weapon=next(o for o in c.objects if o.name.startswith('云岫剑_四面开刃_持握'))
static=next(o for o in sword.objects if o.name=='云岫剑_四面开刃')
original_static=np.array([v.co[:] for v in static.data.vertices])
rotate_world(rig,'wrist.R',(1,0,0),math.radians(35))
bpy.context.view_layer.update()
transform=rig.pose.bones['weapon_hand.R'].matrix@rig.data.bones['weapon_hand.R'].matrix_local.inverted()
expected=np.array([(transform@v.co)[:] for v in weapon.data.vertices])
error=float(np.max(np.linalg.norm(coordinates(weapon)-expected,axis=1)))
assert error<.00001,'持剑网格没有完整跟随手腕挂点'
assert np.max(np.abs(np.array([v.co[:] for v in static.data.vertices])-original_static))==0,'角色动作改动了独立武器'
rig.pose.bones['wrist.R'].rotation_quaternion=(1,0,0,0)

loops={}
meshes=[o for o in c.objects if o.type=='MESH']
for label in ['站立','行走','奔跑','挥剑','受击','握拳','关节检查','倒地']:
    action=bpy.data.actions[rig.name+'_'+label]
    rig.animation_data_create()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    scene.frame_set(1)
    start=np.concatenate([coordinates(o) for o in meshes])
    scene.frame_set(25)
    end=np.concatenate([coordinates(o) for o in meshes])
    assert np.all(np.isfinite(end)),label+'动作产生无效坐标'
    if label=='挥剑':
        scene.frame_set(13)
        shoulder=rig.pose.bones['upperarm01.R'].head
        elbow=rig.pose.bones['lowerarm01.R'].head
        assert (elbow.x-shoulder.x)*shoulder.x>0 and elbow.z>shoulder.z,'挥剑时右上臂穿向胸部，未从肩外侧抬起'
        loops['挥剑肘部抬高米']=round(elbow.z-shoulder.z,6)
    if label!='倒地':
        delta=float(np.max(np.linalg.norm(end-start,axis=1)))
        assert delta<.0001,label+'动作没有完整复位'
        loops[label]=round(delta,7)
    if label=='倒地':
        minimum=[]
        for frame in range(1,26,3):
            scene.frame_set(frame)
            minimum.append(float(min(np.min(coordinates(o)[:,2]) for o in meshes)))
        assert min(minimum)>-.001,'倒地时新服装或佩剑穿过地面'
        loops['倒地最低点米']=round(min(minimum),6)

under=next(o for o in c.objects if o.name.startswith('训练内衫'))
panels=[o for o in c.objects if o.name.startswith('守脉袍_独立袍片_')]
penetrations={}
for label in ['站立','行走','奔跑','挥剑','受击','握拳','关节检查','倒地']:
    rig.animation_data.action=bpy.data.actions[rig.name+'_'+label]
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    deepest=0
    for frame in [1,7,13,19,25]:
        scene.frame_set(frame)
        evaluated=under.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
        evaluated.to_mesh_clear()
        for obj in panels:
            evaluated=obj.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            for vertex,original in zip(mesh.vertices,obj.data.vertices):
                if not .32<original.co.z<.93:
                    continue
                point,normal,index,distance=tree.find_nearest(vertex.co)
                deepest=min(deepest,(vertex.co-point).dot(normal))
            evaluated.to_mesh_clear()
    assert deepest>-.004,label+'动作抽样中长袍与裤腿穿插超过4毫米'
    penetrations[label]=round(-deepest,6)
report={'角色':c.name,'骨骼数':len(rig.data.bones),'网格数':len(meshes),'原始顶点数':sum(len(o.data.vertices) for o in meshes),
        '袍片与飘带位移米':movements,'持剑跟随误差米':round(error,8),'动作复位与地面':loops,
        '裤腿穿插抽样最大深度米':penetrations,'抽样帧':[1,7,13,19,25],
        '独立武器':'不依赖角色且不受角色动作改动','检查结果':'通过','美术状态':'待继续打磨'}
(ROOT/'docs/峨嵋角色检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('峨嵋角色的187骨骼、服装分区、袍片飘带、持剑挂点与八种基础动作检查通过。')
