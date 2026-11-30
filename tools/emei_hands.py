"""按真实掌面细化手背、指甲与云岫剑包握姿态。"""
import math

import bmesh
import bpy
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree


def grip_rotations(rig):
    forward=(rig.data.bones['finger3-1.R'].head_local-rig.data.bones['wrist.R'].head_local).normalized()
    across=(rig.data.bones['finger2-1.R'].head_local-rig.data.bones['finger5-1.R'].head_local).normalized()
    dorsal=forward.cross(across).normalized()
    # 固定成男与当前剑柄的已调校握姿，游戏端只播放烘焙动作。
    rotations={f'finger1-{j}.R':Quaternion(values) for j,values in enumerate([
        (.98991692,.04459427,-.00623884,-.13430130),
        (.89507282,.42820036,-.01118581,.12395096),
        (.95664114,-.29020169,.00009966,-.02491457)],1)}
    for finger,angles in [(2,[.43,.87,1.392]),(3,[.23,1.64,.818]),(4,[.92,.65,1.15]),(5,[.28,1.12,1.128])]:
        for joint,angle in enumerate(angles,1):
            bone=rig.data.bones[f'finger{finger}-{joint}.R']
            direction=(bone.tail_local-bone.head_local).normalized()
            rest=bone.matrix_local.to_quaternion()
            rotations[bone.name]=rest.inverted()@Quaternion(direction.cross(-dorsal).normalized(),angle)@rest
    return rotations


def refine_hands(c,rig):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    weights=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in body.data.vertices]
    warmth={}
    dorsals={}
    for side,sign in [('L',-1),('R',1)]:
        forward=rig.data.bones['finger3-1.'+side].head_local-rig.data.bones['wrist.'+side].head_local
        across=rig.data.bones['finger2-1.'+side].head_local-rig.data.bones['finger5-1.'+side].head_local
        dorsals[side]=forward.cross(across).normalized()*sign
    for vertex,row in zip(body.data.vertices,weights):
        primary=max(row,key=row.get)
        if not primary.startswith('finger'):
            continue
        finger=int(primary[6])
        side=primary[-1]
        dorsal=dorsals[side]
        strength=0
        for joint in [2,3]:
            bone=rig.data.bones[f'finger{finger}-{joint}.'+side]
            tangent=(bone.tail_local-bone.head_local).normalized()
            d=vertex.co-bone.head_local
            along=d.dot(tangent)
            lateral=d-tangent*along-dorsal*d.dot(dorsal)
            knuckle=math.exp(-(along/.0055)**2-(lateral.length/.009)**2)
            back=max(0,vertex.normal.dot(dorsal))
            vertex.co+=dorsal*(.00060*knuckle-.00018*math.exp(-(along/.0018)**2))*back
            strength=max(strength,knuckle*.16)
        warmth[vertex.index]=strength
    body.data.update()
    for loop in body.data.loops:
        if loop.vertex_index in warmth:
            color=body.data.color_attributes['面部艺术色'].data[loop.index]
            color.color=(*Vector(color.color[:3]).lerp(Vector((.51,.255,.185)),warmth[loop.vertex_index]),1)
    for obj in list(c.objects):
        if obj.name.startswith('指甲曲面_'):
            bpy.data.objects.remove(obj,do_unlink=True)
    body.data.calc_loop_triangles()
    bm=bmesh.new()
    bm.from_mesh(body.data)
    bm.faces.ensure_lookup_table()
    attribute=body.data.attributes.new(name='指甲归属',type='INT',domain='FACE')
    for side in ['L','R']:
        for finger in range(1,6):
            wanted={i for i,row in enumerate(weights) if sum(w for name,w in row.items() if name.startswith(f'finger{finger}-') and name.endswith(side))>.5}
            triangles=[t for t in body.data.loop_triangles if all(i in wanted for i in t.vertices)]
            tree=BVHTree.FromPolygons([v.co for v in body.data.vertices],[tuple(t.vertices) for t in triangles],all_triangles=True)
            bone=rig.data.bones[f'finger{finger}-3.'+side]
            tangent=(bone.tail_local-bone.head_local).normalized()
            dorsal=(dorsals[side]-tangent*tangent.dot(dorsals[side])).normalized()
            lateral=tangent.cross(dorsal).normalized()
            offset=.0032*(-1 if side=='L' else 1) if finger==1 else 0
            seed=bone.head_local.lerp(bone.tail_local,.66)+lateral*offset
            hit,normal,index,distance=tree.ray_cast(seed+dorsal*.035,-dorsal,.08)
            assert hit is not None,'连续甲床不在手指背面：'+bone.name
            candidates=set()
            for face in bm.faces:
                if not all(v.index in wanted for v in face.verts):
                    continue
                d=face.calc_center_median()-bone.head_local
                t=d.dot(tangent)/bone.length
                width=.0065 if finger==1 else .0048 if finger==5 else .0068
                if .38<t<.91 and abs(d.dot(lateral)-offset)<width and face.normal.dot(dorsal)>.80:
                    candidates.add(face.index)
            pending=[triangles[index].polygon_index]
            selected=set()
            while pending:
                index=pending.pop()
                if index in selected or index not in candidates:
                    continue
                selected.add(index)
                for edge in bm.faces[index].edges:
                    pending.extend(f.index for f in edge.link_faces if bm.faces[index].normal.angle(f.normal)<.45 and f.index not in selected)
            assert len(selected)>=4,'连续甲床范围不足：'+bone.name
            for index in selected:
                attribute.data[index].value=finger+(10 if side=='R' else 0)
                for loop in body.data.polygons[index].loop_indices:
                    t=(body.data.vertices[body.data.loops[loop].vertex_index].co-bone.head_local).dot(tangent)/bone.length
                    light=max(.15*math.exp(-((t-.43)/.06)**2),max(0,min(1,(t-.82)/.08))*.48)
                    color=Vector((.54,.34,.28)).lerp(Vector((.65,.51,.42)),light)
                    body.data.color_attributes['面部艺术色'].data[loop].color=(*color,1)
    bm.free()
    body['指甲结构']='复用连续甲床拓扑与原始蒙皮，无悬浮甲片'
