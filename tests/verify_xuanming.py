"""检查玄冥实体饰件、完整皮肤间隙、十四动作与真实损坏恢复。"""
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

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_玄冥.blend'))
bpy.context.window.scene=bpy.data.scenes['玄冥_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_XM']
rig=bpy.data.objects['GOD_XM_Rig']
meshes=[o for o in c.objects if o.type=='MESH']
body=next(o for o in meshes if o.name.startswith('连续人体_'))
ornaments=[o for o in meshes if o.name.startswith('玄冥饰_')]
labels=['站立','行走','奔跑','施法','受击','倒地','关节检查','握拳','眨眼','微笑','凝神','冰封','寒潮','冰狱']
assert len(rig.data.bones)==217,'完整骨架或六处冰肩关节缺失'
assert {a.name for a in bpy.data.actions}=={rig.name+'_'+label for label in labels},'十四动作不符'
assert len(bpy.data.collections['GOD_XM_AWK'].objects)==2,'觉醒应只有双寒轮和八枚寒玉'
halo=bpy.data.collections['GOD_XM_AWK'].objects['玄冥觉醒_双重寒轮']
assert max(v.co.x for v in halo.data.vertices)-min(v.co.x for v in halo.data.vertices)>1.,'觉醒轮廓仍被身体包住'
assert len(ornaments)==9,'冠、肩和胸腰佩件缺失'
assert not any(o.name.startswith(('火祭','剑修束发_','守脉袍_')) for o in meshes),'残留其他神灵或门派部件'
for obj in [*meshes,*bpy.data.collections['GOD_XM_AWK'].objects]:
    assert obj.parent==rig and any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers),obj.name+'未绑定完整骨架'
    assert len(obj.data.uv_layers)==1 and len(obj.data.materials)>0,obj.name+'缺少 UV 或材质'
    for vertex in obj.data.vertices:
        weights=[g.weight for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0]
        assert 1<=len(weights)<=4 and abs(sum(weights)-1)<.0001,obj.name+'不满足四影响归一化'
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()


def surface(obj):
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    faces=[tuple(t.vertices) for t in mesh.loop_triangles]
    assert all(t.area>0 for t in mesh.loop_triangles),obj.name+'有退化面'
    assert all(abs(n.vector.length-1)<.0005 for n in mesh.corner_normals),obj.name+'角点法线无效'
    evaluated.to_mesh_clear()
    return points,faces


def closed(obj):
    points,faces=surface(obj)
    mesh=bpy.data.meshes.new('玄冥实测实体')
    mesh.from_pydata(points,[],faces)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_manifold for e in bm.edges),obj.name+'有非流形边或破口'
    assert bm.calc_volume(signed=True)>0,obj.name+'实体朝向反转'
    unseen=set(bm.verts)
    euler=[]
    while unseen:
        stack=[unseen.pop()]
        group=set(stack)
        while stack:
            for edge in stack.pop().link_edges:
                for vertex in edge.verts:
                    if vertex in unseen:
                        unseen.remove(vertex)
                        group.add(vertex)
                        stack.append(vertex)
        euler.append(len(group)-len({e for v in group for e in v.link_edges})+len({f for v in group for f in v.link_faces}))
    bm.free()
    bpy.data.meshes.remove(mesh)
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    crossings=sum(a<b and set(faces[a]).isdisjoint(faces[b]) for a,b in tree.overlap(tree))
    assert crossings==0,obj.name+'自身薄壁反折：'+str(crossings)
    return {'名称':obj.name,'部件Euler':sorted(euler),'三角面':len(faces),'自交':crossings}


records=[closed(obj) for obj in ornaments]
for obj in bpy.data.collections['GOD_XM_AWK'].objects:
    obj.hide_set(False)
awake_records=[closed(obj) for obj in bpy.data.collections['GOD_XM_AWK'].objects]
for obj in bpy.data.collections['GOD_XM_AWK'].objects:
    obj.hide_set(True)
assert next(row for row in awake_records if row['名称']=='玄冥觉醒_双重寒轮')['部件Euler']==[0,0],'觉醒双轮缺少闭合环状实体'
assert next(row for row in records if row['名称']=='玄冥饰_五重镂冰冠')['部件Euler']==[0]*5,'五重冰冠不是真实通孔'
assert next(row for row in records if row['名称']=='玄冥饰_冠上冰玉')['部件Euler']==[2]*5,'五枚冰玉不是独立闭合体'
damaged=c.objects['玄冥饰_五重镂冰冠'].copy()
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
assert rejected,'破损冠饰没有被实物检查拒绝'
data=damaged.data
bpy.data.objects.remove(damaged,do_unlink=True)
bpy.data.meshes.remove(data)
closed(c.objects['玄冥饰_五重镂冰冠'])

