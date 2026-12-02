"""制作眼眶与睑颊过渡、赤金虹膜及沿眼球闭合的睑板体积。"""
import math

import bpy
import numpy as np
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

from eye_surface import eye_sampler
from geometry import Surface
from guardian_eyelids import _posed_vertices,_visible_sections
from human_topology import normalized


def refine_orbits(body,eyes,rig):
    graph=bpy.context.evaluated_depsgraph_get()
    skin=BVHTree.FromObject(body,graph)
    sample=eye_sampler(eyes,graph)
    sections={}
    for side in ['L','R']:
        rows=_visible_sections(rig.data.bones['eye.'+side].head_local,skin,sample)
        sections[side]=([x for x,_,_ in rows],[lo.z for _,lo,_ in rows])
    mesh=bpy.data.meshes.new('眼眶外层临时曲面')
    original=np.asarray([v.co[:] for v in body.data.vertices])
    mesh.from_pydata(original,[],[tuple(p.vertices) for p in body.data.polygons])
    surface=bpy.data.objects.new('眼眶外层临时曲面',mesh)
    bpy.context.scene.collection.objects.link(surface)
    group=surface.vertex_groups.new(name='睑颊与外眦过渡')
    for vertex in mesh.vertices:
        p=vertex.co
        if p.y>=-.130 or vertex.normal.y>=-.3:
            continue
        xs,zs=sections['L' if p.x>0 else 'R']
        lower=float(np.interp(p.x,xs,zs))
        weight=1.
        for value in [(p.x-xs[0]+.005)/.007,(xs[-1]+.008-p.x)/.008,
                      (p.z-1.672)/.007,(lower-.0008-p.z)/.005]:
            t=max(0,min(1,value))
            weight*=t*t*(3-2*t)
        outer=xs[-1] if p.x>0 else xs[0]
        corner=float(np.interp(outer,xs,zs))
        field=1-((abs(p.x)-abs(outer)-.003)/.012)**2-((p.z-corner-.006)/.010)**2
        corner_weight=1.
        for value in [(abs(p.x)-abs(outer)+.001)/.005,(p.z-corner-.0015)/.004,field]:
            t=max(0,min(1,value))
            corner_weight*=t*t*(3-2*t)
        weight=max(weight,corner_weight*.8)
        if weight>0:
            group.add([vertex.index],weight,'REPLACE')
    modifier=surface.modifiers.new('睑颊与外眦体积整理','SMOOTH')
    modifier.vertex_group=group.name
    modifier.factor=.60
    modifier.iterations=12
    bpy.context.view_layer.objects.active=surface
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    shift=np.asarray([v.co[:] for v in mesh.vertices])-original
    # 中立与闭眼共享同一静止差量，接触边界和眼窝返折不参与平滑。
    for key in body.data.shape_keys.key_blocks:
        points=np.asarray([v.co[:] for v in key.data])
        key.data.foreach_set('co',(points+shift).astype(np.float32).ravel())
    body.data.vertices.foreach_set('co',(original+shift).astype(np.float32).ravel())
    body.data.update()
    body['眼周静止修形点数']=int(np.count_nonzero(np.linalg.norm(shift,axis=1)>1e-6))
    body['眼周最大静止修形米']=float(np.linalg.norm(shift,axis=1).max())
    body['眼周造型']='下睑沿实际接触边界淡出，柔化睑颊团块与外眦上方尖折，内侧返折保持'
    bpy.data.objects.remove(surface,do_unlink=True)
    bpy.data.meshes.remove(mesh)
    bpy.context.view_layer.objects.active=body
    bpy.context.view_layer.update()


