"""从固定 CC0 数据构造连续人体拓扑及配套蒙皮。"""
import hashlib
import json
import math
import tarfile
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

from geometry import Surface, collection, ellipsoid, ribbon, tube, vertical_profile

ROOT=Path(__file__).resolve().parents[1]


def parse_obj(text):
    vertices=[]
    uvs=[]
    groups=defaultdict(list)
    group='body'
    for line in text.splitlines():
        parts=line.split()
        if not parts or parts[0].startswith('#'):
            continue
        if parts[0]=='v':
            vertices.append(tuple(map(float,parts[1:4])))
        if parts[0]=='vt':
            uvs.append(tuple(map(float,parts[1:3])))
        if parts[0]=='g':
            group=parts[1]
        if parts[0]=='f':
            groups[group].append(tuple((int(item.split('/')[0])-1,int(item.split('/')[1])-1) for item in parts[1:]))
    return np.array(vertices),uvs,dict(groups)


def load_data(source=ROOT/'vendor/makehuman'):
    records=json.loads((source/'来源.json').read_text())['文件']
    with tarfile.open(source/'人体基础数据.tar.gz') as archive:
        files={r['文件']:archive.extractfile(r['文件']).read() for r in records}
    for record in records:
        if hashlib.sha256(files[record['文件']]).hexdigest()!=record['SHA256']:
            raise ValueError('人体源数据校验不一致：'+record['文件'])
    rig=json.loads(files['rig.json'])
    weights=json.loads(files['weights.json'])
    if rig['license']!='CC0' or weights['license']!='CC0':
        raise ValueError('人体骨架与权重必须为已确认的 CC0 数据')
    vertices,uvs,faces=parse_obj(files['base.obj'].decode())
    if len(vertices)!=19158 or len(faces['body'])!=13378:
        raise ValueError('人体基础网格版本与当前形态目标不一致')
    by_vertex=[{} for _ in vertices]
    for name,rows in weights['weights'].items():
        for index,weight in rows:
            if weight>0:
                by_vertex[index][name]=weight
    return files,vertices,uvs,faces,rig,by_vertex


def normalized(row):
    chosen=sorted(row.items(),key=lambda item:item[1],reverse=True)[:4]
    total=sum(weight for key,weight in chosen)
    return {key:weight/total for key,weight in chosen}


def morph(files,base,sex,young,height,body_faces):
    vertices=base.copy()
    for age,factor in [('young',young),('child',1-young)]:
        if factor==0:
            continue
        for prefix in ['asian-','universal-']:
            name=prefix+sex+'-'+age+('-averagemuscle-averageweight' if prefix=='universal-' else '')+'.target'
            for line in files[name].decode().splitlines():
                if not line or line.startswith('#'):
                    continue
                index,x,y,z=line.split()
                vertices[int(index)]+=np.array([float(x),float(y),float(z)])*factor
    for side in ['l','r']:
        for section in [1,2,3]:
            for line in files[f'{side}-eye-height{section}-incr.target'].decode().splitlines():
                if not line or line.startswith('#'):
                    continue
                index,x,y,z=line.split()
                vertices[int(index)]+=np.array([float(x),float(y),float(z)])*.28
    ids={i for face in body_faces for i,uv in face}
    ground=min(vertices[i,1] for i in ids)
    scale=height/(max(vertices[i,1] for i in ids)-ground)
    converted=np.column_stack((vertices[:,0],-vertices[:,2],vertices[:,1]-ground))*scale
    return vertices,converted,ground,scale


