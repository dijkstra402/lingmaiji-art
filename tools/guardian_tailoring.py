"""以连续裁片制作神将武服，离线固化衣褶并保留四个真实衣口。"""
import hashlib
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion,Vector

from emei_drape import coat_signature,drape_coat
from geometry import Surface
from human_topology import bind_surface,normalized,surface_projector

DATA=Path(__file__).resolve().parents[1]/'assets/sculpts/镇脉武服塑形.npz'


def fit_outside(coat,body,distance):
    masks=[m for m in body.modifiers if m.type=='MASK']
    visibility=[m.show_viewport for m in masks]
    for modifier in masks:
        modifier.show_viewport=False
    bpy.context.view_layer.update()
    modifier=coat.modifiers.new('武服完整皮肤外侧约束','SHRINKWRAP')
    modifier.target=body
    modifier.wrap_method='NEAREST_SURFACEPOINT'
    modifier.wrap_mode='OUTSIDE'
    modifier.offset=distance
    bpy.context.view_layer.objects.active=coat
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    for modifier,visible in zip(masks,visibility):
        modifier.show_viewport=visible
    bpy.context.view_layer.update()


def make_continuous_coat(c,rig,mats,skin):
    coat=next(o for o in c.objects if o.name.startswith('守脉袍_交领上衣'))
    parts=[coat,*[next(o for o in c.objects if o.name=='守脉袍_宽袖.'+side) for side in ['L','R']]]
    cap=bpy.data.materials.new('武服临时封口')
    source_points=[]
    source_faces=[]
    source_weights=[]
    for panel,obj in enumerate(parts):
        for modifier in list(obj.modifiers):
            obj.modifiers.remove(modifier)
        rows=[{obj.vertex_groups[g.group].name:g.weight for g in v.groups} for v in obj.data.vertices]
        obj.vertex_groups.clear()
        for bone in rig.data.bones:
            obj.vertex_groups.new(name=bone.name)
        for vertex,row in zip(obj.data.vertices,rows):
            t=(vertex.index//64)/40
            if panel>0 and t<.25:
                blend=(1-t/.25)**2*.85
                row={name:weight*(1-blend) for name,weight in row.items()}
                row['clavicle.'+obj.name[-1]]=blend
            for name,weight in row.items():
                obj.vertex_groups[name].add([vertex.index],weight,'REPLACE')
        if panel>0:
            centers=[sum((v.co for v in obj.data.vertices[j*64:(j+1)*64]),Vector())/64 for j in range(7)]
            for vertex in obj.data.vertices:
                j=vertex.index//64
                if j>6:
                    continue
                strength=(1-j/6)**2
                vertex.co=centers[j]+(vertex.co-centers[j])*(1-.35*strength)+Vector((-centers[j].x*.45*strength,0,-.028*strength))
        base=len(source_points)
        source_points.extend(v.co.copy() for v in obj.data.vertices)
        source_faces.extend(tuple(base+i for i in f.vertices) for f in obj.data.polygons)
        source_weights.extend({obj.vertex_groups[g.group].name:g.weight for g in v.groups} for v in obj.data.vertices)
        obj.data.materials.append(cap)
        mesh=bmesh.new()
        mesh.from_mesh(obj.data)
        filled=bmesh.ops.holes_fill(mesh,edges=[e for e in mesh.edges if e.is_boundary],sides=0)
        for face in filled['faces']:
            face.material_index=len(obj.data.materials)-1
        bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
        mesh.to_mesh(obj.data)
        mesh.free()
    for obj in parts[1:]:
        bpy.context.view_layer.objects.active=coat
        modifier=coat.modifiers.new('连续武服布片缝合','BOOLEAN')
        modifier.operation='UNION'
        modifier.solver='EXACT'
        modifier.object=obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        bpy.data.objects.remove(obj,do_unlink=True)
    mesh=bmesh.new()
    mesh.from_mesh(coat.data)
    bmesh.ops.delete(mesh,geom=[f for f in mesh.faces if coat.data.materials[f.material_index]==cap],context='FACES')
    mesh.to_mesh(coat.data)
    mesh.free()
    group=coat.vertex_groups.new(name='肩胸曲面整理')
    for vertex in coat.data.vertices:
        if 1.32<vertex.co.z<1.553:
            group.add([vertex.index],math.sin((vertex.co.z-1.32)/.233*math.pi)**2,'REPLACE')
    bpy.context.view_layer.objects.active=coat
    modifier=coat.modifiers.new('肩胸曲面整理','SMOOTH')
    modifier.vertex_group=group.name
    modifier.factor=.5
    modifier.iterations=6
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    coat.vertex_groups.remove(coat.vertex_groups['肩胸曲面整理'])
    mesh=bmesh.new()
    mesh.from_mesh(coat.data)
    # 原生重布拒绝各轴差小于 0.1 毫米的边，布尔短边在输入边界统一溶解。
    bmesh.ops.dissolve_degenerate(mesh,dist=.0002,edges=list(mesh.edges))
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    mesh.to_mesh(coat.data)
    mesh.free()
    result=bpy.ops.object.quadriflow_remesh(target_faces=8000,use_mesh_symmetry=False,
                                         use_preserve_boundary=True,preserve_attributes=True,
                                         smooth_normals=True,seed=212)
    if result!={'FINISHED'} or not all(len(p.vertices)==4 for p in coat.data.polygons):
        raise ValueError('连续武服四边面重布未完成，请检查源裁片与重布日志')
    for vertex in coat.data.vertices:
        strength=max(0,min(1,(vertex.co.z-1.53)/.025))
        if strength==0:
            continue
        point,normal,_,_=skin.ray_cast(Vector((0,0,vertex.co.z)),Vector((vertex.co.x,vertex.co.y,0)).normalized(),.4)
        vertex.co=vertex.co.lerp(point+normal*.012,strength*strength*(3-2*strength))
    coat.data.update()
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    fit_outside(coat,body,.014)
    source_mesh=bpy.data.meshes.new('武服原始裁片权重参照')
    source_mesh.from_pydata(source_points,[],source_faces)
    source_mesh.calc_loop_triangles()
    donor=bpy.data.objects.new('武服原始裁片权重参照',source_mesh)
    project,_=surface_projector(donor,source_weights,[tuple(t.vertices) for t in source_mesh.loop_triangles])
    body.data.calc_loop_triangles()
    body_weights=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in body.data.vertices]
    body_project,_=surface_projector(body,body_weights,[tuple(t.vertices) for t in body.data.loop_triangles])
    # 布尔交点和重布新点不保留可靠蒙皮，全部从原始裁片重新投射。
    coat.vertex_groups.clear()
    for bone in rig.data.bones:
        coat.vertex_groups.new(name=bone.name)
    for vertex in coat.data.vertices:
        row=project(vertex.co)
        blend=max(0,min(1,(.32-abs(vertex.co.x))/.08))*max(0,min(1,(vertex.co.z-1.18)/.08))
        blend=blend*blend*(3-2*blend)
        if blend>0:
            skin_row=body_project(vertex.co)
            row={name:row.get(name,0)*(1-blend)+skin_row.get(name,0)*blend for name in row.keys()|skin_row.keys()}
        for name,weight in normalized(row).items():
            coat.vertex_groups[name].add([vertex.index],weight,'REPLACE')
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(source_mesh)
    bpy.ops.object.select_all(action='DESELECT')
    coat.select_set(True)
    bpy.context.view_layer.objects.active=coat
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(55),island_margin=.01,area_weight=.3)
    bpy.ops.object.mode_set(mode='OBJECT')
    for loop in coat.data.uv_layers.active.data:
        loop.uv*=4
    coat.data.materials.clear()
    coat.data.materials.append(mats['cloth'])
    coat.data.materials.append(mats['lining'])
    for polygon in coat.data.polygons:
        polygon.material_index=0
    bpy.data.materials.remove(cap)
    return coat


