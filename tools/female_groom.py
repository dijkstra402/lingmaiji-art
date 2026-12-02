"""按真实成女头皮制作贴伏梳发、错落发际和后盘髻。"""
import math

import bpy
import numpy as np
from mathutils import Vector

from geometry import Surface,stroke
from zhurong_costume import reference


def groom(c,rig,body):
    for obj in list(c.objects):
        if obj.name.startswith(('分层束发_','剑修束发_','发髻束环_','束发玉簪_','玉簪包金_')):
            bpy.data.objects.remove(obj,do_unlink=True)
    masks=[m for m in body.modifiers if m.type=='MASK']
    for modifier in masks:
        modifier.show_viewport=False
    bpy.context.view_layer.update()
    donor,project,tree,_points,_rows=reference(body,rig)
    for modifier in masks:
        modifier.show_viewport=True
    solid=bpy.data.materials['hair']
    feather=bpy.data.materials['墨发_发际绒层']
    for material in [solid,feather]:
        shader=material.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=.66
        shader.inputs['Specular IOR Level'].default_value=.18
        shader.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=.18
    eye=(rig.data.bones['eye.L'].head_local+rig.data.bones['eye.R'].head_local)/2
    center=Vector((0,rig.data.bones['head'].tail_local.y+.012,eye.z+.016))

    def hairline(theta):
        return 1.43+.78*max(0,math.sin(theta))**4-.37*max(0,-math.sin(theta))+.035*math.sin(theta*2)+.014*math.cos(theta*5)

    def point(theta,phi,lift):
        direction=Vector((math.cos(theta)*math.sin(phi),math.sin(theta)*math.sin(phi),math.cos(phi)))
        p,n,_,_=tree.ray_cast(center,direction,.35)
        return p+n*lift,n

    scalp=Surface()
    n,m=192,40
    for j in range(m+1):
        for i in range(n):
            theta=math.tau*i/n
            phi=.003+(hairline(theta)-.060)*j/m
            p,_=point(theta,phi,.00065)
            scalp.vertex(p,project(p),(i/n*14,j/m*.86))
    scalp.faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m) for i in range(n)]
    scalp.build('分层束发_成女贴伏底发',c,solid,rig)
    locks=Surface()
    for k in range(72):
        base=len(locks.vertices)
        origin=math.tau*k/72+.009*math.sin(k*2.3)
        for j in range(41):
            t=(j/40)**2
            for i in range(7):
                u=i/6
                theta=origin+.12*math.sin(origin)*t+(u-.5)*math.tau/72*1.12
                phi=.045+(hairline(theta)-.045)*(1-t)
                edge=.072/(hairline(theta)-.045)
                fade=.997-.16*t/edge if t<edge else .837*(1-t)/(1-edge)
                p,_=point(theta,phi,.00095+.00006*math.sin(u*math.pi))
                locks.vertex(p,project(p),((1+510*u)/1024,fade))
        locks.faces.extend((base+j*7+i,base+j*7+i+1,base+(j+1)*7+i+1,base+(j+1)*7+i) for j in range(40) for i in range(6))
    obj=locks.build('分层束发_成女顺梳发束',c,feather,rig)
    obj['发束数量']=72
    wisps=Surface()
    rng=np.random.default_rng(12031)
    for theta in np.sort(rng.uniform(math.pi,math.tau,360)):
        points=[]
        for j in range(8):
            t=j/7
            phi=hairline(theta)-.02+.055*t
            p,n=point(theta+.003*math.sin(t*math.pi),phi,.0010*(1-t)+.00016)
            points.append((p,n))
        rings=[]
        for j,(p,normal) in enumerate(points):
            tangent=(points[min(j+1,7)][0]-points[max(0,j-1)][0]).normalized()
            radius=.000033*(1-j/7)**.8+.000004
            across=tangent.cross(normal).normalized()*radius
            rings.append((p,across,tangent.cross(across).normalized()*radius))
        wisps.loft(rings,lambda j,a:project(points[j][0]),6)
    obj=wisps.build('分层束发_发际细丝_成女',c,solid,rig)
    obj['细丝数量']=360
    bun_center=Vector((0,center.y+.053,1.712))
    bun=Surface()
    n,m=128,48
    for j in range(m+1):
        phi=.002+(math.pi-.004)*j/m
        for i in range(n):
            theta=math.tau*i/n
            bun.vertex(bun_center+Vector((.060*math.sin(phi)*math.cos(theta),.035*math.sin(phi)*math.sin(theta),.046*math.cos(phi))),{'head':1},(i/n*8,j/m*.85))
    bun.faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m) for i in range(n)]
    shift=0.
    for p in bun.vertices:
        hit=tree.ray_cast(Vector((p[0],.35,p[2])),Vector((0,-1,0)),.7)[0]
        if hit is not None:
            shift=max(shift,hit.y+.0012-p[1])
    bun_center.y+=shift
    bun.vertices=[(p[0],p[1]+shift,p[2]) for p in bun.vertices]
    bun.build('分层束发_成女后盘髻内芯',c,solid,rig)
    coils=Surface()
    for k in range(40):
        base=len(coils.vertices)
        for j in range(49):
            t=j/48
            phi=.045+(math.pi-.09)*t
            for i in range(7):
                u=i/6
                theta=math.tau*k/40+1.35*t+(u-.5)*math.tau/40*1.08
                n=Vector((math.sin(phi)*math.cos(theta),math.sin(phi)*math.sin(theta),math.cos(phi)))
                p=bun_center+Vector((.060*n.x,.035*n.y,.046*n.z))+n*(.0004+.00005*math.sin(u*math.pi))
                coils.vertex(p,{'head':1},((1+510*u)/1024,t*.85))
        coils.faces.extend((base+j*7+i,base+(j+1)*7+i,base+(j+1)*7+i+1,base+j*7+i+1) for j in range(48) for i in range(6))
    coils.build('分层束发_成女交叠盘髻',c,solid,rig)
    for side,sign in [('L',1),('R',-1)]:
        strands=Surface()
        for k in range(14):
            points=[]
            for j in range(25):
                t=j/24
                theta=(-.25 if sign==1 else math.pi+.25)+sign*(.025*k/13+.07*t)
                phi=1.18+.28*t
                p,n=point(theta,phi,.0012+.00008*k)
                points.append(p+n*.0002*math.sin(t*math.pi))
            stroke(strands,points,.000045,lambda j:project(points[j]),6)
        obj=strands.build('分层束发_成女耳侧细束.'+side,c,solid,rig)
        obj['远景移除']=True
    pin=Surface()
    stroke(pin,[bun_center+Vector((x,-.003,-.004+.002*math.sin(x/.08*math.pi))) for x in np.linspace(-.079,.083,81)],.0014,lambda j:{'head':1},12)
    pin.build('束发玉簪_成女细簪芯',c,bpy.data.materials['gold'],rig)
    jade=Surface()
    for sign in [-1,1]:
        center_pin=bun_center+Vector((sign*.081,-.003,-.004))
        rings=[]
        for j in range(17):
            t=j/16
            radius=.00035+.0042*math.sin(t*math.pi)**.75
            rings.append((center_pin+Vector((sign*(t-.5)*.015,0,0)),(0,radius,0),(0,0,radius*.75)))
        jade.loft(rings,lambda j,a:{'head':1},24)
    jade.build('束发玉簪_成女圆钝玉端',c,bpy.data.materials['jade'],rig)
    data=donor.data
    bpy.data.objects.remove(donor)
    bpy.data.meshes.remove(data)
