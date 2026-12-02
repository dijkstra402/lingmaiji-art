"""蓐收的锻金材质、兽面浮雕与双锋兽耳冠。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import interpolate_bezier

from geometry import Surface,ellipsoid,stroke
from zhurong_bracer import forge_copper


def materials(c):
    mats={}
    for key,old,label,color,roughness,metal in [
        ('metal','镇脉_旧铜甲','蓐收_锻金甲',(.30,.22,.070),.42,.82),
        ('gold','镇脉_鎏金边','蓐收_浅鎏金',(.42,.30,.12),.43,.78),
        ('dark','镇脉_玄漆','蓐收_玄铁深槽',(.018,.023,.028),.45,.64),
        ('leather','镇脉_鞣革','蓐收_深棕鞣革',(.035,.022,.014),.78,0),
        ('jade','玄冥_玄水青玉','蓐收_琥珀玉',(.34,.17,.045),.27,.08)]:
        mat=bpy.data.materials[old]
        mat.name=label
        shader=mat.node_tree.nodes.get('Principled BSDF')
        if key in ['metal','dark']:
            forge_copper(mat)
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Metallic'].default_value=metal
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


def beast(c,mats,prefix,matrix,scale,rig=None,bone=None):
    row={bone:1} if rig else {}
    objects=[]
    cheek=Surface()
    contour=[(-.075,.055),(-.045,.060),(-.027,.043),(0,.058),(.027,.043),(.045,.060),(.075,.055),(.088,.027),(.078,-.022),(.054,-.053),(.022,-.068),(-.022,-.068),(-.054,-.053),(-.078,-.022),(-.088,.027)]
    for depth in [.004,-.008]:
        for x,z in contour:
            cheek.vertex((x,depth,z),row,(x/.20+.5,z/.16+.5))
    n=len(contour)
    cheek.faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    obj=cheek.build(prefix+'_折角兽面底甲',c,mats['metal'],rig)
    bevel=obj.modifiers.new('兽面圆钝锻边','BEVEL')
    bevel.width=.0015
    bevel.segments=3
    if rig:
        bpy.context.view_layer.objects.active=obj
        bpy.ops.object.modifier_move_up(modifier=bevel.name)
    objects.append(obj)
    brows=Surface()
    whiskers=Surface()
    teeth=Surface()
    for sign in [-1,1]:
        rings=[]
        for j in range(33):
            t=j/32
            p=Vector((sign*(.016+.057*t),-.014-.008*math.sin(t*math.pi),.022+.019*math.sin(t*math.pi)-.009*t))
            rings.append((p,Vector((0,.0032,0)),Vector((0,0,.0065*(.65+.35*math.sin(t*math.pi))))))
        brows.loft(rings,lambda j,a:row,12)
        obj=ellipsoid(prefix+'_玄铁眼窝.'+str(sign),(sign*.047,-.015,.015),(.018,.003,.006),mats['dark'],c,rig,bone,32,16)
        objects.append(obj)
        obj=ellipsoid(prefix+'_金瞳.'+str(sign),(sign*.047,-.018,.015),(.006,.0018,.0032),mats['jade'],c,rig,bone,24,14)
        objects.append(obj)
        path=interpolate_bezier(Vector((sign*.043,-.017,-.018)),Vector((sign*.049,-.031,-.029)),Vector((sign*.035,-.033,-.052)),Vector((sign*.027,-.027,-.059)),25)
        rings=[]
        for j,p in enumerate(path):
            t=j/24
            tangent=(path[min(j+1,24)]-path[max(j-1,0)]).normalized()
            up=Vector((0,1,0))-tangent*tangent.y
            up.normalize()
            radius=.0044*(1-t)**.8+.00022
            rings.append((p,up*radius,tangent.cross(up).normalized()*radius))
        teeth.loft(rings,lambda j,a:row,12)
        for line in range(3):
            points=[]
            for j in range(33):
                t=j/32
                points.append((sign*(.024+.050*t),-.015-.004*math.sin(t*math.pi),-.009-.011*line-.005*math.sin(t*math.pi)))
            stroke(whiskers,points,.00105,lambda j:row,8)
    objects.extend([brows.build(prefix+'_扬眉金脊',c,mats['gold'],rig),teeth.build(prefix+'_双弯獠牙',c,mats['gold'],rig),whiskers.build(prefix+'_六道云须',c,mats['gold'],rig)])
    nose=Surface()
    for p in [(-.011,-.012,.021),(.011,-.012,.021),(.014,-.012,-.015),(0,-.012,-.026),(-.014,-.012,-.015),
              (-.006,-.028,.015),(.006,-.028,.015),(.009,-.032,-.012),(0,-.031,-.022),(-.009,-.032,-.012)]:
        nose.vertex(p,row,(p[0]*20+.5,p[2]*10+.5))
    nose.faces=[tuple(reversed(range(5))),tuple(range(5,10))]+[(i,(i+1)%5,(i+1)%5+5,i+5) for i in range(5)]
    objects.append(nose.build(prefix+'_五棱鼻梁',c,mats['gold'],rig,smooth=False))
    for obj in objects:
        finish(obj,matrix@Matrix.Scale(scale,4))
    return objects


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
