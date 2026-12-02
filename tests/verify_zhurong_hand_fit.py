"""检查真实制作边界、皮肤内关节与双蒙皮深屈曲，不把它作为完整握拳验收。"""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_zhurong import prepare
from guardian_playback import lod_meshes
from runtime_emei import apply_surface_modifiers,disconnect_fbx_bones,restore_blink
from zhurong_hands import hand_frame,refine_hand_weights,refit_hand_joints

parser=argparse.ArgumentParser(description='祝融指关节与局部蒙皮检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
report={'格式':args.format,'屈曲检查':[],'范围':'关节拟合和四指深屈曲；完整握拳对掌另行验收'}


def positions(obj):
    evaluation=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluation.to_mesh()
    points=np.empty((len(mesh.vertices),3),dtype=np.float32)
    mesh.vertices.foreach_get('co',points.ravel())
    matrix=np.asarray(obj.matrix_world)
    evaluation.to_mesh_clear()
    points=np.einsum('ij,nj->ni',matrix[:3,:3],points)+matrix[:3,3]
    assert np.isfinite(points).all(),'真实皮肤求值坐标包含无效数值'
    return points


def extract(obj):
    points=positions(obj)
    evaluation=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluation.to_mesh()
    mesh.calc_loop_triangles()
    rows=[{obj.vertex_groups[g.group].name:g.weight for g in v.groups if obj.vertex_groups[g.group].name in rig.data.bones} for v in mesh.vertices]
    faces=[tuple(t.vertices) for t in mesh.loop_triangles if args.format=='source' or mesh.materials[t.material_index].name=='祝融_皮肤']
    evaluation.to_mesh_clear()
    return points,rows,faces


if args.format=='source':
    scene,c,rig,body=prepare()
    vertices=np.asarray([v.co[:] for v in body.data.vertices])
    uv=np.asarray([v.uv[:] for v in body.data.uv_layers.active.data])
    keys={k.name:np.asarray([v.co[:] for v in k.data]) for k in body.data.shape_keys.key_blocks}
    bones={b.name:np.asarray(b.matrix_local) for b in rig.data.bones if not b.name.startswith(('finger','metacarpal'))}
    weights=[{body.vertex_groups[g.group].name:g.weight for g in v.groups} for v in body.data.vertices]
    fixed={i for i,row in enumerate(weights) if sum(w for n,w in row.items() if n.startswith(('wrist.','metacarpal','finger')))<=.05}
    neutral=extract(body)[0]
    refit_hand_joints(body,rig)
    refine_hand_weights(body,rig)
    assert np.array_equal(vertices,np.asarray([v.co[:] for v in body.data.vertices])),'关节拟合改动了人体控制点'
    assert np.array_equal(uv,np.asarray([v.uv[:] for v in body.data.uv_layers.active.data])),'关节拟合改动了UV'
    assert all(np.array_equal(keys[k.name],np.asarray([v.co[:] for v in k.data])) for k in body.data.shape_keys.key_blocks),'关节拟合改动了面部修形'
    error=max(float(np.max(abs(value-np.asarray(rig.data.bones[name].matrix_local)))) for name,value in bones.items())
    assert error<.000001,'手腕以上骨架发生变化'
    actual=[{body.vertex_groups[g.group].name:g.weight for g in v.groups} for v in body.data.vertices]
    assert all(weights[i]==actual[i] for i in fixed),'手部以外权重被改动'
    assert all(len([w for n,w in row.items() if n in rig.data.bones and w>0])<=4 and abs(sum(w for n,w in row.items() if n in rig.data.bones)-1)<.000001 for row in actual),'控制点没有保持四影响归一化'
    for i,row in enumerate(actual):
        added=set(row)-set(weights[i])
        family={n.split('-')[0] for n in weights[i] if n.startswith('finger')}
        assert all(not n.startswith('finger') or n.split('-')[0] in family for n in added),'局部平滑向邻指增加了影响'
    neutral_error=float(np.max(abs(neutral-extract(body)[0])))
    assert neutral_error<.000001,'关节修正改变了中立皮肤'
    report['制作边界']={'原始控制点、UV与面部修形':'保持','未改权重点数':len(fixed),'非手部骨架矩阵最大差':error,'中立皮肤最大差米':neutral_error}

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
rig=bpy.data.objects['GOD_ZR_Rig']
axes={side:hand_frame(rig,side)[3].copy() for side in ['L','R']}
if args.format=='source':
    body=next(o for o in bpy.data.collections['GOD_ZR'].objects if o.name.startswith('连续人体_'))
    assert body['指关节拟合最大位移米']>0 and '指节权重' in body,'正式源文件没有应用指关节制作步骤'
    for modifier in list(body.modifiers):
        if modifier.type=='MASK':
            body.modifiers.remove(modifier)
    levels=[body]
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/'assets/runtime/gods/GOD_ZR.glb' if args.format=='glb' else ROOT/'exports/GOD_ZR/GOD_ZR.fbx'
    bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(path))
    scene=bpy.data.scenes.new('祝融指关节游戏回读')
    for obj in [o for o in bpy.data.objects if o.type in ['ARMATURE','MESH']]:
        scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
    rig=next(o for o in scene.objects if o.type=='ARMATURE')
    levels=lod_meshes([o for o in scene.objects if o.type=='MESH'],args.format,'GOD_ZR')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.rotation_mode='QUATERNION'
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
if args.format=='source':
    game=body.copy()
    game.data=body.data.copy()
    bpy.context.scene.collection.objects.link(game)
    bpy.ops.object.select_all(action='DESELECT')
    game.select_set(True)
    bpy.context.view_layer.objects.active=game
    game.modifiers.remove(next(m for m in game.modifiers if m.type=='ARMATURE'))
    apply_surface_modifiers(game)
    for group in list(game.vertex_groups):
        if group.name not in rig.data.bones:
            game.vertex_groups.remove(group)
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL',limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL',lock_active=False)
    restore_blink(game,rig)
    modifier=game.modifiers.new('游戏四影响','ARMATURE')
    modifier.object=rig
    modifier.use_deform_preserve_volume=False
    levels.append(game)


