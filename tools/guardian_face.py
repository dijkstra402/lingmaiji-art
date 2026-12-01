"""在连续拓扑上塑造神将骨相，沿用面部骨骼制作剑眉、短须与肤质。"""
import math

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from eye_surface import eye_sampler
from geometry import Surface,stroke
from guardian_beard import make_beard
from guardian_eyelids import calibrate_lids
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
    bpy.context.view_layer.update()
    eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
    calibrate_lids(body,eyes,rig)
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
                brows.vertex(p+n*.0004,project_lash(p),(.015+.97*t,.04+.92*k/4))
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
                rows.append(project_lash(p))
            stroke(fibers,points,.000085,lambda k:rows[k],4)
    brows.build('剑修眉形_底色',c,material,rig)
    obj=fibers.build('剑修眉形_细丝',c,material,rig)
    opaque_fibers(obj)
    sample=eye_sampler(eyes,bpy.context.evaluated_depsgraph_get())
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
    make_beard(c,rig,material,skin,project_lash)
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(reference)
    bake_skin(body,bpy.context.scene)
    print('神将眉骨、颧弓、下颌、剑眉、短须与肤质制作完成。',flush=True)
    return skin


def opaque_fibers(obj):
    for loop in obj.data.uv_layers.active.data:
        u,v=loop.uv
        loop.uv=((.5+2*u)/512,(.5+2*v)/128)


def bake_skin(body,scene):
    import numpy as np
    from guardian_skin_detail import relief,tint_exposed_skin

    tint_exposed_skin(body)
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
    # 在局部正面投影中绘制皮纹，再由原生切线烘焙转换至原 UV。
    grid=(np.arange(512,dtype=np.float32)+.5)/512
    height=relief((grid[None,:]-.5)*.18,1.59+grid[:,None]*.18)
    rgba=np.ones((512,512,4),dtype=np.float32)
    rgba[:,:,:3]=height[:,:,None]
    relief_image=bpy.data.images.new('神将_烘焙用肤纹高度',512,512,float_buffer=True)
    relief_image.colorspace_settings.name='Non-Color'
    relief_image.pixels.foreach_set(rgba.ravel())
    mapping=nodes.new('ShaderNodeMapping')
    mapping.inputs['Location'].default_value=(.5,-1.59/.18,0)
    mapping.inputs['Rotation'].default_value=(-math.pi/2,0,0)
    mapping.inputs['Scale'].default_value=(1/.18,1,1/.18)
    links.new(position.outputs['Vector'],mapping.inputs['Vector'])
    engraving=nodes.new('ShaderNodeTexImage')
    engraving.image=relief_image
    engraving.extension='EXTEND'
    links.new(mapping.outputs['Vector'],engraving.inputs['Vector'])
    xyz=nodes.new('ShaderNodeSeparateXYZ')
    links.new(position.outputs['Vector'],xyz.inputs[0])
    front=nodes.new('ShaderNodeMapRange')
    front.interpolation_type='SMOOTHERSTEP'
    front.inputs['From Min'].default_value=-.130
    front.inputs['From Max'].default_value=-.102
    front.inputs['To Min'].default_value=1
    front.inputs['To Max'].default_value=0
    links.new(xyz.outputs['Y'],front.inputs['Value'])
    fold=nodes.new('ShaderNodeBump')
    fold.inputs['Distance'].default_value=.001
    links.new(front.outputs['Result'],fold.inputs['Strength'])
    links.new(engraving.outputs['Color'],fold.inputs['Height'])
    links.new(bump.outputs['Normal'],fold.inputs['Normal'])
    links.new(fold.outputs['Normal'],shader.inputs['Normal'])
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
    for node in [position,noise,bump,mapping,engraving,xyz,front,fold]:
        nodes.remove(node)
    bpy.data.images.remove(relief_image)
    body.data.attributes.remove(body.data.attributes['神将肤质静态坐标'])
    normal=nodes.new('ShaderNodeNormalMap')
    normal.inputs['Strength'].default_value=1
    links.new(target.outputs['Color'],normal.inputs['Color'])
    links.new(normal.outputs['Normal'],shader.inputs['Normal'])
    body['肤质']='额部浅褶、眉间纵纹和鼻翼至口角的折面与微肌理共用二千像素切线法线'
