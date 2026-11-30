"""验证四体型拓扑差异、骨骼蒙皮、关节和动作复位。"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import PROFILES,rotate_world

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_四体型.blend'))
scene=bpy.data.scenes['四体型展示']
bpy.context.window.scene=scene
scene.view_layers[0].layer_collection.children['四体型_资产库'].exclude=False
eye_material=bpy.data.materials['棕色眼球_CC0']
eye_shader=eye_material.node_tree.nodes.get('Principled BSDF')
assert eye_shader.inputs['Alpha'].is_linked,'眼球透明通道未接入，外层角膜会遮住眼白'
reports=[]
shapes=[]
for key,label,sex,young,height in PROFILES:
    c=bpy.data.collections[key]
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    assert len(rig.data.bones)==164,'四体型骨骼数量不完整'
    assert len(body.data.vertices)>13000,'连续人体细节不足'
    assert len(body.data.color_attributes)==1,'缺少面部艺术色'
    assert abs(max(v.co.z for v in body.data.vertices)-height)<.0001,'体型高度与配表不一致'
    assert len([a for a in bpy.data.actions if a.name.startswith(rig.name+'_')])==8,'缺少基础动作'
    body.data.calc_loop_triangles()
    body_tree=BVHTree.FromPolygons([v.co for v in body.data.vertices],[tuple(tri.vertices) for tri in body.data.loop_triangles],all_triangles=True)
    hair=next(o for o in c.objects if o.name.startswith('分层束发_梳理发束_'))
    clearance=max(body_tree.find_nearest(v.co)[3] for v in hair.data.vertices)
    assert clearance<.003*height/1.82,'发束离开头皮过高，近景会出现硬壳棱纹'
    nails=next(o for o in c.objects if o.name.startswith('指甲曲面_'))
    for polygon in nails.data.polygons:
        owner=nails.data.attributes['指甲归属'].data[polygon.index].value
        finger,side=owner%10,'R' if owner>10 else 'L'
        for index in polygon.vertices:
            assert sum(g.weight for g in nails.data.vertices[index].groups if nails.vertex_groups[g.group].name.startswith(f'finger{finger}-') and nails.vertex_groups[g.group].name.endswith(side))>.9,'指甲错误地贴到了相邻手指'
    for obj in [o for o in c.objects if o.type=='MESH']:
        assert obj.data.vertices and obj.data.polygons,obj.name+'缺少有效网格'
        assert len(obj.data.uv_layers)==1,obj.name+'缺少 UV'
        for vertex in obj.data.vertices:
            skin=[g for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones]
            assert skin,obj.name+'存在未蒙皮顶点'
            assert len(skin)<=4,obj.name+'超出四骨骼影响预算'
            assert abs(sum(g.weight for g in skin)-1)<.0001,obj.name+'权重未归一化'
            assert all(obj.vertex_groups[g.group].name in rig.data.bones or obj.vertex_groups[g.group].name=='服装可见区域' for g in vertex.groups),'权重或遮挡组引用不正确'
    shapes.append(np.array([v.co[:] for v in body.data.vertices])/height)
    depsgraph=bpy.context.evaluated_depsgraph_get()
    masks=[mod for mod in body.modifiers if mod.type=='MASK']
    for mod in masks:
        mod.show_viewport=False
    bpy.context.view_layer.update()
    def coordinates():
        evaluated=body.evaluated_get(depsgraph)
        mesh=evaluated.to_mesh()
        coords=np.array([v.co[:] for v in mesh.vertices])
        evaluated.to_mesh_clear()
        return coords
    original=coordinates()
    movements={}
    for name,axis,angle,minimum in [('lowerleg01.L',(1,0,0),65,.15),('lowerarm01.L',(1,0,0),-65,.12),
                                     ('finger3-2.L',(0,0,1),45,.008),('jaw',(1,0,0),8,.004)]:
        rotate_world(rig,name,axis,math.radians(angle))
        bpy.context.view_layer.update()
        changed=coordinates()
        distance=float(np.max(np.linalg.norm(changed-original,axis=1)))
        assert distance>minimum,name+'未产生有效网格变形'
        assert np.all(np.isfinite(changed)),name+'变形产生无效数值'
        rig.pose.bones[name].rotation_quaternion=(1,0,0,0)
        bpy.context.view_layer.update()
        assert np.max(np.abs(coordinates()-original))<.00001,name+'复位后网格未恢复'
        movements[name]=round(distance,5)
    for mod in masks:
        mod.show_viewport=True
    rotate_world(rig,'head',(0,0,1),math.radians(35))
    bpy.context.view_layer.update()
    evaluated=hair.evaluated_get(depsgraph)
    hair_mesh=evaluated.to_mesh()
    actual=np.array([v.co[:] for v in hair_mesh.vertices])
    transform=rig.pose.bones['head'].matrix@rig.data.bones['head'].matrix_local.inverted()
    expected=np.array([(transform@v.co)[:] for v in hair.data.vertices])
    hair_error=float(np.max(np.linalg.norm(actual-expected,axis=1)))
    assert hair_error<.00001,'头部转动时发束没有完整跟随头骨'
    evaluated.to_mesh_clear()
    rig.pose.bones['head'].rotation_quaternion=(1,0,0,0)
    bpy.context.view_layer.update()
    loops={}
    for label_action in ['站立','行走','奔跑','挥剑','受击','握拳','倒地']:
        rig.animation_data_clear()
        for bone in rig.pose.bones:
            bone.rotation_quaternion=(1,0,0,0)
            bone.location=(0,0,0)
        action=bpy.data.actions[rig.name+'_'+label_action]
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        scene.frame_set(1)
        start=coordinates()
        scene.frame_set(25)
        end=coordinates()
        if label_action=='挥剑':
            scene.frame_set(13)
            shoulder=rig.pose.bones['upperarm01.R'].head
            elbow=rig.pose.bones['lowerarm01.R'].head
            assert (elbow.x-shoulder.x)*shoulder.x>0 and elbow.z>shoulder.z,'挥剑时右上臂穿向胸部，未从肩外侧抬起'
            loops['挥剑肘部抬高米']=round(elbow.z-shoulder.z,6)
        if label_action!='倒地':
            error=float(np.max(np.linalg.norm(end-start,axis=1)))
            assert error<.0001,label_action+'动作结束后没有回到起始姿态'
            loops[label_action]=round(error,7)
        if label_action=='倒地':
            minimum=[]
            for obj in c.objects:
                if obj.type!='MESH':
                    continue
                evaluated=obj.evaluated_get(depsgraph)
                mesh=evaluated.to_mesh()
                minimum.append(min((obj.matrix_world@v.co).z for v in mesh.vertices))
                evaluated.to_mesh_clear()
            assert min(minimum)>-.001,'倒地动作穿过地面'
            loops['倒地最低点米']=round(min(minimum),6)
    for previous,frame in [('奔跑',7),('关节检查',13),('倒地',25)]:
        rig.animation_data.action=bpy.data.actions[rig.name+'_'+previous]
        rig.animation_data.action_slot=rig.animation_data.action.slots[0]
        scene.frame_set(frame)
        rig.animation_data.action=bpy.data.actions[rig.name+'_站立']
        rig.animation_data.action_slot=rig.animation_data.action.slots[0]
        scene.frame_set(1)
        assert all(rig.pose.bones[name].rotation_quaternion.angle<.0001 for name in ['upperleg01.L','upperleg01.R','lowerleg01.L','jaw','root_motion']),'切回站立时残留了前一个动作的姿态'
        assert rig.pose.bones['root_motion'].location.length<.0001,'切回站立时残留了倒地的根骨骼位移'
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.rotation_quaternion=(1,0,0,0)
        bone.location=(0,0,0)
    scene.frame_set(1)
    reports.append({'体型':label,'身高米':height,'骨骼数':164,'身体顶点数':len(body.data.vertices),
                    '动作数量':8,'关节最大位移米':movements,'发束最大贴合间距米':round(clearance,6),
                    '转头发束跟随误差米':round(hair_error,8),'动作循环与地面检查':loops,'检查结果':'通过'})
assert np.sqrt(np.mean((shapes[0]-shapes[1])**2))>.004,'男女体型仅进行了等比缩放'
assert np.sqrt(np.mean((shapes[0]-shapes[2])**2))>.003,'少年体型缺少实际比例变化'
(ROOT/'docs/四体型检查.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')
print('四种体型的独立比例、164 根骨骼、四影响权重、八种动作及四处关节变形与复位检查通过。')
