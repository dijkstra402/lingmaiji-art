"""使用原始女性皮肤底图，并按真实骨点烘焙成女面部反射分区。"""
from pathlib import Path

import bpy
import numpy as np

from emei_skin import load_skin


def refine_skin(body,rig,scene):
    material=body.data.materials[0]
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    shader=nodes.get('Principled BSDF')
    photo=load_skin(Path(__file__).resolve().parents[1]/'vendor/makehuman/female')
    photo.name='成女_CC0青年皮肤'
    photo.pack()
    photo.filepath='//../vendor/makehuman/female/young_lightskinned_female_diffuse3.png'
    shader.inputs['Base Color'].links[0].from_node.inputs[1].links[0].from_node.image=photo
    x,y,z=np.asarray([v.co[:] for v in body.data.vertices]).T
    eye=rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)
    mouth=rig.data.bones['oris01'].head_local.lerp(rig.data.bones['oris05'].head_local,.5)
    front=np.clip((-.085-y)/.03,0,1)
    front=front*front*(3-2*front)
    forehead=np.exp(-(x/.044)**4-((z-eye.z-.043)/.019)**4)
    nose=np.exp(-(x/.016)**4-((z-eye.z+.025)/.027)**4)
    eyes=np.exp(-((abs(x)-.031)/.023)**4-((z-eye.z-.002)/.016)**4)
    lips=np.exp(-(x/.026)**6-((z-mouth.z+.006)/.009)**4)
    values=.63-front*(.105*forehead+.165*nose+.06*eyes+.255*lips)
    attribute=body.data.attributes.new('成女肤质分区','FLOAT','CORNER')
    attribute.data.foreach_set('value',values[[loop.vertex_index for loop in body.data.loops]].astype(np.float32))
    region=nodes.new('ShaderNodeAttribute')
    region.attribute_name=attribute.name
    noise=nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=1650
    noise.inputs['Detail'].default_value=2
    coordinate=nodes.new('ShaderNodeNewGeometry')
    links.new(coordinate.outputs['Position'],noise.inputs['Vector'])
    micro=nodes.new('ShaderNodeMath')
    micro.operation='MULTIPLY_ADD'
    micro.inputs[1].default_value=.04
    micro.inputs[2].default_value=-.02
    links.new(noise.outputs['Fac'],micro.inputs[0])
    response=nodes.new('ShaderNodeMath')
    response.operation='ADD'
    links.new(region.outputs['Fac'],response.inputs[0])
    links.new(micro.outputs[0],response.inputs[1])
    emission=nodes.new('ShaderNodeEmission')
    links.new(response.outputs[0],emission.inputs['Color'])
    original=nodes.get('Material Output').inputs['Surface'].links[0].from_socket
    links.new(emission.outputs[0],nodes.get('Material Output').inputs['Surface'])
    image=bpy.data.images.new('成女_面部分区粗糙度',1024,1024,alpha=False)
    image.colorspace_settings.name='Non-Color'
    texture=nodes.new('ShaderNodeTexImage')
    texture.image=image
    nodes.active=texture
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active=body
    masks=[m for m in body.modifiers if m.type=='MASK']
    visibility=[(m.show_viewport,m.show_render) for m in masks]
    for modifier in masks:
        modifier.show_viewport=False
        modifier.show_render=False
    scene.render.engine='CYCLES'
    scene.cycles.samples=8
    scene.render.bake.margin=8
    bpy.ops.object.bake(type='EMIT')
    image.pack()
    links.new(original,nodes.get('Material Output').inputs['Surface'])
    links.new(texture.outputs['Color'],shader.inputs['Roughness'])
    shader.inputs['Roughness'].default_value=1
    shader.inputs['Specular IOR Level'].default_value=.30
    for modifier,visible in zip(masks,visibility):
        modifier.show_viewport,modifier.show_render=visible
    for node in [region,noise,coordinate,micro,response,emission]:
        nodes.remove(node)
    body.data.attributes.remove(attribute)
    body['皮肤底色']='匹配原始UV的CC0青年女性皮肤，继承原有唇色与甲床艺术色'
    body['皮肤反射']='额鼻柔和皮脂、眼周过渡、哑光脸颊与微润唇部，共用1024像素粗糙度'
