"""检查连续甲床、真实包握及分层云履的实际动作变形。"""
import json
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
scene=bpy.context.scene
c=bpy.data.collections['CHR_M01_EM01']
rig=bpy.data.objects['CHR_M01_EM01_Rig']
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
next(m for m in body.modifiers if m.type=='MASK').show_viewport=False
assert not any(o.name.startswith(('指甲曲面_','剑修_指甲曲面','守脉袍_靴口绣边.')) for o in c.objects),'旧悬浮指甲或靴口没有移除'
assert len(body.data.vertices)==13380 and len(body.data.polygons)==13378,'连续人体原始拓扑被破坏'
owners={1,2,3,4,5,11,12,13,14,15}
assert {p.value for p in body.data.attributes['指甲归属'].data}=={0,*owners},'连续甲床归属不完整'
nail_ids={owner:set() for owner in owners}
nail_faces={owner:0 for owner in owners}
for polygon in body.data.polygons:
    owner=body.data.attributes['指甲归属'].data[polygon.index].value
    if owner==0:
        continue
    nail_faces[owner]+=1
    side='R' if owner>10 else 'L'
    for index in polygon.vertices:
        nail_ids[owner].add(index)
        assert sum(g.weight for g in body.data.vertices[index].groups if body.vertex_groups[g.group].name.startswith(f'finger{owner%10}-') and body.vertex_groups[g.group].name.endswith(side))>.9,'甲床继承了相邻手指的蒙皮'
        assert body.vertex_groups['服装可见区域'].index in {g.group for g in body.data.vertices[index].groups},'甲床被服装遮挡组隐藏'
assert all(count>=4 for count in nail_faces.values()),'甲床缺少连续面'
for obj in [o for o in c.objects if o.name.startswith(('守脉袍_束腕.','守脉袍_腕箍.'))]:
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    assert sum(e.is_boundary for e in bm.edges)==64,'护腕端面被封盖或存在额外破口'
    bm.free()
    assert all(len(v.groups)==1 and obj.vertex_groups[v.groups[0].group].name.startswith('lowerarm02.') for v in obj.data.vertices),'护腕受手指牵拉'
    assert next(m for m in obj.modifiers if m.type=='SOLIDIFY').offset==-1,'护腕厚度没有朝内'
for side in ['L','R']:
    upper=bpy.data.objects['守脉袍_云履.'+side]
    bm=bmesh.new()
    bm.from_mesh(upper.data)
    assert sum(e.is_boundary for e in bm.edges)==192,'靴口被封盖或靴面存在额外破口'
    assert all(len(f.verts)==4 for f in bm.faces),'靴面不是连续四边形'
    bm.free()
    assert len(upper.data.vertices)==4704,'靴楦细分不足'
    lining=next(m for m in upper.modifiers if m.type=='SOLIDIFY')
    assert lining.offset==-1 and lining.material_offset==1,'靴内衬没有朝内'
    lining.show_viewport=False
    for label in ['纳底','折口','侧襟','纳底针脚','缉边','卷云绣']:
        assert bpy.data.objects['守脉袍_云履'+label+'.'+side].get('部位')=='鞋','鞋履缺少可编辑分层：'+label
    sole=bpy.data.objects['守脉袍_云履纳底.'+side]
    bm=bmesh.new()
    bm.from_mesh(sole.data)
    assert all(e.is_manifold for e in bm.edges),'独立鞋底没有闭合'
    bm.free()
    assert min(v.co.z for v in sole.data.vertices)==0,'鞋底没有放在地面'
    assert all(len(v.groups)==1 and sole.vertex_groups[v.groups[0].group].name=='foot.'+side for v in sole.data.vertices),'鞋底被脚趾或小腿拉伸'
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
evaluated=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
skin=evaluated.to_mesh()
body_ids={side:{v.index for v in skin.vertices if sum(g.weight for g in v.groups if body.vertex_groups[g.group].name.endswith('.'+side) and body.vertex_groups[g.group].name.startswith(('foot','toe','lowerleg')))> .35} for side in ['L','R']}
forward=rig.data.bones['finger3-1.R'].head_local-rig.data.bones['wrist.R'].head_local
across=rig.data.bones['finger2-1.R'].head_local-rig.data.bones['finger5-1.R'].head_local
dorsal=forward.cross(across).normalized()
finger_ids={}
for finger in range(1,6):
    bone=rig.data.bones[f'finger{finger}-3.R']
    tangent=(bone.tail_local-bone.head_local).normalized()
    palmar=-(dorsal-tangent*tangent.dot(dorsal)).normalized()
    finger_ids[finger]={v.index for v in skin.vertices if any(body.vertex_groups[g.group].name==bone.name and g.weight>.7 for g in v.groups) and v.normal.dot(palmar)>.2 and (v.co-bone.head_local).dot(tangent)/bone.length>.3}
