"""共享一张轻量眉丝裁切图，保留实际眉毛和睫毛细丝。"""
import bpy
import numpy as np


def refine_brows(c,material):
    y,x=np.mgrid[0:128,0:512]
    x=x/511
    y=y/127
    alpha=np.zeros((128,512),dtype=np.float32)
    rng=np.random.default_rng(61)
    for index in range(360):
        root=rng.uniform(.005,.96)
        bottom=rng.uniform(.03,.36)
        top=rng.uniform(.62,1.06)
        t=np.clip((y-bottom)/(top-bottom),0,1)
        across=root+(.012+.060*root)*t+.006*np.sin(t*np.pi)
        width=rng.uniform(.0014,.0028)*(1-t)+.00045
        strand=np.exp(-((x-across)/width)**2)*np.clip((1-t)*12,0,1)
        strand[(y<bottom)|(y>top)]=0
        alpha=np.maximum(alpha,strand)
    pixels=np.ones((128,512,4),dtype=np.float32)
    pixels[:,:,:3]=np.array([.012,.009,.007])**(1/2.2)
    pixels[:,:,3]=alpha
    pixels[:4,:4,3]=1
    image=bpy.data.images.new('剑修_眉丝底色与裁切',512,128,alpha=True)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    nodes=material.node_tree.nodes
    shader=nodes.get('Principled BSDF')
    texture=nodes.new('ShaderNodeTexImage')
    texture.image=image
    cutoff=nodes.new('ShaderNodeMath')
    cutoff.operation='GREATER_THAN'
    cutoff.inputs[1].default_value=.5
    links=material.node_tree.links
    links.new(texture.outputs['Color'],shader.inputs['Base Color'])
    links.new(texture.outputs['Alpha'],cutoff.inputs[0])
    links.new(cutoff.outputs[0],shader.inputs['Alpha'])
    material['透明方式']='MASK'
    shader.inputs['Roughness'].default_value=.72
    shader.inputs['Specular IOR Level'].default_value=.22
    for obj in c.objects:
        if obj.name=='剑修眉形_底色':
            for data in obj.data.uv_layers.active.data:
                u,t=data.uv
                data.uv=(.015+.97*t,.04+.92*u)
            continue
        if obj.name.startswith(('剑修眉形_细丝','剑修眼睑_睫缘细丝')):
            for data in obj.data.uv_layers.active.data:
                u,v=data.uv
                data.uv=((.5+2*u)/512,(.5+2*v)/128)