def centers(points,rows,faces):
    errors=[]
    for side in ['L','R']:
        hand={i for i,row in enumerate(rows) if sum(w for n,w in row.items() if n.startswith(('wrist.','metacarpal','finger')) and n.endswith('.'+side))>.1}
        surface=BVHTree.FromPolygons(points,[t for t in faces if all(i in hand for i in t)],all_triangles=True)
        for finger in range(1,6):
            ids={i for i,row in enumerate(rows) if sum(w for n,w in row.items() if n.startswith(f'finger{finger}-') and n.endswith('.'+side))>.3}
            segment=BVHTree.FromPolygons(points,[t for t in faces if all(i in ids for i in t)],all_triangles=True)
            for joint in range(1,4):
                bone=rig.data.bones[f'finger{finger}-{joint}.'+side]
                tangent=(rig.matrix_world.to_3x3()@(bone.tail_local-bone.head_local)).normalized()
                normal=(axes[side]-tangent*axes[side].dot(tangent)).normalized()
                point=rig.matrix_world@bone.head_local
                tree=surface if joint==1 else segment
                a=tree.ray_cast(point+normal*.04,-normal,.08)[0]
                b=tree.ray_cast(point-normal*.04,normal,.08)[0]
                assert a is not None and b is not None,'正式模型指关节没有处于真实皮肤内：'+bone.name
                errors.append(abs(((a+b)/2-point).dot(normal)))
    assert max(errors)<.002,'指关节偏离掌背截面中心：'+str(max(errors)*1000)
    return max(errors)*1000


for level,obj in enumerate(levels):
    points,rows,faces=extract(obj)
    center_error=centers(points,rows,faces)
    if args.format=='source' and level==0:
        bone=rig.data.bones['finger3-2.R']
        matrix,length=bone.matrix_local.copy(),bone.length
        bpy.context.view_layer.objects.active=rig
        rig.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        changed=rig.data.edit_bones['finger3-2.R']
        changed.head+=axes['R']*.007
        changed.tail+=axes['R']*.007
        bpy.ops.object.mode_set(mode='OBJECT')
        rejected=False
        try:
            centers(points,rows,faces)
        except AssertionError:
            rejected=True
        assert rejected,'人为偏移的关节没有被拒绝'
        bpy.ops.object.mode_set(mode='EDIT')
        changed=rig.data.edit_bones['finger3-2.R']
        changed.matrix=matrix
        changed.length=length
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.context.view_layer.update()
        centers(*extract(obj))
        report['偏移关节拒绝与恢复']='通过'
    _,weld=np.unique(np.round(points,7),axis=0,return_inverse=True)
    hand={i for i,row in enumerate(rows) if sum(w for n,w in row.items() if n.startswith(('wrist.','metacarpal','finger')))>.1}
    hand_faces=[t for t in faces if all(i in hand for i in t)]
    neighbours=[set(weld[list(t)]) for t in hand_faces]
    for strength in [0,.25,.5,.75,1,.75,.5,.25,0]:
        for side in ['L','R']:
            for finger in range(2,6):
                for joint,angle in enumerate([1.1,1.25,.7],1):
                    bone=rig.data.bones[f'finger{finger}-{joint}.'+side]
                    tangent=(bone.tail_local-bone.head_local).normalized()
                    axis=tangent.cross(-(rig.matrix_world.to_3x3().inverted()@axes[side])).normalized()
                    rest=bone.matrix_local.to_quaternion()
                    rig.pose.bones[bone.name].rotation_quaternion=rest.inverted()@Quaternion(axis,angle*strength)@rest
        bpy.context.view_layer.update()
        actual=positions(obj)
        tree=BVHTree.FromPolygons(actual,hand_faces,all_triangles=True)
        intersections=sum(a<b and neighbours[a].isdisjoint(neighbours[b]) for a,b in tree.overlap(tree))
        assert intersections==0,f'{args.format}层级{level}屈曲幅度{strength}出现手面反折：{intersections}'
    assert np.max(abs(points-actual))<.000001,'深屈曲复位后手面未还原'
    report['屈曲检查'].append({'层级':level,'模式':('源保体积' if level==0 else '游戏四影响') if args.format=='source' else '实际游戏网格','关节截面最大偏差毫米':round(center_error,4),'完整手面采样':9,'非邻面交面':0,'复位':'通过'})
    print('指关节检查通过：',report['屈曲检查'][-1],flush=True)
report['结果']='通过'
(ROOT/'docs'/('祝融指关节'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
