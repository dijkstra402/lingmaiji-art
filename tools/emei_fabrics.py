"""制作可直接导出的织物法线，并按米制尺寸统一经纬密度。"""
import math

import bpy
import numpy as np
from mathutils import Vector


def make_fabrics(mats):
    y,x=np.mgrid[0:512,0:512]/512
    warp=(.5+.5*np.cos(math.tau*x*64))**2
    weft=(.5+.5*np.cos(math.tau*y*64))**2
    heights={}
    normals={}
    for weave in ['平纹','斜纹']:
        over=.5+.5*np.cos(math.pi*x*64)*np.cos(math.pi*y*64) if weave=='平纹' else .5+.5*np.sin(math.tau*(x+y)*16)
        height=np.maximum(warp*(.65+.22*over),weft*(.65+.22*(1-over)))
        dx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*.5
        dy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*.5
        normal=np.stack([-dx,-dy,np.ones_like(x)],axis=2)
        normal/=np.linalg.norm(normal,axis=2)[:,:,None]
        pixels=np.ones((512,512,4),dtype=np.float32)
        pixels[:,:,:3]=normal*.5+.5
        image=bpy.data.images.new('织物_'+weave+'_切线法线',512,512,alpha=False)
        image.colorspace_settings.name='Non-Color'
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        heights[weave]=height
        normals[weave]=image
    for key,label,color,weave,roughness,strength in [
        ('moon_silk','峨嵋_月白绢',(.68,.72,.70),'平纹',.48,.38),
        ('mountain_blue','峨嵋_青黛绫',(.025,.12,.145),'斜纹',.62,.50),
        ('ink_cloth','峨嵋_墨青内衫',(.018,.035,.045),'平纹',.76,.58)]:
        material=bpy.data.materials.new(label)
        material.use_nodes=True
        material['织物组织']=weave
        nodes=material.node_tree.nodes
        shader=nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Specular IOR Level'].default_value=.5
        pixels=np.ones((512,512,4),dtype=np.float32)
        grain=1+.018*(heights[weave]-heights[weave].mean())
        pixels[:,:,:3]=np.array(color)[None,None,:]**(1/2.2)*grain[:,:,None]
        image=bpy.data.images.new(label+'_经纬底色',512,512,alpha=False)
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        color_node=nodes.new('ShaderNodeTexImage')
        color_node.image=image
        normal_node=nodes.new('ShaderNodeTexImage')
        normal_node.image=normals[weave]
        normal_map=nodes.new('ShaderNodeNormalMap')
        normal_map.inputs['Strength'].default_value=strength
        material.node_tree.links.new(color_node.outputs['Color'],shader.inputs['Base Color'])
        material.node_tree.links.new(normal_node.outputs['Color'],normal_map.inputs['Color'])
        material.node_tree.links.new(normal_map.outputs['Normal'],shader.inputs['Normal'])
        mats[key]=material


def fit_fabric_uv(c,mats):
    fabrics={mats[key] for key in ['moon_silk','mountain_blue','ink_cloth']}
    for obj in [o for o in c.objects if o.type=='MESH']:
        slots={i for i,m in enumerate(obj.data.materials) if m in fabrics}
        if not slots:
            continue
        obj.data.calc_loop_triangles()
        uv=obj.data.uv_layers.active.data
        for polygon in obj.data.polygons:
            values={uv[i].uv.x for i in polygon.loop_indices}
            if polygon.material_index in slots and len(values)==2 and min(values)==0 and .95<max(values)<1:
                for i in polygon.loop_indices:
                    if uv[i].uv.x==0:
                        uv[i].uv.x=1
        metric=Vector((0,0))
        area=0
        for triangle in obj.data.loop_triangles:
            if obj.data.polygons[triangle.polygon_index].material_index not in slots:
                continue
            a,b,d=[uv[i].uv for i in triangle.loops]
            ab,ad=b-a,d-a
            determinant=ab.x*ad.y-ab.y*ad.x
            # 管状缉线的端面在原 UV 中为直线，不参与经纬尺度估计。
            if determinant==0:
                continue
            p,q,r=[obj.data.vertices[i].co for i in triangle.vertices]
            du=((q-p)*ad.y-(r-p)*ab.y)/determinant
            dv=((r-p)*ab.x-(q-p)*ad.x)/determinant
            metric+=Vector((du.length,dv.length))*abs(determinant)
            area+=abs(determinant)
        scale=Vector(max(1,round(value/area/.016)) for value in metric)
        for data in uv:
            data.uv=Vector((data.uv.x*scale.x,data.uv.y*scale.y))
        obj['织纹UV比例']=list(scale)
