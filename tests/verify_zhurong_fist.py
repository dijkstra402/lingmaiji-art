"""回读完整握拳，检查半帧路径、真实指腹接触、镜像及动作恢复。"""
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
from guardian_playback import lod_meshes,play_action
from runtime_emei import apply_surface_modifiers,disconnect_fbx_bones,restore_blink
from zhurong_hands import hand_frame

parser=argparse.ArgumentParser(description='祝融完整握拳实物回归')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
path=ROOT/'assets/灵脉纪_祝融.blend'
if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(path))
    bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
    body=next(o for o in bpy.data.collections['GOD_ZR'].objects if o.name.startswith('连续人体_'))
    for modifier in list(body.modifiers):
        if modifier.type=='MASK':
            body.modifiers.remove(modifier)
    levels=[body]
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime/gods/GOD_ZR.glb'),disable_bone_shape=True) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports/GOD_ZR/GOD_ZR.fbx'))
    scene=bpy.data.scenes.new('祝融握拳游戏回读')
    for obj in [o for o in bpy.data.objects if o.type in ['ARMATURE','MESH']]:
        scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
    levels=lod_meshes([o for o in scene.objects if o.type=='MESH'],args.format,'GOD_ZR')
scene=bpy.context.scene
rig=next(o for o in scene.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
anchor=rig
if args.format!='source':
    # 末节尾端由游戏导入器推算，只加载静止骨架数据，避免带入源动作干扰回读。
    with bpy.data.libraries.load(str(path)) as (source,target):
        target.armatures=source.armatures
    anchor=bpy.data.objects.new('握拳静止锚点',target.armatures[0])
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
if args.format=='source':
    game=body.copy()
    game.data=body.data.copy()
    scene.collection.objects.link(game)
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


def positions(obj):
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    points=np.empty((len(mesh.vertices),3),dtype=np.float32)
    mesh.vertices.foreach_get('co',points.ravel())
    evaluated.to_mesh_clear()
    matrix=np.asarray(obj.matrix_world)
    points=np.einsum('ij,nj->ni',matrix[:3,:3],points)+matrix[:3,3]
    assert np.isfinite(points).all(),'完整手面包含无效求值坐标'
    return points


def selections(obj):
    points=positions(obj)
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    normals=np.asarray([v.normal[:] for v in mesh.vertices])
    matrix=np.asarray(obj.matrix_world.inverted().transposed())[:3,:3]
    normals=np.einsum('ij,nj->ni',matrix,normals)
    normals/=np.linalg.norm(normals,axis=1)[:,None]
    assert np.isfinite(normals).all(),'中立手面法线失效'
    rows=[{obj.vertex_groups[g.group].name:g.weight for g in v.groups if obj.vertex_groups[g.group].name in rig.data.bones} for v in mesh.vertices]
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles if args.format=='source' or mesh.materials[t.material_index].name=='祝融_皮肤']
    _,weld=np.unique(np.round(points,7),axis=0,return_inverse=True)
    result={}
    for side in ['L','R']:
        hand={i for i,row in enumerate(rows) if sum(w for name,w in row.items() if name.startswith(('wrist.','metacarpal','finger')) and name.endswith('.'+side))>.1}
        faces=[t for t in triangles if all(i in hand for i in t)]
        origin,across,forward,dorsal=hand_frame(anchor,side)
        length=(anchor.data.bones['finger3-1.'+side].head_local-origin).length
        palm={i for i in hand if .005<(Vector(points[i])-origin).dot(forward)<length*1.05 and sum(w for name,w in rows[i].items() if name.startswith(('wrist.','metacarpal')) and name.endswith('.'+side))>.5 and Vector(normals[i]).dot(-dorsal)>.4}
        pads={}
        for finger in range(1,6):
            bone=anchor.data.bones[f'finger{finger}-3.'+side]
            tangent=(bone.tail_local-bone.head_local).normalized()
            normal=(dorsal-tangent*dorsal.dot(tangent)).normalized()
            pads[finger]=[i for i in hand if sum(w for name,w in rows[i].items() if name.startswith(f'finger{finger}-') and name.endswith('.'+side))>.6 and .65<(Vector(points[i])-bone.head_local).dot(tangent)/bone.length<1.2 and Vector(normals[i]).dot(-normal)>.45]
            assert len(pads[finger])>=8,'真实指腹采样不足：'+side+str(finger)
        fingers={i for i in hand if sum(w for name,w in rows[i].items() if name.startswith(('finger2-','finger3-')) and name.endswith('.'+side))>.4}
        contact={}
        for finger in range(2,6):
            bone=anchor.data.bones[f'finger{finger}-1.'+side]
            tangent=(bone.tail_local-bone.head_local).normalized()
            # 排除相连指蹼，检查实际指身贴合；短小指与无名指并非同名关节对齐。
            ids={i for i in hand if sum(w for name,w in rows[i].items() if name.startswith(f'finger{finger}-') and name.endswith('.'+side))>.5 and (Vector(points[i])-bone.head_local).dot(tangent)>bone.length*.5}
            contact[finger]=[t for t in faces if all(i in ids for i in t)]
            assert contact[finger],'缺少实际指身接触面'
        bone=anchor.data.bones['finger1-2.'+side]
        tangent=(bone.tail_local-bone.head_local).normalized()
        normal=(dorsal-tangent*dorsal.dot(tangent)).normalized()
        proximal=[i for i in hand if sum(w for name,w in rows[i].items() if name.startswith('finger1-') and name.endswith('.'+side))>.6 and .25<(Vector(points[i])-bone.head_local).dot(tangent)/bone.length<.8 and Vector(normals[i]).dot(-normal)>.45]
        assert len(proximal)>=8,'拇指近节接触采样不足'
        result[side]={'faces':faces,'neighbours':[set(weld[list(t)]) for t in faces],
                      'palm':[t for t in faces if all(i in palm for i in t)],
                      'fingers':[t for t in faces if all(i in fingers for i in t)],'pads':pads,
                      'contact':contact,'proximal':proximal}
        assert result[side]['palm'] and result[side]['fingers'],'实际网格缺少掌面或食指接触面'
    evaluated.to_mesh_clear()
    return result


