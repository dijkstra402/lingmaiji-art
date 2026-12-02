"""胸盾共用的连续兽面铸坯、凹刻与圆钝鎏边。"""
import math

import bmesh
import numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import interpolate_bezier

from geometry import Surface


def relief_height(x,z):
    """深度共用于铸坯、镶线和实物检查，凹刻留在连续金属表面。"""
    a=abs(x)
    brow_t=np.clip((a-.014)/.059,0,1)
    brow_z=.028+.019*np.sin(math.pi*brow_t)-.009*brow_t
    height=.004+.007*np.exp(-(x/.052)**2-((z-.027)/.034)**2)
    height+=.013*np.exp(-(x/.011)**4-((z-.006)/.030)**4)
    height+=.015*np.exp(-(x/.020)**4-((z+.015)/.011)**4)
    height+=.009*np.exp(-((a-.024)/.017)**2-((z+.027)/.016)**2)
    height+=.005*np.exp(-((a-.057)/.018)**2-((z+.003)/.029)**2)
    height+=.006*np.exp(-(x/.031)**4-((z+.052)/.010)**2)
    height+=.010*np.exp(-((z-brow_z)/.0048)**2)*np.exp(-((a-.044)/.035)**8)
    height-=.005*np.exp(-((a-.046)/.018)**4-((z-.021-.12*(a-.046))/.0058)**2)
    height-=.005*np.exp(-((a-.011)/.0042)**4-((z+.017)/.0028)**4)
    height-=.0022*np.exp(-((z+.041-.22*a)/.0026)**2)*np.exp(-(a/.034)**8)
    return height