def sculpt_coat(coat,body):
    base,signature=coat_signature(coat)
    collider=body.copy()
    collider.data=body.data.copy()
    collider.parent=None
    scene=bpy.context.scene
    scene.collection.objects.link(collider)
    for modifier in list(collider.modifiers):
        collider.modifiers.remove(modifier)
    for vertex in collider.data.vertices:
        vertex.co+=vertex.normal*.008
    collider.data.update()
    collider.modifiers.new('连续武服碰撞','COLLISION')
    collider.collision.thickness_outer=.001
    mesh=bmesh.new()
    mesh.from_mesh(coat.data)
    boundary={v.index for e in mesh.edges if e.is_boundary for v in e.verts}
    mesh.free()
    fixed=np.array([v.index in boundary or v.co.z>1.54 or v.co.z<1.06 or abs(v.co.x)>.38 or
                    (abs(v.co.x)<.13 and 1.20<v.co.z<1.43 and abs(v.co.y)>.085) for v in coat.data.vertices])
    pin=coat.vertex_groups.new(name='武服固定口与甲下压边')
    pin.add(np.flatnonzero(fixed).tolist(),1,'REPLACE')
    coat.parent=None
    modifier=coat.modifiers.new('连续武服离线衣褶','CLOTH')
    settings=modifier.settings
    settings.quality=8
    settings.mass=.15
    settings.tension_stiffness=60
    settings.compression_stiffness=60
    settings.shear_stiffness=30
    settings.bending_stiffness=2
    settings.air_damping=2
    settings.vertex_group_mass=pin.name
    settings.shrink_min=.01
    settings.shrink_max=.01
    modifier.collision_settings.distance_min=.0025
    modifier.collision_settings.collision_quality=4
    modifier.collision_settings.use_self_collision=True
    modifier.collision_settings.self_distance_min=.002
    modifier.point_cache.frame_start=1
    modifier.point_cache.frame_end=48
    modifier.point_cache.use_disk_cache=False
    scene.render.fps=24
    graph=bpy.context.evaluated_depsgraph_get()
    for frame in range(1,49):
        scene.frame_set(frame)
        evaluated=coat.evaluated_get(graph)
        evaluated.to_mesh()
        evaluated.to_mesh_clear()
        if frame%12==0:
            print('连续武服原生塑形帧：'+str(frame),flush=True)
    evaluated=coat.evaluated_get(graph)
    result=evaluated.to_mesh()
    points=np.array([v.co[:] for v in result.vertices],dtype=np.float32)
    evaluated.to_mesh_clear()
    points[fixed]=base[fixed]
    coat.modifiers.remove(coat.modifiers['连续武服离线衣褶'])
    coat.data.vertices.foreach_set('co',points.ravel())
    pin=coat.vertex_groups['武服固定口与甲下压边']
    for vertex in coat.data.vertices:
        pin.remove([vertex.index])
    pin.add(np.flatnonzero(~fixed).tolist(),1,'REPLACE')
    modifier=coat.modifiers.new('衣褶曲面整理','SMOOTH')
    modifier.vertex_group=pin.name
    modifier.factor=.35
    modifier.iterations=6
    bpy.context.view_layer.objects.active=coat
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    coat.vertex_groups.remove(coat.vertex_groups['武服固定口与甲下压边'])
    fit_outside(coat,body,.012)
    points=np.array([v.co[:] for v in coat.data.vertices],dtype=np.float32)
    assert np.all(np.isfinite(points)) and np.array_equal(points[fixed],base[fixed]),'武服求解出现无效坐标或固定衣口漂移'
    assert .003<float(np.linalg.norm(points-base,axis=1).max())<.05,'武服塑形没有生效或偏离裁片过远'
    metadata={'来源':'Blender 原生精确布尔、QuadriFlow 与 Cloth 离线塑形','Blender':bpy.app.version_string,
              '基础SHA256':signature,'结果SHA256':hashlib.sha256(points.tobytes()).hexdigest(),
              '顶点数':len(points),'固定顶点数':int(fixed.sum()),'帧数':48,'抗弯刚度':2,
              '整理系数':.35,'整理次数':6,'重布种子':212,'重布目标面数':8000}
    np.savez_compressed(DATA,positions=points,metadata=np.array(json.dumps(metadata,ensure_ascii=False)))
    coat.data.vertices.foreach_set('co',base.ravel())
    coat.data.update()
    bpy.data.objects.remove(collider,do_unlink=True)


