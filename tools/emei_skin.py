"""为连续人体匹配官方皮肤 UV，保留局部艺术色与可编辑曲面。"""
import hashlib
import json
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]


def load_skin(source=ROOT/'vendor/makehuman'):
    record=json.loads((source/'皮肤来源.json').read_text())
    path=source/record['文件']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=record['SHA256']:
        raise ValueError('皮肤源数据校验不一致：'+path.name)
    return bpy.data.images.load(str(path),check_existing=True)


def refine_skin(c):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    material=body.data.materials[0]
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    shader=nodes.get('Principled BSDF')
    color=shader.inputs['Base Color'].links[0].from_node
    ratio=nodes.new('ShaderNodeVectorMath')
    ratio.operation='DIVIDE'
    ratio.inputs[1].default_value=(.57,.32,.21)
    links.new(color.outputs['Color'],ratio.inputs[0])
    texture=nodes.new('ShaderNodeTexImage')
    texture.image=load_skin()
    texture.image.name='剑修_CC0青年皮肤'
    texture.image.pack()
    texture.image.filepath='//../vendor/makehuman/young_lightskinned_male_diffuse3.png'
    tint=nodes.new('ShaderNodeVectorMath')
    tint.operation='MULTIPLY'
    links.new(ratio.outputs['Vector'],tint.inputs[0])
    links.new(texture.outputs['Color'],tint.inputs[1])
    links.new(tint.outputs['Vector'],shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value=.55
    modifier=body.modifiers.new('近景皮肤曲面','SUBSURF')
    modifier.levels=1
    modifier.render_levels=1
    bpy.context.view_layer.objects.active=body
    while body.modifiers.find(modifier.name)>0:
        bpy.ops.object.modifier_move_up(modifier=modifier.name)
    body['皮肤底色']='匹配原始 UV 的 CC0 青年皮肤，保留唇色与连续甲床绘色'
