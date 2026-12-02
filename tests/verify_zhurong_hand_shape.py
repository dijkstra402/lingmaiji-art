"""检查连续手背塑形的真实表面、制作边界及缺失细节后的拒绝与恢复。"""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_zhurong import prepare
from guardian_playback import lod_meshes
from runtime_emei import disconnect_fbx_bones
from zhurong_hands import hand_frame,refine_hand_shape,refine_hand_weights,refit_hand_joints

parser=argparse.ArgumentParser(description='祝融连续手背塑形检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
scene,c,rig,body=prepare()
refit_hand_joints(body,rig)
refine_hand_weights(body,rig)
samples=[]
for side in ['L','R']:
    origin,_,_,dorsal=hand_frame(rig,side)
    for finger in range(2,6):
        for joint in [1,2,3]:
            bone=rig.data.bones[f'finger{finger}-{joint}.'+side]
            tangent=(bone.tail_local-bone.head_local).normalized()
            normal=(dorsal-tangent*dorsal.dot(tangent)).normalized()
            samples.append((f'指节{finger}-{joint}.'+side,bone.head_local.copy(),normal))
        head=rig.data.bones[f'finger{finger}-1.'+side].head_local
        samples.append((f'肌腱{finger}.'+side,origin.lerp(head,.6),dorsal))


def heights(obj,skin_only=False):
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    faces=[tuple(t.vertices) for t in mesh.loop_triangles if not skin_only or mesh.materials[t.material_index].name=='祝融_皮肤']
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    result={}
    for name,point,normal in samples:
        hit=tree.ray_cast(point+normal*.06,-normal,.12)[0]
        assert hit is not None,'真实手背表面未命中：'+name
        result[name]=(hit-point).dot(normal)
    evaluated.to_mesh_clear()
    return result


def validate(values):
    deltas={name:(value-baseline[name])*1000 for name,value in values.items()}
    assert all(.025<value<1.7 for name,value in deltas.items() if name.startswith('指节')),'指节体积缺失或形成过高凸包：'+str(deltas)
    assert all(.025<value<.65 for name,value in deltas.items() if name.startswith('肌腱')),'连续肌腱缺失或形成硬脊：'+str(deltas)
    return {name:round(value,4) for name,value in deltas.items()}


baseline=heights(body)
report={'格式':args.format,'真实手背表面':[]}
if args.format=='source':
    vertices=np.asarray([v.co[:] for v in body.data.vertices])
    uv=np.asarray([v.uv[:] for v in body.data.uv_layers.active.data])
    keys={k.name:np.asarray([v.co[:] for v in k.data]) for k in body.data.shape_keys.key_blocks}
    bones={b.name:np.asarray(b.matrix_local) for b in rig.data.bones}
    weights=[{body.vertex_groups[g.group].name:g.weight for g in v.groups} for v in body.data.vertices]
    fixed=[i for i,row in enumerate(weights) if sum(w for name,w in row.items() if name.startswith(('wrist.','metacarpal','finger')))<=.5]
    nails={i for p,t in zip(body.data.polygons,body.data.attributes['指甲归属'].data) if t.value for i in p.vertices}
    refine_hand_shape(body,rig)
    shaped=np.asarray([v.co[:] for v in body.data.vertices])
    delta=shaped-vertices
    assert np.array_equal(vertices[fixed],shaped[fixed]),'连续塑形修改了非手部控制点'
    assert np.array_equal(vertices[list(nails)],shaped[list(nails)]),'连续甲床发生位移'
    assert np.array_equal(uv,np.asarray([v.uv[:] for v in body.data.uv_layers.active.data])),'连续塑形改变了原UV'
    assert all(np.array_equal(value,np.asarray(rig.data.bones[name].matrix_local)) for name,value in bones.items()),'连续塑形改动了骨架'
    assert weights==[{body.vertex_groups[g.group].name:g.weight for g in v.groups} for v in body.data.vertices],'连续塑形改动了原权重'
    assert all(np.max(abs(np.asarray([v.co[:] for v in key.data])-keys[key.name]-delta))<.0000002 for key in body.data.shape_keys.key_blocks),'面部相对笼形没有保留原差量'
    validate(heights(body))
    for key in body.data.shape_keys.key_blocks:
        key.data.foreach_set('co',keys[key.name].astype(np.float32).ravel())
    body.data.vertices.foreach_set('co',vertices.astype(np.float32).ravel())
    body.data.update()
    bpy.context.view_layer.update()
    rejected=False
    try:
        validate(heights(body))
    except AssertionError:
        rejected=True
    assert rejected,'真实回退手背细节没有被拒绝'
    for key in body.data.shape_keys.key_blocks:
        key.data.foreach_set('co',(keys[key.name]+delta).astype(np.float32).ravel())
    body.data.vertices.foreach_set('co',shaped.astype(np.float32).ravel())
    body.data.update()
    bpy.context.view_layer.update()
    validate(heights(body))
    report['制作边界']={'非手部固定点':len(fixed),'连续甲床固定点':len(nails),'控制拓扑、UV、权重和面部相对差量':'保持','真实回退与恢复':'通过'}

if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
    bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
    levels=[next(o for o in bpy.data.collections['GOD_ZR'].objects if o.name.startswith('连续人体_'))]
    for modifier in list(levels[0].modifiers):
        if modifier.type=='MASK':
            levels[0].modifiers.remove(modifier)
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime/gods/GOD_ZR.glb'),disable_bone_shape=True) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports/GOD_ZR/GOD_ZR.fbx'))
    scene=bpy.data.scenes.new('祝融手背游戏回读')
    for obj in [o for o in bpy.data.objects if o.type in ['ARMATURE','MESH']]:
        scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
    levels=lod_meshes([o for o in scene.objects if o.type=='MESH'],args.format,'GOD_ZR')
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
for level,obj in enumerate(levels):
    deltas=validate(heights(obj,args.format!='source'))
    report['真实手背表面'].append({'层级':level,'相对未塑形表面高度增量毫米':deltas})
report['结果']='通过'
(ROOT/'docs'/('祝融手背塑形'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('连续手背真实表面、制作边界及回退恢复检查通过。',flush=True)