def tailor(c,rig,mats,skin,sculpt=False):
    coat=make_continuous_coat(c,rig,mats,skin)
    if sculpt:
        sculpt_coat(coat,next(o for o in c.objects if o.name.startswith('连续人体_')))
    drape_coat(coat,DATA)
    bind_shoulders(coat,rig)
    shape_joint_allowance(coat,rig)
    coat.parent=rig
    modifier=coat.modifiers.new('骨骼变形','ARMATURE')
    modifier.object=rig
    modifier.use_deform_preserve_volume=True
    modifier=coat.modifiers.new('武服内衬厚度','SOLIDIFY')
    modifier.thickness=.0015
    modifier.offset=-1
    modifier.material_offset=1
    modifier.material_offset_rim=1
    coat['部位']='连续武服'
    coat['资源标识']='GOD_ZM'
    coat['裁片']='衣身与双袖连续，保留领口、腰口与双袖口'
    inner=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_'))
    group=inner.vertex_groups.new(name='武服内领显示')
    for vertex in inner.data.vertices:
        weight=max(0,min(1,(1.55-vertex.co.z)/.012))
        if weight>0:
            group.add([vertex.index],weight,'REPLACE')
    modifier=inner.modifiers.new('武服内领裁切','MASK')
    modifier.vertex_group=group.name
    modifier.threshold=.5
    modifier.use_smooth=True
    for name in ['守脉袍_双层交领','守脉袍_领边金线']:
        bpy.data.objects.remove(next(o for o in c.objects if o.name==name),do_unlink=True)
    coat.data.calc_loop_triangles()
    weights=[{coat.vertex_groups[g.group].name:g.weight for g in v.groups} for v in coat.data.vertices]
    project,_=surface_projector(coat,weights,[tuple(t.vertices) for t in coat.data.loop_triangles])
    mesh=bmesh.new()
    mesh.from_mesh(coat.data)
    neck=sorted({v for e in mesh.edges if e.is_boundary for v in e.verts if v.co.z>1.50},key=lambda v:math.atan2(v.co.y,v.co.x))
    rim=[v.co.copy() for v in neck]
    mesh.free()
    collar=Surface()
    for j in range(5):
        for k,point in enumerate(rim):
            collar.vertex(point-Vector((0,0,.020*j/4)),{},(k/len(rim)*3,j/4))
    collar.faces=[(j*len(rim)+k,(j+1)*len(rim)+k,(j+1)*len(rim)+(k+1)%len(rim),j*len(rim)+(k+1)%len(rim)) for j in range(4) for k in range(len(rim))]
    obj=collar.build('神将袍_贴合圆领',c,mats['leather'])
    coat.modifiers['武服内衬厚度'].show_viewport=False
    modifier=obj.modifiers.new('贴合武服领口','SHRINKWRAP')
    modifier.target=coat
    modifier.wrap_method='NEAREST_SURFACEPOINT'
    modifier.wrap_mode='ABOVE_SURFACE'
    modifier.offset=.0022
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    coat.modifiers['武服内衬厚度'].show_viewport=True
    obj.parent=rig
    bind_surface(obj,project)
    modifier=obj.modifiers.new('骨骼变形','ARMATURE')
    modifier.object=rig
    modifier.use_deform_preserve_volume=True
    obj.data.update()
    threads=Surface()
    for j in [0,4]:
        points=[v.co+v.normal*.001 for v in obj.data.vertices[j*len(rim):(j+1)*len(rim)]]
        rows=[project(p) for p in points]
        rings=[]
        for k,p in enumerate(points):
            tangent=(points[(k+1)%len(points)]-points[(k-1)%len(points)]).normalized()
            u=tangent.cross(Vector((0,0,1))).normalized()*.00065
            rings.append((p,u,tangent.cross(u).normalized()*.00065))
        threads.loft(rings+[rings[0]],lambda k,a:rows[k%len(rows)],6,cap=False)
    modifier=obj.modifiers.new('圆领折口厚度','SOLIDIFY')
    modifier.thickness=.001
    modifier.offset=-1
    obj=threads.build('神将袍_领口缉线',c,mats['gold'],rig)
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.remove_doubles(mesh,verts=list(mesh.verts),dist=.0000001)
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    mesh.to_mesh(obj.data)
    mesh.free()
    print('连续武服、离线衣褶与贴合圆领制作完成。',flush=True)


