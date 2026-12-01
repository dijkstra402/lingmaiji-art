"""在连续拓扑上塑造神将骨相，沿用面部骨骼制作剑眉、短须与肤质。"""
import math

import bpy
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree

from emei_head import face_units
from eye_surface import eye_sampler
from geometry import Surface,stroke
from human_topology import surface_projector


def refine_face(c,rig):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    eye=rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)
    for vertex in body.data.vertices:
        p=vertex.co
        if p.z<1.58:
            continue
        front=math.exp(-((p.y+.13)/.075)**4)
        orbital=max(0,min(1,(math.sqrt(((abs(p.x)-.033)/.022)**2+((p.z-eye.z)/.014)**2)-1)/.8))
        orbital=orbital*orbital*(3-2*orbital)
        mouth=max(0,min(1,(max(abs(p.x)/.042,abs(p.z-1.620)/.032)-1)/.4))
        mouth=mouth*mouth*(3-2*mouth)
        fade=max(0,min(1,(p.z-1.58)/.030))
        strength=front*orbital*mouth*fade*fade*(3-2*fade)
        jaw=math.exp(-((p.z-1.600)/.035)**2)*min(1,abs(p.x)/.035)
        p.x*=1+.12*jaw*strength
        p.y+=.0025*math.exp(-((abs(p.x)-.052)/.025)**2-((p.z-eye.z+.055)/.026)**2)*strength
        p.y-=.0016*math.exp(-((abs(p.x)-.055)/.028)**2-((p.z-eye.z+.025)/.018)**2)*strength
        p.y-=.003*math.exp(-((abs(p.x)-.033)/.041)**4-((p.z-eye.z-.030)/.012)**2)*strength
        p.y-=.0015*math.exp(-(p.x/.013)**2-((p.z-eye.z+.025)/.035)**2)*strength
    body.data.update()
    for polygon in body.data.polygons:
        for index in polygon.loop_indices:
            p=body.data.vertices[body.data.loops[index].vertex_index].co
            lip=max(math.exp(-(p.x/.028)**6-((p.z-1.624)/.005)**2),math.exp(-(p.x/.028)**6-((p.z-1.613)/.005)**2)) if p.y<-.11 else 0
            loop=body.data.color_attributes['面部艺术色'].data[index]
            color=Vector(loop.color[:3]).lerp(Vector((.54,.30,.21)),lip*.45)
            loop.color=(color.x*.90,color.y*.88,color.z*.85,1)
    body['头脸造型']='眉骨、颧弓与下颌分区塑形，保留眼睑和口唇边界'
    body.data.calc_loop_triangles()
    weights=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in body.data.vertices]
    project,_=surface_projector(body,weights,[tuple(t.vertices) for t in body.data.loop_triangles])
    mask=next(m for m in body.modifiers if m.type=='MASK')
    mask.show_viewport=False
    bpy.context.view_layer.update()
    evaluated=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get())
    mesh.calc_loop_triangles()
    skin=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    reference=bpy.data.meshes.new('神将睫缘细分权重参照')
    reference.from_pydata([v.co[:] for v in mesh.vertices],[],[tuple(t.vertices) for t in mesh.loop_triangles])
    donor=bpy.data.objects.new('神将睫缘细分权重参照',reference)
    rows=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in mesh.vertices]
    project_lash,_=surface_projector(donor,rows,[tuple(t.vertices) for t in mesh.loop_triangles])
    evaluated.to_mesh_clear()
    mask.show_viewport=True
    for obj in list(c.objects):
        if obj.name.startswith(('剑修眉形_','剑修眼睑_')):
            bpy.data.objects.remove(obj,do_unlink=True)
    material=bpy.data.materials['eyebrow']
    brows=Surface()
    fibers=Surface()
    for side,sign in [('L',1),('R',-1)]:
        base=len(brows.vertices)
        for j in range(41):
            t=j/40
            x=sign*(.012+.060*t)
            z=eye.z+.021+.008*t+.003*math.sin(t*math.pi)
            width=.0001+(.001+.007*math.sin(math.pi*(.08+.84*t))**.65)*(1-t)**.45
            for k in range(5):
                p,n,_,_=skin.ray_cast(Vector((x,-.35,z+(k/4-.5)*width)),Vector((0,1,0)),.6)
                brows.vertex(p+n*.0004,project(p),(.015+.97*t,.04+.92*k/4))
        brows.faces.extend((base+j*5+k,base+(j+1)*5+k,base+(j+1)*5+k+1,base+j*5+k+1) if sign==1 else
                           (base+j*5+k,base+j*5+k+1,base+(j+1)*5+k+1,base+(j+1)*5+k) for j in range(40) for k in range(4))
        for j in range(128):
            t=j/127
            x=sign*(.013+.058*t)
            z=eye.z+.0208+.008*t+.003*math.sin(t*math.pi)+.001*math.sin(j*2.4)
            points=[]
            rows=[]
            for k in range(4):
                u=k/3
                p,n,_,_=skin.ray_cast(Vector((x+sign*.0015*u,-.35,z+.0019*u)),Vector((0,1,0)),.6)
                points.append(p+n*(.00045+.0002*math.sin(u*math.pi)))
                rows.append(project(p))
            stroke(fibers,points,.000085,lambda k:rows[k],4)
    brows.build('剑修眉形_底色',c,material,rig)
    obj=fibers.build('剑修眉形_细丝',c,material,rig)
    opaque_fibers(obj)
    sample=eye_sampler(next(o for o in c.objects if o.name.startswith('双眼_')),bpy.context.evaluated_depsgraph_get())
    lashes=Surface()
    for side,sign in [('L',1),('R',-1)]:
        center=rig.data.bones['eye.'+side].head_local
        points=[]
        rows=[]
        for j in range(33):
            previous=None
            for k in range(97):
                origin=Vector((center.x-.018+.036*j/32,-.35,center.z+.016-.034*k/96))
                p,n,_,_=skin.ray_cast(origin,Vector((0,1,0)),.6)
                globe=sample(origin)
                if globe is not None and globe.y<p.y-.0001:
                    p,n=previous
                    if (p.x-center.x)*sign>=-.003:
                        p,n,_,_=skin.ray_cast(Vector((p.x,-.35,p.z+.0007)),Vector((0,1,0)),.6)
                        points.append(p+n*.0003)
                        rows.append(project_lash(p))
                    break
                previous=(p,n)
        stroke(lashes,points,.000075,lambda j:rows[j],6)
        for j in range(2,len(points)-2,2):
            p=points[j]
            stroke(lashes,[p,p+Vector((sign*.0003,-.0008,.0001)),p+Vector((sign*.00045,-.0014,.0002))],.00004,lambda k:rows[j],4)
    opaque_fibers(lashes.build('剑修眼睑_睫缘细丝',c,material,rig))
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(reference)
    make_beard(c,rig,material,skin,project)
    bake_skin(body,bpy.context.scene)
    print('神将眉骨、颧弓、下颌、剑眉、短须与肤质制作完成。',flush=True)
    return skin


