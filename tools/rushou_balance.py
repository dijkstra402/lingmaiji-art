"""悬衡金身的实体衡梁、独立衡盘铰链与交替方向闭合链环。"""
import math

import bpy
import numpy as np
from mathutils import Matrix,Vector

from geometry import Surface,ellipsoid,stroke
from rushou_armor import finish


def make_balance(c,rig,mats):
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    beam=rig.data.edit_bones.new('balance_beam')
    beam.head=(0,.30,1.82)
    beam.tail=(.10,.30,1.82)
    beam.parent=rig.data.edit_bones['spine02']
    for side,sign in [('L',1),('R',-1)]:
        pan=rig.data.edit_bones.new('balance_pan.'+side)
        pan.head=(sign*.48,.30,1.82)
        pan.tail=(sign*.48,.30,1.72)
        pan.parent=beam
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    beam=Surface()
    for sign in [-1,1]:
        rings=[]
        for j in range(65):
            t=j/64
            p=Vector((sign*.50*t,.30,1.82+.030*math.sin(t*math.pi)))
            rings.append((p,Vector((0,.011*(1-.30*t),0)),Vector((0,0,.015*(1-.45*t)))))
        beam.loft(rings,lambda j,a:{'balance_beam':1},16)
    finish(beam.build('蓐收觉醒_双弧锻金衡梁',c,mats['gold'],rig),Matrix.Identity(4))
    support=Surface()
    stroke(support,[(0,.30,1.22+.60*t) for t in np.linspace(0,1,65)],.009,lambda j:{'spine02':1},16)
    finish(support.build('蓐收觉醒_玄铁衡柱',c,mats['dark'],rig),Matrix.Identity(4))
    ellipsoid('蓐收觉醒_衡梁轴承',(0,.30,1.82),(.024,.022,.024),mats['metal'],c,rig,'spine02',40,24)
    halo=Surface()
    rings=[]
    for i in range(257):
        a=i/256*math.tau
        p=Vector((math.cos(a)*.54,.34,1.45+math.sin(a)*.54))
        rings.append((p,Vector((math.cos(a)*.006,0,math.sin(a)*.006)),Vector((0,.006,0))))
    # 首末环直接共用索引，避免把重合封盖当作闭合圆环。
    rings=rings[:-1]
    for i,(p,u,v) in enumerate(rings):
        for j in range(12):
            a=j/12*math.tau
            halo.vertex(p+u*math.cos(a)+v*math.sin(a),{'spine02':1},(i/256,j/12))
    halo.faces=[(i*12+j,i*12+(j+1)%12,((i+1)%256)*12+(j+1)%12,((i+1)%256)*12+j) for i in range(256) for j in range(12)]
    finish(halo.build('蓐收觉醒_闭合金衡光轮',c,mats['light'],rig),Matrix.Identity(4))
    chains=Surface()
    bowls=Surface()
    rim=Surface()
    for side,sign in [('L',1),('R',-1)]:
        bone='balance_pan.'+side
        center=Vector((sign*.48,.30,1.38))
        n=96
        base=len(bowls.vertices)
        for layer in [0,1]:
            for j in range(13):
                t=.02+.98*j/12
                for i in range(n):
                    a=i/n*math.tau
                    p=center+Vector((.11*t*math.cos(a),.11*t*math.sin(a),.024*t*t-.003*layer))
                    bowls.vertex(p,{bone:1},((p.x-center.x)/.24+.5,(p.y-center.y)/.24+.5))
        for j in range(12):
            for i in range(n):
                k=(i+1)%n
                a=base+j*n
                b=base+(13+j)*n
                bowls.faces.extend([(a+i,a+k,a+n+k,a+n+i),(b+i,b+n+i,b+n+k,b+k)])
        bowls.faces.extend([tuple(base+i for i in reversed(range(n))),tuple(base+13*n+i for i in range(n))])
        bowls.faces.extend((base+12*n+i,base+12*n+(i+1)%n,base+25*n+(i+1)%n,base+25*n+i) for i in range(n))
        ring_base=len(rim.vertices)
        for i in range(n):
            a=i/n*math.tau
            for j in range(10):
                b=j/10*math.tau
                p=center+Vector(((.11+.002*math.cos(b))*math.cos(a),(.11+.002*math.cos(b))*math.sin(a),.024+.002*math.sin(b)))
                rim.vertex(p,{bone:1},(i/n,j/10))
        rim.faces.extend((ring_base+i*10+j,ring_base+i*10+(j+1)%10,ring_base+((i+1)%n)*10+(j+1)%10,ring_base+((i+1)%n)*10+j) for i in range(n) for j in range(10))
        for k in range(4):
            a=(k+.5)/4*math.tau
            top=Vector((sign*.48,.30,1.82))
            bottom=center+Vector((.103*math.cos(a),.103*math.sin(a),.024))
            axis=(bottom-top).normalized()
            u=axis.cross(Vector((1,0,0))).normalized()
            v=axis.cross(u).normalized()
            for link in range(29):
                p=top.lerp(bottom,(link+.5)/29)
                plane=u if link%2==0 else v
                normal=axis.cross(plane).normalized()
                base=len(chains.vertices)
                for i in range(16):
                    t=i/16*math.tau
                    radial=(plane*math.cos(t)+axis*math.sin(t)).normalized()
                    point=p+plane*(.0039*math.cos(t))+axis*(.0084*math.sin(t))
                    for j in range(6):
                        b=j/6*math.tau
                        chains.vertex(point+radial*(.00085*math.cos(b))+normal*(.00085*math.sin(b)),{bone:1},(i/16,j/6))
                chains.faces.extend((base+i*6+j,base+i*6+(j+1)%6,base+((i+1)%16)*6+(j+1)%6,base+((i+1)%16)*6+j) for i in range(16) for j in range(6))
    for builder,name,mat in [(bowls,'蓐收觉醒_双层弧底衡盘',mats['metal']),(rim,'蓐收觉醒_衡盘圆金口',mats['gold']),(chains,'蓐收觉醒_二百三十二枚闭合链环',mats['gold'])]:
        finish(builder.build(name,c,mat,rig),Matrix.Identity(4))
