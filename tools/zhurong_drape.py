"""以连续斜帛求解原生衣褶，再按原骨架拆回前、肩、后三块裁片。"""
import hashlib
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from emei_drape import coat_signature,drape_coat
from guardian_tailoring import fit_outside
from human_topology import normalized

DATA=Path(__file__).resolve().parents[1]/'assets/sculpts/祝融斜帛塑形.npz'
ROWS=65
SHOULDER_ROWS=25
COLS=17


def sash_pattern(project,skin):
    def sash(t,u,back):
        target=Vector((.120-.230*t,.4 if back else -.4,1.485-.460*t))+Vector((.88,0,-.476))*u*.037*(1-.25*t**3)
        hit,n,_,_=skin.ray_cast(target,Vector((0,-1 if back else 1,0)),.8)
        pleat=.00065*math.sin(22*t+u*.7)*math.sin(math.pi*(u+1)/2)**2
        ease=(.007*math.exp(-((t-.10)/.10)**2)+.006*math.exp(-((t-.075)/.10)**2)) if not back else 0
        return hit+n*(.0065+pleat+ease),n,project(hit)

    def bridge(t,u):
        front,back=sash(0,u,False),sash(0,u,True)
        if t==0:
            return front
        if t==1:
            return back
        a,b=front[0]+Vector((0,0,.055)),back[0]+Vector((0,0,.055))
        p=front[0]*(1-t)**3+a*3*(1-t)**2*t+b*3*(1-t)*t*t+back[0]*t**3
        center=(front[0]+back[0])/2
        hit,n,_,_=skin.ray_cast(center,(p-center).normalized(),.30)
        blend=min(1,t/.18,(1-t)/.18)
        blend=blend*blend*(3-2*blend)
        weights={name:weight*(1-blend) for name,weight in project(hit).items()}
        weights['clavicle.L']=weights.get('clavicle.L',0)+blend
        return hit+n*(.012+.003*math.sin(math.pi*t)),n,normalized(weights)
    return sash,bridge