neck=[v for v in body.data.vertices if 1.515<v.co.z<1.58 and abs(v.co.x)<.075]
visible=body.vertex_groups['服装可见区域']
assert neck and all(visible.weight(v.index)==1 for v in neck),'颈口皮肤仍有裁切缺口'


def neck_hits():
    bpy.context.view_layer.update()
    # 平滑裁切的临时重合边由导出清理；颈口查询直接使用原生求值表面。
    tree=BVHTree.FromObject(body,bpy.context.evaluated_depsgraph_get())
    return sum(tree.ray_cast((0,.01,z),(np.cos(a),np.sin(a),0),.15)[0] is not None
               for z in [1.54,1.55,1.56] for a in np.arange(16)*np.pi/8)


assert neck_hits()==48,'真实颈口表面存在贯通缺缝'
visible.add([v.index for v in neck],0,'REPLACE')
assert neck_hits()<48,'真实裁掉颈口皮肤没有被检查检出'
visible.add([v.index for v in neck],1,'REPLACE')
assert neck_hits()==48,'颈口损坏检查后未恢复'
assert all(not m.name.startswith('火祭') for obj in meshes for m in obj.data.materials),'水神仍使用火祭材质'
play_action(rig,meshes,'眨眼','source')
scene.frame_set(1)
baseline={name:(rig.pose.bones[name].rotation_quaternion.copy(),rig.pose.bones[name].location.copy()) for name in ['orbicularis03.L','orbicularis03.R','orbicularis04.L','orbicularis04.R']}
scene.frame_set(13)
blink={name:{'局部转角度':float(bone.rotation_quaternion.rotation_difference(baseline[name][0]).angle*180/np.pi),
             '轴心位移米':float((bone.location-baseline[name][1]).length)} for name,bone in [(n,rig.pose.bones[n]) for n in baseline]}
assert min(row['局部转角度'] for row in blink.values())>1,'眨眼关节没有真实运动'
(ROOT/'docs/玄冥头脸检查.json').write_text(json.dumps({'眨眼关节峰值':blink,'说明':'眼口核心沿用已验证连续拓扑，骨相只在核心以外收敛；整体美术待验收'},ensure_ascii=False,indent=2)+'\n')
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
for modifier in list(body.modifiers):
    if modifier.type=='MASK':
        body.modifiers.remove(modifier)
bpy.context.view_layer.update()

parts=[o for o in meshes if o.name.startswith(('玄冥衣_','玄冥履_','玄冥饰_','玄冥发_分束长发')) and not o.name.startswith('玄冥履_千层纳底.')]
results=[]
failures=[]
for linear in [False,True]:
    if linear:
        # 真实应用静止细分与薄壁后才限制游戏权重，避免用源保体积结果代替线性蒙皮。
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
            modifier=obj.modifiers.new('游戏四影响线性实测','ARMATURE')
            modifier.object=rig
            modifier.use_deform_preserve_volume=False
    for label in labels:
        play_action(rig,meshes,label,'source')
        frames=range(1,26) if label in ['冰封','寒潮','冰狱'] else [1,7,13,19,25]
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
                failures.append({'蒙皮':'线性' if linear else '保体积','动作':label,'帧':frame,'与完整皮肤相交':dict(counts)})
        results.append({'蒙皮':'线性' if linear else '保体积','动作':label,'检查帧':list(frames)})
        print(('线性' if linear else '保体积')+label+'动作间隙已检查。',flush=True)
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
if failures:
    Path('/private/tmp/xuanming-clearance-failures.json').write_text(json.dumps(failures,ensure_ascii=False,indent=2)+'\n')
assert not failures,'玄寒衣冠外表面与皮肤动作穿插，详见本地失败报告：'+str(failures[:3])
(ROOT/'docs/玄冥源检查.json').write_text(json.dumps({'实体':records,'觉醒实体':awake_records,'错误拒绝及原件恢复':'通过','颈口皮肤连续':'48条真实射线及裁切损坏恢复通过',
    '骨骼数':len(rig.data.bones),'姿态数':sum(len(row['检查帧']) for row in results),'动作':results,
    '间隙范围':'衣冠、长发与靴外表面对完整皮肤；靴底内部包覆被隐藏足底，不作零交面判定',
    '结果':'通过','美术终审':'待近景与动作验收'},ensure_ascii=False,indent=2)+'\n')
print('玄冥实体、颈口、四影响、完整动作间隙与损坏恢复检查通过。',flush=True)
