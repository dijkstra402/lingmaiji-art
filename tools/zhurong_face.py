"""塑造火神骨相，沿实际眉骨梳理神灵的疏密渐变眉毛。"""
import math

import bpy
import numpy as np
from geometry import Surface


def refine_identity(body):
    mesh=body.data
    base=np.asarray([v.co[:] for v in mesh.vertices])
    x,y,z=base.T
    ax=abs(x)
    influence=np.ones(len(base))
    for field in [(-.075-y)/.045,(z-1.575)/.025,(1.755-z)/.020,
                  np.maximum((abs(ax-.033)-.028)/.010,(abs(z-1.7025)-.031)/.012),
                  np.maximum((ax-.044)/.012,(abs(z-1.620)-.027)/.012)]:
        t=np.clip(field,0,1)
        influence*=t*t*(3-2*t)
    jaw=np.exp(-((z-1.600)/.030)**2)*np.clip((ax-.020)/.035,0,1)
    cheek=np.exp(-((ax-.061)/.019)**2-((z-1.657)/.022)**2)
    arch=np.exp(-((ax-.064)/.021)**2-((z-1.676)/.016)**2)
    bridge=np.exp(-(x/.015)**2-((z-1.671)/.035)**2)
    shift=np.column_stack((np.sign(x)*(.0045*jaw+.0006*arch-.0008*cheek),
                           .0018*cheek-.0012*arch-.0013*bridge-.0007*jaw,
                           -.0008*jaw))*influence[:,None]
    # 同一骨相差量同时作用于中立和合睑笼形，保留原来的闭眼接触。
    for key in mesh.shape_keys.key_blocks:
        points=np.asarray([v.co[:] for v in key.data])
        key.data.foreach_set('co',(points+shift).astype(np.float32).ravel())
    mesh.vertices.foreach_set('co',(base+shift).astype(np.float32).ravel())
    mesh.update()
    body['头脸造型']='宽下颌、颧颊转折和鼻梁承托，眼睑与口唇核心保留连续拓扑'


