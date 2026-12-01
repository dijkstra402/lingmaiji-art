"""沿真实胸背甲和衣肩裁制双肩承重革带，收边、扣舌和铆钉共用已有材质。"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from geometry import Surface,stroke
from human_topology import normalized,surface_projector


def grain_leather(material):
    nodes=material.node_tree.nodes
    shader=nodes.get('Principled BSDF')
    x,y=np.meshgrid(np.arange(256)/256*26,np.arange(256)/256*26)
    rng=np.random.default_rng(2901)
    jitter=rng.uniform(.13,.87,(26,26,2))
    ix,iy=x.astype(int),y.astype(int)
    neighbors=[]
    for j in [-1,0,1]:
        for i in [-1,0,1]:
            centers=jitter[(iy+j)%26,(ix+i)%26]
            neighbors.append((x-ix-i-centers[:,:,0])**2+(y-iy-j-centers[:,:,1])**2*.77)
    near=np.sqrt(np.partition(np.stack(neighbors),1,axis=0)[:2])
    pores=np.exp(-((near[1]-near[0])/.078)**2)
    fine=rng.normal(0,.026,(256,256))
    height=.17*(1-pores)+fine
    base=np.asarray(shader.inputs['Base Color'].default_value[:3])
    for normal in [False,True]:
        rgba=np.ones((256,256,4),dtype=np.float32)
        if normal:
            v=np.stack((np.roll(height,1,axis=1)-np.roll(height,-1,axis=1),
                        np.roll(height,1,axis=0)-np.roll(height,-1,axis=0),np.full_like(height,1.5)),axis=2)
            rgba[:,:,:3]=.5+.5*v/np.linalg.norm(v,axis=2)[:,:,None]
        if not normal:
            rgba[:,:,:3]=(base[None,None,:]*(1.1-.135*pores+fine)[:,:,None])**(1/2.2)
        image=bpy.data.images.new('镇脉_鞣革'+('_切线法线' if normal else '_底色'),256,256,alpha=False)
        image.colorspace_settings.name='Non-Color' if normal else 'sRGB'
        image.pixels.foreach_set(rgba.ravel())
        image.pack()
        texture=nodes.new('ShaderNodeTexImage')
        texture.image=image
        if normal:
            mapped=nodes.new('ShaderNodeNormalMap')
            mapped.inputs['Strength'].default_value=.48
            material.node_tree.links.new(texture.outputs['Color'],mapped.inputs['Color'])
            material.node_tree.links.new(mapped.outputs['Normal'],shader.inputs['Normal'])
        if not normal:
            material.node_tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])


def build_harness(c,rig):
    coat=c.objects['守脉袍_交领上衣']
    graph=bpy.context.evaluated_depsgraph_get()
    trees=[]
    for obj in [coat,c.objects['神将甲_弧面胸甲'],c.objects['神将甲_后背护板']]:
        mesh=obj.evaluated_get(graph).data
        mesh.calc_loop_triangles()
        trees.append(BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True))
    coat.data.calc_loop_triangles()
    rows=[{coat.vertex_groups[g.group].name:g.weight for g in v.groups} for v in coat.data.vertices]
    project,_=surface_projector(coat,rows,[tuple(t.vertices) for t in coat.data.loop_triangles])
    leather=bpy.data.materials['镇脉_鞣革']
    grain_leather(leather)
    n,m=57,9
    for sign,side in [(1,'L'),(-1,'R')]:
        centers=[]
        rays=[]
        weights=[]
        radius=np.empty((n,m))
        plates=np.zeros((n,m),dtype=bool)
        for j in range(n):
            t=j/(n-1)
            angle=math.radians(8+162*t)
            d=Vector((0,-math.cos(angle),math.sin(angle)))
            rays.append(d)
            half=.021*(.80+.20*min(1,4*t,4*(1-t)))
            centers.append([])
            weights.append([])
            for k in range(m):
                u=2*k/(m-1)-1
                x=sign*(.109+.006*math.sin(angle)+.004*math.cos(angle)+u*half)
                anchor=Vector((x,-.012,1.356))
                centers[j].append(anchor)
                hit=trees[0].ray_cast(anchor+d*.50,-d,.50)[0]
                weights[j].append(project(hit))
                plate=trees[1 if t<.5 else 2].ray_cast(anchor+d*.50,-d,.50)[0]
                plates[j,k]=plate is not None and (plate-hit).dot(d)>0
                surface=plate if plates[j,k] else hit
                radius[j,k]=(surface-anchor).length
        # 皮革在甲口与衣面的高差间连续受拉，不追随硬甲末端的垂直断面。
        limit=radius.copy()
        for _ in range(16):
            radius[1:-1]=np.maximum(limit[1:-1],.5*(radius[:-2]+radius[2:]))
        points=[]
        for j in range(n):
            points.append([])
            for k in range(m):
                dist=int(min(abs(np.flatnonzero(plates[:,k])-j)))
                blend=min(1,dist/8)
                blend=blend*blend*(3-2*blend)
                row={name:w*blend for name,w in weights[j][k].items()}
                row['spine01']=row.get('spine01',0)+1-blend
                weights[j][k]=normalized(row)
                # 胸甲上口的外侧留出摆臂余量，内侧贴紧锁骨。
                ease=.0044*math.exp(-((j/(n-1)-.194)/.041)**2)*(.35+.65*(k/(m-1))**2)
                points[j].append(centers[j][k]+rays[j]*(radius[j,k]+.0021+ease))

        def at(t,u,lift):
            along=min(n-1,max(0,t*(n-1)))
            across=min(m-1,max(0,(u+1)*(m-1)/2))
            j,k=min(n-2,math.floor(along)),min(m-2,math.floor(across))
            f,g=along-j,across-k
            position=points[j][k].lerp(points[j][k+1],g).lerp(points[j+1][k].lerp(points[j+1][k+1],g),f)
            row={}
            for a,b,w in [(j,k,(1-f)*(1-g)),(j,k+1,(1-f)*g),(j+1,k,f*(1-g)),(j+1,k+1,f*g)]:
                for name,value in weights[a][b].items():
                    row[name]=row.get(name,0)+value*w
            return position+rays[j].lerp(rays[j+1],f).normalized()*lift,normalized(row)

        # 截面由反革衬底、收细的油封切边及外侧厚皮一体闭合。
        profile=[(-.93,0),(-.74,0),(-.50,0),(-.25,0),(0,0),(.25,0),(.50,0),(.74,0),(.93,0),(1,.0007),(1,.0017),(.94,.0021),(.86,.0021),
                 (.86,.0035),(.74,.0042),(.50,.00442),(.25,.00456),(0,.0046),(-.25,.00456),(-.50,.00442),(-.74,.0042),(-.86,.0035),
                 (-.86,.0021),(-.94,.0021),(-1,.0017),(-1,.0007)]
        strap=Surface()
        for j in range(n):
            for u,h in profile:
                p,row=at(j/(n-1),u,h)
                strap.vertex(p,row,(.5+u*.43,j/(n-1)*9))
        count=len(profile)
        for j in range(n-1):
            for k in range(count):
                q=(k+1)%count
                strap.faces.append((j*count+k,j*count+q,(j+1)*count+q,(j+1)*count+k))
        strap.faces.extend([tuple(reversed(range(count))),tuple((n-1)*count+k for k in range(count))])
        if sign>0:
            strap.faces=[tuple(reversed(face)) for face in strap.faces]
        obj=strap.build('神将甲_跨肩承重革带.'+side,c,leather,rig)
        obj['层次']='反革衬底、油封切边与鞣革主带'
        obj['截面顶点数']=count
        obj['衬底中线序号']=4
        obj['沿肩截面数']=n
        stitches=Surface()
        for u in [-.69,.69]:
            for i in range(46):
                a=(i+.13)/46
                b=(i+.73)/46
                samples=[at(a,u,.00445),at((a+b)/2,u,.00483),at(b,u,.00445)]
                stroke(stitches,[s[0] for s in samples],.00058,lambda k:samples[k][1],5)
        stitches.build('神将甲_革带鞍缝.'+side,c,bpy.data.materials['镇脉_月白绢'],rig)
        # 四个真实贯穿调节孔由上下皮面和孔壁围成，扣舌穿过使用中的末孔。
        tongue=Surface()
        holes=[.178,.206,.234,.263]
        stations=sorted([.145,.154,.163,.307,.326,.345,*[t+d for t in holes for d in [-.009,.009]]])
        columns=[-.66,-.19,.19,.66]
        for t in stations:
            width=.52+.48*min(1,(t-.145)/.020)
            for u in columns:
                p,row=at(t,u*width,.0063)
                tongue.vertex(p,row,(.5+u*.42,t*9))
        for j,(a,b) in enumerate(zip(stations,stations[1:])):
            for k in range(3):
                v=j*4+k
                quad=[v,v+1,v+5,v+4]
                if k!=1 or not any(a<t<b for t in holes):
                    tongue.faces.append(tuple(quad))
                    continue
                rim=[]
                for i in range(12):
                    angle=math.radians(225+i*30)
                    t=(a+b)/2+.0039*math.sin(angle)
                    u=.090*math.cos(angle)
                    point,w=at(t,u,.0063)
                    rim.append(tongue.vertex(point,w,(.5+u*.42,t*9)))
                for i,corner in enumerate(quad):
                    start=i*3
                    tongue.faces.extend([(corner,rim[start+1],rim[start]),(corner,rim[start+2],rim[start+1]),
                                         (corner,quad[(i+1)%4],rim[(start+3)%12],rim[start+2])])
        if sign<0:
            tongue.faces=[tuple(reversed(face)) for face in tongue.faces]
        obj=tongue.build('神将甲_四孔调节带舌.'+side,c,leather,rig)
        solid=obj.modifiers.new('带舌孔壁与背里','SOLIDIFY')
        solid.thickness=.0014
        bpy.context.view_layer.objects.active=obj
        bpy.ops.object.modifier_move_to_index(modifier=solid.name,index=0)
        bpy.ops.object.modifier_apply(modifier=solid.name)
        metal=Surface()
        def wire(coords,r):
            samples=[at(t,u,lift) for t,u,lift in coords]
            stroke(metal,[s[0] for s in samples],r,lambda k:samples[k][1],9)
        # 圆角日字扣有独立横梁和扣舌，前后板上的蘑菇铆钉穿过带尾。
        t=.25
        ring=[]
        for cx,cy,start in [(.70,.027,0),(-.70,.027,90),(-.70,-.027,180),(.70,-.027,270)]:
            for k in range(7):
                a=math.radians(start+90*k/6)
                ring.append((t+cy+.008*math.sin(a),cx+.22*math.cos(a),.00855))
        wire([*ring,ring[0]],.00215)
        wire([(t,u,.00885) for u in [-.93,-.50,0,.50,.93]],.0018)
        wire([(t-.002,0,.0092),(t+.006,0,.0052),(t+.013,0,.0064),(t+.034,.02,.0101)],.00165)
        fittings=Surface()
        for a in [.024,.978]:
            for u in [-.39,.39]:
                p,w=at(a,u,.0044)
                normal=rays[round(a*(n-1))]
                axis=Vector((1,0,0))
                cross=normal.cross(axis).normalized()
                fittings.loft([(p+normal*h,axis*r,cross*r) for h,r in
                               [(-.0088,.00155),(-.0007,.00155),(-.0005,.0028),(.0004,.0036),(.0014,.0034),(.0024,.0022),(.0028,.0006)]],lambda j,theta:w,12)
        metal.build('神将甲_承重日字铜扣.'+side,c,bpy.data.materials['镇脉_旧铜甲'],rig)
        fittings.build('神将甲_前后甲革带铆钉.'+side,c,bpy.data.materials['镇脉_鎏金边'],rig)
    print('左右承重革带、鞍缝、铜扣与前后铆接已制作。',flush=True)
