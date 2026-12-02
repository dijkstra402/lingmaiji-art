"""把额鼻、眼周、脸颊和唇部的粗糙度烘到同一张原始皮肤UV。"""
import bpy
import numpy as np
from zhurong_hands import hand_roughness


def refine_skin_response(body,rig,scene):
    mesh=body.data
    x,y,z=np.asarray([v.co[:] for v in mesh.vertices]).T
    front=np.clip((-.09-y)/.035,0,1)
    front=front*front*(3-2*front)
    forehead=np.exp(-(x/.047)**4-((z-1.743)/.020)**4)
    nose=np.exp(-(x/.018)**4-((z-1.673)/.034)**4)
    eyes=np.exp(-((abs(x)-.033)/.025)**4-((z-1.700)/.018)**4)
    lips=np.exp(-(x/.030)**6-((z-1.620)/.010)**4)
    values=.65-front*(.11*forehead+.17*nose+.055*eyes+.24*lips)
    attribute=mesh.attributes.new('祝融皮肤分区粗糙度','FLOAT','CORNER')
    attribute.data.foreach_set('value',hand_roughness(body,rig,values).astype(np.float32))
    material=mesh.materials[0]
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    shader=nodes.get('Principled BSDF')
    original=nodes.get('Material Output').inputs['Surface'].links[0].from_socket
    region=nodes.new('ShaderNodeAttribute')
    region.attribute_name=attribute.name
    noise=nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=1600
    noise.inputs['Detail'].default_value=2
    noise.inputs['Roughness'].default_value=.55
    coordinate=nodes.new('ShaderNodeNewGeometry')
    links.new(coordinate.outputs['Position'],noise.inputs['Vector'])
    micro=nodes.new('ShaderNodeMath')
    micro.operation='MULTIPLY_ADD'
    micro.inputs[1].default_value=.050
    micro.inputs[2].default_value=-.025
    links.new(noise.outputs['Fac'],micro.inputs[0])
    response=nodes.new('ShaderNodeMath')
    response.operation='ADD'
    links.new(region.outputs['Fac'],response.inputs[0])
    links.new(micro.outputs[0],response.inputs[1])
    emission=nodes.new('ShaderNodeEmission')
    links.new(response.outputs[0],emission.inputs['Color'])
    links.new(emission.outputs[0],nodes.get('Material Output').inputs['Surface'])
    image=bpy.data.images.new('祝融_分区皮脂粗糙度',1024,1024,alpha=False)
    image.colorspace_settings.name='Non-Color'
    texture=nodes.new('ShaderNodeTexImage')
    texture.image=image
    nodes.active=texture
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active=body
    scene.render.engine='CYCLES'
    scene.cycles.samples=8
    scene.render.bake.margin=8
    bpy.ops.object.bake(type='EMIT')
    image.pack()
    links.new(original,nodes.get('Material Output').inputs['Surface'])
    links.new(texture.outputs['Color'],shader.inputs['Roughness'])
    shader.inputs['Roughness'].default_value=1
    shader.inputs['Specular IOR Level'].default_value=.32
    for node in [region,noise,coordinate,micro,response,emission]:
        nodes.remove(node)
    mesh.attributes.remove(attribute)
    body['皮肤反射']='额鼻细腻皮脂、眼周轻柔过渡、脸颊哑光、唇部微润，共用一张1024像素粗糙度'