def sash_reference(sash,bridge):
    points=[sash(1-j/(ROWS-1),i/(COLS-1)*2-1,False)[0] for j in range(ROWS) for i in range(COLS)]
    points.extend(bridge(j/(SHOULDER_ROWS-1),i/(COLS-1)*2-1)[0] for j in range(1,SHOULDER_ROWS-1) for i in range(COLS))
    points.extend(sash(j/(ROWS-1),i/(COLS-1)*2-1,True)[0] for j in range(ROWS) for i in range(COLS))
    count=2*ROWS+SHOULDER_ROWS-2
    mesh=bpy.data.meshes.new('祝融斜帛连续参照')
    mesh.from_pydata(points,[],[(j*COLS+i,j*COLS+i+1,(j+1)*COLS+i+1,(j+1)*COLS+i) for j in range(count-1) for i in range(COLS-1)])
    mesh.update()
    obj=bpy.data.objects.new(mesh.name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def sculpt_sash(obj,body):
    base,signature=coat_signature(obj)
    scene=bpy.context.scene
    graph=bpy.context.evaluated_depsgraph_get()
    collision_mesh=bpy.data.meshes.new_from_object(body.evaluated_get(graph))
    collider=bpy.data.objects.new('祝融斜帛碰撞参照',collision_mesh)
    scene.collection.objects.link(collider)
    for vertex in collision_mesh.vertices:
        vertex.co+=vertex.normal*.003
    collision_mesh.update()
    collider.modifiers.new('斜帛人体碰撞','COLLISION')
    collider.collision.thickness_outer=.001
    grid=base.reshape(-1,COLS,3)
    center=grid.mean(axis=1,keepdims=True)
    obj.shape_key_add(name='基形')
    rest=obj.shape_key_add(name='绢料放量')
    lengths=np.concatenate([np.linspace(1,0,ROWS),np.zeros(SHOULDER_ROWS-2),np.linspace(0,1,ROWS)])
    rest.data.foreach_set('co',(center+(grid-center)*(1.06+.10*lengths[:,None,None]**2)).astype(np.float32).ravel())
    middle=ROWS-1+(SHOULDER_ROWS-1)//2
    fixed_rows=[0,1,*range(middle-2,middle+3),len(grid)-2,len(grid)-1]
    fixed=np.repeat(np.isin(np.arange(len(grid)),fixed_rows),COLS)
    pin=obj.vertex_groups.new(name='斜帛肩腰固定')
    pin.add(np.flatnonzero(fixed).tolist(),1.,'REPLACE')
    cloth=obj.modifiers.new('斜帛原生离线衣褶','CLOTH')
    settings=cloth.settings
    settings.rest_shape_key=rest
    settings.quality=10
    settings.mass=.10
    settings.tension_stiffness=80
    settings.compression_stiffness=80
    settings.shear_stiffness=40
    settings.bending_stiffness=.08
    settings.air_damping=3
    settings.vertex_group_mass=pin.name
    settings.effector_weights.gravity=.35
    cloth.collision_settings.distance_min=.0025
    cloth.collision_settings.collision_quality=6
    cloth.collision_settings.use_self_collision=True
    cloth.collision_settings.self_distance_min=.0015
    cloth.point_cache.frame_start=1
    cloth.point_cache.frame_end=60
    cloth.point_cache.use_disk_cache=False
    scene.render.fps=24
    for frame in range(1,61):
        scene.frame_set(frame)
        evaluated=obj.evaluated_get(graph)
        evaluated.to_mesh()
        evaluated.to_mesh_clear()
        if frame%12==0:
            print('祝融斜帛原生塑形帧：'+str(frame),flush=True)
    evaluated=obj.evaluated_get(graph)
    result=evaluated.to_mesh()
    points=np.array([v.co[:] for v in result.vertices],dtype=np.float32)
    evaluated.to_mesh_clear()
    obj.modifiers.remove(cloth)
    obj.shape_key_clear()
    points[fixed]=base[fixed]
    obj.data.vertices.foreach_set('co',points.ravel())
    obj.data.update()
    relax=obj.vertex_groups.new(name='斜帛自由曲面')
    relax.add(np.flatnonzero(~fixed).tolist(),1.,'REPLACE')
    modifier=obj.modifiers.new('斜帛自由折弯整理','SMOOTH')
    modifier.vertex_group=relax.name
    modifier.factor=.35
    modifier.iterations=6
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.vertex_groups.remove(obj.vertex_groups['斜帛自由曲面'])
    fit_outside(obj,body,.0065)
    points=np.array([v.co[:] for v in obj.data.vertices],dtype=np.float32)
    skin=BVHTree.FromObject(body,bpy.context.evaluated_depsgraph_get())
    for i in range(ROWS*COLS):
        t=1-(i//COLS)/(ROWS-1)
        fade=min(1,t/.05)
        fade=fade*fade*(3-2*fade)
        ease=(.0065*math.exp(-((base[i,0]-.095)/.030)**2-((base[i,2]-1.422)/.050)**2)
              +.004*math.exp(-((base[i,0]-.126)/.020)**2-((base[i,2]-1.426)/.030)**2))*fade
        points[i]+=np.array(skin.find_nearest(Vector(base[i]))[1])*ease
        # 抬臂的肩前折叠朝向与静止皮肤法线不同，承托余量沿上方收回肩口。
        points[i,2]+=.002*math.exp(-((base[i,0]-.095)/.022)**2-((base[i,2]-1.469)/.022)**2)*fade
        points[i,2]+=.0025*math.exp(-((points[i,0]-.126)/.020)**2-((points[i,2]-1.430)/.030)**2)*fade
    points[fixed]=base[fixed]
    obj.data.vertices.foreach_set('co',points.ravel())
    obj.data.update()
    obj.data.calc_loop_triangles()
    faces=[tuple(t.vertices) for t in obj.data.loop_triangles]
    neighbours=[set(t) for t in faces]
    tree=BVHTree.FromPolygons([Vector(p) for p in points],faces,all_triangles=True)
    assert np.all(np.isfinite(points)) and not any(a<b and neighbours[a].isdisjoint(neighbours[b]) for a,b in tree.overlap(tree)),'斜帛塑形产生无效坐标或自交'
    maximum=float(np.linalg.norm(points-base,axis=1).max())
    assert .003<maximum<.04,'斜帛原生衣褶无效或偏离裁片过远'
    metadata={'来源':'Blender原生Cloth，连续前肩后裁片离线塑形','Blender':bpy.app.version_string,
              '基础SHA256':signature,'结果SHA256':hashlib.sha256(points.tobytes()).hexdigest(),
              '固定行':fixed_rows,'行列':[len(grid),COLS],'固定顶点数':int(fixed.sum()),'帧数':60,
              '最大位移米':maximum,'横向放量':[.06,.16],'弯曲刚度':.08,'整理次数':6,'整理系数':.35,
              '胸肩活动余量上限米':.0065,'胸侧额外余量上限米':.004,'肩前上方承托余量上限米':.002,'胸侧薄边上方余量上限米':.0025}
    DATA.parent.mkdir(exist_ok=True)
    np.savez_compressed(DATA,positions=points,metadata=np.array(json.dumps(metadata,ensure_ascii=False)))
    obj.data.vertices.foreach_set('co',base.ravel())
    obj.data.update()
    obj.vertex_groups.remove(obj.vertex_groups['斜帛肩腰固定'])
    bpy.data.objects.remove(collider,do_unlink=True)
    bpy.data.meshes.remove(collision_mesh)
    scene.frame_set(1)


def fit_sash(sash,bridge,body,sculpt=False):
    obj=sash_reference(sash,bridge)
    if sculpt:
        sculpt_sash(obj,body)
    drape_coat(obj,DATA)
    points=np.array([v.co[:] for v in obj.data.vertices]).reshape(-1,COLS,3)
    normals=np.array([v.normal[:] for v in obj.data.vertices]).reshape(-1,COLS,3)
    rows=[sash(1-j/(ROWS-1),i/(COLS-1)*2-1,False)[2] for j in range(ROWS) for i in range(COLS)]
    rows.extend(bridge(j/(SHOULDER_ROWS-1),i/(COLS-1)*2-1)[2] for j in range(1,SHOULDER_ROWS-1) for i in range(COLS))
    rows.extend(sash(j/(ROWS-1),i/(COLS-1)*2-1,True)[2] for j in range(ROWS) for i in range(COLS))
    for name in sorted({name for row in rows for name in row}):
        obj.vertex_groups.new(name=name)
    for vertex,row in zip(obj.data.vertices,rows):
        for name,weight in row.items():
            obj.vertex_groups[name].add([vertex.index],weight,'REPLACE')
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    # 三片先共用连续权重场，再拆片；逐片整理会把两处肩缝拉开。
    for _ in range(24):
        bpy.ops.object.vertex_group_smooth(group_select_mode='ALL',factor=.5,repeat=6,expand=0)
        bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL',limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL',lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    rows=[{obj.vertex_groups[g.group].name:g.weight for g in v.groups} for v in obj.data.vertices]
    mesh=obj.data
    bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.meshes.remove(mesh)

    def sample(row,u):
        column=(u+1)/2*(COLS-1)
        j,i=min(int(row),len(points)-2),min(int(column),COLS-2)
        a,b=row-j,column-i
        weights=((1-a)*(1-b),(1-a)*b,a*(1-b),a*b)
        vertices=((j,i),(j,i+1),(j+1,i),(j+1,i+1))
        p=sum((Vector(points[y,x])*w for (y,x),w in zip(vertices,weights)),Vector())
        n=sum((Vector(normals[y,x])*w for (y,x),w in zip(vertices,weights)),Vector()).normalized()
        row={}
        for (y,x),weight in zip(vertices,weights):
            for name,value in rows[y*COLS+x].items():
                row[name]=row.get(name,0)+value*weight
        return p,n,normalized(row)

    def draped_sash(t,u,back):
        return sample(ROWS+SHOULDER_ROWS-2+(ROWS-1)*t if back else (ROWS-1)*(1-t),u)

    def draped_bridge(t,u):
        return sample(ROWS-1+(SHOULDER_ROWS-1)*t,u)
    return draped_sash,draped_bridge
