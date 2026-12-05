"""按真实颈肩裁制后土弧形领口、连续包边和叠穿斜襟。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from geometry import Surface
from human_topology import normalized
from zhurong_costume import reference,thin_shell


def neckline(angle):
    front=max(0,-math.sin(angle))
    return 1.458-.078*front**3


def tailor_collar(c,rig,body,mats):
    coat=c.objects['后土衣_交领上衣']
    coat['运行时保留领肩高度']=1.32
    for name in ['后土衣_双层交领','后土衣_领边金线']:
        bpy.data.objects.remove(c.objects[name],do_unlink=True)
    donor,project,skin,_points,_weights=reference(body,rig)
    editable=bmesh.new()
    editable.from_mesh(coat.data)
    top=sorted([v for v in editable.verts if v.is_boundary and v.co.z>1.33],
               key=lambda vertex:math.atan2(vertex.co.y+.025,vertex.co.x))
    rings=[top]
    visited=set(top)
    while len(visited)<len(editable.verts):
        row=[[edge.other_vert(v) for edge in v.link_edges if edge.other_vert(v) not in visited] for v in rings[-1]]
        assert all(len(neighbors)==1 for neighbors in row),'后土衣身环向拓扑已改变'
        rings.append([neighbors[0] for neighbors in row])
        visited.update(rings[-1])
    rows=[[v.index for v in ring] for ring in rings]
    editable.free()
    angles=[math.atan2(coat.data.vertices[i].co.y+.025,coat.data.vertices[i].co.x) for i in rows[0]]
    for indices in rows:
        height=float(np.mean([coat.data.vertices[i].co.z for i in indices]))
        if height<1.20:
            continue
        t=max(0,min(1,(height-1.20)/(1.464-1.20)))
        heights=[neckline(angle) if indices==rows[0] else height+(neckline(angle)-1.464)*t*t*(3-2*t) for angle in angles]
        radii=[]
        for angle,z in zip(angles,heights):
            direction=Vector((math.cos(angle),math.sin(angle),0))
            origin=Vector((0,-.025,z))
            hit=skin.ray_cast(origin,direction,.4)[0]
            assert hit is not None,'后土颈肩截面没有实际皮肤'
            radii.append((hit-origin).dot(direction)+.013)
        radii=np.asarray(radii)
        limit=radii.copy()
        for _ in range(12):
            radii=np.maximum(limit,(np.roll(radii,1)+np.roll(radii,-1))*.5)
        for index,angle,z,radius in zip(indices,angles,heights,radii):
            vertex=coat.data.vertices[index]
            vertex.co=Vector((0,-.025,z))+Vector((math.cos(angle),math.sin(angle),0))*radius
            row={}
            for name,weight in project(vertex.co).items():
                target='clavicle.'+name[-1] if name.startswith(('upperarm','lowerarm','wrist')) else name
                row[target]=row.get(target,0)+weight
            for group_index in [g.group for g in vertex.groups]:
                coat.vertex_groups[group_index].remove([vertex.index])
            for name,weight in normalized(row).items():
                (coat.vertex_groups.get(name) or coat.vertex_groups.new(name=name)).add([vertex.index],weight,'REPLACE')
    smooth=coat.vertex_groups.new(name='颈肩连续曲面')
    safe=coat.vertex_groups.new(name='颈肩皮肤余量')
    for vertex in coat.data.vertices:
        weight=max(0,min(1,(vertex.co.z-1.20)/.04))
        safe.add([vertex.index],weight,'REPLACE')
        smooth.add([vertex.index],0 if vertex.index in rows[0] else weight,'REPLACE')
    modifier=coat.modifiers.new('颈肩原生曲面整理','SMOOTH')
    modifier.vertex_group=smooth.name
    modifier.factor=.5
    modifier.iterations=12
    bpy.context.view_layer.objects.active=coat
    while coat.modifiers.find(modifier.name)>0:
        bpy.ops.object.modifier_move_up(modifier=modifier.name)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    modifier=coat.modifiers.new('颈肩完整皮肤外侧贴合','SHRINKWRAP')
    modifier.vertex_group='颈肩皮肤余量'
    modifier.target=body
    modifier.wrap_method='NEAREST_SURFACEPOINT'
    modifier.wrap_mode='OUTSIDE'
    modifier.offset=.012
    while coat.modifiers.find(modifier.name)>0:
        bpy.ops.object.modifier_move_up(modifier=modifier.name)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    coat.vertex_groups.remove(coat.vertex_groups['颈肩连续曲面'])
    coat.vertex_groups.remove(coat.vertex_groups['颈肩皮肤余量'])
    armholes=coat.vertex_groups.new(name='真实袖窿开口')
    for vertex in coat.data.vertices:
        value=1.
        for side in ['L','R']:
            bone=rig.data.bones['upperarm01.'+side]
            axis=(bone.tail_local-bone.head_local).normalized()
            offset=vertex.co-bone.head_local
            along=offset.dot(axis)
            distance=(offset-axis*along).length
            if along>.005:
                value=min(value,max(0,min(1,(distance-.042)/.008)))
        armholes.add([vertex.index],value,'REPLACE')
    modifier=coat.modifiers.new('袖窿平滑开口','MASK')
    modifier.vertex_group=armholes.name
    modifier.threshold=.5
    modifier.use_smooth=True
    bpy.context.view_layer.objects.active=coat
    while coat.modifiers.find(modifier.name)>0:
        bpy.ops.object.modifier_move_up(modifier=modifier.name)
    coat.data.update()
    for obj in [body,c.objects['后土衣_深棕内衫']]:
        visible=obj.vertex_groups['服装可见区域']
        for vertex in obj.data.vertices:
            if vertex.co.z<1.29 or abs(vertex.co.x)>.32:
                continue
            if obj==body:
                show=vertex.co.z>1.48 or abs(vertex.co.x)<.105 and vertex.co.z>neckline(math.atan2(vertex.co.y+.025,vertex.co.x))-.05
                visible.add([vertex.index],float(show),'REPLACE')
            if obj!=body and vertex.co.z>1.31:
                visible.add([vertex.index],0,'REPLACE')
    bpy.context.view_layer.update()
    cloth_donor,cloth_project,tree,_cloth_points,_cloth_weights=reference(coat,rig)
    for side in ['L','R']:
        sleeve=c.objects['后土衣_宽袖.'+side]
        centers=[sum((v.co for v in sleeve.data.vertices[j*64:(j+1)*64]),Vector())/64 for j in range(7)]
        for vertex in sleeve.data.vertices[:7*64]:
            j=vertex.index//64
            strength=(1-j/6)**2
            vertex.co=centers[j]+(vertex.co-centers[j])*(1-.35*strength)+Vector((-centers[j].x*.45*strength,0,-.026*strength))
            row={sleeve.vertex_groups[g.group].name:g.weight*(1-strength) for g in vertex.groups}
            for name,weight in cloth_project(vertex.co).items():
                row[name]=row.get(name,0)+weight*strength
            for index in [g.group for g in vertex.groups]:
                sleeve.vertex_groups[index].remove([vertex.index])
            for name,weight in normalized(row).items():
                (sleeve.vertex_groups.get(name) or sleeve.vertex_groups.new(name=name)).add([vertex.index],weight,'REPLACE')
        sleeve.data.update()
    editable=bmesh.new()
    editable.from_mesh(coat.data)
    rim=sorted([v.co.copy() for v in editable.verts if v.is_boundary and v.co.z>1.33],
               key=lambda p:math.atan2(p.y+.025,p.x))
    editable.free()
    assert len(rim)==128,'后土原始领口拓扑已改变'
    facing=Surface()
    upper_edge=[]
    lower_edge=[]
    for i,point in enumerate(rim):
        direction=Vector((point.x,point.y+.025,0)).normalized()
        for j in range(9):
            z=point.z-.024*j/8
            origin=Vector((0,-.025,z))
            # 领缘本身使用真实边界，内侧采样完整衣面。
            hit=point if j==0 else tree.ray_cast(origin,direction,.5)[0]
            assert hit is not None,'后土领口包边离开实际衣面'
            normal=tree.ray_cast(Vector((0,-.025,point.z-.003)),direction,.5)[1] if j==0 else tree.find_nearest(hit)[1]
            if normal.dot(direction)<0:
                normal=-normal
            pos=hit+normal*(.0036+.0007*math.sin(math.pi*j/8))
            row=cloth_project(hit)
            facing.vertex(pos,row,(i/128*4,j/8))
            if j==0:
                upper_edge.append((pos,normal,row))
            if j==8:
                lower_edge.append((pos,normal,row))
    facing.faces=[(i*9+j,i*9+j+1,((i+1)%128)*9+j+1,((i+1)%128)*9+j) for i in range(128) for j in range(8)]
    obj=facing.build('后土衣_连续领口包边',c,mats['ivory'],rig)
    thin_shell(obj,.0012)
    obj['运行时保留薄层']=True
    seams=Surface()
    for edge in [upper_edge,lower_edge]:
        base=len(seams.vertices)
        for i,(point,normal,row) in enumerate(edge):
            tangent=(edge[(i+1)%128][0]-edge[(i-1)%128][0]).normalized()
            across=(normal-tangent*normal.dot(tangent)).normalized()
            up=tangent.cross(across).normalized()
            for k in range(8):
                angle=math.tau*k/8
                seams.vertex(point+normal*.00018+.00028*(across*math.cos(angle)+up*math.sin(angle)),row,(i/128,k/8))
        seams.faces.extend((base+i*8+k,base+i*8+(k+1)%8,base+((i+1)%128)*8+(k+1)%8,base+((i+1)%128)*8+k) for i in range(128) for k in range(8))
    lapel=Surface()
    for j in range(97):
        t=j/96
        z=1.376-.446*t
        x=.010-.105*t
        width=.029-.006*t
        center=tree.ray_cast(Vector((x,-.5,z)),Vector((0,1,0)),1)[0]
        assert center is not None,'后土斜襟中线没有衣面承托'
        row=cloth_project(center)
        for k in range(9):
            u=k/8-.5
            p,n,_,_=tree.ray_cast(Vector((x+u*width,-.5,z)),Vector((0,1,0)),1)
            assert p is not None,'后土斜襟未落在实际胸腰衣面'
            lapel.vertex(p+n*.0052,row,(k/8,t*8))
    lapel.faces=[(j*9+k,(j+1)*9+k,(j+1)*9+k+1,j*9+k+1) for j in range(96) for k in range(8)]
    obj=lapel.build('后土衣_双层交领',c,mats['ivory'],rig)
    thin_shell(obj,.0012)
    obj['运行时保留薄层']=True
    seams.build('后土衣_领边金线',c,mats['gold'],rig)
    for original in [donor,cloth_donor]:
        data=original.data
        bpy.data.objects.remove(original,do_unlink=True)
        bpy.data.meshes.remove(data)
