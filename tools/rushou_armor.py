"""蓐收的锻金材质、兽面浮雕与双锋兽耳冠。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import interpolate_bezier

from geometry import Surface
from rushou_relief import beast
from zhurong_bracer import forge_copper


def worked_surface(material,roughness):
    shader=material.node_tree.nodes.get('Principled BSDF')
    rng=np.random.default_rng(7319)
    frequency=np.fft.fftfreq(512)[:,None]**2+np.fft.rfftfreq(512)[None,:]**2
    field=np.fft.irfft2(np.fft.rfft2(rng.normal(size=(512,512)))*np.exp(-frequency/.0015),s=(512,512),axes=(0,1))
    field/=field.std()
    brush=np.fft.irfft2(np.fft.rfft2(rng.normal(size=(512,512)))*np.exp(-np.fft.fftfreq(512)[:,None]**2/.00025),s=(512,512),axes=(0,1))
    brush/=brush.std()
    rgba=np.ones((512,512,4),dtype=np.float32)
    rgba[:,:,:3]=np.clip(roughness+.026*field+.006*brush,roughness-.10,roughness+.10)[:,:,None]
    image=bpy.data.images.new(material.name+'_锻磨粗糙度',512,512,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    texture=material.node_tree.nodes.new('ShaderNodeTexImage')
    texture.image=image
    material.node_tree.links.new(texture.outputs['Color'],shader.inputs['Roughness'])


def materials(c):
    mats={}
    for key,old,label,color,roughness,metal in [
        ('metal','镇脉_旧铜甲','蓐收_锻金甲',(.24,.17,.070),.51,.82),
        ('gold','镇脉_鎏金边','蓐收_浅鎏金',(.34,.24,.11),.36,.78),
        ('dark','镇脉_玄漆','蓐收_玄铁深槽',(.018,.023,.028),.54,.64),
        ('leather','镇脉_鞣革','蓐收_深棕鞣革',(.035,.022,.014),.78,0)]:
        mat=bpy.data.materials[old]
        mat.name=label
        shader=mat.node_tree.nodes.get('Principled BSDF')
        if key in ['metal','dark']:
            forge_copper(mat)
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Metallic'].default_value=metal
        if key in ['metal','gold','dark']:
            worked_surface(mat,roughness)
        if shader.inputs['Base Color'].is_linked:
            image=shader.inputs['Base Color'].links[0].from_node.image
            rgba=np.asarray(image.pixels[:],dtype=np.float32).reshape(image.size[1],image.size[0],4)
            grain=rgba[:,:,:3].mean(axis=2)
            grain/=grain.mean()
            rgba[:,:,:3]=np.asarray(color)**(1/2.2)*grain[:,:,None]
            image.name=label+'_底色'
            image.pixels.foreach_set(rgba.ravel())
            image.pack()
        mats[key]=mat
    palette={'玄冥_寒锻银':mats['gold'],'玄冥_玄色鞣革':mats['leather']}
    for obj in c.objects:
        if obj.type!='MESH':
            continue
        for index,mat in enumerate(obj.data.materials):
            if mat.name in palette:
                obj.data.materials[index]=palette[mat.name]
    for old,label,color in [('玄冥_玄青波锦','蓐收_褐金武绢',(.060,.045,.032)),
                            ('玄冥_冰绡领袖','蓐收_玄褐领袖',(.11,.085,.055)),
                            ('玄冥_深海内衫','蓐收_炭褐内衫',(.025,.021,.018))]:
        mat=bpy.data.materials[old]
        mat.name=label
        image=mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
        rgba=np.asarray(image.pixels[:],dtype=np.float32).reshape(image.size[1],image.size[0],4)
        grain=rgba[:,:,:3].mean(axis=2)
        rgba[:,:,:3]=np.asarray(color)*(grain/grain.mean())[:,:,None]
        image.name=label+'_底色'
        image.pixels.foreach_set(rgba.ravel())
        image.pack()
    mat=bpy.data.materials['镇脉_月白绢']
    mat.name='蓐收_革带鞍缝'
    mats['thread']=mat
    glow=bpy.data.materials.new('蓐收_金衡神光')
    glow.use_nodes=True
    shader=glow.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(.55,.30,.075,1)
    shader.inputs['Metallic'].default_value=.55
    shader.inputs['Roughness'].default_value=.36
    shader.inputs['Emission Color'].default_value=(.60,.30,.06,1)
    shader.inputs['Emission Strength'].default_value=1.3
    mats['light']=glow
    return mats


def finish(obj,matrix):
    obj.data.transform(matrix)
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def crown_and_badge(c,rig,mats):
    band=c.objects['蓐收冠_兽耳冠箍']
    band.data.materials[0]=mats['gold']
    ears=Surface()
    for sign in [-1,1]:
        point=band.data.vertices[4*128+(84 if sign<0 else 108)].co.copy()
        path=interpolate_bezier(point,point+Vector((sign*.030,-.006,.038)),point+Vector((sign*.030,-.012,.085)),point+Vector((sign*.014,-.010,.116)),33)
        rings=[]
        for j,p in enumerate(path):
            t=j/32
            tangent=(path[min(j+1,32)]-path[max(j-1,0)]).normalized()
            normal=Vector((0,1,0))-tangent*tangent.y
            normal.normalize()
            rings.append((p,normal*(.005*(1-t)**.8+.00022),tangent.cross(normal).normalized()*(.013*(1-t)**.8+.00022)))
        ears.loft(rings,lambda j,a:{'head':1},16)
    finish(ears.build('蓐收冠_双锋兽耳',c,mats['metal'],rig),Matrix.Identity(4))
    chest=c.objects['蓐收甲_弧面胸甲']
    tree=BVHTree.FromObject(chest,bpy.context.evaluated_depsgraph_get())
    point,normal,_,_=tree.ray_cast((0,-.6,1.375),(0,1,0),1)
    assert point is not None,'兽面胸饰没有命中真实胸甲'
    matrix=Matrix.Identity(4)
    matrix.translation=point+normal*.006
    beast(c,mats,'蓐收饰_胸前兽面',matrix,.68,rig,'spine01')
