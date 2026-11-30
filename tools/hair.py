"""制作贴合头皮的分层束发、鬓发与盘髻饰件。"""
import math

from mathutils import Vector

from geometry import Surface,tube


def make_hair(label,c,rig,tree,height,mats,crown_y):
    s=height/1.82
    eye=rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)
    center=Vector((eye.x,crown_y,eye.z+.02*s))

    def hairline(theta):
        return 1.45+.8*max(0,math.sin(theta))**4-.35*max(0,-math.sin(theta))+.025*math.sin(theta*3)+.018*math.cos(theta*5)

    def scalp_point(theta,phi,offset):
        direction=Vector((math.cos(theta)*math.sin(phi),math.sin(theta)*math.sin(phi),math.cos(phi)))
        point,normal,index,distance=tree.ray_cast(center,direction,.4*s)
        return point+normal*offset*s

    scalp=Surface()
    n,m=96,28
    for j in range(m+1):
        for i in range(n):
            theta=math.tau*i/n
            phi=.003+hairline(theta)*j/m
            scalp.vertex(scalp_point(theta,phi,.0012),{'head':1},(i/n,j/m))
    scalp.faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m) for i in range(n)]
    scalp.build('分层束发_底发_'+label,c,mats['hair'],rig)

    locks=Surface()
    for k in range(24):
        base=len(locks.vertices)
        origin=math.tau*k/24+.025*math.sin(k*2.3)
        for j in range(25):
            t=j/24
            sweep=origin+.18*math.sin(origin)*t+.06*math.sin(t*math.tau)
            for i in range(7):
                u=i/6
                theta=sweep+(u-.5)*math.tau/24*(1.35+.14*math.sin(k*1.7))
                phi=.035+(hairline(theta)-.035)*(1-t)
                lift=.0014+.0009*math.sin(math.pi*u)**1.4*(.65+.35*math.sin(math.pi*t))
                locks.vertex(scalp_point(theta,phi,lift),{'head':1},(u,t))
        locks.faces.extend((base+j*7+i,base+j*7+i+1,base+(j+1)*7+i+1,base+(j+1)*7+i) for j in range(24) for i in range(6))
    obj=locks.build('分层束发_梳理发束_'+label,c,mats['hair'],rig)
    obj['发束数量']=24

    wisps=Surface()
    for k in range(120):
        theta=math.pi+math.pi*k/119+.004*math.sin(k*3.4)
        points=[]
        for j in range(8):
            t=j/7
            phi=hairline(theta)-.008+(.035+.022*(.5+.5*math.sin(k*5.3)))*t
            points.append(scalp_point(theta+.006*math.sin(t*math.pi),phi,.0027*(1-t)+.0003))
        rings=[]
        for j,point in enumerate(points):
            t=j/7
            tangent=(points[min(j+1,7)]-points[max(j-1,0)]).normalized()
            radius=(.00018*(1-t)**.65+.000025)*s
            u=tangent.cross((point-center).normalized()).normalized()*radius
            rings.append((point,u,tangent.cross(u).normalized()*radius))
        wisps.loft(rings,lambda j,a:{'head':1},6)
    wisps.build('分层束发_发际细丝_'+label,c,mats['hair'],rig)

    sideburns=Surface()
    for side in [-1,1]:
        base=len(sideburns.vertices)
        for j in range(25):
            t=j/24
            x=side*(.078+.006*math.sin(t*math.pi*.8)-.002*t)*s
            z=eye.z+(.052-.077*t)*s
            width=.009*(1-t)**.7+.00018
            point,normal,index,distance=tree.find_nearest(Vector((x,eye.y+.025*s,z)))
            lateral=Vector((0,0,1)).cross(normal).normalized()
            for i in range(5):
                u=i/4
                sideburns.vertex(point+lateral*(u-.5)*width*s+normal*(.0008+.0007*math.sin(math.pi*u))*s,{'head':1},(u,t))
        sideburns.faces.extend((base+j*5+i,base+(j+1)*5+i,base+(j+1)*5+i+1,base+j*5+i+1) for j in range(24) for i in range(4))
    sideburns.build('分层束发_鬓发_'+label,c,mats['hair'],rig)

    bun_center=Vector((0,center.y,height+.026*s))
    bun=Surface()
    n,m=48,24
    for j in range(m+1):
        phi=.003+(math.pi-.006)*j/m
        for i in range(n):
            theta=math.tau*i/n
            radius=1+.035*math.cos(theta*8+phi*3)
            point=bun_center+Vector((.042*math.sin(phi)*math.cos(theta)*radius,.034*math.sin(phi)*math.sin(theta)*radius,.041*math.cos(phi)))*s
            bun.vertex(point,{'head':1},(i/n,j/m))
    bun.faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m) for i in range(n)]
    bun.build('分层束发_盘髻内层_'+label,c,mats['hair'],rig)
    coils=Surface()
    for k in range(8):
        base=len(coils.vertices)
        for j in range(25):
            t=j/24
            phi=.12+2.9*t
            for i in range(7):
                u=i/6
                theta=math.tau*k/8+1.6*t+(u-.5)*math.tau/8*1.1
                normal=Vector((math.sin(phi)*math.cos(theta),math.sin(phi)*math.sin(theta),math.cos(phi)))
                point=bun_center+Vector((.042*normal.x,.034*normal.y,.041*normal.z))*s
                coils.vertex(point+normal*(.0018+.002*math.sin(math.pi*u))*s,{'head':1},(u,t))
        coils.faces.extend((base+j*7+i,base+(j+1)*7+i,base+(j+1)*7+i+1,base+j*7+i+1) for j in range(24) for i in range(6))
    coils.build('分层束发_盘绕发束_'+label,c,mats['hair'],rig)
    tube('发髻束环_'+label,[(.041*math.cos(t)*s,center.y+.034*math.sin(t)*s,bun_center.z-.019*s)
                          for t in [j*math.tau/64 for j in range(65)]],[.0018*s]*65,mats['gold'],c,rig,lambda j,a:{'head':1},8)
    centers=[(x*s,center.y,bun_center.z) for x in [-.078,-.076,-.072,-.068,-.062,-.056,.056,.062,.068,.072]]
    tube('束发玉簪_'+label,centers,[r*s for r in [.0005,.0025,.005,.006,.004,.0022,.0022,.0035,.0045,.0006]],mats['jade'],c,rig,lambda j,a:{'head':1},16)
    for x in [-.062,.058]:
        tube('玉簪包金_'+label,[(x*s,center.y,bun_center.z),((x+.002)*s,center.y,bun_center.z)],[.0038*s,.0038*s],mats['gold'],c,rig,lambda j,a:{'head':1},16)
