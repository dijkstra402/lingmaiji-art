"""回归旧长剑和带厚度修改器的新长戟的真实持握复制。"""
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from emei_weapon import attach_sword,weapon_matrix
from geometry import collection

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_镇脉神将.blend'))
bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
c=bpy.data.collections['GOD_ZM']
rig=next(o for o in c.objects if o.type=='ARMATURE')
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_峨嵋剑修.blend')) as (source,target):
    target.collections=['WPN_SW_EM01']
bpy.context.scene.collection.children.link(target.collections[0])
bpy.context.scene.collection.children.link(bpy.data.collections['WPN_JI_ZM01'])
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
hand=rig.data.bones['weapon_hand.R']
matrix=weapon_matrix(hand.head_local+(hand.tail_local-hand.head_local).normalized()*.075,hand.tail_local-hand.head_local)
results=[]
for source in [target.collections[0],bpy.data.collections['WPN_JI_ZM01']]:
    copies=collection('持握回归_'+source.name)
    originals={obj.name:np.array([v.co[:] for v in obj.data.vertices]) for obj in source.objects}
    attach_sword(source,copies,rig,matrix,'weapon_hand.R')
    maximum=0
    for original in source.objects:
        held=next(o for o in copies.objects if o.name.startswith(original.name+'_持握'))
        evaluated=original.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        expected=np.array([(matrix@v.co)[:] for v in mesh.vertices])
        evaluated.to_mesh_clear()
        assert len(held.data.vertices)==len(expected),'持握复制遗漏了实际修改器几何'
        actual=np.array([v.co[:] for v in held.data.vertices])
        maximum=max(maximum,float(np.max(abs(actual-expected))))
        assert np.max(abs(actual-expected))<1e-5,'持握几何与独立武器最终表面不一致'
        if original.modifiers:
            bm=bmesh.new()
            bm.from_mesh(held.data)
            assert all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True)>0,'持握月牙刃遗漏厚度或面方向错误'
            bm.free()
    rotate_world(rig,'wrist.R',(1,0,0),.6)
    bpy.context.view_layer.update()
    transform=rig.pose.bones['weapon_hand.R'].matrix@hand.matrix_local.inverted()
    for held in copies.objects:
        evaluated=held.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        actual=np.array([v.co[:] for v in mesh.vertices])
        evaluated.to_mesh_clear()
        expected=np.array([(transform@v.co)[:] for v in held.data.vertices])
        assert np.max(abs(actual-expected))<1e-5,'持握复制没有刚性跟随武器挂点'
    for original in source.objects:
        assert np.array_equal(originals[original.name],np.array([v.co[:] for v in original.data.vertices])),'持握动作修改了独立武器源网格'
    rig.pose.bones['wrist.R'].matrix_basis.identity()
    bpy.context.view_layer.update()
    results.append({'武器':source.name,'部件数':len(copies.objects),'几何最大误差米':maximum,'修改器表面与持握跟随':'通过','独立源数据':'保持原样'})
(ROOT/'docs/武器持握复制检查.json').write_text(json.dumps({'武器':results,'结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('旧长剑与带修改器长戟的复制、闭合、刚性跟随及源数据保持检查通过。')
