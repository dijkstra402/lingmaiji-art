"""细化剑修梳理发束、发际和随骨骼运动的方向发纹。"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

from geometry import Surface


def groom(c,rig,tree,mats):
    shader=mats['hair'].node_tree.nodes.get('Principled BSDF')
    y,x=np.mgrid[0:512,0:512]/512
    phase=x*96+.10*np.sin(y*math.tau*3)+.025*np.sin(y*math.tau*11)
    fibers=.10*np.sin(phase*math.tau)+.035*np.sin(phase*math.tau*2)
    pixels=np.ones((512,512,4),dtype=np.float32)
    pixels[:,:,:3]=(np.array([.011,.008,.006])[None,None,:]*(1+fibers[:,:,None]))**(1/2.2)
    rng=np.random.default_rng(601)
    ends=rng.uniform(.900,.995,96)[np.floor(x*96).astype(int)]
    strand=np.clip((.5+.5*np.cos(phase*math.tau))/.58,0,1)
    alpha=np.maximum(np.clip((.900-y)/.060,0,1),strand*np.clip((ends-y)/.018,0,1))
    pixels[:,:,3]=alpha
    cards=pixels.copy()
    side_fade=np.clip(np.minimum(x,1-x)/.13,0,1)
    cards[:,:,3]*=side_fade*side_fade*(3-2*side_fade)
    roots=np.random.default_rng(602).uniform(.012,.075,96)[np.floor(x*96).astype(int)]
    cards[:,:,3]*=np.clip((y-roots)/.035,0,1)
    pixels=np.concatenate([pixels,cards],axis=1)
    dy,dx=np.gradient(fibers,1/512)
    normals=np.stack([-dx*.003,-dy*.003,np.ones_like(x)],axis=2)
    normals/=np.linalg.norm(normals,axis=2)[:,:,None]
    normal_pixels=np.ones_like(pixels)
    normal_pixels[:,:,:3]=np.tile(normals,(1,2,1))*.5+.5
    nodes=mats['hair'].node_tree.nodes
    nodes.remove(next(n for n in nodes if n.type=='TEX_IMAGE'))
    textures=[]
    for label,data,space in [('墨发_顺向底色',pixels,'sRGB'),('墨发_细丝法线',normal_pixels,'Non-Color')]:
        image=bpy.data.images.new(label,1024,512,alpha=space=='sRGB')
        image.colorspace_settings.name=space
        image.pixels.foreach_set(data.ravel())
        image.pack()
        texture=nodes.new('ShaderNodeTexImage')
        texture.image=image
        textures.append(texture)
    normal=nodes.new('ShaderNodeNormalMap')
    normal.inputs['Strength'].default_value=.28
    links=mats['hair'].node_tree.links
    links.new(textures[0].outputs['Color'],shader.inputs['Base Color'])
    links.new(textures[1].outputs['Color'],normal.inputs['Color'])
    links.new(normal.outputs['Normal'],shader.inputs['Normal'])
    shader.inputs['Roughness'].default_value=.67
    shader.inputs['Specular IOR Level'].default_value=.20
    feather=mats['hair'].copy()
    feather.name='墨发_发际绒层'
    feather['透明方式']='MASK'
    feather_shader=feather.node_tree.nodes.get('Principled BSDF')
    feather_texture=feather_shader.inputs['Base Color'].links[0].from_node
    cutoff=feather.node_tree.nodes.new('ShaderNodeMath')
    cutoff.operation='GREATER_THAN'
    cutoff.inputs[1].default_value=.5
    feather.node_tree.links.new(feather_texture.outputs['Alpha'],cutoff.inputs[0])
    feather.node_tree.links.new(cutoff.outputs[0],feather_shader.inputs['Alpha'])

    sideburns=next(o for o in c.objects if o.name.startswith('分层束发_鬓发_'))
    sideburns.data.materials[0]=feather
    eye=rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)
    for side,sign in enumerate([-1,1]):
        for j in range(25):
            t=j/24
            x=sign*(.080+.008*math.sin(t*math.pi))
            z=eye.z+.080-.135*t
            p,n,index,distance=tree.find_nearest(Vector((x,eye.y+.055-.025*t,z)))
            across=Vector((0,0,1)).cross(n).normalized()
            for i in range(5):
                target=p+across*(i/4-.5)*(.016*(1-t)**.9+.00010)
                hit,normal,index,distance=tree.find_nearest(target)
                sideburns.data.vertices[side*125+j*5+i].co=hit+normal*(.0012+.00015*math.sin(i/4*math.pi))
    for loop in sideburns.data.loops:
        index=loop.vertex_index%125
        sideburns.data.uv_layers.active.data[loop.index].uv=((513+index%5/4*510)/1024,index//5/24*.997)
    sideburns.data.update()

    for obj in list(c.objects):
        if obj.name.startswith(('分层束发_底发_','分层束发_梳理发束_','分层束发_发际细丝_','分层束发_盘绕发束_')):
            bpy.data.objects.remove(obj,do_unlink=True)
    center=Vector((eye.x,rig.data.bones['head'].tail_local.y+.010,eye.z+.02))

    def hairline(theta):
        return 1.45+.8*max(0,math.sin(theta))**4-.33*max(0,-math.sin(theta))+.12*math.exp(-((math.sin(theta)+.35)/.23)**2)+.012*math.sin(theta*3)

    def point(theta,phi,offset):
        direction=Vector((math.cos(theta)*math.sin(phi),math.sin(theta)*math.sin(phi),math.cos(phi)))
        p,n,index,distance=tree.ray_cast(center,direction,.4)
        return p+n*offset,n

    scalp=Surface()
    n,m=192,32
    for j in range(m+1):
        for i in range(n):
            theta=math.tau*i/n
            phi=.003+(hairline(theta)-.065+.002*math.sin(theta*53))*j/m
            scalp.vertex(point(theta,phi,.00070)[0],{'head':1},(i/n*12,j/m*.997))
    scalp.faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m) for i in range(n)]
    scalp.build('分层束发_底发_剑修',c,mats['hair'],rig)
    locks=Surface()
    for k in range(36):
        base=len(locks.vertices)
        origin=math.tau*k/36+.012*math.sin(k*2.3)
        for j in range(33):
            # 发际边缘加密，渐隐带必须在实心底发的轮廓之外收尖。
            t=(j/32)**2
            sweep=origin+.14*math.sin(origin)*t+.025*math.sin(t*math.tau)
            for i in range(7):
                u=i/6
                theta=sweep+(u-.5)*math.tau/36*1.12
                phi=.035+(hairline(theta)-.035)*(1-t)
                edge_span=.060/(hairline(theta)-.035)
                fade=.997-.157*t/edge_span if t<edge_span else .84*(1-t)/(1-edge_span)
                locks.vertex(point(theta,phi,.00095+.00030*math.sin(math.pi*u)*math.sin(math.pi*(.12+.8*t)))[0],{'head':1},((1+u*510)/1024,fade))
        locks.faces.extend((base+j*7+i,base+j*7+i+1,base+(j+1)*7+i+1,base+(j+1)*7+i) for j in range(32) for i in range(6))
    obj=locks.build('分层束发_梳理发束_剑修',c,feather,rig)
    obj['发束数量']=36
    wisps=Surface()
    for k,theta in enumerate(np.sort(rng.uniform(math.pi,math.tau,160))):
        points=[]
        for j in range(8):
            t=j/7
            phi=hairline(theta)-.01+(.035+.015*math.sin(k*3.7)**2)*t
            p,normal=point(theta+.004*math.sin(t*math.pi),phi,.0010*(1-t)+.00025)
            points.append((p,normal))
        rings=[]
        for j,(p,normal) in enumerate(points):
            t=j/7
            tangent=(points[min(j+1,7)][0]-points[max(j-1,0)][0]).normalized()
            radius=.000045*(1-t)**.7+.000008
            u=tangent.cross(normal).normalized()*radius
            rings.append((p,u,tangent.cross(u).normalized()*radius))
        wisps.loft(rings,lambda j,a:{'head':1},6)
    wisps.build('分层束发_发际细丝_剑修',c,mats['hair'],rig)

    bun_center=Vector((0,center.y,1.846))
    bun=next(o for o in c.objects if o.name.startswith('分层束发_盘髻内层_'))
    for j in range(25):
        phi=.003+(math.pi-.006)*j/24
        for i in range(48):
            theta=math.tau*i/48
            radius=1+.009*math.cos(theta*8+phi*3)
            bun.data.vertices[j*48+i].co=bun_center+Vector((.0357*math.sin(phi)*math.cos(theta)*radius,.0289*math.sin(phi)*math.sin(theta)*radius,.0328*math.cos(phi)))
    bun.data.update()
    coils=Surface()
    for k in range(24):
        base=len(coils.vertices)
        for j in range(33):
            t=j/32
            phi=.12+2.9*t
            for i in range(7):
                u=i/6
                theta=math.tau*k/24+1.2*t+(u-.5)*math.tau/24*1.08
                normal=Vector((math.sin(phi)*math.cos(theta),math.sin(phi)*math.sin(theta),math.cos(phi)))
                radius=1+.009*math.cos(theta*8+phi*3)
                p=bun_center+Vector((.0357*normal.x*radius,.0289*normal.y*radius,.0328*normal.z))
                coils.vertex(p+normal*(.00035+.00040*math.sin(math.pi*u)),{'head':1},(u,t))
        coils.faces.extend((base+j*7+i,base+(j+1)*7+i,base+(j+1)*7+i+1,base+j*7+i+1) for j in range(32) for i in range(6))
    coils.build('分层束发_盘绕发束_剑修',c,mats['hair'],rig)
    make_fringe(c,rig,tree,feather,mats['hair'])


def make_fringe(c,rig,tree,material,solid):
    fringe=Surface()
    fibers=Surface()
    rng=np.random.default_rng(1701)
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    body.data.calc_loop_triangles()
    triangles=[tuple(t.vertices) for t in body.data.loop_triangles]
    layer_points=[]
    layer_faces=[]
    for name in ['分层束发_底发_剑修','分层束发_梳理发束_剑修']:
        layer=c.objects[name].data
        layer.calc_loop_triangles()
        offset=len(layer_points)
        layer_points.extend(v.co[:] for v in layer.vertices)
        layer_faces.extend(tuple(offset+i for i in t.vertices) for t in layer.loop_triangles)
    layers=BVHTree.FromPolygons(layer_points,layer_faces,all_triangles=True)
    def project(probe):
        point,_,index,_=tree.find_nearest(probe)
        vertices=[body.data.vertices[i] for i in triangles[index]]
        normal=barycentric_transform(point,*[v.co for v in vertices],*[v.normal for v in vertices]).normalized()
        origin=point-normal*.003
        depth=0.
        # 同一射线上可能先后穿过底发和交叠梳束，根部贴合最外层。
        for _ in range(4):
            hit,_,_,_=layers.ray_cast(origin,normal,.008)
            if hit is None:
                break
            depth=max(depth,(hit-point).dot(normal))
            origin=hit+normal*.00001
        return point,normal,depth
    for side,sign,count in [('L',1,18),('R',-1,8)]:
        for k in range(count):
            q=k/(count-1)
            root_x=-.058+.074*q if side=='L' else -.062+.042*q
            controls=[Vector((root_x,-.064,1.810-.005*q)),
                      Vector((root_x+.009*sign,-.133,1.797-.004*math.sin(k*1.7))),
                      Vector((sign*(.010+.055*q),-.155,1.767-.012*q)),
                      Vector((sign*(.033+.051*q),-.140,1.741-.050*q+rng.uniform(-.002,.002)))]
            rows=[]
            weights=[]
            base=len(fringe.vertices)
            for j in range(33):
                t=j/32
                center=controls[0]*(1-t)**3+controls[1]*3*(1-t)**2*t+controls[2]*3*(1-t)*t*t+controls[3]*t**3
                point,normal,_=project(center)
                tangent=(controls[1]-controls[0])*(1-t)**2+(controls[2]-controls[1])*2*(1-t)*t+(controls[3]-controls[2])*t*t
                across=tangent.normalized().cross(normal).normalized()
                width=(.0048+.0011*math.sin(k*2.7))*math.sin(math.pi*(.08+.92*t))**.6+.00008
                head=max(0,1-t/.65)
                tip=max(0,(t-.65)/.35)*.7
                row={'head':head,f'hair_fringe0.{side}':1-head-tip,f'hair_fringe1.{side}':tip}
                weights.append(row)
                rows.append((point,normal,across,width))
                for i in range(5):
                    u=i/4
                    hit,n,depth=project(point+across*(u-.5)*width)
                    lift=max(.00130,depth+.00045)+.00007*(k%3)+.00015*math.sin(math.pi*t)+.00008*math.sin(math.pi*u)
                    fringe.vertex(hit+n*lift,row,((513+510*u)/1024,t*.997))
            fringe.faces.extend((base+j*5+i,base+j*5+i+1,base+(j+1)*5+i+1,base+(j+1)*5+i) for j in range(32) for i in range(4))
            for strand in range(2):
                rings=[]
                offset=rng.uniform(-.40,.40)
                for j in range(25,33):
                    point,normal,across,width=rows[j]
                    t=(j-25)/7
                    probe=point+across*(width*offset+.00035*math.sin(math.pi*t)*(1 if strand else -1))
                    hit,n,depth=project(probe)
                    radius=.000040*(1-t)**.7+.000006
                    direction=(rows[min(j+1,32)][0]-rows[max(j-1,0)][0]).normalized()
                    lateral=direction.cross(n).normalized()*radius
                    rings.append((hit+n*(max(.00140,depth+.00055)+.00035*(1-t)),lateral,direction.cross(lateral).normalized()*radius))
                start=len(fibers.vertices)
                fibers.loft(rings,lambda j,a:weights[25+j],3)
                fibers.uvs[start:]=[((32+4*u)/1024,.40+.01*v) for u,v in fibers.uvs[start:]]
    obj=fringe.build('剑修束发_侧扫前发',c,material,rig)
    obj['发束数量']=26
    obj=fibers.build('剑修束发_前发散丝',c,solid,rig)
    for polygon in obj.data.polygons:
        if len(polygon.vertices)!=3:
            continue
        for index,uv in zip(polygon.loop_indices,[(32/1024,.40),(36/1024,.40),(34/1024,.41)]):
            obj.data.uv_layers.active.data[index].uv=uv
