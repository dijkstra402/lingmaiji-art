"""按神灵实际头皮梳理窄束、分层鬓发和错落发际细丝。"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import barycentric_transform

from geometry import Surface


def refine_hair(c,rig,donor,skin,project,silver=False):
    solid=bpy.data.materials['蓐收_银灰束发' if silver else 'hair']
    feather=next(o.data.materials[0] for o in c.objects if o.name.startswith('分层束发_梳理发束_'))
    rng=np.random.default_rng(6217)
    y,x=np.mgrid[:512,:512]/512
    lane=np.floor(x*96).astype(int)
    offsets=rng.uniform(-.16,.16,96)[lane]
    phase=x*96+offsets+.09*np.sin(y*math.tau*2+lane*.61)+.025*np.sin(y*math.tau*7)
    fibers=(.12*np.sin(phase*math.tau)+.035*np.sin(phase*math.tau*2))*rng.uniform(.6,1.2,96)[lane]+rng.uniform(-.10,.10,96)[lane]
    bundles=.11*np.sin(math.tau*(3*x+.04*np.sin(y*math.tau)))+.06*np.sin(math.tau*(8*x-.03*np.cos(y*math.tau*2)))
    pixels=np.ones((512,512,4),dtype=np.float32)
    pixels[:,:,:3]=(np.asarray([.0048,.0038,.0030])[None,None,:]*(1+fibers[:,:,None]+bundles[:,:,None]))**(1/2.2)
    if silver:
        pixels[:,:,:3]=np.asarray([.32,.36,.40])[None,None,:]*(1+1.7*fibers+.8*bundles)[:,:,None]
    ends=rng.uniform(.905,.995,96)[lane]
    strand=np.clip((.5+.5*np.cos(phase*math.tau))/.58,0,1)
    pixels[:,:,3]=np.maximum(np.clip((.900-y)/.060,0,1),strand*np.clip((ends-y)/.018,0,1))
    cards=pixels.copy()
    lateral=np.clip(np.minimum(x,1-x)/.18,0,1)
    cards[:,:,3]*=lateral*lateral*(3-2*lateral)
    roots=rng.uniform(.012,.075,96)[lane]
    cards[:,:,3]*=np.clip((y-roots)/.035,0,1)
    dy,dx=np.gradient(fibers+.20*bundles,1/512)
    vectors=np.stack([-dx*.0008,-dy*.0008,np.ones_like(x)],axis=2)
    vectors/=np.linalg.norm(vectors,axis=2)[:,:,None]
    normal_pixels=np.ones((512,1024,4),dtype=np.float32)
    normal_pixels[:,:,:3]=np.tile(vectors,(1,2,1))*.5+.5
    for mat in [solid,feather]:
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=(.60 if mat==solid else .56) if silver else .50
        shader.inputs['Specular IOR Level'].default_value=.18 if silver else .08
        normal=shader.inputs['Normal'].links[0].from_node
        normal.inputs['Strength'].default_value=.32
    shader=solid.node_tree.nodes.get('Principled BSDF')
    texture=shader.inputs['Base Color'].links[0].from_node
    image=texture.image.copy() if silver else texture.image
    texture.image=image
    if silver:
        image.name='蓐收_银灰底发色'
    image.pixels.foreach_set(np.concatenate([pixels,cards],axis=1).astype(np.float32).ravel())
    image.pack()
    if silver:
        image=feather.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
        outer=np.concatenate([pixels,cards],axis=1)
        outer[:,:,:3]=np.asarray([.58,.62,.65])[None,None,:]*np.tile((1+1.7*fibers+.8*bundles),(1,2))[:,:,None]
        image.name='蓐收_银丝外层色'
        image.pixels.foreach_set(outer.astype(np.float32).ravel())
        image.pack()
    image=shader.inputs['Normal'].links[0].from_node.inputs['Color'].links[0].from_node.image
    image.pixels.foreach_set(normal_pixels.ravel())
    image.pack()
    for obj in list(c.objects):
        if obj.name.startswith(('分层束发_底发_','分层束发_梳理发束_','分层束发_发际细丝_','分层束发_鬓发_')):
            bpy.data.objects.remove(obj,do_unlink=True)
    eye=rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)
    center=Vector((eye.x,rig.data.bones['head'].tail_local.y+.010,eye.z+.02))
    donor.data.calc_loop_triangles()
    triangles=[tuple(t.vertices) for t in donor.data.loop_triangles]

    def sample(hit,index):
        a,b,d=[donor.data.vertices[i] for i in triangles[index]]
        normal=barycentric_transform(hit-a.co,Vector(),b.co-a.co,d.co-a.co,a.normal,b.normal,d.normal).normalized()
        return normal,project(hit)

    def point(theta,phi,lift):
        direction=Vector((math.cos(theta)*math.sin(phi),math.sin(theta)*math.sin(phi),math.cos(phi)))
        hit,_,index,_=skin.ray_cast(center,direction,.4)
        normal,row=sample(hit,index)
        return hit+normal*lift,normal,row

    def boundary(theta):
        return 1.45+.8*max(0,math.sin(theta))**4-.33*max(0,-math.sin(theta))+.045*math.exp(-((math.sin(theta)+.35)/.26)**2)+.012*math.sin(theta*3)

    # 仅整理盘髻底部，整体抬髻会让根部脱离承托发层。
    for obj in c.objects:
        if not obj.name.startswith(('分层束发_盘髻内层_','分层束发_盘绕发束_')):
            continue
        for vertex in obj.data.vertices:
            if vertex.co.z>=1.83:
                continue
            hit,_,_,_=skin.ray_cast((vertex.co.x,vertex.co.y,2),(0,0,-1),.5)
            vertex.co.z=max(vertex.co.z,hit.z+.0016)
        obj.data.update()

    scalp=Surface()
    for j in range(33):
        for i in range(192):
            theta=math.tau*i/192
            p,_,row=point(theta,.003+(boundary(theta)-.105+.0015*math.sin(theta*29))*j/32,.00065)
            scalp.vertex(p,row,(i/192*4,j/32*.997))
    scalp.faces=[(j*192+i,(j+1)*192+i,(j+1)*192+(i+1)%192,j*192+(i+1)%192) for j in range(32) for i in range(192)]
    scalp.build('分层束发_底发_剑修',c,solid,rig)

    locks=Surface()
    for k in range(64):
        base=len(locks.vertices)
        origin=math.tau*k/64+.009*math.sin(k*2.3)
        for j in range(33):
            t=(j/32)**2
            sweep=origin+.13*math.sin(origin)*t+.021*math.sin(t*math.tau+k*.19)
            for i in range(7):
                u=i/6
                theta=sweep+(u-.5)*math.tau/64*(1.13+.025*math.sin(k*2.7))
                end=boundary(theta)+(.018*math.sin(k*2.3)+.009*math.sin(k*5.2) if silver else 0)
                phi=.035+(end-.035)*(1-t)
                span=.085/(end-.035)
                fade=.997-.157*t/span if t<span else .84*(1-t)/(1-span)
                lift=.00090+.00022*math.sin(math.pi*u)**1.4*(.45+.55*math.sin(math.pi*(.12+.8*t)))+.000025*(k%5)
                p,_,row=point(theta,phi,lift)
                locks.vertex(p,row,((1+(k%4)*128+u*125)/1024,fade))
        locks.faces.extend((base+j*7+i,base+j*7+i+1,base+(j+1)*7+i+1,base+(j+1)*7+i) for j in range(32) for i in range(6))
    obj=locks.build('分层束发_梳理发束_剑修',c,feather,rig)
    obj['发束数量']=64
    obj['发际渐隐角度']=.085

    wisps=Surface()
    for k,theta in enumerate(np.sort(rng.uniform(math.pi,math.tau,320))):
        rings=[]
        rows=[]
        points=[]
        normals=[]
        radius=rng.uniform(.000020,.000040)
        length=.055+.026*rng.random()
        for j in range(8):
            t=j/7
            phi=boundary(theta)-.05+length*t
            p,n,row=point(theta+.0035*math.sin(math.pi*t)*(1 if k%2 else -1),phi,.00110*(1-t)**1.6+.00025)
            points.append(p)
            normals.append(n)
            rows.append(row)
        for j,p in enumerate(points):
            t=j/7
            tangent=(points[min(j+1,7)]-points[max(j-1,0)]).normalized()
            lateral=tangent.cross(normals[j]).normalized()
            r=radius*(1-t)**.8+.000004
            rings.append((p,lateral*r,tangent.cross(lateral).normalized()*r))
        start=len(wisps.vertices)
        wisps.loft(rings,lambda j,a:rows[j],4)
        wisps.uvs[start:]=[((32+(i%4)*.4)/1024,(200+(i//4)*.4)/512) for i in range(len(wisps.vertices)-start)]
    obj=wisps.build('分层束发_发际细丝_剑修',c,solid,rig)
    for polygon in obj.data.polygons:
        if len({i//4 for i in polygon.vertices})!=1:
            continue
        for i in polygon.loop_indices:
            angle=obj.data.loops[i].vertex_index%4*math.tau/4
            obj.data.uv_layers.active.data[i].uv=((34+.6*math.cos(angle))/1024,(204+.6*math.sin(angle))/512)
    obj['细丝数量']=320

    sideburns=Surface()
    for sign in [-1,1]:
        for k in range(4):
            base=len(sideburns.vertices)
            for j in range(33):
                t=j/32
                length=.074+.008*math.sin(k*2.4) if silver else .129
                probe=Vector((sign*(.079+.007*math.sin(math.pi*t)),eye.y+.055-.026*t,eye.z+(.060 if silver else .080)-length*t+(k-1.5)*.0008*t))
                anchor,_,index,_=skin.find_nearest(probe)
                normal,_=sample(anchor,index)
                across=Vector((0,0,1)).cross(normal).normalized()
                width=((.0027 if silver else .0054)+(.00025 if silver else .0005)*math.sin(k*2.8))*(1-t)**.85+(.00005 if silver else .00008)
                for i in range(5):
                    u=i/4
                    hit,_,index,_=skin.find_nearest(anchor+across*((k-1.5)*(.0017 if silver else .0027)+(u-.5)*width))
                    normal,row=sample(hit,index)
                    sideburns.vertex(hit+normal*(.00095+.00022*math.sin(math.pi*u)+.00003*k),row,((513+u*510)/1024,t*.997))
            sideburns.faces.extend((base+j*5+i,base+(j+1)*5+i,base+(j+1)*5+i+1,base+j*5+i+1) for j in range(32) for i in range(4))
    obj=sideburns.build('分层束发_鬓发_剑修',c,feather,rig)
    obj['鬓发束数']=8
