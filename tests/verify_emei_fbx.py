"""实际回读 Unity 交付 FBX 的贴图、距离网格和完整动作。"""
import json
from pathlib import Path

import bpy
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'exports/CHR_M01_EM01/CHR_M01_EM01.fbx'
spec=json.loads((path.parent/'materials.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(path))
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
meshes=sorted([o for o in bpy.context.scene.objects if o.type=='MESH'],key=lambda o:o.name)
assert len(meshes)==3 and len(rig.data.bones)==187,'FBX 的三级网格或关节缺失'
assert len(bpy.data.actions)==11,'FBX 没有保存十一种独立动作'
for record in spec['materials']:
    if not record['texture']:
        continue
    mat=bpy.data.materials[record['name']]
    texture=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
    assert texture.image.size[0]>0 and texture.image.packed_file,'FBX 图片没有内嵌：'+record['name']
    assert Path(texture.image.filepath).name==record['texture'],'不同材质图片被空路径去重覆盖'
    if record['name'] in ['hair','墨发_发际绒层']:
        assert tuple(texture.image.size)==(1024,512),'FBX 没有保留双区发际图集'
    if record['normalTexture']:
        assert any(n.type=='TEX_IMAGE' and Path(n.image.filepath).name==record['normalTexture'] and n.image.packed_file for n in mat.node_tree.nodes),'FBX 切线法线没有内嵌'
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
triangles=[]
for obj in meshes:
    obj.data.calc_loop_triangles()
    assert all(t.area>0 for t in obj.data.loop_triangles),'FBX 包含零面积三角面'
    triangles.append(len(obj.data.loop_triangles))
    bones={g.index for g in obj.vertex_groups if g.name in rig.data.bones}
    for vertex in obj.data.vertices:
        weights=[g.weight for g in vertex.groups if g.group in bones and g.weight>0]
        assert 1<=len(weights)<=4,'FBX 蒙皮影响超出预算'
        assert abs(sum(weights)-1)<.0002,'FBX 权重未归一化'
    evaluated=obj.evaluated_get(graph)
    points=[obj.matrix_world@v.co for v in evaluated.data.vertices]
    skin_slot=next(i for i,m in enumerate(obj.data.materials) if m.name=='剑修_皮肤')
    skin_ids={i for p in obj.data.polygons if p.material_index==skin_slot for i in p.vertices}
    assert 1.815<max(points[i].z for i in skin_ids)<1.825,'FBX 人体米制尺寸或坐标方向错误'
    assert abs(min(p.z for p in points))<.001,'FBX 脚底没有位于地面'
assert triangles==spec['triangles'],'FBX 实际三角面与材质描述不一致'
rig.animation_data_create()
action=next(a for a in bpy.data.actions if '关节检查' in a.name)
rig.animation_data.action=action
rig.animation_data.action_slot=action.slots[0]
bpy.context.scene.frame_set(13)
support=rig.pose.bones['sleeve_elbow.L']
elbow=rig.pose.bones['lowerarm01.L']
parent=elbow.parent
expected=(parent.matrix@parent.bone.matrix_local.inverted()).to_quaternion().slerp((elbow.matrix@elbow.bone.matrix_local.inverted()).to_quaternion(),.5)
actual=(support.matrix@support.bone.matrix_local.inverted()).to_quaternion()
assert abs(expected.dot(actual))>.99999,'FBX 没有烘焙袖肘支撑约束'
swing=next(a for a in bpy.data.actions if '挥剑' in a.name)
rig.animation_data.action=swing
rig.animation_data.action_slot=swing.slots[0]
bpy.context.scene.frame_set(round(sum(swing.frame_range)/2))
shoulder=rig.matrix_world@rig.pose.bones['upperarm01.R'].head
elbow=rig.matrix_world@rig.pose.bones['lowerarm01.R'].head
assert (elbow.x-shoulder.x)*shoulder.x>0 and elbow.z>shoulder.z,'FBX 挥剑动作把右上臂转向胸部'
deltas={}
for obj in meshes:
    skin_slot=next(i for i,m in enumerate(obj.data.materials) if m.name=='剑修_皮肤')
    face=sorted({i for p in obj.data.polygons if p.material_index==skin_slot for i in p.vertices if obj.data.vertices[i].co.z>1.6})
    assert len(face)>100,'近景皮肤部位丢失'
    for label in ['眨眼','微笑','凝神']:
        action=next(a for a in bpy.data.actions if label in a.name)
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        coordinates=[]
        for frame in [1,13,25]:
            bpy.context.scene.frame_set(frame)
            mesh=obj.evaluated_get(graph).data
            coordinates.append(np.array([mesh.vertices[i].co[:] for i in face]))
        delta=float(np.max(np.linalg.norm(coordinates[1]-coordinates[0],axis=1)))
        assert delta>.0005,'FBX 的'+label+'没有驱动实际面部'
        assert np.max(np.abs(coordinates[2]-coordinates[0]))<.00002,'FBX 表情没有复位'
        deltas[obj.name+'_'+label]=round(delta,6)
report={'文件':path.name,'大小字节':path.stat().st_size,'三级三角面':triangles,'关节':187,'独立动作':11,'挥剑方向':'右肘从肩外侧抬起',
        '面部动作回读位移米':deltas,'材质数':len(spec['materials']),'内嵌图片':'逐材质路径与回读检查通过','检查结果':'通过'}
(ROOT/'docs/峨嵋FBX检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('FBX 的三级网格、米制尺寸、四影响蒙皮、独立动作与完整内嵌贴图检查通过。')
