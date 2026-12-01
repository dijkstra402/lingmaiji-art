"""峨嵋云岫剑的刃面、缠柄、云纹剑格与独立剑鞘。"""
import math

import bpy
from mathutils import Matrix,Vector

from geometry import Surface,collection,ellipsoid,stroke,tube,vertical_profile


def make_sword(parent,mats):
    c=collection('WPN_SW_EM01',parent)
    c['名称']='云岫剑'
    c['原点']='剑格中心，剑尖朝正 Z，刃宽沿 X'
    c['类型']='独立长剑'
    blade=Surface()
    rows=[(0,.023),(.035,.027),(.10,.024),(.66,.019),(.80,.011),(.88,.0001)]
    for j,(z,width) in enumerate(rows):
        for i,(x,y) in enumerate([(-width,0),(0,-.0035),(width,0),(0,.0035)]):
            blade.vertex((x,y,z),{},(i/4,j/(len(rows)-1)))
    blade.faces=[(j*4+i,j*4+(i+1)%4,(j+1)*4+(i+1)%4,(j+1)*4+i) for j in range(len(rows)-1) for i in range(4)]
    blade.faces+=[(3,2,1,0),(20,21,22,23)]
    blade.build('云岫剑_四面开刃',c,mats['steel'],smooth=False)
    vertical_profile('云岫剑_剑根',[(0,.025,.008,0,0),(.045,.023,.007,0,0)],mats['silver'],c,segments=8)
    guard=Surface()
    for side in [-1,1]:
        points=[(side*x,0,z) for x,z in [(0,0),(.024,-.004),(.048,-.016),(.070,-.008),(.079,.005),(.073,.018)]]
        stroke(guard,points,.007,lambda j:{},12)
    guard.build('云岫剑_卷云剑格',c,mats['gold'])
    ellipsoid('云岫剑_剑格玉心',(0,-.010,-.002),(.014,.006,.017),mats['jade'],c,segments=24,rings=16)
    vertical_profile('云岫剑_柄芯',[(-.148,.009,.009,0,0),(-.025,.010,.010,0,0),(-.010,.014,.012,0,0)],mats['leather'],c,segments=24)
    wrap=Surface()
    for side in [-1,1]:
        points=[(.0108*math.cos(t),.0108*math.sin(t),-.143+.115*j/160) for j,t in enumerate([side*j*math.tau*9/160 for j in range(161)])]
        stroke(wrap,points,.0011,lambda j:{},6)
    wrap.build('云岫剑_交叉缠柄',c,mats['blue_cloth'])
    for z in [-.145,-.025]:
        vertical_profile('云岫剑_柄箍',[(z,.012,.012,0,0),(z+.006,.012,.012,0,0)],mats['gold'],c,segments=32)
    ellipsoid('云岫剑_剑首', (0,0,-.167),(.015,.012,.025),mats['jade'],c,segments=32,rings=18)
    rings=Surface()
    points=[(.007*math.cos(t),0,-.192+.009*math.sin(t)) for t in [j*math.tau/32 for j in range(33)]]
    stroke(rings,points,.0015,lambda j:{},8)
    rings.build('云岫剑_剑首穿环',c,mats['gold'])
    engraving=Surface()
    for side in [-1,1]:
        for k in range(3):
            points=[(side*(.006+.003*math.sin(t)), -.0037, .065+k*.026+.007*math.cos(t)) for t in [j*math.pi*1.7/28 for j in range(29)]]
            stroke(engraving,points,.00045,lambda j:{},5)
    engraving.build('云岫剑_剑根铭纹',c,mats['gold'])
    for obj in c.objects:
        obj['资源标识']=c.name
        obj['部位']='武器'
    return c


def make_scabbard(c,rig,mats,matrix,bone):
    scabbard=Surface()
    rows=[(0,.031,.012),(.035,.032,.013),(.72,.025,.011),(.84,.017,.010),(.89,.003,.006)]
    scabbard.loft([((0,0,z),(x,0,0),(0,y,0)) for z,x,y in rows],lambda j,a:{bone:1},12)
    obj=scabbard.build('背剑_青漆鞘身',c,mats['blue_cloth'],rig)
    for vertex in obj.data.vertices:
        vertex.co=matrix@vertex.co
    metal=Surface()
    for z in [.005,.045,.32,.83]:
        width=.034 if z<.10 else .028 if z<.7 else .020
        metal.loft([((0,0,z),(width,0,0),(0,.014,0)),((0,0,z+.012),(width,0,0),(0,.014,0))],lambda j,a:{bone:1},16)
    for depth in [-1,1]:
        for side in [-1,1]:
            points=[(side*(.018+.006*math.sin(t)), depth*.013,.15+.055*math.cos(t)) for t in [j*math.pi*1.8/36 for j in range(37)]]
            stroke(metal,points,.0012,lambda j:{bone:1},6)
            points=[(side*(.014+.004*math.sin(t)),depth*.012,.68+.035*math.cos(t)) for t in [j*math.pi*1.8/28 for j in range(29)]]
            stroke(metal,points,.001,lambda j:{bone:1},6)
    obj=metal.build('背剑_鞘箍与卷云雕纹',c,mats['gold'],rig)
    for vertex in obj.data.vertices:
        vertex.co=matrix@vertex.co


def attach_sword(source,c,rig,matrix,bone):
    graph=bpy.context.evaluated_depsgraph_get()
    for original in source.objects:
        mesh=bpy.data.meshes.new_from_object(original.evaluated_get(graph),preserve_all_data_layers=True,depsgraph=graph)
        mesh.name=original.name+'_持握'
        mesh.transform(matrix)
        obj=bpy.data.objects.new(original.name+'_持握',mesh)
        c.objects.link(obj)
        obj.parent=rig
        group=obj.vertex_groups.new(name=bone)
        group.add(list(range(len(mesh.vertices))),1,'REPLACE')
        mod=obj.modifiers.new('骨骼变形','ARMATURE')
        mod.object=rig
        obj['部位']='武器'
        obj['资源标识']=source.name


def weapon_matrix(origin,direction):
    z=Vector(direction).normalized()
    x=Vector((0,1,0)).cross(z).normalized()
    y=z.cross(x).normalized()
    result=Matrix((x,y,z)).transposed().to_4x4()
    result.translation=origin
    return result