def make_beard(c,rig,material,skin,project):
    cards=Surface()
    fibers=Surface()
    for sign in [-1,1]:
        base=len(cards.vertices)
        for j in range(41):
            t=j/40
            x=sign*(.0035+.031*t)
            z=1.639-.0055*t**1.4
            width=.0102*math.sin(math.pi*(.12+.86*t))**.4+.0002
            for k in range(7):
                u=k/6
                p,n,_,_=skin.ray_cast(Vector((x,-.35,z-u*width)),Vector((0,1,0)),.6)
                cards.vertex(p+n*.00065,project(p),(.04+.90*t,.08+.91*u))
        cards.faces.extend((base+j*7+k,base+j*7+k+1,base+(j+1)*7+k+1,base+(j+1)*7+k) if sign==1 else
                           (base+j*7+k,base+(j+1)*7+k,base+(j+1)*7+k+1,base+j*7+k+1) for j in range(40) for k in range(6))
        for j in range(100):
            t=(j+.5)/100
            x=sign*(.004+.030*t)
            z=1.6385-.0055*t**1.4+.0003*math.sin(j*2.3)
            points=[]
            rows=[]
            for k in range(5):
                u=k/4
                p,n,_,_=skin.ray_cast(Vector((x+sign*.0015*u,-.35,z-(.004+.001*math.sin(j*1.8))*u)),Vector((0,1,0)),.6)
                points.append(p+n*(.00075+.00035*math.sin(u*math.pi)))
                rows.append(project(p))
            stroke(fibers,points,.000045,lambda k:rows[k],4)
    base=len(cards.vertices)
    for j in range(49):
        t=j/48
        x=(2*t-1)*.029
        top=1.605+.002*abs(2*t-1)
        width=.014*math.sin(math.pi*(.005+.99*t))**.6+.00015
        for k in range(9):
            u=k/8
            p,n,_,_=skin.ray_cast(Vector((x,-.35,top-u*width)),Vector((0,1,0)),.6)
            cards.vertex(p+n*.00065,project(p),(.04+.90*t,.08+.91*u))
    cards.faces.extend((base+j*9+k,base+j*9+k+1,base+(j+1)*9+k+1,base+(j+1)*9+k) for j in range(48) for k in range(8))
    for j in range(150):
        t=(j+.5)/150
        x=(2*t-1)*.028
        top=1.6045+.002*abs(2*t-1)
        length=.013*math.sin(math.pi*t)**.6
        points=[]
        rows=[]
        for k in range(7):
            u=k/6
            p,n,_,_=skin.ray_cast(Vector((x+.0006*math.sin(j*1.7)*u,-.35,top-length*u)),Vector((0,1,0)),.6)
            points.append(p+n*(.00075+.0004*math.sin(u*math.pi)))
            rows.append(project(p))
        stroke(fibers,points,.000045,lambda k:rows[k],4)
    obj=cards.build('神将须_毛簇卡片',c,material,rig)
    obj['毛簇数量']=3
    obj['部位']='连续髭须与颏须'
    obj=fibers.build('神将须_近景细丝',c,material,rig)
    opaque_fibers(obj)


