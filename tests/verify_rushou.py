"""实测蓐收盾带、甲片实体、悬衡关节与两种蒙皮下完整皮肤间隙。"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import play_action
from runtime_emei import apply_surface_modifiers,restore_blink

parser=argparse.ArgumentParser(description='检查蓐收的实际实体、悬衡和动作间隙')
parser.add_argument('--structure-only',action='store_true',help='仅执行实体与骨架检查，便于近景几何迭代')
parser.add_argument('--fail-fast',action='store_true',help='首次真实穿插立即报告，便于缩短修形反馈')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_蓐收.blend'))
bpy.context.window.scene=bpy.data.scenes['蓐收_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_RS']
rig=bpy.data.objects['GOD_RS_Rig']
meshes=[o for o in c.objects if o.type=='MESH']
body=next(o for o in meshes if o.name.startswith('连续人体_'))
awake=list(bpy.data.collections['GOD_RS_AWK'].objects)
labels=['站立','行走','奔跑','施法','受击','倒地','关节检查','握拳','眨眼','微笑','凝神','金身','反锋','天秤']
controls=[rig.pose.bones[n] for n in ['balance_beam','balance_pan.L','balance_pan.R']]
assert len(rig.data.bones)==215,'完整人体、腰甲、盾架与悬衡骨架不符'
assert {a.name for a in bpy.data.actions}=={rig.name+'_'+label for label in labels},'十四段完整动作不符'
assert rig.data.bones['shield_mount.L'].parent.name=='lowerarm02.L','前臂盾架没有随实际腕肘关节绑定'
assert len(awake)==7,'衡梁、衡柱、轴承、光轮、盘体、金口和链环缺失'
assert not any('玄冥' in o.name for o in meshes+awake),'残留冰冠或寒轮部件'
for obj in meshes+awake:
    assert obj.parent==rig and any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers),obj.name+'未绑定共享骨架'
    assert len(obj.data.uv_layers)==1 and obj.data.materials,obj.name+'缺少实际 UV 或材质'
    for v in obj.data.vertices:
        row=[g.weight for g in v.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0]
        assert 1<=len(row)<=4 and abs(sum(row)-1)<.0001,obj.name+'没有四影响归一化'
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
for obj in awake:
    obj.hide_set(False)
bpy.context.view_layer.update()


def surface(obj):
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    faces=[tuple(t.vertices) for t in mesh.loop_triangles]
    assert all(t.area>0 for t in mesh.loop_triangles),obj.name+'有退化三角面'
    assert all(abs(n.vector.length-1)<.0005 for n in mesh.corner_normals),obj.name+'法线失效'
    evaluated.to_mesh_clear()
    return points,faces


def closed(obj):
    points,faces=surface(obj)
    data=bpy.data.meshes.new('金甲盾衡实体实测')
    data.from_pydata(points,[],faces)
    bm=bmesh.new()
    bm.from_mesh(data)
    assert all(edge.is_manifold for edge in bm.edges),obj.name+'有破口或非流形接缝'
    assert bm.calc_volume(signed=True)>0,obj.name+'实体内外朝向有误'
    unseen=set(bm.verts)
    components={}
    euler=[]
    while unseen:
        stack=[unseen.pop()]
        group=set(stack)
        while stack:
            for edge in stack.pop().link_edges:
                for v in edge.verts:
                    if v in unseen:
                        unseen.remove(v)
                        group.add(v)
                        stack.append(v)
        components.update((v.index,len(euler)) for v in group)
        euler.append(len(group)-len({e for v in group for e in v.link_edges})+len({f for v in group for f in v.link_faces}))
    bm.free()
    bpy.data.meshes.remove(data)
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    # 铆钉、链环与浮雕是装配实体；同一实体内部不得折叠相交。
    crossings=sum(a<b and components[faces[a][0]]==components[faces[b][0]] and set(faces[a]).isdisjoint(faces[b]) for a,b in tree.overlap(tree))
    assert crossings==0,obj.name+'部件内部反折：'+str(crossings)
    return {'名称':obj.name,'闭合部件':len(euler),'Euler':sorted(euler),'三角面':len(faces),'部件内部自交':crossings}


parts=[o for o in meshes if o.name.startswith(('蓐收冠_','蓐收饰_','蓐收腰_','蓐收甲_鞶带','蓐收甲_叠片肩甲_','蓐收甲_肩缘铆钉_','守衡盾_'))]+awake
records=[closed(o) for o in parts]
by_name={row['名称']:row for row in records}
assert by_name['蓐收觉醒_二百三十二枚闭合链环']['Euler']==[0]*232,'实际链环没有闭合或环数不符'
assert by_name['蓐收觉醒_双层弧底衡盘']['Euler']==[2,2],'衡盘底部破口或缺失厚度'
assert by_name['守衡盾_双束臂革带_持握']['Euler']==[0,0],'实际束臂带不是两条闭合实体'
damaged=c.objects['守衡盾_七毫米弧面盾板_持握'].copy()
damaged.data=damaged.data.copy()
c.objects.link(damaged)
bm=bmesh.new()
bm.from_mesh(damaged.data)
bm.faces.ensure_lookup_table()
bmesh.ops.delete(bm,geom=[bm.faces[0]],context='FACES')
bm.to_mesh(damaged.data)
bm.free()
rejected=False
try:
    closed(damaged)
except AssertionError:
    rejected=True
assert rejected,'真实破损盾板没有被拒绝'
data=damaged.data
bpy.data.objects.remove(damaged,do_unlink=True)
bpy.data.meshes.remove(data)
closed(c.objects['守衡盾_七毫米弧面盾板_持握'])
play_action(rig,meshes,'眨眼','source')
scene.frame_set(1)
baseline={name:(rig.pose.bones[name].rotation_quaternion.copy(),rig.pose.bones[name].location.copy()) for name in ['orbicularis03.L','orbicularis03.R','orbicularis04.L','orbicularis04.R']}
scene.frame_set(13)
blink={name:{'局部转角度':float(bone.rotation_quaternion.rotation_difference(baseline[name][0]).angle*180/np.pi),'轴心位移米':float((bone.location-baseline[name][1]).length)} for name,bone in [(n,rig.pose.bones[n]) for n in baseline]}
assert min(row['局部转角度'] for row in blink.values())>1,'眨眼关节没有真实运动'
(ROOT/'docs/蓐收头脸检查.json').write_text(json.dumps({'眨眼关节峰值':blink,'说明':'眼口核心连续，保护区外增宽下颌；整体美术待验收'},ensure_ascii=False,indent=2)+'\n')
movement=[]
for label in ['金身','反锋','天秤']:
    play_action(rig,meshes,label,'source')
    scene.frame_set(1)
    before={o.name:np.asarray(surface(o)[0]) for o in awake}
    shield_start=np.asarray(surface(c.objects['守衡盾_七毫米弧面盾板_持握'])[0])
    scene.frame_set(13)
    assert min(b.rotation_quaternion.angle for b in controls)>.03,'三处悬衡关节没有实际运动'
    for side in ['L','R']:
        pan=rig.pose.bones['balance_pan.'+side]
        rest=rig.data.bones[pan.name].head_local
        anchor=rig.pose.bones['balance_beam'].matrix@rig.data.bones['balance_beam'].matrix_local.inverted()@rest
        assert (pan.head-anchor).length<.000001,'衡盘悬点脱离衡梁'
        axis=(pan.tail-pan.head).normalized()
        body_axis=rig.pose.bones['spine02'].matrix@rig.data.bones['spine02'].matrix_local.inverted()@Vector((0,0,1))-rig.pose.bones['spine02'].matrix@rig.data.bones['spine02'].matrix_local.inverted()@Vector((0,0,0))
        assert axis.dot(-body_axis.normalized())>.99999,'悬衡盘反向补偿未保持盘面平衡'
    displacement=max(float(np.linalg.norm(np.asarray(surface(o)[0])-before[o.name],axis=1).max()) for o in awake)
    shield_displacement=float(np.linalg.norm(np.asarray(surface(c.objects['守衡盾_七毫米弧面盾板_持握'])[0])-shield_start,axis=1).max())
    assert displacement>.015 and shield_displacement>.03,'实际衡盘或前臂盾没有随动作运动'
    play_action(rig,meshes,'站立','source')
    scene.frame_set(1)
    error=max(float(np.max(abs(np.asarray(surface(o)[0])-before[o.name]))) for o in awake)
    assert error<.000001,'从神技峰值切回站立后悬衡残留姿态'
    movement.append({'动作':label,'悬衡峰值位移米':displacement,'盾板峰值位移米':shield_displacement,'切回站立最大误差米':error})
if args.structure_only:
    print('蓐收最新实体、破损恢复、悬衡平衡与切换复位检查通过。',flush=True)
    sys.exit(0)
for obj in awake:
    obj.hide_set(True)
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
for modifier in list(body.modifiers):
    if modifier.type=='MASK':
        body.modifiers.remove(modifier)
bpy.context.view_layer.update()
parts=[o for o in meshes if o.name.startswith(('蓐收衣_','蓐收履_','蓐收冠_','蓐收甲_','蓐收饰_','蓐收腰_','蓐收发_分束长发','守衡盾_')) and not o.name.startswith('蓐收履_千层纳底.')]
failures=[]
results=[]
for linear in [False,True]:
    if linear:
        for obj in meshes:
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active=obj
            for modifier in list(obj.modifiers):
                if modifier.type=='ARMATURE':
                    obj.modifiers.remove(modifier)
            apply_surface_modifiers(obj)
            for group in list(obj.vertex_groups):
                if group.name not in rig.data.bones:
                    obj.vertex_groups.remove(group)
            bpy.ops.object.vertex_group_limit_total(limit=4)
            bpy.ops.object.vertex_group_normalize_all(lock_active=False)
            restore_blink(obj,rig)
            modifier=obj.modifiers.new('实际游戏四影响线性','ARMATURE')
            modifier.object=rig
            modifier.use_deform_preserve_volume=False
    for label in labels:
        play_action(rig,meshes,label,'source')
        frames=range(1,26) if label in ['金身','反锋','天秤'] else [1,7,13,19,25]
        for frame in frames:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            skin=BVHTree.FromPolygons(*surface(body),all_triangles=True)
            points=[]
            faces=[]
            owners=[]
            for obj in parts:
                p,f=surface(obj)
                offset=len(points)
                points.extend(p)
                faces.extend(tuple(offset+i for i in t) for t in f)
                owners.extend([obj.name]*len(f))
            tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
            counts=Counter(owners[a] for a,b in tree.overlap(skin))
            shield_ids=[i for i,name in enumerate(owners) if name.startswith('守衡盾_') and not name.startswith(('守衡盾_双束臂革带','守衡盾_四座承托拱桥'))]
            garment_faces=[face for face,name in zip(faces,owners) if name.startswith(('蓐收衣_','蓐收甲_'))]
            shield_tree=BVHTree.FromPolygons(points,[faces[i] for i in shield_ids],all_triangles=True)
            garments=BVHTree.FromPolygons(points,garment_faces,all_triangles=True)
            garment_counts=Counter(owners[shield_ids[a]] for a,b in shield_tree.overlap(garments))
            if counts or garment_counts:
                failures.append({'蒙皮':'线性' if linear else '保体积','动作':label,'帧':frame,'与完整皮肤交面':dict(counts),'盾面与实际衣甲交面':dict(garment_counts)})
                assert not args.fail_fast,'首个实际穿插：'+str(failures[-1])
        results.append({'蒙皮':'线性' if linear else '保体积','动作':label,'帧':list(frames)})
        print(('线性' if linear else '保体积')+label+'完整皮肤间隙已检查。',flush=True)
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
if failures:
    Path('/private/tmp/rushou-clearance-failures.json').write_text(json.dumps(failures,ensure_ascii=False,indent=2)+'\n')
assert not failures,'蓐收佩戴外观实际穿插：'+str(failures[:3])
(ROOT/'docs/蓐收源检查.json').write_text(json.dumps({'骨骼数':215,'实体':records,'真实破损拒绝与恢复':'通过','悬衡与盾架运动':movement,'两种蒙皮姿态数':sum(len(row['帧']) for row in results),'动作':results,'间隙范围':'所有外甲、盾、衣冠与长发对完整皮肤，盾面另外对实际衣甲；靴底内部包覆足底不作零交面断言','盾面与实际衣甲交面':'两种蒙皮260姿态均为零','结果':'通过','美术终审':'待近景与动作验收'},ensure_ascii=False,indent=2)+'\n')
print('蓐收甲盾实体、悬衡铰链、切换复位与两种蒙皮完整动作检查通过。',flush=True)
