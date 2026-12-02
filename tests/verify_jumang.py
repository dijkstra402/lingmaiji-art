"""实测句芒枝叶衣冠、翼根连接、换动作复位和两种蒙皮的完整皮肤间隙。"""
import json
import sys
from collections import Counter
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import play_action
from runtime_emei import apply_surface_modifiers,restore_blink

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_句芒.blend'))
bpy.context.window.scene=bpy.data.scenes['句芒_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_JM']
rig=bpy.data.objects['GOD_JM_Rig']
meshes=[o for o in c.objects if o.type=='MESH']
body=next(o for o in meshes if o.name.startswith('连续人体_'))
awake=list(bpy.data.collections['GOD_JM_AWK'].objects)
ornaments=[o for o in meshes if o.name.startswith(('句芒冠_','句芒肩_'))]
labels=['站立','行走','奔跑','施法','受击','倒地','关节检查','握拳','眨眼','微笑','凝神','万木生','藤甲','枝缠']
wings=[b for b in rig.pose.bones if b.name.startswith('wing_')]
assert len(rig.data.bones)==225 and len(wings)==8,'完整人体、叠叶与八关节羽翼骨架不符'
assert {a.name for a in bpy.data.actions}=={rig.name+'_'+label for label in labels},'十四段完整动作不符'
assert len(ornaments)==7 and len(awake)==4,'枝冠、肩饰或四类羽翼网格缺失'
assert sum(o.get('羽片数',0) for o in awake)==192,'飞羽与覆羽数量不符'
assert not any('玄冥' in o.name for o in meshes+awake),'残留冰冠或寒轮部件'
for obj in meshes+awake:
    assert obj.parent==rig and any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers),obj.name+'未绑定共享骨架'
    assert len(obj.data.uv_layers)==1 and obj.data.materials,obj.name+'缺少实际 UV 或材质'
    for v in obj.data.vertices:
        weights=[g.weight for g in v.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0]
        assert 1<=len(weights)<=4 and abs(sum(weights)-1)<.0001,obj.name+'没有四影响归一化'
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
    data=bpy.data.meshes.new('枝叶羽片闭合实测')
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
    # 羽片叠放和枝杈接入属于装配；只将同一闭合部件内部的反折判为自交。
    crossings=sum(a<b and components[faces[a][0]]==components[faces[b][0]] and set(faces[a]).isdisjoint(faces[b]) for a,b in tree.overlap(tree))
    assert crossings==0,obj.name+'部件内部反折：'+str(crossings)
    return {'名称':obj.name,'闭合部件':len(euler),'Euler':sorted(euler),'三角面':len(faces),'部件内部自交':crossings}


records=[closed(o) for o in ornaments+awake]
expected={'句芒冠_双藤冠箍':[0,0],'句芒冠_五枝春芽':[2]*20,'句芒冠_十五片春叶':[2]*15,
          '句芒肩_枝脉承托.L':[2]*3,'句芒肩_枝脉承托.R':[2]*3,
          '句芒肩_十五片叠叶.L':[2]*15,'句芒肩_十五片叠叶.R':[2]*15,
          '句芒觉醒_四十八片飞羽':[2]*48,'句芒觉醒_一百四十四片覆羽':[2]*144,
          '句芒觉醒_四十八根羽轴':[2]*48,'句芒觉醒_八段翼根承托':[2]*8}
for row in records:
    assert row['Euler']==expected[row['名称']],row['名称']+'真实部件数或闭合拓扑不符'
damaged=c.objects['句芒冠_十五片春叶'].copy()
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
assert rejected,'实际破损叶片没有被拒绝'
data=damaged.data
bpy.data.objects.remove(damaged,do_unlink=True)
bpy.data.meshes.remove(data)
closed(c.objects['句芒冠_十五片春叶'])
for obj in awake:
    obj.hide_set(True)

play_action(rig,meshes,'眨眼','source')
scene.frame_set(1)
baseline={name:(rig.pose.bones[name].rotation_quaternion.copy(),rig.pose.bones[name].location.copy()) for name in ['orbicularis03.L','orbicularis03.R','orbicularis04.L','orbicularis04.R']}
scene.frame_set(13)
blink={name:{'局部转角度':float(bone.rotation_quaternion.rotation_difference(baseline[name][0]).angle*180/np.pi),
             '轴心位移米':float((bone.location-baseline[name][1]).length)} for name,bone in [(n,rig.pose.bones[n]) for n in baseline]}
assert min(row['局部转角度'] for row in blink.values())>1,'眨眼关节没有真实运动'
(ROOT/'docs/句芒头脸检查.json').write_text(json.dumps({'眨眼关节峰值':blink,'说明':'眼口核心保持连续，春和骨相只在保护区外调整；整体美术待验收'},ensure_ascii=False,indent=2)+'\n')
for obj in awake:
    obj.hide_set(False)
wing_motion=[]
for label in ['万木生','藤甲','枝缠']:
    play_action(rig,meshes,label,'source')
    scene.frame_set(1)
    before={o.name:np.asarray(surface(o)[0]) for o in awake}
    scene.frame_set(13)
    angles=[bone.rotation_quaternion.angle for bone in wings]
    assert min(angles)>.02,'神技没有驱动全部八处羽翼关节'
    displacement=max(float(np.linalg.norm(np.asarray(surface(o)[0])-before[o.name],axis=1).max()) for o in awake)
    assert displacement>.03,'羽翼关节没有驱动实际羽片'
    for bone in wings:
        if bone.parent.name.startswith('wing_'):
            assert (bone.head-bone.parent.tail).length<.00001,'翼根铰接脱节'
    play_action(rig,meshes,'站立','source')
    scene.frame_set(1)
    error=max(float(np.max(abs(np.asarray(surface(o)[0])-before[o.name]))) for o in awake)
    assert error<.000001,'从神技峰值切回站立后羽翼残留姿态'
    wing_motion.append({'动作':label,'羽片峰值位移米':displacement,'切回站立最大误差米':error})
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
parts=[o for o in meshes if o.name.startswith(('句芒衣_','句芒履_','句芒冠_','句芒肩_','句芒饰_','句芒发_分束长发')) and not o.name.startswith('句芒履_千层纳底.')]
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
        frames=range(1,26) if label in ['万木生','藤甲','枝缠'] else [1,7,13,19,25]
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
            if counts:
                failures.append({'蒙皮':'线性' if linear else '保体积','动作':label,'帧':frame,'与完整皮肤交面':dict(counts)})
        results.append({'蒙皮':'线性' if linear else '保体积','动作':label,'帧':list(frames)})
        print(('线性' if linear else '保体积')+label+'间隙已检查。',flush=True)
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
if failures:
    Path('/private/tmp/jumang-clearance-failures.json').write_text(json.dumps(failures,ensure_ascii=False,indent=2)+'\n')
assert not failures,'句芒衣冠与完整皮肤相交：'+str(failures[:3])
(ROOT/'docs/句芒源检查.json').write_text(json.dumps({'骨骼数':225,'实体':records,'真实破损拒绝与恢复':'通过',
    '羽翼关节与切换':wing_motion,'两种蒙皮姿态数':sum(len(row['帧']) for row in results),'动作':results,
    '间隙范围':'衣冠、长发及靴外表面对完整皮肤；靴底内包覆隐藏足底不作零交面断言',
    '结果':'通过','美术终审':'待近景与动作验收'},ensure_ascii=False,indent=2)+'\n')
print('句芒实体、八关节羽翼、神技切换与两种蒙皮完整动作检查通过。',flush=True)
