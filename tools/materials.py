"""共享材质保留游戏导出需要的基础色与粗糙度。"""
import math

import bpy
import numpy as np


def create_materials():
    palette = {
        'skin': ((.57,.32,.21), .53, 0),
        'lips': ((.29,.075,.065), .55, 0),
        'hair': ((.009,.008,.006), .54, 0),
        'ivory': ((.75,.70,.54), .7, 0),
        'jade_cloth': ((.025,.19,.18), .64, 0),
        'blue_cloth': ((.035,.085,.15), .65, 0),
        'violet': ((.095,.045,.15), .62, 0),
        'saffron': ((.58,.235,.047), .7, 0),
        'gold': ((.61,.36,.12), .3, .78),
        'bronze': ((.23,.13,.055), .44, .65),
        'jade': ((.055,.36,.28), .25, .12),
        'leather': ((.04,.032,.027), .65, 0),
        'sclera': ((.72,.68,.53), .3, 0),
        'iris': ((.035,.018,.009), .24, 0),
        'stone': ((.235,.265,.25), .88, 0),
        'stone_light': ((.40,.43,.38), .85, 0),
        'plaster': ((.65,.61,.48), .83, 0),
        'wood': ((.09,.048,.025), .72, 0),
        'wood_light': ((.22,.12,.055), .7, 0),
        'roof': ((.055,.105,.115), .65, 0),
        'bamboo': ((.11,.205,.052), .68, 0),
        'bamboo_joint': ((.235,.29,.10), .76, 0),
        'leaf': ((.025,.115,.045), .8, 0),
        'leaf_light': ((.10,.24,.045), .8, 0),
        'moss': ((.105,.16,.052), .94, 0),
        'earth': ((.17,.145,.095), .95, 0),
        'water': ((.025,.13,.12), .2, .15),
        'glow': ((1,.48,.12), .3, 0),
    }
    mats = {}
    for key, (color, roughness, metallic) in palette.items():
        mat = bpy.data.materials.new(key)
        mat.use_nodes = True
        mat.diffuse_color = (*color, 1)
        shader = mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = (*color, 1)
        shader.inputs['Roughness'].default_value = roughness
        shader.inputs['Metallic'].default_value = metallic
        if key=='hair':
            shader.inputs['Specular IOR Level'].default_value=.3
        if key in ['skin','hair','ivory','jade_cloth','blue_cloth','violet','saffron','stone','stone_light','wood','wood_light','plaster','bamboo','leaf','moss','earth']:
            y,x=np.mgrid[0:256,0:256]/256
            rng=np.random.default_rng(list(palette).index(key))
            grain=rng.normal(0,.025,(256,256))
            if key in ['ivory','jade_cloth','blue_cloth','violet','saffron']:
                grain+=.035*np.sin(x*math.tau*48)*np.sin(y*math.tau*48)
            if key in ['wood','wood_light','bamboo']:
                grain+=.09*np.sin(x*math.tau*16+.9*np.sin(y*math.tau*2))
            if key=='hair':
                grain+=.18*np.sin(x*math.tau*73+.5*np.sin(y*math.tau*3))
            if key in ['stone','stone_light','plaster','moss','earth']:
                grain+=.06*np.sin(x*math.tau*7+np.sin(y*math.tau*9))
            pixels=np.ones((256,256,4),dtype=np.float32)
            # 图像颜色使用显示色域，避免线性色直接存入贴图后变暗。
            pixels[:,:,:3]=np.clip(np.array(color)[None,None,:]**(1/2.2)*(1+grain[:,:,None]),0,1)
            image=bpy.data.images.new('共享纹理_'+key,width=256,height=256,alpha=False)
            image.pixels.foreach_set(pixels.ravel())
            image.pack()
            node=mat.node_tree.nodes.new('ShaderNodeTexImage')
            node.image=image
            mat.node_tree.links.new(node.outputs['Color'],shader.inputs['Base Color'])
        if key in ['skin', 'ivory', 'jade_cloth', 'blue_cloth', 'violet', 'saffron']:
            shader.inputs['Subsurface Weight'].default_value = .04 if key == 'skin' else 0
            shader.inputs['Sheen Weight'].default_value = .18 if key != 'skin' else 0
        if key in ['stone', 'stone_light', 'wood', 'wood_light', 'ivory', 'jade_cloth', 'blue_cloth', 'violet', 'saffron']:
            noise = mat.node_tree.nodes.new('ShaderNodeTexNoise')
            noise.inputs['Scale'].default_value = 120 if 'cloth' in key or key in ['ivory','violet','saffron'] else 8
            bump = mat.node_tree.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value = .14
            bump.inputs['Distance'].default_value = .0006 if key in ['ivory','jade_cloth','blue_cloth','violet','saffron'] else .014
            mat.node_tree.links.new(noise.outputs['Fac'], bump.inputs['Height'])
            mat.node_tree.links.new(bump.outputs['Normal'], shader.inputs['Normal'])
        if key == 'glow':
            shader.inputs['Emission Color'].default_value = (*color,1)
            shader.inputs['Emission Strength'].default_value = 2
        mats[key] = mat
    return mats