def refine_eyes(c,rig):
    for obj in [o for o in c.objects if o.name.startswith(('连续人体_','剑修眼睑_'))]:
        mesh=obj.data
        points=np.array([v.co[:] for v in mesh.vertices],dtype=np.float32)
        peak=np.array([v.co[:] for v in mesh.shape_keys.key_blocks['合睑贴合'].data],dtype=np.float32)
        for vertex in mesh.vertices:
            side='L' if vertex.co.x>0 else 'R'
            center=Vector(rig['眼睑拟合轴心_'+side])
            offset=vertex.co-center
            if offset.y>-.006 or not 0<offset.z<.025 or abs(offset.x)>.020:
                continue
            weight=sum(g.weight for g in vertex.groups if obj.vertex_groups[g.group].name=='orbicularis03.'+side)
            across=max(0,min(1,(.019-abs(offset.x))/.006))
            angle=.090*weight*across*across*(3-2*across)
            points[vertex.index]=(center+Quaternion((1,0,0),angle)@offset)[:]
        mesh.vertices.foreach_set('co',points.ravel())
        mesh.shape_keys.key_blocks['基形'].data.foreach_set('co',points.ravel())
        mesh.shape_keys.key_blocks['合睑贴合'].data.foreach_set('co',peak.ravel())
        mesh.update()
        obj['上睑造型']='沿原眼球弧面轻收静止上睑，闭合体积另在真实姿态中整理'
    eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
    material=eyes.data.materials[0]
    material.name='祝融_赤金眼球'
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    shader=nodes.get('Principled BSDF')
    for node in list(nodes):
        if node.type not in ['BSDF_PRINCIPLED','OUTPUT_MATERIAL']:
            nodes.remove(node)
    size=1024
    y,x=np.indices((size,size),dtype=np.float32)
    x=(x+.5)/size
    y=(y+.5)/size
    pixels=np.ones((size,size,4),dtype=np.float32)
    pixels[:,:,:3]=(.70,.685,.645)
    height=np.zeros((size,size),dtype=np.float32)
    for index,(cx,cy) in enumerate([(.2915,.2915),(.7065,.7015)]):
        dx,dy=x-cx,y-cy
        radius=np.sqrt(dx*dx+dy*dy)/.101
        angle=np.arctan2(dy,dx)
        rng=np.random.default_rng(6201+index)
        sectors=rng.uniform(-1,1,512)
        noise=sectors[np.floor((angle+math.pi)/math.tau*511).astype(int)]
        streak=(.48*np.sin(angle*157+.7*np.sin(radius*29+angle*7))+
                .28*np.sin(angle*283+radius*11)+.15*np.sin(angle*389-radius*17)+.22*noise)
        collarette=np.exp(-((radius-.43-.025*np.sin(angle*19))/.055)**2)
        warm=np.exp(-((radius-.39)/.21)**2)
        color=np.stack((.34+.12*warm,.205+.035*warm,.052-.016*warm),axis=2)
        color*=1+streak[:,:,None]*(.26+.12*np.sin(radius*7)**2)[:,:,None]
        color*=1-.28*collarette[:,:,None]
        limbus=np.clip((radius-.88)/.12,0,1)
        color=color*(1-limbus[:,:,None])+np.array((.085,.054,.024))*limbus[:,:,None]
        pupil=np.clip((radius-.278)/.028,0,1)
        color=color*pupil[:,:,None]+np.array((.009,.007,.005))*(1-pupil[:,:,None])
        blend=np.clip((1.012-radius)/.022,0,1)
        pixels[:,:,:3]=pixels[:,:,:3]*(1-blend[:,:,None])+color*blend[:,:,None]
        fibers=streak*.000005*np.clip((radius-.29)/.12,0,1)*np.clip((1-radius)/.1,0,1)
        height+=fibers
        vessels=np.zeros_like(radius)
        for branch in range(11):
            root=rng.uniform(-math.pi,math.pi)
            curve=root+.035*np.sin(radius*9+branch)+.022*np.sin(radius*17+branch*.7)
            distance=np.arctan2(np.sin(angle-curve),np.cos(angle-curve))
            width=.0014+.0016*np.clip((radius-1.2)/2,0,1)
            line=np.exp(-(distance/width)**2)*np.clip((radius-1.15)/.6,0,1)*np.clip((3.5-radius)/.8,0,1)
            vessels=np.maximum(vessels,line)
        vessels*=.12
        pixels[:,:,:3]*=1-vessels[:,:,None]*np.array((.15,.62,.68))
        pink=np.exp(-((radius-1.18)/.12)**2)*.05
        pixels[:,:,:3]*=1-pink[:,:,None]*np.array((.10,.46,.52))
    # 原外层角膜独立占据右下小区；保持透空，让眼睑采样继续查询后面的实眼球。
    pixels[(x>.87)&(y<.135),3]=0
    dy,dx=np.gradient(height,1/size)
    normal=np.stack((-dx/.10,-dy/.10,np.ones_like(x)),axis=2)
    normal/=np.linalg.norm(normal,axis=2)[:,:,None]
    normal_pixels=np.ones_like(pixels)
    normal_pixels[:,:,:3]=normal*.5+.5
    for name,data,space in [('祝融_赤金虹膜',pixels,'sRGB'),('祝融_虹膜切线法线',normal_pixels,'Non-Color')]:
        image=bpy.data.images.new(name,size,size,alpha=space=='sRGB')
        image.colorspace_settings.name=space
        image.pixels.foreach_set(data.ravel())
        image.pack()
        texture=nodes.new('ShaderNodeTexImage')
        texture.image=image
        if space=='sRGB':
            links.new(texture.outputs['Color'],shader.inputs['Base Color'])
            links.new(texture.outputs['Alpha'],shader.inputs['Alpha'])
            continue
        mapping=nodes.new('ShaderNodeNormalMap')
        mapping.inputs['Strength'].default_value=.32
        links.new(texture.outputs['Color'],mapping.inputs['Color'])
        links.new(mapping.outputs['Normal'],shader.inputs['Normal'])
    shader.inputs['Roughness'].default_value=.19
    shader.inputs['Specular IOR Level'].default_value=.32
    eyes['虹膜造型']='赤金放射纤维、褐色虹膜缘、瞳孔收边与低对比巩膜血管；无自发光'
    bpy.context.view_layer.update()


