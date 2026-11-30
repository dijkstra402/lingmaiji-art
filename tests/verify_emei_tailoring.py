"""检查开放袖口、袖面自交、肩甲法线及两种蒙皮下的臂部覆盖。"""
import json
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
scene=bpy.context.scene
c=bpy.data.collections['CHR_M01_EM01']
rig=next(o for o in c.objects if o.type=='ARMATURE')
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
next(m for m in body.modifiers if m.type=='MASK').show_viewport=False
assert not any(o.name.startswith(('守脉袍_肩部裁片','守脉袍_肩部压线')) for o in c.objects),'旧肩片没有移除'
evaluated=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
skin=evaluated.to_mesh()
arm_ids={side:{v.index for v in skin.vertices if sum(g.weight for g in v.groups if body.vertex_groups[g.group].name.startswith(('upperarm','lowerarm')) and body.vertex_groups[g.group].name.endswith('.'+side))>.35} for side in ['L','R']}
evaluated.to_mesh_clear()
for side in ['L','R']:
    obj=bpy.data.objects['守脉袍_宽袖.'+side]
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    assert sum(edge.is_boundary for edge in bm.edges)==128,'袖筒端部被封盖或存在额外破口'
    assert all(len(face.verts)==4 for face in bm.faces),'袖筒存在跨整个开口的封盖'
    bm.free()
    assert len(obj.data.vertices)==2624 and len(obj.data.materials)==2,'细分袖筒或内衬材质缺失'
    thickness=next(m for m in obj.modifiers if m.type=='SOLIDIFY')
    assert thickness.material_offset==1 and thickness.offset==-1,'内衬厚度没有朝内'
    thickness.show_viewport=False
plate=bpy.data.objects['守脉袍_叠叶肩甲']
normal=next(m for m in plate.modifiers if m.type=='WEIGHTED_NORMAL')
assert normal.mode=='FACE_AREA' and plate.modifiers.find(normal.name)>next(i for i,m in enumerate(plate.modifiers) if m.type=='SOLIDIFY'),'甲片法线没有在厚度之后按面积计算'
graph=bpy.context.evaluated_depsgraph_get()
normal_records=[]
for active in [False,True,False,True]:
    normal.show_viewport=active
    graph.update()
    evaluated=plate.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    coordinates=np.array([v.co[:] for v in mesh.vertices])
    vectors=np.array([n.vector[:] for n in mesh.corner_normals])
    assert mesh.has_custom_normals==active,'甲片法线修改器开关没有改变实际结果'
    assert np.all(np.isfinite(vectors)) and np.max(np.abs(np.linalg.norm(vectors,axis=1)-1))<.00001,'甲片角点法线无效或没有保持单位长度'
    normal_records.append((coordinates,vectors))
    evaluated.to_mesh_clear()
assert all(np.array_equal(record[0],normal_records[0][0]) for record in normal_records),'面积法线改变了甲片几何'
assert np.array_equal(normal_records[0][1],normal_records[2][1]) and np.array_equal(normal_records[1][1],normal_records[3][1]),'甲片法线切换后不能恢复'
normal_delta=float(np.linalg.norm(normal_records[0][1]-normal_records[1][1],axis=1).max())
assert normal_delta>.1,'面积法线没有修正薄边对外表面高光的影响'
next(m for m in plate.modifiers if m.type=='SOLIDIFY').show_viewport=False
reports={}
failures=[]
for mode,volume in [('源文件',True),('游戏线性蒙皮',False)]:
    if not volume:
        bpy.context.view_layer.objects.active=body
        bpy.ops.object.modifier_apply(modifier='近景皮肤曲面')
        for vertex in body.data.vertices:
            weights=sorted([(g.group,g.weight) for g in vertex.groups if body.vertex_groups[g.group].name in rig.data.bones],key=lambda p:p[1],reverse=True)
            total=sum(w for _,w in weights[:4])
            for rank,(index,weight) in enumerate(weights):
                body.vertex_groups[index].add([vertex.index],weight/total if rank<4 else 0,'REPLACE')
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
        arm_gaps=[]
        cuff_gaps=[]
        armor_gaps=[]
        self_intersections=0
        worst=(1,None)
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            evaluated=body.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            arm_trees={side:BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles if all(i in arm_ids[side] for i in t.vertices)],all_triangles=True) for side in ['L','R']}
            evaluated.to_mesh_clear()
            for side in ['L','R']:
                obj=bpy.data.objects['守脉袍_宽袖.'+side].evaluated_get(graph)
                mesh=obj.to_mesh()
                mesh.calc_loop_triangles()
                sleeve_tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
                triangle_ids=[set(t.vertices) for t in mesh.loop_triangles]
                self_intersections+=sum(a<b and triangle_ids[a].isdisjoint(triangle_ids[b]) for a,b in sleeve_tree.overlap(sleeve_tree))
                for j in range(14,39):
                    for k in range(64):
                        v=mesh.vertices[j*64+k].co
                        p,n,index,distance=arm_trees[side].find_nearest(v)
                        gap=(v-p).dot(n)
                        arm_gaps.append(gap)
                        if gap<worst[0]:
                            worst=(gap,(side,frame,j,k,tuple(v),tuple(p)))
                obj.to_mesh_clear()
                for name,target in [('守脉袍_袖缘.'+side,cuff_gaps),('守脉袍_叠叶肩甲',armor_gaps)]:
                    if name=='守脉袍_叠叶肩甲' and side=='R':
                        continue
                    obj=bpy.data.objects[name].evaluated_get(graph)
                    mesh=obj.to_mesh()
                    for vertex in mesh.vertices:
                        p,n,index,distance=sleeve_tree.find_nearest(vertex.co)
                        target.append((vertex.co-p).dot(n))
                    obj.to_mesh_clear()
        if min(arm_gaps)<=.002:
            failures.append(mode+label+'袖臂间距：'+str(worst))
        if self_intersections:
            failures.append(mode+label+'袖面自交：'+str(self_intersections))
        if min(cuff_gaps)<=.0005 or max(cuff_gaps)>=.004:
            failures.append(mode+label+'袖缘间距：'+str([min(cuff_gaps),max(cuff_gaps)]))
        if min(armor_gaps)<=.001 or max(armor_gaps)>=.015:
            failures.append(mode+label+'肩甲间距：'+str([min(armor_gaps),max(armor_gaps)]))
        reports[mode][label]={'臂部最小间距米':round(min(arm_gaps),6),'袖面自交':self_intersections,'袖缘间距米':[round(min(cuff_gaps),6),round(max(cuff_gaps),6)],'肩甲间距米':[round(min(armor_gaps),6),round(max(armor_gaps),6)]}
assert not failures,'\n'.join(failures)
(ROOT/'docs/峨嵋肩袖检查.json').write_text(json.dumps({'袖口':'两端开放、内衬厚度向内','自交检查':'完整袖面三角形，排除共享顶点的相邻面','臂部覆盖':'两侧各二十五圈、每圈六十四点','甲片面积法线':{'几何变化米':0,'最大角点法线变化':round(normal_delta,6),'法线长度':'单位向量','开关与复位':'通过'},'姿态间距':reports,'检查结果':'通过','美术状态':'待继续打磨'},ensure_ascii=False,indent=2)+'\n')
print('开放袖口、内衬、完整袖面自交、臂部覆盖与两种蒙皮的八十个姿态检查通过。')