def opaque_fibers(obj):
    for loop in obj.data.uv_layers.active.data:
        u,v=loop.uv
        loop.uv=((.5+2*u)/512,(.5+2*v)/128)


def bake_blink(rig,scene):
    units=face_units()
    action=bpy.data.actions[rig.name+'_眨眼']
    rig.animation_data_create()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    for frame in range(1,26):
        scene.frame_set(frame)
        strength=max(0,1-abs(frame-13)/4)
        for side,label in [('L','Left'),('R','Right')]:
            for unit,name,factor in [('UpperLidClosed','orbicularis03.',1),('LowerLidUp','orbicularis04.',.35)]:
                bone=rig.pose.bones[name+side]
                rest=bone.bone.matrix_local.to_quaternion()
                bone.rotation_quaternion=rest.inverted()@Quaternion().slerp(units[label+unit][bone.name],strength*factor)@rest
                bone.location=bone.bone.matrix_local.to_3x3().inverted()@Vector((0,.007*strength,0)) if name=='orbicularis03.' else (0,0,0)
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    scene.frame_set(1)


def bake_skin(body,scene):
    material=body.data.materials[0]
    material.name='镇脉_风霜肤色'
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    shader=nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.58
    coordinates=body.data.attributes.new('神将肤质静态坐标','FLOAT_VECTOR','POINT')
    coordinates.data.foreach_set('vector',[axis for v in body.data.vertices for axis in v.co])
    position=nodes.new('ShaderNodeAttribute')
    position.attribute_name=coordinates.name
    noise=nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=2200
    noise.inputs['Detail'].default_value=2
    noise.inputs['Roughness'].default_value=.55
    links.new(position.outputs['Vector'],noise.inputs['Vector'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.32
    bump.inputs['Distance'].default_value=.00006
    links.new(noise.outputs['Fac'],bump.inputs['Height'])
    links.new(bump.outputs['Normal'],shader.inputs['Normal'])
    image=bpy.data.images.new('神将_肌理切线法线',2048,2048,alpha=False)
    image.colorspace_settings.name='Non-Color'
    target=nodes.new('ShaderNodeTexImage')
    target.image=image
    nodes.active=target
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active=body
    mask=next(m for m in body.modifiers if m.type=='MASK')
    mask.show_viewport=False
    scene.render.engine='CYCLES'
    scene.cycles.samples=16
    scene.render.bake.margin=8
    scene.render.bake.normal_space='TANGENT'
    bpy.ops.object.bake(type='NORMAL')
    image.pack()
    mask.show_viewport=True
    for node in [position,noise,bump]:
        nodes.remove(node)
    body.data.attributes.remove(body.data.attributes['神将肤质静态坐标'])
    normal=nodes.new('ShaderNodeNormalMap')
    normal.inputs['Strength'].default_value=1
    links.new(target.outputs['Color'],normal.inputs['Color'])
    links.new(normal.outputs['Normal'],shader.inputs['Normal'])
    body['肤质']='原生静态空间微肌理烘焙至二千像素切线法线，源与游戏共用'