def refine_lid_volume(body,rig,scene):
    action=bpy.data.actions[rig.name+'_眨眼']
    rig.animation_data_create().action=action
    rig.animation_data.action_slot=action.slots[0]
    scene.frame_set(13)
    bpy.context.view_layer.update()
    modifiers=[m for m in body.modifiers if m.show_viewport and m.type in ('MASK','SUBSURF')]
    for modifier in modifiers:
        modifier.show_viewport=False
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    posed=_posed_vertices(body,graph)
    key=body.data.shape_keys.key_blocks['合睑贴合']
    original=np.array([v.co[:] for v in key.data],dtype=np.float32)
    mesh=bpy.data.meshes.new('合睑外层临时曲面')
    mesh.from_pydata(posed,[],[tuple(p.vertices) for p in body.data.polygons])
    surface=bpy.data.objects.new('合睑外层临时曲面',mesh)
    scene.collection.objects.link(surface)
    group=surface.vertex_groups.new(name='上睑外层')
    for vertex in mesh.vertices:
        p=vertex.co
        if vertex.normal.y>=-.3 or p.y>=-.135:
            continue
        weight=1.
        for value in [(abs(p.x)-.008)/.008,(.066-abs(p.x))/.012,
                      (p.z-1.696)/.004,(1.734-p.z)/.010]:
            t=max(0,min(1,value))
            weight*=t*t*(3-2*t)
        if weight:
            group.add([vertex.index],weight,'REPLACE')
    # 只整理外层，接触边界与朝向眼窝的返折层保持原位。
    modifier=surface.modifiers.new('上睑外层体积整理','SMOOTH')
    modifier.vertex_group=group.name
    modifier.factor=.65
    modifier.iterations=18
    bpy.context.view_layer.objects.active=surface
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    change=np.asarray([v.co[:] for v in mesh.vertices])-posed
    axes=[]
    for axis in range(3):
        trial=original.copy()
        trial[:,axis]+=.005
        key.data.foreach_set('co',trial.ravel())
        body.data.update()
        bpy.context.view_layer.update()
        axes.append((_posed_vertices(body,graph)-posed)/.005)
    moving=np.flatnonzero(np.linalg.norm(change,axis=1)>1e-9)
    original[moving]+=np.linalg.solve(np.stack(axes,axis=2)[moving],change[moving,:,None])[:,:,0]
    key.data.foreach_set('co',original.ravel())
    body.data.update()
    bpy.context.view_layer.update()
    error=float(np.linalg.norm(_posed_vertices(body,graph)-posed-change,axis=1).max())
    assert error<.00001,'上睑体积逆蒙皮误差过大：'+str(error)
    body['合睑外层修形点数']=len(moving)
    body['合睑外层最大修形米']=float(np.linalg.norm(change,axis=1).max())
    body['合睑体积']='实际闭眼姿态整理外层曲面，接触缝与内层返折保持，随后逆蒙皮回单个合睑键'
    bpy.data.objects.remove(surface,do_unlink=True)
    bpy.data.meshes.remove(mesh)
    for modifier in modifiers:
        modifier.show_viewport=True
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    scene.frame_set(1)
    bpy.context.view_layer.objects.active=body
    bpy.context.view_layer.update()


