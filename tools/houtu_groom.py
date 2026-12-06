"""按后土真实头皮制作错落发际与扁椭圆交叠盘髻。"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import barycentric_transform

from geometry import Surface,stroke
from zhurong_costume import reference


def groom(c,rig,body):
    pin_material=c.objects['束发玉簪_成女细簪芯'].data.materials[0]
    jade_material=c.objects['束发玉簪_成女圆钝玉端'].data.materials[0]
    for obj in list(c.objects):
        if obj.name.startswith(('分层束发_','束发玉簪_成女')):
            bpy.data.objects.remove(obj,do_unlink=True)
    masks=[m for m in body.modifiers if m.type=='MASK']
    visibility=[m.show_viewport for m in masks]
    for modifier in masks:
        modifier.show_viewport=False
    bpy.context.view_layer.update()
    donor,project,tree,_points,_weights=reference(body,rig)
    for modifier,visible in zip(masks,visibility):
        modifier.show_viewport=visible
    donor.data.calc_loop_triangles()
    triangles=[tuple(t.vertices) for t in donor.data.loop_triangles]
    solid=bpy.data.materials['hair']
    feather=bpy.data.materials['墨发_发际绒层']
    rng=np.random.default_rng(12037)
    y,x=np.mgrid[:512,:512]/512
    lane=np.floor(x*96).astype(int)
    phase=x*96+rng.uniform(-.12,.12,96)[lane]+.07*np.sin(y*math.tau*3+lane*.47)
    fibers=.13*np.sin(phase*math.tau)+.034*np.sin(phase*math.tau*2)+rng.uniform(-.09,.09,96)[lane]
    bundles=.10*np.cos(math.tau*(x*4+.025*np.sin(y*math.tau)))
    pixels=np.ones((512,512,4),dtype=np.float32)
    pixels[:,:,:3]=(np.asarray([.0085,.0060,.0043])[None,None,:]*(1+fibers[:,:,None]+bundles[:,:,None]))**(1/2.2)
    ends=rng.uniform(.912,.996,96)[lane]
    strand=np.clip((.5+.5*np.cos(phase*math.tau))/.60,0,1)
    pixels[:,:,3]=np.maximum(np.clip((.905-y)/.065,0,1),strand*np.clip((ends-y)/.020,0,1))
    cards=pixels.copy()
    side=np.clip(np.minimum(x,1-x)/.16,0,1)
    cards[:,:,3]*=side*side*(3-2*side)
    roots=rng.uniform(.012,.065,96)[lane]
    cards[:,:,3]*=np.clip((y-roots)/.035,0,1)
    dy,dx=np.gradient(fibers+.25*bundles,1/512)
    normals=np.stack((-dx*.0011,-dy*.0011,np.ones_like(x)),axis=2)
    normals/=np.linalg.norm(normals,axis=2)[:,:,None]
    normal_pixels=np.ones((512,1024,4),dtype=np.float32)
    normal_pixels[:,:,:3]=np.tile(normals,(1,2,1))*.5+.5
    shader=solid.node_tree.nodes.get('Principled BSDF')
    color_image=shader.inputs['Base Color'].links[0].from_node.image
    color_image.pixels.foreach_set(np.concatenate([pixels,cards],axis=1).ravel())
    color_image.pack()
    normal_image=shader.inputs['Normal'].links[0].from_node.inputs['Color'].links[0].from_node.image
    normal_image.pixels.foreach_set(normal_pixels.ravel())
    normal_image.pack()
    for material in [solid,feather]:
        shader=material.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=.54
        shader.inputs['Specular IOR Level'].default_value=.10
        shader.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=.28
    eye=(rig.data.bones['eye.L'].head_local+rig.data.bones['eye.R'].head_local)/2
    center=Vector((0,rig.data.bones['head'].tail_local.y+.012,eye.z+.016))

    def boundary(theta):
        return 1.43+.78*max(0,math.sin(theta))**4-.37*max(0,-math.sin(theta))+.035*math.sin(theta*2)+.014*math.cos(theta*5)

    def point(theta,phi,lift):
        direction=Vector((math.cos(theta)*math.sin(phi),math.sin(theta)*math.sin(phi),math.cos(phi)))
        p,_,index,_=tree.ray_cast(center,direction,.35)
        a,b,d=[donor.data.vertices[i] for i in triangles[index]]
        normal=barycentric_transform(p-a.co,Vector(),b.co-a.co,d.co-a.co,a.normal,b.normal,d.normal).normalized()
        return p+normal*lift,normal,project(p)

    scalp=Surface()
    for j in range(33):
        for i in range(192):
            theta=math.tau*i/192
            p,_,row=point(theta,.003+(boundary(theta)-.086)*j/32,.00070)
            scalp.vertex(p,row,(i/192*4,j/32*.84))
    scalp.faces=[(j*192+i,(j+1)*192+i,(j+1)*192+(i+1)%192,j*192+(i+1)%192) for j in range(32) for i in range(192)]
    scalp.build('分层束发_成女贴伏底发',c,solid,rig)
    locks=Surface()
    for k in range(72):
        base=len(locks.vertices)
        origin=math.tau*k/72+.009*math.sin(k*2.3)
        for j in range(41):
            t=(j/40)**2
            for i in range(7):
                u=i/6
                theta=origin+.12*math.sin(origin)*t+(u-.5)*math.tau/72*1.14
                end=boundary(theta)+.012*math.sin(k*2.3)+.006*math.sin(k*5.2)
                span=.082/(end-.045)
                fade=.997-.157*t/span if t<span else .84*(1-t)/(1-span)
                p,_,row=point(theta,.045+(end-.045)*(1-t),.00095+.00020*math.sin(u*math.pi))
                locks.vertex(p,row,((1+(k%4)*128+u*125)/1024,fade))
        locks.faces.extend((base+j*7+i,base+j*7+i+1,base+(j+1)*7+i+1,base+(j+1)*7+i) for j in range(40) for i in range(6))
    obj=locks.build('分层束发_成女顺梳发束',c,feather,rig)
    obj['发束数量']=72
    obj['发际渐隐角度']=.082
    wisps=Surface()
    for theta in np.sort(rng.uniform(math.pi,math.tau,320)):
        points=[]
        rows=[]
        for j in range(8):
            t=j/7
            p,n,row=point(theta+.003*math.sin(t*math.pi),boundary(theta)-.03+.067*t,.0011*(1-t)+.00018)
            points.append((p,n))
            rows.append(row)
        rings=[]
        radius=rng.uniform(.000025,.000038)
        for j,(p,n) in enumerate(points):
            tangent=(points[min(j+1,7)][0]-points[max(j-1,0)][0]).normalized()
            across=tangent.cross(n).normalized()*(radius*(1-j/7)**.8+.000004)
            rings.append((p,across,tangent.cross(across).normalized()*across.length))
        start=len(wisps.vertices)
        wisps.loft(rings,lambda j,a:rows[j],4)
        wisps.uvs[start:]=[((32+(i%4)*.4)/1024,(200+(i//4)*.4)/512) for i in range(len(wisps.vertices)-start)]
    obj=wisps.build('分层束发_发际细丝_成女',c,solid,rig)
    for polygon in obj.data.polygons:
        if len({i//4 for i in polygon.vertices})!=1:
            continue
        for loop in polygon.loop_indices:
            angle=obj.data.loops[loop].vertex_index%4*math.tau/4
            obj.data.uv_layers.active.data[loop].uv=((34+.6*math.cos(angle))/1024,(204+.6*math.sin(angle))/512)
    obj['细丝数量']=320
    for sign,side in [(1,'L'),(-1,'R')]:
        strands=Surface()
        for k in range(4):
            base=len(strands.vertices)
            for j in range(33):
                t=j/32
                theta=(-.26 if sign==1 else math.pi+.26)+sign*(.018*k+.045*t)
                phi=1.15+(.33+.014*math.sin(k*2.4))*t
                for i in range(5):
                    u=i/4
                    p,_,row=point(theta+(u-.5)*(.055*(1-t)**.85+.0008),phi,.00105+.00012*math.sin(u*math.pi)+k*.000025)
                    strands.vertex(p,row,((513+u*510)/1024,t*.997))
            strands.faces.extend((base+j*5+i,base+(j+1)*5+i,base+(j+1)*5+i+1,base+j*5+i+1) for j in range(32) for i in range(4))
        obj=strands.build('分层束发_成女耳侧细束.'+side,c,feather,rig)
        obj['远景移除']=True
    bun_center=Vector((0,center.y+.058,1.714))
    radii=Vector((.052,.029,.034))
    bun=Surface()
    n,m=96,32
    for j in range(m+1):
        phi=.004+(math.pi-.008)*j/m
        for i in range(n):
            theta=math.tau*i/n
            p=bun_center+Vector((radii.x*math.sin(phi)*math.cos(theta),radii.y*math.sin(phi)*math.sin(theta),radii.z*math.cos(phi)))
            bun.vertex(p,{'head':1},(i/n*2,j/m*.84))
    bun.faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m) for i in range(n)]
    bun.faces.extend([tuple(range(n)),tuple(m*n+i for i in reversed(range(n)))])
    shift=0.
    for p in bun.vertices:
        hit=tree.ray_cast(Vector((p[0],.35,p[2])),Vector((0,-1,0)),.7)[0]
        if hit is not None:
            shift=max(shift,hit.y+.0015-p[1])
    bun_center.y+=shift
    bun.vertices=[(p[0],p[1]+shift,p[2]) for p in bun.vertices]
    obj=bun.build('分层束发_成女后盘髻内芯',c,solid,rig)
    for polygon in obj.data.polygons[-2:]:
        for loop in polygon.loop_indices:
            angle=obj.data.loops[loop].vertex_index%n*math.tau/n
            obj.data.uv_layers.active.data[loop].uv=(.25+.04*math.cos(angle),.40+.04*math.sin(angle))
    obj['盘髻中心']=list(bun_center)
    coils=Surface()
    for k in range(24):
        base=len(coils.vertices)
        for j in range(49):
            t=j/48
            phi=.045+(math.pi-.09)*t
            for i in range(7):
                u=i/6
                theta=math.tau*k/24+1.75*t+.025*math.sin(k*2.3)*math.sin(math.pi*t)+(u-.5)*math.tau/24*1.03
                normal=Vector((math.sin(phi)*math.cos(theta)/radii.x,math.sin(phi)*math.sin(theta)/radii.y,math.cos(phi)/radii.z)).normalized()
                p=bun_center+Vector((radii.x*math.sin(phi)*math.cos(theta),radii.y*math.sin(phi)*math.sin(theta),radii.z*math.cos(phi)))
                lift=.00045+(.0010+.00028*math.sin(k*2.7))*math.sin(math.pi*u)**1.3*math.sin(math.pi*t)**.55
                coils.vertex(p+normal*lift,{'head':1},((1+(k%4)*128+u*125)/1024,t*.84))
        coils.faces.extend((base+j*7+i,base+(j+1)*7+i,base+(j+1)*7+i+1,base+j*7+i+1) for j in range(48) for i in range(6))
    obj=coils.build('分层束发_成女交叠盘髻',c,solid,rig)
    obj['交叠发束数']=24
    pin=Surface()
    stroke(pin,[bun_center+Vector((x,-.002,-.004+.002*math.sin(x/.07*math.pi))) for x in np.linspace(-.069,.073,65)],.0014,lambda j:{'head':1},12)
    pin.build('束发玉簪_成女细簪芯',c,pin_material,rig)
    jade=Surface()
    for sign in [-1,1]:
        rings=[]
        for j in range(17):
            t=j/16
            radius=.00035+.0037*math.sin(t*math.pi)**.75
            rings.append((bun_center+Vector((sign*(.071+(t-.5)*.015),-.002,-.004)),(0,radius,0),(0,0,radius*.75)))
        jade.loft(rings,lambda j,a:{'head':1},24)
    jade.build('束发玉簪_成女圆钝玉端',c,jade_material,rig)
    data=donor.data
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(data)
