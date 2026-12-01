"""验证连续武服四衣口、塑形恢复、实际蒙皮及与完整皮肤的动态间隙。"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from runtime_emei import apply_surface_modifiers,restore_blink
from emei_drape import coat_signature,drape_coat,load_drape
from guardian_tailoring import DATA,make_continuous_coat,shape_joint_allowance

bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'),link=False) as (source,target):
    target.collections=['CHR_M01_EM01']
c=target.collections[0]
bpy.context.scene.collection.children.link(c)
rig=next(o for o in c.objects if o.type=='ARMATURE')
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
next(m for m in body.modifiers if m.type=='MASK').show_viewport=False
bpy.context.view_layer.update()
evaluated=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
mesh=evaluated.to_mesh()
mesh.calc_loop_triangles()
skin=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
evaluated.to_mesh_clear()
reference=make_continuous_coat(c,rig,{'cloth':bpy.data.materials['峨嵋_月白绢'],'lining':bpy.data.materials['峨嵋_墨青内衫']},skin)
base,signature=coat_signature(reference)
points,metadata=load_drape(DATA)
assert signature==metadata['基础SHA256'],'连续裁片不能从原始资产确定重建'
assert points.shape==base.shape and .003<float(np.linalg.norm(points-base,axis=1).max())<.05,'原生衣褶无效或偏离裁片过远'
with tempfile.TemporaryDirectory(prefix='灵脉纪武服检查-') as folder:
    for case in ['错误结果校验','非有限坐标','错误裁片签名']:
        candidate=points.copy()
        record=dict(metadata)
        if case=='错误结果校验':
            record['结果SHA256']='0'*64
        if case=='非有限坐标':
            candidate[0,0]=np.nan
            record['结果SHA256']=hashlib.sha256(candidate.tobytes()).hexdigest()
        if case=='错误裁片签名':
            record['基础SHA256']='0'*64
        path=Path(folder)/(case+'.npz')
        np.savez_compressed(path,positions=candidate,metadata=np.array(json.dumps(record,ensure_ascii=False)))
        rejected=False
        try:
            drape_coat(reference,path)
        except ValueError:
            rejected=True
        assert rejected and np.array_equal(coat_signature(reference)[0],base),'错误塑形被接受或部分修改了原始裁片：'+case
drape_coat(reference,DATA)
assert np.array_equal(coat_signature(reference)[0],points),'恢复正确塑形后不能重放'
mesh=bmesh.new()
mesh.from_mesh(reference.data)
boundary=[v.index for e in mesh.edges if e.is_boundary for v in e.verts]
mesh.free()
shape_joint_allowance(reference,rig)
tailored=coat_signature(reference)[0]
assert np.array_equal(tailored[boundary],points[boundary]),'关节放量移动了真实衣口'
assert .005<float(np.linalg.norm(tailored-points,axis=1).max())<.015,'关节放量不足或超过裁片约束'

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_镇脉神将.blend'))
bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_ZM']
rig=next(o for o in c.objects if o.type=='ARMATURE')
coat=next(o for o in c.objects if o.name=='守脉袍_交领上衣')
for side in ['L','R']:
    support=rig.data.bones['garment_shoulder.'+side]
    source=rig.data.bones['upperarm01.'+side]
    assert support.parent==source.parent and (support.head_local-source.head_local).length<1e-6 and (support.tail_local-source.tail_local).length<1e-6,'武服肩部辅助骨支点或父链错误'
    assert any(coat.vertex_groups[support.name].index in [g.group for g in v.groups] for v in coat.data.vertices),'武服肩骨没有实际蒙皮'
assert np.array_equal(coat_signature(coat)[0],tailored),'最终源文件未使用已校验的衣褶和关节放量'
assert not any(o.name.startswith(('守脉袍_宽袖.','守脉袍_双层交领')) for o in c.objects),'旧袖筒或悬空交领未移除'
assert not any(m.type=='CLOTH' for o in c.objects for m in o.modifiers),'源文件遗留实时布料求解或缓存'


def openings(data):
    mesh=bmesh.new()
    mesh.from_mesh(data)
    assert all(e.is_manifold or e.is_boundary for e in mesh.edges),'连续武服含非流形边'
    assert len(mesh.verts)-len(mesh.edges)+len(mesh.faces)==-2,'连续武服缺少衣口或出现额外破口'
    assert all(len(f.verts)==4 for f in mesh.faces),'武服未保持四边面'
    unseen=set(mesh.verts)
    seed=unseen.pop()
    stack=[seed]
    while stack:
        vertex=stack.pop()
        for edge in vertex.link_edges:
            neighbor=edge.other_vert(vertex)
            if neighbor in unseen:
                unseen.remove(neighbor)
                stack.append(neighbor)
    assert not unseen,'武服仍是互不相连的衣身与袖筒'
    boundary={v for e in mesh.edges if e.is_boundary for v in e.verts}
    loops=[]
    while boundary:
        seed=boundary.pop()
        stack=[seed]
        ring=[]
        while stack:
            vertex=stack.pop()
            ring.append(vertex.co.copy())
            edges=[e for e in vertex.link_edges if e.is_boundary]
            assert len(edges)==2,'衣口边界存在裂缝或分叉'
            for edge in edges:
                neighbor=edge.other_vert(vertex)
                if neighbor in boundary:
                    boundary.remove(neighbor)
                    stack.append(neighbor)
        loops.append(ring)
    assert len(loops)==4,'武服必须保留领、腰和双袖口'
    mesh.free()
    return [len(ring) for ring in loops]


ports=openings(coat.data)
damaged=coat.data.copy()
mesh=bmesh.new()
mesh.from_mesh(damaged)
bmesh.ops.delete(mesh,geom=[next(f for f in mesh.faces if all(not e.is_boundary for e in f.edges))],context='FACES_ONLY')
mesh.to_mesh(damaged)
mesh.free()
rejected=False
try:
    openings(damaged)
except AssertionError:
    rejected=True
assert rejected,'新增衣面破口未被识别'
bpy.data.meshes.remove(damaged)
assert openings(coat.data)==ports,'破口检查影响了原始裁片'
coat.data.calc_loop_triangles()
uv=coat.data.uv_layers.active.data
assert all(abs((uv[t.loops[1]].uv.x-uv[t.loops[0]].uv.x)*(uv[t.loops[2]].uv.y-uv[t.loops[0]].uv.y)-(uv[t.loops[1]].uv.y-uv[t.loops[0]].uv.y)*(uv[t.loops[2]].uv.x-uv[t.loops[0]].uv.x))>1e-12 for t in coat.data.loop_triangles),'连续裁片 UV 退化，不能使用切线法线'
for vertex in coat.data.vertices:
    assert 1<=len(vertex.groups)<=4 and abs(sum(g.weight for g in vertex.groups)-1)<.0001,'连续武服的四影响权重未归一化'

garments=[coat,*[o for o in c.objects if o.name.startswith('神将袍_')]]
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
for modifier in list(body.modifiers):
    if modifier.type=='MASK':
        body.modifiers.remove(modifier)
for obj in garments:
    for modifier in obj.modifiers:
        if modifier.type=='SOLIDIFY':
            modifier.show_viewport=False
reports=[]
failures=[]
graph=bpy.context.evaluated_depsgraph_get()
for linear in [False,True]:
    if linear:
        for modifier in list(body.modifiers):
            if modifier.type=='ARMATURE':
                body.modifiers.remove(modifier)
        bpy.context.view_layer.objects.active=body
        apply_surface_modifiers(body)
        restore_blink(body,rig)
        for group in list(body.vertex_groups):
            if group.name not in rig.data.bones:
                body.vertex_groups.remove(group)
        for vertex in body.data.vertices:
            row=sorted([(g.group,g.weight) for g in vertex.groups if g.weight>0],key=lambda p:p[1],reverse=True)
            total=sum(w for _,w in row[:4])
            for index,_ in row[4:]:
                body.vertex_groups[index].remove([vertex.index])
            for index,weight in row[:4]:
                body.vertex_groups[index].add([vertex.index],weight/total,'REPLACE')
        modifier=body.modifiers.new('实际游戏线性蒙皮','ARMATURE')
        modifier.object=rig
    for obj in [body,*garments]:
        for modifier in obj.modifiers:
            if modifier.type=='ARMATURE':
                modifier.use_deform_preserve_volume=not linear
    for label in ['站立','行走','奔跑','挥剑','受击','关节检查','破阵','军魂','守关']:
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        minimum=1
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            for side in ['L','R']:
                source=rig.pose.bones['upperarm01.'+side]
                rest=source.bone.matrix_local.to_quaternion()
                swing,_=(rest@source.rotation_quaternion@rest.inverted()).to_swing_twist('Y')
                blend=min(1,swing.angle/.10)
                blend=blend*blend*(3-2*blend)
                expected=Quaternion().slerp(source.rotation_quaternion,1-.5*blend)
                actual=rig.pose.bones['garment_shoulder.'+side].rotation_quaternion
                assert abs(expected.dot(actual))>1-1e-6,'动作没有保留武服肩部的实际支撑旋转'
            evaluated=body.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            skin=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
            evaluated.to_mesh_clear()
            for obj in garments:
                evaluated=obj.evaluated_get(graph)
                mesh=evaluated.to_mesh()
                mesh.calc_loop_triangles()
                triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
                tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],triangles,all_triangles=True)
                self_pairs=sum(a<b and set(triangles[a]).isdisjoint(triangles[b]) for a,b in tree.overlap(tree))
                skin_pairs=len(tree.overlap(skin))
                gap=min(skin.find_nearest(v.co)[3] for v in mesh.vertices)
                minimum=min(minimum,gap)
                if self_pairs or skin_pairs or gap<.0015:
                    failures.append({'动作':label,'帧':frame,'线性':linear,'部件':obj.name,'衣面自交':self_pairs,'完整皮肤交面':skin_pairs,'最小采样间距米':gap})
                evaluated.to_mesh_clear()
        reports.append({'动作':label,'蒙皮':'实际游戏四影响线性' if linear else '源文件保体积','最小采样间距米':round(minimum,6)})
if failures:
    Path('/private/tmp/lingmaiji-shoulder-failures.json').write_text(json.dumps(failures,ensure_ascii=False,indent=2)+'\n')
assert not failures,'连续武服动作间隙未通过，共 '+str(len(failures))+' 条，详见 /private/tmp/lingmaiji-shoulder-failures.json'
(ROOT/'docs/镇脉神将武服检查.json').write_text(json.dumps({'塑形':metadata,'关节放量':coat['活动松量'],'顶点数':len(coat.data.vertices),'四边面数':len(coat.data.polygons),'衣口边数':ports,
    '数据错误恢复':'错误结果、非有限坐标和错裁片均拒绝且不修改基型，恢复正确数据可重放','破口回归':'新增破口被拒绝，原裁片保持原样',
    '姿态数':90,'范围':'连续武服、圆领与缉线的完整衣面，对未裁切完整皮肤；不代表所有插值时间','动作抽样':reports,'结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('连续武服四衣口、确定重建、塑形恢复、UV、蒙皮和九十姿态间隙检查通过。')