def lash_surface(paths):
    surface=Surface()
    rng=np.random.default_rng(3218)
    for rows in [paths[1],paths[3]]:
        sign=1 if rows[len(rows)//2][0].x>0 else -1
        for j in range(32):
            t=.12+.82*(j+.5+rng.uniform(-.30,.30))/32
            index=round((t if sign>0 else 1-t)*(len(rows)-1))
            point,normal,row,*_=rows[index]
            tangent=(rows[index+1][0]-rows[index-1][0]).normalized()
            up=normal.cross(tangent).normalized()
            length=rng.uniform(.00085,.00135)*(1-.25*abs(2*t-1))
            radius=rng.uniform(.000022,.000030)
            points=[point+normal*(.000020+length*k/5)+tangent*(sign*.18*length*k/5)+up*(.14*length*(k/5)**2) for k in range(6)]
            rings=[]
            for k,center in enumerate(points):
                direction=(points[min(k+1,5)]-points[max(0,k-1)]).normalized()
                across=direction.cross(Vector((0,0,1))).normalized()
                thickness=radius*(1-.91*(k/5)**1.2)
                rings.append((center,across*thickness,direction.cross(across)*thickness))
            surface.loft(rings,lambda k,a:row,6)
    return surface


def closure_shape(obj,target,rig,graph):
    original=np.array([v.co[:] for v in obj.data.vertices],dtype=np.float32)
    obj.shape_key_add(name='基形',from_mix=False)
    key=obj.shape_key_add(name='合睑贴合',from_mix=False)
    key.value=1.

    def posed():
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        points=np.array([v.co[:] for v in mesh.vertices],dtype=np.float64)
        evaluated.to_mesh_clear()
        return points

    base=posed()
    axes=[]
    for axis in range(3):
        trial=original.copy()
        trial[:,axis]+=.005
        key.data.foreach_set('co',trial.ravel())
        obj.data.update()
        bpy.context.view_layer.update()
        axes.append((posed()-base)/.005)
    change=np.asarray(target.vertices)-base
    corrected=original+np.linalg.solve(np.stack(axes,axis=2),change[:,:,None])[:,:,0]
    key.data.foreach_set('co',corrected.astype(np.float32).ravel())
    driver=key.driver_add('value').driver
    driver.type='SUM'
    control=driver.variables.new()
    control.type='SINGLE_PROP'
    control.targets[0].id=rig
    control.targets[0].data_path='["合睑贴合"]'
    obj.data.update()
    bpy.context.view_layer.update()
    error=float(np.linalg.norm(posed()-np.asarray(target.vertices),axis=1).max())
    obj['合睑曲面拟合最大误差米']=error
    assert error<.00001,'合睑曲面拟合误差过大：'+str((obj.name,error))
    print(obj.name+'合睑曲面拟合最大误差米：'+str(error),flush=True)


def add_waterline(c,rig,donor,project,skin):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
    graph=bpy.context.evaluated_depsgraph_get()
    sample=eye_sampler(eyes,graph)
    paths=[]
    for side in ['L','R']:
        sections=_visible_sections(rig.data.bones['eye.'+side].head_local,skin,sample,columns=129,rows=449)
        # 合睑时眦部略向两侧展开，内缘延入静止睑裂两端的皮肤。
        first,last=sections[0],sections[-1]
        sections=[(first[0]-.0005,first[1]+Vector((-.0005,0,0)),first[2]+Vector((-.0005,0,0))),
                  *sections,(last[0]+.0005,last[1]+Vector((.0005,0,0)),last[2]+Vector((.0005,0,0)))]
        for edge in [1,2]:
            rows=[]
            for x,lo,hi in sections:
                point,normal,index,_=skin.find_nearest(lo if edge==1 else hi)
                triangle=tuple(donor.data.polygons[index].vertices)
                a,b,d=[donor.data.vertices[i].co for i in triangle]
                # 面部三角形很小，先移到局部原点，避免全局坐标放大浮点误差。
                bary=barycentric_transform(point-a,Vector(),b-a,d-a,Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
                rows.append((point+normal*.000025,normal,project(point),triangle,bary))
            paths.append(rows)
    for rows in paths:
        names=sorted({name for row in rows for name in row[2]})
        weights=np.array([[row[2].get(name,0) for name in names] for row in rows])
        for _ in range(4):
            weights[1:-1]=(weights[:-2]+2*weights[1:-1]+weights[2:])/4
        for row,values in zip(rows,weights):
            row[2].clear()
            row[2].update(normalized(dict(zip(names,values))))
    material=bpy.data.materials.new('祝融_睑缘湿润')
    material.use_nodes=True
    shader=material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(.40,.17,.12,1)
    shader.inputs['Roughness'].default_value=.28
    shader.inputs['Specular IOR Level'].default_value=.38
    surface=Surface()
    for rows in paths:
        rings=[]
        for j,(point,normal,_,_,_) in enumerate(rows):
            tangent=(rows[min(j+1,len(rows)-1)][0]-rows[max(0,j-1)][0]).normalized()
            across=tangent.cross(normal).normalized()
            radius=.00032+.00002*(2*j/(len(rows)-1)-1)**2
            rings.append((point,across*radius,tangent.cross(across)*radius))
        surface.loft(rings,lambda j,a:rows[j][2],8)
    obj=surface.build('火祭眼_睑缘湿线',c,material,rig)
    obj['用途']='有实体截面的上下睑内缘，随原眼睑与合睑矫正共同运动'
    for previous in [o for o in c.objects if o.name.startswith('剑修眼睑_')]:
        bpy.data.objects.remove(previous,do_unlink=True)
    lashes=lash_surface(paths).build('剑修眼睑_睫缘细丝',c,bpy.data.materials['eyebrow'],rig)
    for loop in lashes.data.uv_layers.active.data:
        u,v=loop.uv
        loop.uv=((.5+2*u)/512,(.5+2*v)/512)
    lashes['造型']='六十四根渐细上睫毛，根部贴合实际睑缘，内眦留空，错落长度与梢端弧度'
    scene=bpy.context.scene
    action=bpy.data.actions[rig.name+'_眨眼']
    rig.animation_data_create().action=action
    rig.animation_data.action_slot=action.slots[0]
    scene.frame_set(13)
    bpy.context.view_layer.update()
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    closed=[v.co.copy() for v in mesh.vertices]
    normals=[v.normal.copy() for v in mesh.vertices]
    evaluated.to_mesh_clear()
    target=Surface()
    closed_paths=[]
    for rows in paths:
        points=[]
        directions=[]
        for _,_,_,triangle,bary in rows:
            a,b,d=[closed[index] for index in triangle]
            point=a+(b-a)*bary.y+(d-a)*bary.z
            a,b,d=[normals[index] for index in triangle]
            normal=(a+(b-a)*bary.y+(d-a)*bary.z).normalized()
            points.append(point+normal*.000025)
            directions.append(normal)
        closed_paths.append([(point,normal,row[2]) for point,normal,row in zip(points,directions,rows)])
        rings=[]
        for j,point in enumerate(points):
            tangent=(points[min(j+1,len(points)-1)]-points[max(0,j-1)]).normalized()
            across=tangent.cross(directions[j]).normalized()
            radius=.00032+.00002*(2*j/(len(points)-1)-1)**2
            rings.append((point,across*radius,tangent.cross(across)*radius))
        target.loft(rings,lambda j,a:{},8)
    closure_shape(obj,target,rig,graph)
    closure_shape(lashes,lash_surface(closed_paths),rig,graph)
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    scene.frame_set(1)
    obj.data.update()
    bpy.context.view_layer.update()
