"""制作带断面与风化层的山石，并离线烘焙游戏材质。"""
import math
import random

import bmesh
import bpy
from bpy_extras.mesh_utils import mesh_linked_uv_islands
from mathutils import Vector,noise


ROCK_ASSETS=['SM_RockLarge','SM_RockMedium','SM_RockSmall','SM_Cliff','SM_Bank','SM_Cave']


def color_ramp(nodes,name,values):
    node=nodes.new('ShaderNodeValToRGB')
    node.name=name
    node.color_ramp.interpolation='EASE'
    for element,(position,color) in zip(node.color_ramp.elements,values):
        element.position=position
        element.color=(*color,1)
    return node


def make_rock_material(mats):
    material=bpy.data.materials.new('青云山石_离线塑形材质')
    material.use_nodes=True
    material.use_fake_user=True
    nodes,links=material.node_tree.nodes,material.node_tree.links
    shader=nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.88
    shader.inputs['Specular IOR Level'].default_value=.25
    geometry=nodes.new('ShaderNodeNewGeometry')
    broad=nodes.new('ShaderNodeTexNoise')
    broad.inputs['Scale'].default_value=4.5
    broad.inputs['Detail'].default_value=3
    broad.inputs['Roughness'].default_value=.7
    links.new(geometry.outputs['Position'],broad.inputs['Vector'])
    mineral=color_ramp(nodes,'青灰矿物色差',[(.22,(.105,.123,.122)),(.78,(.29,.315,.30))])
    links.new(broad.outputs['Fac'],mineral.inputs[0])
    detail=nodes.new('ShaderNodeTexNoise')
    detail.inputs['Scale'].default_value=170
    detail.inputs['Detail'].default_value=2.5
    detail.inputs['Roughness'].default_value=.68
    links.new(geometry.outputs['Position'],detail.inputs['Vector'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.32
    bump.inputs['Distance'].default_value=.004
    links.new(detail.outputs['Fac'],bump.inputs['Height'])
    links.new(bump.outputs['Normal'],shader.inputs['Normal'])
    upward=nodes.new('ShaderNodeSeparateXYZ')
    links.new(geometry.outputs['Normal'],upward.inputs[0])
    slope=nodes.new('ShaderNodeMapRange')
    slope.interpolation_type='SMOOTHERSTEP'
    slope.inputs['From Min'].default_value=.28
    slope.inputs['From Max'].default_value=.82
    links.new(upward.outputs['Z'],slope.inputs['Value'])
    patch=nodes.new('ShaderNodeTexNoise')
    patch.inputs['Scale'].default_value=3.3
    patch.inputs['Detail'].default_value=3.2
    patch.inputs['Roughness'].default_value=.7
    links.new(geometry.outputs['Position'],patch.inputs['Vector'])
    coverage=nodes.new('ShaderNodeMapRange')
    coverage.interpolation_type='SMOOTHERSTEP'
    coverage.inputs['From Min'].default_value=.38
    coverage.inputs['From Max'].default_value=.63
    links.new(patch.outputs['Fac'],coverage.inputs['Value'])
    mask=nodes.new('ShaderNodeMath')
    mask.operation='MULTIPLY'
    links.new(slope.outputs['Result'],mask.inputs[0])
    links.new(coverage.outputs['Result'],mask.inputs[1])
    moss=color_ramp(nodes,'青苔明暗',[(.22,(.036,.065,.021)),(.78,(.12,.16,.048))])
    links.new(detail.outputs['Fac'],moss.inputs[0])
    blend=nodes.new('ShaderNodeMixRGB')
    links.new(mask.outputs[0],blend.inputs[0])
    links.new(mineral.outputs['Color'],blend.inputs[1])
    links.new(moss.outputs['Color'],blend.inputs[2])
    links.new(blend.outputs[0],shader.inputs['Base Color'])
    mats['mountain_rock_source']=material


def stone(name,c,mats,size=(1.4,1.0,1.1),center=(0,0,0),seed=1,rotation=(0,0,0)):
    rng=random.Random(seed)
    shift=Vector(tuple(rng.uniform(-20,20) for _ in range(3)))
    cuts=[(Vector((math.cos(a),math.sin(a),.4)),d) for a,d in [(rng.uniform(0,math.tau),.95),(rng.uniform(0,math.tau),1.02)]]
    mesh=bmesh.new()
    bmesh.ops.create_icosphere(mesh,subdivisions=2,radius=1)
    points=[]
    for v in mesh.verts:
        p=v.co/(sum(abs(value)**2.7 for value in v.co)**(1/2.7))
        p*=1+.2*noise.noise(p*1.5+shift)
        p.x+=.12*p.y
        p.z=max(-.92,min(.72+.16*p.x-.05*p.y,p.z))
        for normal,distance in cuts:
            if normal.dot(p)>distance:
                p*=distance/normal.dot(p)
        points.append(p)
    mesh.free()
    mesh=bmesh.new()
    for p in points:
        mesh.verts.new(p)
    bmesh.ops.convex_hull(mesh,input=list(mesh.verts),use_existing_faces=False)
    bmesh.ops.delete(mesh,geom=[v for v in mesh.verts if not v.link_faces],context='VERTS')
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    data=bpy.data.meshes.new(name)
    mesh.to_mesh(data)
    mesh.free()
    obj=bpy.data.objects.new(name,data)
    c.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bevel=obj.modifiers.new('断面风化圆角','BEVEL')
    bevel.width,bevel.segments=.055,3
    bevel.angle_limit=.25
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    obj.data.remesh_voxel_size=.045
    bpy.ops.object.voxel_remesh()
    smooth=obj.modifiers.new('风化面整理','SMOOTH')
    smooth.factor,smooth.iterations=.6,3
    bpy.ops.object.modifier_apply(modifier=smooth.name)
    for v in obj.data.vertices:
        p=v.co.copy()
        layer=p.z+.18*p.x-.10*p.y+.045*noise.noise(p*3+shift)
        erosion=math.exp(-(math.sin(layer*math.tau*2.6)/.5)**2)
        wall=1-min(1,abs(p.z))**5
        amount=.004*noise.noise(p*16+shift)-.033*erosion*wall*(.5+.5*noise.noise(p*7+shift))
        v.co*=1+amount
    low=[min(v.co[i] for v in obj.data.vertices) for i in range(3)]
    high=[max(v.co[i] for v in obj.data.vertices) for i in range(3)]
    for v in obj.data.vertices:
        for i in range(3):
            v.co[i]=size[i]*((v.co[i]-low[i])/(high[i]-low[i])-(0 if i==2 else .5))
    obj.rotation_euler=rotation
    obj.location=center
    # 倾斜岩体仍以最低点落在基准高度，局部网格保持便于编辑的原点。
    obj.location.z-=min((obj.rotation_euler.to_matrix()@v.co).z for v in obj.data.vertices)
    for face in obj.data.polygons:
        face.use_smooth=True
    obj.data.uv_layers.new(name='UVMap')
    obj.data.materials.append(mats['mountain_rock_source'])
    obj['目标尺寸米']=list(size)
    obj['基准点米']=list(center)
    obj['造型种子']=seed
    obj.data.update()
    return obj


def bake_rocks(entries,mats):
    scene=bpy.context.scene
    previous_samples=scene.cycles.samples
    scene.render.engine='CYCLES'
    scene.cycles.samples=4
    scene.render.bake.use_pass_direct=False
    scene.render.bake.use_pass_indirect=False
    scene.render.bake.use_pass_color=True
    scene.render.bake.margin=8
    scene.render.bake.margin_type='EXTEND'
    scene.render.bake.normal_space='TANGENT'
    for c in [c for c in entries.values() if c.name in ROCK_ASSETS]:
        meshes=[o for o in c.objects if o.type=='MESH']
        resolution=1024 if c.name in ['SM_RockMedium','SM_RockSmall'] else 2048
        bpy.ops.object.select_all(action='DESELECT')
        for obj in meshes:
            obj.select_set(True)
        bpy.context.view_layer.objects.active=meshes[0]
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(45),island_margin=.01,area_weight=.3)
        bpy.ops.object.mode_set(mode='OBJECT')
        for obj in meshes:
            uv=obj.data.uv_layers.active.data
            for island in mesh_linked_uv_islands(obj.data):
                indices={i for face in island for i in obj.data.polygons[face].loop_indices}
                low=Vector(tuple(min(uv[i].uv[axis] for i in indices) for axis in range(2)))
                high=Vector(tuple(max(uv[i].uv[axis] for i in indices) for axis in range(2)))
                if min(high-low)>=8/resolution:
                    continue
                # 孤立小面必须覆盖实际像素，不能只保证数学上没有 UV 重叠。
                factor=(8/resolution)/min(high-low)
                center=(low+high)/2
                for i in indices:
                    uv[i].uv=center+(uv[i].uv-center)*factor
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(rotate=True,margin_method='FRACTION',margin=18/resolution)
        bpy.ops.object.mode_set(mode='OBJECT')
        material=mats['mountain_rock_source'].copy()
        material.name='青云山石_'+c['名称']
        material.use_fake_user=False
        for obj in meshes:
            obj.data.materials[0]=material
        nodes,links=material.node_tree.nodes,material.node_tree.links
        images={}
        for kind,label in [('DIFFUSE','底色'),('NORMAL','切线法线')]:
            image_resolution=1024 if kind=='NORMAL' else resolution
            image=bpy.data.images.new(c.name+'_'+label,image_resolution,image_resolution,alpha=False)
            image.colorspace_settings.name='Non-Color' if kind=='NORMAL' else 'sRGB'
            texture=nodes.new('ShaderNodeTexImage')
            texture.image=image
            nodes.active=texture
            scene.render.bake.margin=8 if image_resolution==resolution else 4
            bpy.ops.object.bake(type=kind)
            image.pack()
            images[kind]=texture
        shader=nodes.get('Principled BSDF')
        for node in list(nodes):
            if node not in [shader,*images.values()] and node.type!='OUTPUT_MATERIAL':
                nodes.remove(node)
        links.new(images['DIFFUSE'].outputs['Color'],shader.inputs['Base Color'])
        normal=nodes.new('ShaderNodeNormalMap')
        links.new(images['NORMAL'].outputs['Color'],normal.inputs['Color'])
        links.new(normal.outputs['Normal'],shader.inputs['Normal'])
        mats['mountain_rock_'+c.name]=material
        c['岩石图集尺寸']=resolution
        print(c['名称']+'的青灰矿物、青苔过渡与微表面已烘焙。',flush=True)
    scene.cycles.samples=previous_samples