evaluated.to_mesh_clear()
hilt=bpy.data.objects['云岫剑_柄芯_持握']
graph=bpy.context.evaluated_depsgraph_get()
report={}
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
    report[mode]={}
    for label in ['站立','行走','奔跑','挥剑','受击','握拳','关节检查','倒地']:
        rig.animation_data_create()
        rig.animation_data.action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data.action_slot=rig.animation_data.action.slots[0]
        boot_gaps=[]
        hilt_gaps=[]
        intersections=0
        inside=0
        contacts={finger:[] for finger in range(1,6)}
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            obj=body.evaluated_get(graph)
            mesh=obj.to_mesh()
            mesh.calc_loop_triangles()
            vertices=[v.co.copy() for v in mesh.vertices]
            skin=BVHTree.FromPolygons(vertices,[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
            legs={side:BVHTree.FromPolygons(vertices,[tuple(t.vertices) for t in mesh.loop_triangles if all(i in body_ids[side] for i in t.vertices)],all_triangles=True) for side in ['L','R']}
            obj.to_mesh_clear()
            obj=hilt.evaluated_get(graph)
            mesh=obj.to_mesh()
            mesh.calc_loop_triangles()
            handle=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
            intersections+=len(handle.overlap(skin))
            for v in mesh.vertices:
                p,n,index,distance=skin.find_nearest(v.co)
                hilt_gaps.append(distance)
                # 凹边的最近面可能换侧，内外判定使用射线首个交面的朝向。
                hit,normal,index,distance=skin.ray_cast(v.co,Vector((.61,.43,.665)).normalized(),20)
                inside+=int(hit is not None and normal.dot(Vector((.61,.43,.665)))>0)
            obj.to_mesh_clear()
            for finger,indices in finger_ids.items():
                contacts[finger].append(min(handle.find_nearest(vertices[i])[3] for i in indices))
            for side in ['L','R']:
                obj=bpy.data.objects['守脉袍_云履.'+side].evaluated_get(graph)
                mesh=obj.to_mesh()
                for j in range(4,49,2):
                    for k in range(0,96,6):
                        v=mesh.vertices[j*96+k].co
                        p,n,index,distance=legs[side].find_nearest(v)
                        boot_gaps.append((v-p).dot(n))
                obj.to_mesh_clear()
        if intersections or inside:
            failures.append(mode+label+'握柄与皮肤相交：'+str([intersections,inside]))
        if max(max(rows) for rows in contacts.values())>.004:
            failures.append(mode+label+'手指离开握柄：'+str({i:max(rows) for i,rows in contacts.items()}))
        if min(boot_gaps)<.0015:
            failures.append(mode+label+'靴面与皮肤间距：'+str(min(boot_gaps)))
        report[mode][label]={'握柄皮肤相交面数':intersections,'握柄皮肤内顶点数':inside,'剑柄皮肤最小间距米':round(min(hilt_gaps),6),'五指指腹距握柄最大间隙米':{i:round(max(rows),6) for i,rows in contacts.items()},'靴面皮肤最小间距米':round(min(boot_gaps),6)}
assert not failures,'\n'.join(failures)
(ROOT/'docs/峨嵋手足检查.json').write_text(json.dumps({'甲床连续面':nail_faces,'指甲结构':'连续人体原生甲床，无悬浮甲片','姿态贴合':report,'抽样姿态数':80,'检查结果':'通过','美术状态':'待继续打磨'},ensure_ascii=False,indent=2)+'\n')
print('十指连续甲床、八十姿态包握与分层云履检查通过。')