def bind_shoulders(coat,rig):
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for side in ['L','R']:
        source=rig.data.edit_bones['upperarm01.'+side]
        bone=rig.data.edit_bones.new('garment_shoulder.'+side)
        bone.head,bone.tail,bone.roll=source.head,source.tail,source.roll
        bone.parent=source.parent
    bpy.ops.object.mode_set(mode='OBJECT')
    for side in ['L','R']:
        coat.vertex_groups.new(name='garment_shoulder.'+side)
    rows=[{coat.vertex_groups[g.group].name:g.weight for g in v.groups} for v in coat.data.vertices]
    for vertex,row in zip(coat.data.vertices,rows):
        held={}
        for name,weight in row.items():
            if name.startswith(('sleeve_elbow.','lowerarm')):
                arm=rig.data.bones['upperarm01.'+name[-1]]
                axis=(rig.data.bones['lowerarm01.'+name[-1]].head_local-arm.head_local).normalized()
                distance=(vertex.co-arm.head_local).dot(axis)
                blend=max(0,min(1,(.26-distance)/.08))
                blend=blend*blend*(3-2*blend)
                held[name]=held.get(name,0)+weight*(1-blend)
                key='upperarm02.'+name[-1]
                held[key]=held.get(key,0)+weight*blend
                continue
            held[name]=held.get(name,0)+weight
        row=held
        held={}
        neck=max(0,min(1,(.18-abs(vertex.co.x))/.05))*max(0,min(1,(vertex.co.z-1.43)/.05))
        neck=neck*neck*(3-2*neck)
        for name,weight in row.items():
            if name.startswith('upperarm'):
                held[name]=held.get(name,0)+weight*(1-neck)
                key='clavicle.'+name[-1]
                held[key]=held.get(key,0)+weight*neck
                continue
            held[name]=held.get(name,0)+weight
        row=held
        held={}
        blend=max(0,min(1,(.38-abs(vertex.co.x))/.16))*max(0,min(1,(abs(vertex.co.x)-.09)/.06))*max(0,min(1,(1.49-vertex.co.z)/.10))*max(0,min(1,(vertex.co.z-1.12)/.10))
        blend=blend*blend*(3-2*blend)
        for name,weight in row.items():
            if name.startswith('upperarm'):
                held[name]=held.get(name,0)+weight*(1-blend)
                key='garment_shoulder.'+name[-1]
                held[key]=held.get(key,0)+weight*blend
                continue
            held[name]=held.get(name,0)+weight
        for index in [g.group for g in vertex.groups]:
            coat.vertex_groups[index].remove([vertex.index])
        for name,weight in held.items():
            if weight>0:
                coat.vertex_groups[name].add([vertex.index],weight,'REPLACE')
    bpy.ops.object.select_all(action='DESELECT')
    coat.select_set(True)
    bpy.context.view_layer.objects.active=coat
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    for _ in range(2):
        bpy.ops.object.vertex_group_smooth(group_select_mode='ALL',factor=.5,repeat=6,expand=0)
        bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL',limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL',lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def shape_joint_allowance(coat,rig):
    normals=[v.normal.copy() for v in coat.data.vertices]
    for vertex,normal in zip(coat.data.vertices,normals):
        x=abs(vertex.co.x)
        z=vertex.co.z
        shoulder=math.sin((z-1.50)/.04*math.pi)**2 if 1.50<z<1.54 else 0
        shoulder*=max(0,min(1,(x-.07)/.03))*max(0,min(1,(.26-x)/.06))
        vertex.co.z+=.008*shoulder
        armpit=max(0,min(1,(x-.17)/.04))*max(0,min(1,(.34-x)/.05))*max(0,min(1,(z-1.29)/.05))*max(0,min(1,(1.47-z)/.04))
        armpit=armpit*armpit*(3-2*armpit)
        elbow=max(0,1-min((vertex.co-rig.data.bones['lowerarm01.'+side].head_local).length for side in ['L','R'])/.14)
        elbow=elbow*elbow*(3-2*elbow)
        vertex.co+=normal*(.004*armpit+.014*elbow)
    coat.data.update()
    coat['活动松量']='肩顶抬高八毫米、腋下四毫米、肘部最大十四毫米，均渐进过渡'


def bake_shoulders(rig,scene):
    # 前摆收臂时宽松腋下取半角支撑，侧向举戟仍完整跟随，避免领肩被牵入颈部。
    for action in [a for a in bpy.data.actions if a.name.startswith(rig.name+'_')]:
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in range(1,26):
            scene.frame_set(frame)
            for side in ['L','R']:
                source=rig.pose.bones['upperarm01.'+side]
                rest=source.bone.matrix_local.to_quaternion()
                swing,_=(rest@source.rotation_quaternion@rest.inverted()).to_swing_twist('Y')
                blend=min(1,swing.angle/.10)
                blend=blend*blend*(3-2*blend)
                bone=rig.pose.bones['garment_shoulder.'+side]
                bone.rotation_mode='QUATERNION'
                bone.rotation_quaternion=Quaternion().slerp(source.rotation_quaternion,1-.5*blend)
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    scene.frame_set(1)
