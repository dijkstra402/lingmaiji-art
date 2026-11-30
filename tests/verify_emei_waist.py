"""检查开放束腰、飘带藏入固定与八十个关键姿态中的腰线分层。"""
import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Quaternion
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
scene=bpy.context.scene
c=bpy.data.collections['CHR_M01_EM01']
rig=next(o for o in c.objects if o.type=='ARMATURE')
sash=bpy.data.objects['守脉袍_双飘带']
belt=bpy.data.objects['守脉袍_束腰']
coat=bpy.data.objects['守脉袍_交领上衣']
for obj,boundary,thickness in [(sash,136,.0012),(belt,128,.002)]:
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    assert sum(edge.is_boundary for edge in mesh.edges)==boundary,obj.name+'的开放裁片边界不完整'
    assert all(len(face.verts)==4 for face in mesh.faces),obj.name+'仍有横穿身体的封盖'
    mesh.free()
    modifier=next(m for m in obj.modifiers if m.type=='SOLIDIFY')
    assert abs(modifier.thickness-thickness)<.000001 and modifier.offset==-1,obj.name+'没有保持向内薄厚度'
    modifier.show_viewport=False
next(m for m in coat.modifiers if m.type=='SOLIDIFY').show_viewport=False
assert len(sash.data.vertices)==406 and len(sash.data.polygons)==336,'双飘带裁片不完整'
anchors=[*range(7),*range(203,210)]
for index in anchors:
    groups=[g for g in sash.data.vertices[index].groups if sash.vertex_groups[g.group].name in rig.data.bones]
    assert len(groups)==1 and sash.vertex_groups[groups[0].group].name=='root' and groups[0].weight==1,'飘带根部没有固定在腰骨'
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
graph=bpy.context.evaluated_depsgraph_get()
graph.update()
for side,offset in [('L',0),('R',203)]:
    rig.pose.bones['sash0.'+side].rotation_mode='QUATERNION'
    rig.pose.bones['sash0.'+side].rotation_quaternion=Quaternion((1,0,0),math.radians(30))
    graph.update()
    evaluated=sash.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    assert max((mesh.vertices[i].co-sash.data.vertices[i].co).length for i in range(offset,offset+7))<.000001,'独立摆动拉开了藏入腰带的根部'
    assert max((mesh.vertices[i].co-sash.data.vertices[i].co).length for i in range(offset,offset+203))>.07,'固定根部后飘带失去了独立摆动'
    evaluated.to_mesh_clear()
    rig.pose.bones['sash0.'+side].rotation_quaternion=(1,0,0,0)
    graph.update()
    evaluated=sash.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    assert max((v.co-sash.data.vertices[v.index].co).length for v in mesh.vertices)<.000001,'飘带摆动后没有正确复位'
    evaluated.to_mesh_clear()

reports={}
failures=[]
for mode,volume in [('源文件',True),('游戏线性蒙皮',False)]:
    for obj in c.objects:
        for modifier in obj.modifiers:
            if modifier.type=='ARMATURE':
                modifier.use_deform_preserve_volume=volume
    reports[mode]={}
    for label in ['站立','行走','奔跑','挥剑','受击','握拳','关节检查','倒地']:
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        coat_gaps=[]
        belt_cover=[]
        movement_errors=[]
        intersections=0
        panel_intersections=0
        coverage=0
        frames=range(1,26) if label in ['行走','奔跑'] else [1,7,13,19,25]
        for frame in frames:
            scene.frame_set(frame)
            trees={}
            for name,obj in [('上衣',coat),('束腰',belt)]:
                evaluated=obj.evaluated_get(graph)
                mesh=evaluated.to_mesh()
                mesh.calc_loop_triangles()
                trees[name]=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
                evaluated.to_mesh_clear()
            evaluated=sash.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
            ids=[set(t) for t in triangles]
            surface=BVHTree.FromPolygons([v.co for v in mesh.vertices],triangles,all_triangles=True)
            intersections+=sum(a<b and ids[a].isdisjoint(ids[b]) for a,b in surface.overlap(surface))
            transform=rig.pose.bones['root'].matrix@rig.data.bones['root'].matrix_local.inverted()
            for index in anchors:
                vertex=mesh.vertices[index].co
                point,normal,_,_=trees['上衣'].find_nearest(vertex)
                coat_gaps.append((vertex-point).dot(normal))
                point,normal,_,_=trees['束腰'].find_nearest(vertex)
                belt_cover.append(-(vertex-point).dot(normal))
                hit=trees['束腰'].ray_cast(vertex,normal,.02)
                coverage+=int(hit[0] is not None and hit[1].dot(normal)>0)
                movement_errors.append((vertex-transform@sash.data.vertices[index].co).length)
            evaluated.to_mesh_clear()
            for obj in [o for o in c.objects if o.name.startswith('守脉袍_独立袍片_')]:
                evaluated=obj.evaluated_get(graph)
                mesh=evaluated.to_mesh()
                mesh.calc_loop_triangles()
                panel=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
                panel_intersections+=len(surface.overlap(panel))
                evaluated.to_mesh_clear()
        if min(coat_gaps)<=.001 or min(belt_cover)<=.001 or max(belt_cover)>=.012:
            failures.append(mode+label+'带端没有处于上衣与腰带之间：'+str([min(coat_gaps),min(belt_cover),max(belt_cover)]))
        if coverage!=14*len(frames) or max(movement_errors)>=.000001:
            failures.append(mode+label+'带端覆盖或根部固定异常：'+str([coverage,max(movement_errors)]))
        if intersections or panel_intersections:
            failures.append(mode+label+'飘带自交或与袍片相交：'+str([intersections,panel_intersections]))
        reports[mode][label]={'检查帧数':len(frames),'带端到上衣最小间距米':round(min(coat_gaps),6),'腰带包覆深度米':[round(min(belt_cover),6),round(max(belt_cover),6)],
                             '根部跟随误差米':round(max(movement_errors),8),'带端向外射线覆盖':coverage,'飘带自交':intersections,'飘带与袍片交面':panel_intersections}
        print(mode+label+'：'+json.dumps(reports[mode][label],ensure_ascii=False),flush=True)
assert not failures,'\n'.join(failures)
report={'束腰':'上下开放、两毫米向内厚度','飘带':'根部藏入腰带，腰骨固定，双段摆动保留，一点二毫米向内厚度','摆动与复位':'左右独立摆动三十度均通过',
        '关键帧检查':reports,'范围说明':'两种蒙皮；行走与奔跑各逐帧检查二十五帧，其余六动作各五个关键帧，共一百六十姿态；不代表任意插值时间的全部姿态','检查结果':'通过','美术状态':'待继续打磨'}
(ROOT/'docs/峨嵋腰线检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('开放束腰、带端藏入、独立摆动及一百六十个姿态腰线检查通过。')