def refine_brows(c,rig,skin,project,silver=False,feminine=False):
    material=bpy.data.materials['eyebrow']
    shader=material.node_tree.nodes.get('Principled BSDF')
    texture=shader.inputs['Base Color'].links[0].from_node
    for obj in list(c.objects):
        if obj.name.startswith('剑修眉形_'):
            bpy.data.objects.remove(obj,do_unlink=True)
    # 睫缘沿用左下角实色区，只有火神缩短图集时调整原 UV。
    for obj in c.objects:
        if not silver and not feminine and obj.name.startswith('剑修眼睑_'):
            for loop in obj.data.uv_layers.active.data:
                loop.uv.y*=2
    rng=np.random.default_rng(2819 if silver else 2803)
    factor=2 if silver or feminine else 1
    scale=2*factor
    pixels=np.zeros((256*scale,512*scale,4),dtype=np.float32)
    pixels[:,:,:3]=(.22,.24,.25) if silver else (.15,.102,.072)
    for _ in range(1160 if silver else 940):
        s=rng.uniform(.005,.99)
        root=rng.uniform(.02,.53)
        ds=min(.997-s,rng.uniform(.011,.021)+s*rng.uniform(.025,.039))
        dv=min(.98-root,rng.uniform(.46,.76)*(1-.55*s))
        if silver:
            ds=min(.997-s,(.006+.047*s)*rng.uniform(.7,1.3))
            dv=min(.98-root,rng.uniform(.42,.72)*(1-.70*s))
            if s>.15 and root>.3 and rng.random()<.18:
                dv=-root*.65
        curl=rng.uniform(-.035,.055)
        color=np.array((.20,.22,.23) if silver else (.14,.091,.061))*rng.uniform(.80,1.32)
        radius=scale*rng.uniform(.48,.67)
        for j in range(15):
            a,b=j/15,(j+1)/15
            points=[((1.5+509*(s+ds*t+.0035*math.sin(math.pi*t)))*scale,
                     (8.5+239*(root+dv*t+curl*math.sin(math.pi*t)))*scale) for t in [a,b]]
            start,end=np.array(points)
            delta=end-start
            left=max(0,int(min(start[0],end[0])-radius-1))
            right=min(512*scale,int(max(start[0],end[0])+radius+2))
            bottom=max(8*scale,int(min(start[1],end[1])-radius-1))
            top=min(248*scale,int(max(start[1],end[1])+radius+2))
            y,x=np.mgrid[bottom:top,left:right]
            along=np.clip(((x-start[0])*delta[0]+(y-start[1])*delta[1])/np.dot(delta,delta),0,1)
            t=a+(b-a)*along
            distance=np.sqrt((x-start[0]-delta[0]*along)**2+(y-start[1]-delta[1]*along)**2)
            coverage=np.clip(radius*(.97-.73*t)+.5-distance,0,1)
            coverage*=np.minimum(1,t*12+.5)*np.minimum(1,(1-t)*10+.08)
            section=pixels[bottom:top,left:right]
            paint=color[None,None,:]*(.78+.60*t)[:,:,None] if silver else color
            section[:,:,:3]=section[:,:,:3]*(1-coverage[:,:,None])+paint*coverage[:,:,None]
            section[:,:,3]=1-(1-section[:,:,3])*(1-coverage)
    pixels=pixels.reshape(256*factor,2,512*factor,2,4).mean(axis=(1,3))
    pixels[:4*factor,:4*factor]=(.11,.12,.13,1) if silver else (.14,.091,.061,1)
    image=bpy.data.images.new('成女_疏密眉丝图集' if feminine else ('蓐收_银灰交错眉丝' if silver else '祝融_疏密眉丝图集'),512*factor,256*factor,alpha=True)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    texture.image=image
    shader.inputs['Roughness'].default_value=.80
    shader.inputs['Specular IOR Level'].default_value=.16
    eye=rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)

    def sample(sign,s,v,lift):
        width=.0003+(.0085 if silver else .0070)*math.sin(math.pi*(.02+.96*s))**.70*(1-.38*s)
        z=eye.z+.0192+(.0045 if silver else .009)*s+.0018*math.sin(math.pi*s)+(v-.5)*width
        x=sign*(.012+.060*s)
        if feminine:
            width=.0002+.0040*math.sin(math.pi*(.02+.96*s))**.70*(1-.42*s)
            z=eye.z+.0205+.003*s+.0045*math.sin(math.pi*s)+(v-.5)*width
            x=sign*(.010+.054*s)
        point,normal,_,_=skin.ray_cast((x,-.35,z),(0,1,0),.6)
        return point+normal*lift,project(point),normal

    cards,fibers=Surface(),Surface()
    for sign in [1,-1]:
        base=len(cards.vertices)
        for j in range(65):
            s=j/64
            for k in range(9):
                point,row,_=sample(sign,s,k/8,.00035)
                cards.vertex(point,row,((1.5+509*s)/512,(8.5+239*k/8)/256))
        for j in range(64):
            for k in range(8):
                a=base+j*9+k
                face=(a,a+9,a+10,a+1)
                cards.faces.append(face if sign==1 else tuple(reversed(face)))
        for _ in range(144 if silver or feminine else 88):
            s=rng.uniform(.015,.94)
            root=rng.uniform(.04,.48)
            ds=rng.uniform(.013,.021)+s*rng.uniform(.027,.040)
            dv=min(.98-root,rng.uniform(.43,.73)*(1-.55*s))
            if silver:
                ds=(.006+.047*s)*rng.uniform(.7,1.3)
                dv=min(.98-root,rng.uniform(.42,.72)*(1-.70*s))
                if s>.15 and root>.3 and rng.random()<.18:
                    dv=-root*.65
            curl=rng.uniform(-.03,.05)
            radius=rng.uniform(.000023,.000035)
            points=[]
            rows=[]
            normals=[]
            for k in range(6):
                t=k/5
                point,row,normal=sample(sign,s+ds*t+.0035*math.sin(math.pi*t),root+dv*t+curl*math.sin(math.pi*t),.00044+.00010*math.sin(math.pi*t))
                points.append(point)
                rows.append(row)
                normals.append(normal)
            length=sum((points[k+1]-points[k]).length for k in range(5))
            if length>.0038:
                factor=.0035/length
                for k in range(6):
                    t=k/5*factor
                    points[k],rows[k],normals[k]=sample(sign,s+ds*t+.0035*math.sin(math.pi*t),root+dv*t+curl*math.sin(math.pi*t),.00044+.00010*math.sin(math.pi*t))
            rings=[]
            for k,point in enumerate(points):
                tangent=(points[min(k+1,5)]-points[max(0,k-1)]).normalized()
                across=tangent.cross(normals[k]).normalized()
                thickness=radius*(1-.82*(k/5)**1.3)
                rings.append((point,across*thickness,tangent.cross(across)*thickness))
            fibers.loft(rings,lambda j,a:rows[j],4)
    card=cards.build('剑修眉形_底色',c,material,rig)
    card['造型']='眉头疏立，眉身顺眉骨交错，眉尾收尖'
    obj=fibers.build('剑修眉形_细丝',c,material,rig)
    for loop in obj.data.uv_layers.active.data:
        u,v=loop.uv
        loop.uv=((.5+2*u)/(512*factor),(.5+2*v)/(256*factor))
    obj['细丝说明']='独立渐细实体，共用面部插值权重，仅近景保留'
    if feminine:
        for lashes in [o for o in c.objects if o.name.startswith('剑修眼睑_')]:
            for loop in lashes.data.uv_layers.active.data:
                loop.uv=(1.5/1024,1.5/512)