def rig_from_data(key,target,definition,vertices,height):
    points={name:Vector(vertices[indices].mean(axis=0)) for name,indices in definition['joints'].items()}
    data=bpy.data.armatures.new(key+'_Skeleton')
    rig=bpy.data.objects.new(key+'_Rig',data)
    target.objects.link(rig)
    rig.show_in_front=True
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    root=data.edit_bones.new('root_motion')
    root.head,root.tail=(0,0,0),(0,0,.12)
    for name,values in definition['bones'].items():
        b=data.edit_bones.new(name)
        b.head,b.tail=points[values['head']],points[values['tail']]
        plane=[points[p] for p in definition['planes'][values['rotation_plane']]]
        b.align_roll((plane[1]-plane[0]).cross(plane[2]-plane[0]))
    for name,values in definition['bones'].items():
        data.edit_bones[name].parent=data.edit_bones[values['parent'] or 'root_motion']
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    rig['单位']='米'
    rig['人体拓扑来源']='MakeHuman CC0'
    rig['骨骼说明']='保留面部、手指、脚趾与肢体分段骨骼，另设地面根骨骼'
    return rig,points


def mesh_from_faces(name,vertices,faces,uvs,source_weights,target,material,rig,offset=0):
    ids=sorted({i for face in faces for i,uv in face})
    remap={index:new for new,index in enumerate(ids)}
    data=bpy.data.meshes.new(name)
    data.from_pydata([vertices[i] for i in ids],[],[[remap[i] for i,uv in face] for face in faces])
    data.update()
    obj=bpy.data.objects.new(name,data)
    target.objects.link(obj)
    data.materials.append(material)
    uv_layer=data.uv_layers.new(name='UVMap')
    for polygon,face in zip(data.polygons,faces):
        polygon.use_smooth=True
        for loop,indices in zip(polygon.loop_indices,face):
            uv_layer.data[loop].uv=uvs[indices[1]]
    for index,vertex in enumerate(data.vertices):
        vertex.co+=vertex.normal*offset
    groups={key:obj.vertex_groups.new(name=key) for key in sorted({key for i in ids for key in source_weights[i]})}
    for local,source in enumerate(ids):
        for key,weight in source_weights[source].items():
            groups[key].add([local],weight,'REPLACE')
    obj.parent=rig
    mod=obj.modifiers.new('骨骼变形','ARMATURE')
    mod.object=rig
    mod.use_deform_preserve_volume=True
    return obj,ids