def beast(c,mats,prefix,matrix,scale,rig=None,bone=None):
    row={bone:1} if rig else {}
    objects=[]
    points=[Vector((x,z,0)) for x,z in [(-.076,.051),(-.063,.066),(-.041,.056),(-.020,.050),(0,.060),(.020,.050),(.041,.056),(.063,.066),(.076,.051),(.084,.023),(.074,-.012),(.055,-.041),(.029,-.060),(0,-.065),(-.029,-.060),(-.055,-.041),(-.074,-.012),(-.084,.023)]]
    outline=[]
    for i,a in enumerate(points):
        b=points[(i+1)%len(points)]
        outline.extend(interpolate_bezier(a,a+(b-points[i-1])/6,b-(points[(i+2)%len(points)]-a)/6,b,9)[:-1])
    count=len(outline)
    casting=Surface()
    center=casting.vertex((0,-.007-float(relief_height(0,0)),0),row,(.5,.5))
    stations=[*[j/48 for j in range(1,48)],.985,.99,.995,1]
    for t in stations:
        for p in outline:
            x,z=p.x*t,p.y*t
            # 外缘逐渐收回铸坯厚度，避免底甲边缘浮雕突断。
            fade=min(1,(1-t)/.055)
            fade=fade*fade*(3-2*fade)
            casting.vertex((x,-.007-float(relief_height(x,z))*fade,z),row,(.5+x/.18,.5+z/.15))
    for i in range(count):
        q=(i+1)%count
        casting.faces.append((center,1+i,1+q))
        for j in range(len(stations)-1):
            a=1+j*count
            casting.faces.append((a+i,a+count+i,a+count+q,a+q))
    back=len(casting.vertices)
    for p in outline:
        casting.vertex((p.x,.0015,p.y),row,(.5+p.x/.18,.5+p.y/.15))
    last=1+(len(stations)-1)*count
    for i in range(count):
        q=(i+1)%count
        casting.faces.append((last+i,back+i,back+q,last+q))
    casting.faces.append(tuple(reversed(range(back,back+count))))
    obj=casting.build(prefix+'_连续铸金兽面',c,mats['metal'],rig)
    obj['浮雕径向截面']=len(stations)
    obj['局部正面朝向']=[0,-1,0]
    obj['局部变换']=[list(v) for v in matrix@Matrix.Scale(scale,4)]
    objects.append(obj)
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.calc_loop_triangles()
    casting_tree=BVHTree.FromPolygons([v.co for v in obj.data.vertices],[tuple(t.vertices) for t in obj.data.loop_triangles],all_triangles=True)
    trim=Surface()
    inlay=Surface()
    teeth=Surface()

    def wire(surface,coords,radius,lift=0,closed=False):
        path=[casting_tree.ray_cast((x,-.15,z),(0,1,0),.20)[0]+Vector((0,-lift,0)) for x,z in coords]
        rings=[]
        for j,p in enumerate(path):
            tangent=(path[(j+1)%len(path)]-path[j-1]).normalized() if closed else (path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
            across=tangent.cross(Vector((0,-1,0))).normalized()
            depth=tangent.cross(across).normalized()
            rings.append((p,across*radius,depth*radius*.65))
        start=len(surface.vertices)
        surface.loft(rings,lambda j,a:row,10,cap=not closed)
        if closed:
            last=start+(len(path)-1)*10
            surface.faces.extend((last+i,last+(i+1)%10,start+(i+1)%10,start+i) for i in range(10))

    # 外缘采用铸坯自己的边界高度，内部线条才跟随浮雕曲面。
    rings=[]
    for i,p in enumerate(outline):
        tangent=(outline[(i+1)%count]-outline[i-1]).normalized()
        across=Vector((-tangent.y,0,tangent.x))
        rings.append(((p.x,-.007,p.y),across*.0011,Vector((0,.0008,0))))
    trim.loft(rings,lambda j,a:row,10,cap=False)
    trim.faces.extend(((count-1)*10+i,(count-1)*10+(i+1)%10,(i+1)%10,i) for i in range(10))
    for sign in [-1,1]:
        eye=[]
        for j in range(64):
            a=math.tau*j/64
            x=.045+.018*math.cos(a)
            z=.020+.12*(x-.045)+.0042*math.sin(a)
            eye.append((sign*x,z))
        wire(trim,eye,.0004,.00035,True)
        # 瞳孔是窄的玄铁镶条，不使用球形宝石替代兽目。
        wire(inlay,[(sign*(.046+.00015*math.sin(math.pi*j/12)),.017+.006*j/12) for j in range(13)],.00065,.0007)
        wire(inlay,[(sign*(.011+.0032*math.cos(math.tau*j/48)),-.017+.00165*math.sin(math.tau*j/48)) for j in range(48)],.00025,-.0001,True)
        path=interpolate_bezier(Vector((sign*.037,-.023,-.026)),Vector((sign*.044,-.036,-.038)),Vector((sign*.033,-.039,-.057)),Vector((sign*.022,-.032,-.058)),33)
        rings=[]
        for j,p in enumerate(path):
            t=j/32
            tangent=(path[min(j+1,32)]-path[max(j-1,0)]).normalized()
            normal=(Vector((0,1,0))-tangent*tangent.y).normalized()
            radius=.0042*(1-t)**.8+.00016
            rings.append((p,normal*radius,tangent.cross(normal).normalized()*radius))
        teeth.loft(rings,lambda j,a:row,16)
        for k in range(3):
            curve=interpolate_bezier(Vector((.034+.005*k,-.013-.009*k,0)),Vector((.050+.005*k,-.020-.009*k,0)),Vector((.070-.003*k,-.010-.009*k,0)),Vector((.068-.005*k,.003-.011*k,0)),33)
            wire(trim,[(sign*p.x,p.y) for p in curve],.00065,.00018)
        # 额角回纹收成圆弧，截面在整条路径上保持同一朝向。
        curl=[]
        for j in range(65):
            t=j/64
            a=.5+math.tau*1.1*t
            r=.009*(1-.72*t)
            curl.append((sign*(.063+r*math.cos(a)),.048+r*math.sin(a)))
        wire(trim,curl,.00070,.0003)
        for j in range(5):
            x=sign*(.018+.0030*j)
            z=-.028+.0012*(j%2)
            wire(inlay,[(x+.00025*math.cos(math.tau*k/16),z+.00025*math.sin(math.tau*k/16)) for k in range(16)],.00015,.00012,True)
    wire(inlay,[(.034*(2*j/64-1),-.041+.22*abs(.034*(2*j/64-1))) for j in range(65)],.00050,-.00015)
    for sign in [-1,1]:
        wire(trim,[(sign*(.003+.013*j/24),-.051-.003*math.sin(math.pi*j/24)) for j in range(25)],.00060,.0002)
    objects.extend([trim.build(prefix+'_圆钝鎏边与回纹',c,mats['gold'],rig),inlay.build(prefix+'_鼻孔口缝玄铁镶刻',c,mats['dark'],rig),teeth.build(prefix+'_渐收弯獠牙',c,mats['gold'],rig)])
    for obj in objects:
        obj.data.transform(matrix@Matrix.Scale(scale,4))
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        obj['运行时保留薄层']=True
    return objects
