"""验证神将真实绑定、独立甲片、神技动作、复位与觉醒共用关系。"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_镇脉神将.blend'))
bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_ZM']
rig=next(o for o in c.objects if o.type=='ARMATURE')
meshes=[o for o in c.objects if o.type=='MESH']
awakening=bpy.data.collections['GOD_ZM_AWK']
assert len(rig.data.bones)==209,'神将缺少完整面部、手指、两处武服肩部支撑或二十处腰甲铰链'
assert len(awakening.objects)==3 and not any(o.type=='ARMATURE' for o in awakening.objects),'觉醒应只增加神环和镇印，不复制人体或骨架'
assert len([a for a in bpy.data.actions if a.name.startswith(rig.name+'_')])==14,'缺少基础、表情或三种独立神技动作'
assert len([o for o in meshes if o.name.startswith('神将甲_鱼鳞裙甲_')])==80,'四面四行五列的裙甲没有完整生成'
assert len([b for b in rig.data.bones if b.name.startswith('armor_waist_')])==20,'腰甲没有按片设置铰链'
for bone in [b for b in rig.data.bones if b.name.startswith('armor_waist_')]:
    piece=next(o for o in meshes if o.get('绑定关节')==bone.name)
    assert (piece.data.vertices[3].co-bone.head_local).length<1e-5,'腰甲铰链没有位于实际上缘中心'
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()


def coordinates(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    result=np.array([(obj.matrix_world@v.co)[:] for v in mesh.vertices])
    evaluated.to_mesh_clear()
    return result


records=[]
for obj in [*meshes,*awakening.objects]:
    assert obj.parent==rig and any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers),obj.name+'未绑定共享骨架'
    assert len(obj.data.uv_layers)==1 and obj.data.materials,obj.name+'缺少 UV 或材质'
    for vertex in obj.data.vertices:
        row=[g.weight for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones]
        assert row and abs(sum(row)-1)<.0001,obj.name+'实际骨骼权重没有归一化'
    if not obj.name.startswith(('神将甲_','神将盔_','神将觉醒_','镇关戟_')):
        continue
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    assert all(math.isfinite(value) for v in mesh.vertices for value in v.co),obj.name+'出现无效坐标'
    assert all(abs(n.vector.length-1)<.0005 for n in mesh.corner_normals),obj.name+'存在无效方向法线'
    bm=bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_manifold for e in bm.edges),obj.name+'的最终表面存在破口'
    volume=bm.calc_volume(signed=True)
    assert volume>1e-13,obj.name+'表面方向反转或失去实体体积'
    bm.free()
    mesh.calc_loop_triangles()
    assert all(t.area>0 for t in mesh.loop_triangles),obj.name+'出现零面积面'
    if '甲片厚度米' in obj:
        triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
        tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],triangles,all_triangles=True)
        pairs=[(a,b) for a,b in tree.overlap(tree) if a<b and set(triangles[a]).isdisjoint(triangles[b])]
        assert not pairs,obj.name+'独立甲片自交：'+str(len(pairs))
        records.append({'名称':obj.name,'最终三角面':len(triangles),'自交数':len(pairs),'体积立方米':volume})
    evaluated.to_mesh_clear()
plate=next(o for o in meshes if o.name=='神将甲_叠片肩甲_L_0')
before=coordinates(plate)
rotate_world(rig,'upperarm01.L',(0,1,0),-.45)
bpy.context.view_layer.update()
movement=float(np.max(np.linalg.norm(coordinates(plate)-before,axis=1)))
assert movement>.04,'肩部关节没有驱动实际肩甲'
rig.pose.bones['upperarm01.L'].matrix_basis.identity()
bpy.context.view_layer.update()
assert np.max(abs(coordinates(plate)-before))<1e-5,'肩部复位后甲片没有恢复'
helmet=next(o for o in meshes if o.name=='神将盔_玄铜兜鍪')
before=coordinates(helmet)
rotate_world(rig,'head',(0,0,1),.4)
bpy.context.view_layer.update()
assert np.max(np.linalg.norm(coordinates(helmet)-before,axis=1))>.025,'头部转动没有驱动兜鍪'
rig.pose.bones['head'].matrix_basis.identity()
bpy.context.view_layer.update()
assert np.max(abs(coordinates(helmet)-before))<1e-5,'头盔复位后没有恢复'
poses={}
foot=next(o for o in meshes if o.name=='守脉袍_云履纳底.L')
for label in ['破阵','军魂','守关']:
    action=bpy.data.actions[rig.name+'_'+label]
    rig.animation_data_create()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    scene.frame_set(1)
    start=coordinates(plate)
    footstart=coordinates(foot)
    scene.frame_set(13)
    midpoint=np.array([p.head[:] for p in [rig.pose.bones['wrist.L'],rig.pose.bones['wrist.R'],rig.pose.bones['head']]])
    assert np.all(np.isfinite(midpoint)),label+'产生无效姿态'
    if label=='守关':
        assert abs(np.min(coordinates(foot)[:,2])-np.min(footstart[:,2]))<.001,'守关屈膝后脚底悬空或下沉'
    scene.frame_set(25)
    assert np.max(abs(coordinates(plate)-start))<1e-5,label+'动作首尾没有复位'
    poses[label]=midpoint.round(6).tolist()
assert all(np.linalg.norm(np.array(poses[a])-np.array(poses[b]))>.03 for a,b in [('破阵','军魂'),('军魂','守关'),('破阵','守关')]),'三种神技复用了同一姿态'
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
height=max(np.max(coordinates(o)[:,2]) for o in meshes if o.get('部位')!='武器')
assert 2.0<height<2.3,'神将盔缨与人体的米制比例不正确'
report={'标识':c.name,'骨骼数':len(rig.data.bones),'人物网格数':len(meshes),'头盔顶高米':round(float(height),4),
        '独立甲片':records,'独立甲片数':len(records),'肩甲关节位移米':movement,
        '三种神技峰值关节位置':poses,'觉醒':'共用身体与骨架，仅三个附加网格','结果':'通过','美术状态':'继续近景与动作打磨'}
(ROOT/'docs/镇脉神将检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('神将绑定、独立甲片实体、关节变形、三种神技和觉醒共用检查通过。')