def surface_projector(body,weights,tris):
    points=[v.co for v in body.data.vertices]
    tree=BVHTree.FromPolygons(points,tris,all_triangles=True)

    def project(point):
        nearest,normal,index,distance=tree.find_nearest(Vector(point))
        a,b,c=tris[index]
        factors=barycentric_transform(nearest,points[a],points[b],points[c],Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
        row=defaultdict(float)
        for vertex,factor in zip([a,b,c],factors):
            for key,weight in weights[vertex].items():
                row[key]+=weight*max(0,factor)
        return normalized(row)
    return project,tree


def bind_surface(obj,project):
    for vertex in obj.data.vertices:
        for key,weight in project(vertex.co).items():
            group=obj.vertex_groups.get(key) or obj.vertex_groups.new(name=key)
            group.add([vertex.index],weight,'REPLACE')


def make_eye_data(files,raw,ground,scale):
    _,uvs,groups=parse_obj(files['eyes.obj'].decode())
    axes={}
    rows=[]
    mapping=False
    for line in files['eyes.mhclo'].decode().splitlines():
        parts=line.split()
        if not parts or parts[0].startswith('#'):
            continue
        if parts[0] in ['x_scale','y_scale','z_scale']:
            axis='xyz'.index(parts[0][0])
            axes[axis]=abs(raw[int(parts[1]),axis]-raw[int(parts[2]),axis])/float(parts[3])
        if parts[0]=='verts':
            mapping=True
            continue
        if not mapping or not parts[0][0].isdigit():
            continue
        indices=list(map(int,parts[:3]))
        weights=list(map(float,parts[3:6]))
        offset=np.array(list(map(float,parts[6:9])))*[axes[i] for i in range(3)]
        rows.append(np.sum(raw[indices]*np.array(weights)[:,None],axis=0)+offset)
    points=np.array(rows)
    return np.column_stack((points[:,0],-points[:,2],points[:,1]-ground))*scale,uvs,[face for rows in groups.values() for face in rows]


def make_body(key,label,sex,young,height,mats,data,parent):
    files,base,uvs,faces,definition,original_weights=data
    raw,vertices,ground,scale=morph(files,base,sex,young,height,faces['body'])
    c=collection(key,parent)
    c['名称']=label
    c['类型']='四体型角色基础'
    c['状态']='待美术与关节验收'
    c['人体数据许可']='CC0 1.0'
    rig,points=rig_from_data(key,c,definition,vertices,height)
    weights=[normalized(row) if row else {} for row in original_weights]
    body,ids=mesh_from_faces('连续人体_'+label,vertices,faces['body'],uvs,weights,c,mats['skin'],rig)
    body['基础拓扑']='面部与躯干连续网格，非球体拼接'
    body_weights=[weights[i] for i in ids]
    body.data.calc_loop_triangles()
    triangles=[tuple(tri.vertices) for tri in body.data.loop_triangles]
    project,tree=surface_projector(body,body_weights,triangles)
    tights_weights=[{} for _ in vertices]
    for index in {i for face in faces['helper-tights'] for i,uv in face}:
        tights_weights[index]=project(vertices[index])
    under,_=mesh_from_faces('训练内衫与长裤_'+label,vertices,faces['helper-tights'],uvs,tights_weights,c,mats['blue_cloth'],rig,.006)
    under['用途']='覆盖身体与长裤，外层裁片另外制作'
    eye_points,eye_uvs,eye_faces=make_eye_data(files,raw,ground,scale)
    eye_weights=[{'eye.L' if p[0]>0 else 'eye.R':1} for p in eye_points]
    mesh_from_faces('双眼_'+label,eye_points,eye_faces,eye_uvs,eye_weights,c,mats['human_eye'],rig)
    eye_z=(points['eye.L____head'].z+points['eye.R____head'].z)/2
    eye_y=(points['eye.L____head'].y+points['eye.R____head'].y)/2
    scalp=Surface()
    center=Vector((0,eye_y+.055*height/1.82,eye_z+.02*height/1.82))
    n,m=64,22
    for j in range(m+1):
        for i in range(n):
            theta=math.tau*i/n
            maximum=1.45+.8*max(0,math.sin(theta))**4-.35*max(0,-math.sin(theta))
            phi=.003+maximum*j/m
            direction=Vector((math.cos(theta)*math.sin(phi),math.sin(theta)*math.sin(phi),math.cos(phi)))
            point,normal,index,distance=tree.ray_cast(center,direction,.4*height/1.82)
            scalp.vertex(point+normal*.003,{'head':1},(i/n,j/m))
    scalp.faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m) for i in range(n)]
    scalp.build('发髻底发_'+label,c,mats['hair'],rig)
    crown_z=max(v[2] for v in vertices[ids])+height*.025
    ellipsoid('束发髻_'+label,(0,eye_y+.055,crown_z),(.040,.035,.045),mats['hair'],c,rig,'head')
    tube('束发玉簪_'+label,[(-.07,eye_y+.055,crown_z),(.07,eye_y+.055,crown_z)],[.004,.004],mats['jade'],c,rig,lambda j,a:{'head':1},12)
    tube('发髻束环_'+label,[(.042*math.cos(t),eye_y+.055+.037*math.sin(t),crown_z-.018)
                           for t in [j*math.tau/40 for j in range(41)]],[.002]*41,mats['gold'],c,rig,lambda j,a:{'head':1},8)
    brow=Surface()
    s=height/1.82
    for sign,side in [(1,'L'),(-1,'R')]:
        eye=points[f'eye.{side}____head']
        for k in range(32):
            t=k/31
            x=eye.x+sign*(-.019+.048*t)*s
            z=eye.z+(.028+.006*math.sin(t*math.pi)-.004*t)*s
            point,normal,index,distance=tree.ray_cast(Vector((x,eye.y-.22*s,z)),Vector((0,1,0)),.5*s)
            start=point+normal*.0003*s
            end=start+Vector((sign*.0016*s,0,.003*s))
            tangent=(end-start).normalized()
            u=tangent.cross(Vector((0,1,0))).normalized()
            v=tangent.cross(u).normalized()
            brow.loft([(start,u*.00024*s,v*.00024*s),(start.lerp(end,.65)+normal*.0002*s,u*.00020*s,v*.00020*s),
                       (end,u*.000025*s,v*.000025*s)],lambda j,a:project(point),6)
    brow.build('细眉发丝_'+label,c,mats['eyebrow'],rig)
    nails=Surface()
    nail_ids=[]
    for side in ['L','R']:
        for finger in range(1,6):
            wanted={i for i,row in enumerate(body_weights) if sum(w for key,w in row.items() if key.startswith(f'finger{finger}-') and key.endswith(side))>.5}
            finger_tris=[tri for tri in triangles if all(i in wanted for i in tri)]
            finger_project,finger_tree=surface_projector(body,body_weights,finger_tris)
            bone=rig.data.bones[f'finger{finger}-3.{side}']
            tangent=(bone.tail_local-bone.head_local).normalized()
            dorsal=(Vector((0,1,0))-tangent*tangent.dot(Vector((0,1,0)))).normalized()
            lateral=tangent.cross(dorsal).normalized()
            center=bone.head_local.lerp(bone.tail_local,.62)
            length=(bone.tail_local-bone.head_local).length*.55
            width=(.010 if finger==1 else .006 if finger==5 else .008)*s
            base=len(nails.vertices)
            for j in range(7):
                t=j/6
                spread=width*.5*math.sin(math.pi*(.02+.96*t))**.55
                for k in range(5):
                    p=center+tangent*(t-.5)*length+lateral*(k-2)*spread/2
                    point,normal,index,distance=finger_tree.find_nearest(p+dorsal*.006*s)
                    nails.vertex(point+normal*.00025*s,finger_project(point),(k/4,t))
            nails.faces.extend((base+j*5+k,base+j*5+k+1,base+(j+1)*5+k+1,base+(j+1)*5+k)
                               for j in range(6) for k in range(4))
            nail_ids.extend([finger+(10 if side=='R' else 0)]*24)
    nail=nails.build('指甲曲面_'+label,c,mats['nail'],rig)
    attribute=nail.data.attributes.new(name='指甲归属',type='INT',domain='FACE')
    attribute.data.foreach_set('value',nail_ids)
    # 脸部颜色跟随现有连续拓扑，保留后续绘制贴图需要的原始 UV。
    colors=body.data.color_attributes.new(name='面部艺术色',type='FLOAT_COLOR',domain='CORNER')
    skin=np.array([.57,.32,.21])
    mouth=(points['oris01____head']+points['oris05____head'])/2
    for polygon in body.data.polygons:
        for loop_index in polygon.loop_indices:
            p=body.data.vertices[body.data.loops[loop_index].vertex_index].co
            lip=math.exp(-((p.z-mouth.z)/(.006*height/1.82))**2-((p.x-mouth.x)/(.026*height/1.82))**4) if p.y<mouth.y+.012 else 0
            brow=0
            for side in ['L','R']:
                eye=points[f'eye.{side}____head']
                if p.y<eye.y+.01:
                    brow=max(brow,math.exp(-((p.x-eye.x)/(.024*height/1.82))**6-((p.z-eye.z-.028*height/1.82)/(.005*height/1.82))**2))
            color=skin*(1-lip*.7)+np.array([.30,.085,.07])*lip*.7
            color=color*(1-brow*.9)+np.array([.025,.016,.012])*brow*.9
            colors.data[loop_index].color=(*color,1)
    body.data.materials[0]=mats['human_skin']
    return c,rig,body,project,points,height
