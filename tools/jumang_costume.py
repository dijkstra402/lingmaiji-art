"""句芒春木衣冠：双藤枝冠、真实叶脉肩饰与松叶锦。"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import interpolate_bezier

from foliage import LeafMesh,make_plant_materials
from geometry import Surface


def materials(c):
    for name,label,color,roughness in [
        ('玄冥_玄青波锦','句芒_松叶锦',(.060,.14,.070),.78),
        ('玄冥_冰绡领袖','句芒_春绢领袖',(.42,.36,.22),.70),
        ('玄冥_深海内衫','句芒_深叶内衫',(.018,.042,.028),.85)]:
        mat=bpy.data.materials[name]
        mat.name=label
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Specular IOR Level'].default_value=.23
        image=shader.inputs['Base Color'].links[0].from_node.image
        pixels=np.asarray(image.pixels[:],dtype=np.float32).reshape(image.size[1],image.size[0],4)
        grain=pixels[:,:,:3].mean(axis=2)
        grain/=grain.mean()
        pixels[:,:,:3]=np.asarray(color)*grain[:,:,None]
        image.name=label+'_底色'
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
    gold=bpy.data.materials['玄冥_寒锻银']
    gold.name='句芒_哑金缉线'
    shader=gold.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(.30,.23,.095,1)
    shader.inputs['Metallic'].default_value=.66
    shader.inputs['Roughness'].default_value=.50
    jade=bpy.data.materials['玄冥_玄水青玉']
    jade.name='句芒_春水碧玉'
    shader=jade.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(.080,.23,.10,1)
    shader.inputs['Metallic'].default_value=0
    shader.inputs['Roughness'].default_value=.27
    bpy.data.materials['玄冥_玄色鞣革'].name='句芒_深棕鞣革'
    for obj in c.objects:
        if obj.name.startswith('句芒衣_水纹绣_'):
            obj.name=obj.name.replace('水纹绣_','春流绣_')
    mats={}
    make_plant_materials(mats)
    mats['wood']=mats['plant_bark']
    mats['leaf']=mats['plant_leaf']
    mats['wood'].name='句芒_枝冠木皮'
    mats['leaf'].name='句芒_春叶叶脉'
    return mats


def twig(surface,points,radii,row,normal):
    rings=[]
    for i,(point,radius) in enumerate(zip(points,radii)):
        tangent=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
        up=Vector(normal)-tangent*Vector(normal).dot(tangent)
        up.normalize()
        rings.append((point,up*radius,tangent.cross(up).normalized()*radius))
    surface.loft(rings,lambda j,a:row,12)


def ornaments(c,rig,mats,crown_points,shoulder_points):
    vines=Surface()
    for phase in [0,math.pi]:
        base=len(vines.vertices)
        for i in range(128):
            point=crown_points[i]
            tangent=(crown_points[(i+1)%128]-crown_points[(i-1)%128]).normalized()
            radial=Vector((point.x,point.y-rig.data.bones['head'].tail_local.y-.010,0)).normalized()
            up=(radial-tangent*radial.dot(tangent)).normalized()
            cross=tangent.cross(up).normalized()
            angle=i/128*math.tau*5+phase
            center=point+up*(.001+.0023*math.cos(angle))+cross*(.0023*math.sin(angle))
            radius=.0021+.00015*math.sin(i*.7+phase)
            for k in range(12):
                a=k/12*math.tau
                vines.vertex(center+radius*(up*math.cos(a)+cross*math.sin(a)),{'head':1},(k/12,i/128*3))
        vines.faces.extend((base+i*12+k,base+i*12+(k+1)%12,base+((i+1)%128)*12+(k+1)%12,base+((i+1)%128)*12+k) for i in range(128) for k in range(12))
    vines.build('句芒冠_双藤冠箍',c,mats['wood'],rig)
    branches=Surface()
    leaves=LeafMesh(2)
    for i,k in enumerate([80,88,96,104,112]):
        root=crown_points[k]
        sign=-1 if root.x<0 else 1
        height=.105+.060*(1-abs(i-2)/2)
        tip=root+Vector((root.x*.30,-.014,height))
        points=interpolate_bezier(root,root+Vector((sign*.014,-.010,.035)),tip+Vector((-sign*.015,.002,-.025)),tip,33)
        twig(branches,points,[.0031*(1-t)**.8+.00035 for t in np.linspace(0,1,33)],{'head':1},(0,-1,0))
        for j in [12,21,28]:
            start=points[j]
            end=start+Vector((sign*(.041+.008*math.sin(j)), -.008,.025+.006*(j/28)))
            leaves.add_oriented(start,end,.023,.002,j%2,(0,-1,0),{'head':1})
            fork=interpolate_bezier(start,start+(end-start)*.25,end-(end-start)*.22,end,9)
            twig(branches,fork,[.0011*(1-t)+.00012 for t in np.linspace(0,1,9)],{'head':1},(0,-1,0))
    branches.build('句芒冠_五枝春芽',c,mats['wood'],rig)
    obj=leaves.surface.build('句芒冠_十五片春叶',c,mats['leaf'],rig)
    obj['叶片根索引']=leaves.roots
    obj['叶片数']=len(leaves.roots)
    smooth=obj.modifiers.new('近景春叶曲面','SUBSURF')
    smooth.levels=1
    smooth.render_levels=1
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.modifier_move_up(modifier=smooth.name)
    for side in ['L','R']:
        root=rig.data.bones['upperarm01.'+side].head_local
        forward=(rig.data.bones['lowerarm01.'+side].head_local-root).normalized()
        branches=Surface()
        leaves=LeafMesh(2)
        for layer in range(3):
            bone='leaf_shoulder'+str(layer)+'.'+side
            points=[shoulder_points[side][layer*13*49+2*49+i] for i in [8,16,24,32,40]]
            spine=[]
            for j in range(4):
                spine.extend(points[j].lerp(points[j+1],t) for t in np.linspace(0,1,9)[:-1])
            spine.append(points[-1])
            twig(branches,spine,[.00165]*len(spine),{bone:1},forward)
            for i,p in enumerate(points):
                normal=(p-(root+forward*(p-root).dot(forward))).normalized()
                end=p+forward*(.080-.008*abs(i-2))+normal*.004
                leaves.add_oriented(p,end,.031,.0015,(i+layer)%2,normal,{bone:1})
        branches.build('句芒肩_枝脉承托.'+side,c,mats['wood'],rig)
        obj=leaves.surface.build('句芒肩_十五片叠叶.'+side,c,mats['leaf'],rig)
        obj['叶片根索引']=leaves.roots
        obj['叶片数']=len(leaves.roots)
        smooth=obj.modifiers.new('近景叠叶曲面','SUBSURF')
        smooth.levels=1
        smooth.render_levels=1
        bpy.context.view_layer.objects.active=obj
        bpy.ops.object.modifier_move_up(modifier=smooth.name)