def measure(points,selection,contact=False):
    result={}
    for side,data in selection.items():
        hand=BVHTree.FromPolygons(points,data['faces'],all_triangles=True)
        intersections=sum(a<b and data['neighbours'][a].isdisjoint(data['neighbours'][b]) for a,b in hand.overlap(hand))
        palm=BVHTree.FromPolygons(points,data['palm'],all_triangles=True)
        fingers=BVHTree.FromPolygons(points,data['fingers'],all_triangles=True)
        gaps={}
        inside=0
        for finger,ids in data['pads'].items():
            nearest=[(fingers if finger==1 else palm).find_nearest(Vector(points[i])) for i in ids]
            gaps[finger]=round(float(np.median([p[3] for p in nearest]))*1000,4)
            inside+=sum((Vector(points[i])-hit[0]).dot(hit[1])<-.0001 for i,hit in zip(ids,nearest))
        result[side]={'非邻面交面数':intersections,'指腹间隙中位数毫米':gaps,'指腹潜入采样数':inside}
        if contact:
            trees={finger:BVHTree.FromPolygons(points,faces,all_triangles=True) for finger,faces in data['contact'].items()}
            gaps={}
            for a,b in [(2,3),(3,4),(4,5)]:
                distances=[trees[b].find_nearest(Vector(points[i]))[3]*1000 for i in {i for t in data['contact'][a] for i in t}]
                distances.extend(trees[a].find_nearest(Vector(points[i]))[3]*1000 for i in {i for t in data['contact'][b] for i in t})
                gaps[str(a)+str(b)]={'最近毫米':round(min(distances),4),'百分之五毫米':round(float(np.percentile(distances,5)),4)}
            result[side]['相邻指身间隙']=gaps
            result[side]['拇指近节间隙毫米']=round(min(fingers.find_nearest(Vector(points[i]))[3] for i in data['proximal'])*1000,4)
    return result


def validate(actual,peak=False):
    assert all(v['非邻面交面数']==0 for v in actual.values()),'完整手面自交：'+str(actual)
    if not peak:
        return
    assert all(v['指腹间隙中位数毫米'][f]<4 for v in actual.values() for f in range(2,6)),'四指没有收拢到实际掌面：'+str(actual)
    assert all(v['指腹间隙中位数毫米'][1]<6 for v in actual.values()),'拇指没有覆盖实际食指表面：'+str(actual)
    assert all(p['最近毫米']<2 and p['百分之五毫米']<6 for v in actual.values() for p in v['相邻指身间隙'].values()),'相邻手指仍呈分散爪形：'+str(actual)
    assert all(v['拇指近节间隙毫米']<2 for v in actual.values()),'拇指只有指尖靠近、近节仍悬空：'+str(actual)
    assert all(v['指腹潜入采样数']==0 for v in actual.values()),'指腹潜入了掌面或食指内部：'+str(actual)


report={'格式':args.format,'完整握拳':[]}
for level,obj in enumerate(levels):
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    selection=selections(obj)
    play_action(rig,[obj],'握拳',args.format)
    first=None
    for step in range(49):
        frame=1+step*.5
        scene.frame_set(int(frame),subframe=frame-int(frame))
        bpy.context.view_layer.update()
        points=positions(obj)
        if step==0:
            first=points.copy()
            start_tips={b.name:rig.pose.bones['wrist.'+b.name[-1]].matrix.inverted()@b.head for b in rig.pose.bones if b.name.startswith('finger') and '-3.' in b.name}
            assert max(b.matrix_basis.to_quaternion().angle for b in rig.pose.bones if b.name.startswith(('finger','metacarpal')))<.00001,'握拳起始没有张开双手'
        actual=measure(points,selection,step==24)
        validate(actual,step==24)
        if step==24:
            peak=actual
            cup={b.name:round(float(np.degrees(b.matrix_basis.to_quaternion().angle)),5) for b in rig.pose.bones if b.name.startswith(('metacarpal3.','metacarpal4.'))}
            assert all(4<angle<9 for angle in cup.values()),'尺侧掌骨没有参与真实收握'
            if args.format=='source' and level==0:
                report['末节关节相对腕骨位移米']={name:round(((rig.pose.bones['wrist.'+name[-1]].matrix.inverted()@rig.pose.bones[name].head)-point).length,9) for name,point in start_tips.items()}
            tails={side:np.asarray([rig.matrix_world@rig.pose.bones[f'finger{f}-{j}.'+side].tail for f in range(1,6) for j in range(1,4)]) for side in ['L','R']}
            tails['R'][:,0]*=-1
            mirrored=float(np.max(np.linalg.norm(tails['L']-tails['R'],axis=1)))
            assert mirrored<.00015,'两侧握拳没有镜像对掌'
    assert np.max(abs(points-first))<.000001,'握拳末帧没有恢复起始皮肤'
    if args.format=='source' and level==0:
        scene.frame_set(13)
        bpy.context.view_layer.update()
        rig.animation_data.action=None
        for joint in range(1,4):
            rig.pose.bones[f'finger2-{joint}.R'].matrix_basis.identity()
        bpy.context.view_layer.update()
        rejected=False
        try:
            validate(measure(positions(obj),selection,True),True)
        except AssertionError:
            rejected=True
        assert rejected,'张开的食指没有被完整握拳检查拒绝'
        play_action(rig,[obj],'握拳','source')
        scene.frame_set(13)
        bpy.context.view_layer.update()
        validate(measure(positions(obj),selection,True),True)
        report['破坏实际食指与恢复']='通过'
    play_action(rig,[obj],'站立',args.format)
    scene.frame_set(1)
    bpy.context.view_layer.update()
    assert max(b.matrix_basis.to_quaternion().angle for b in rig.pose.bones if b.name.startswith(('finger','metacarpal')))<.00001,'切回站立仍残留握拳姿态'
    report['完整握拳'].append({'层级':level,'模式':('源保体积' if level==0 else '游戏四影响') if args.format=='source' else '实际游戏网格','半帧采样数':49,'峰值':peak,'尺侧掌骨转角度':cup,'左右指骨最大镜像差毫米':round(mirrored*1000,6),'末帧与切换复位':'通过'})
    print('完整握拳通过：',report['完整握拳'][-1],flush=True)
report['结果']='通过'
(ROOT/'docs'/('祝融握拳'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
