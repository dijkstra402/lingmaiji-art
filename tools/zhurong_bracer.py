"""制作祝融弧面护臂、革衬、带孔扣带和同冠饰的曲面焰纹。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from geometry import Surface,stroke
from zhurong_crown import OUTLINE,WINDOW,contour


def forge_copper(material):
    shader=material.node_tree.nodes.get('Principled BSDF')
    rng=np.random.default_rng(6281)
    fy=np.fft.fftfreq(512)[:,None]
    fx=np.fft.rfftfreq(512)[None,:]
    field=np.fft.irfft2(np.fft.rfft2(rng.normal(size=(512,512)))*np.exp(-(fx*fx+fy*fy)/.003),s=(512,512),axes=(0,1))
    field/=field.std()
    grain=rng.normal(0,.0025,(512,512))
    height=.022*field+grain
    dx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*.5
    dy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*.5
    vectors=np.stack([-dx*1.3,-dy*1.3,np.ones_like(dx)],axis=2)
    vectors/=np.linalg.norm(vectors,axis=2)[:,:,None]
    pixels=np.ones((512,512,4),dtype=np.float32)
    pixels[:,:,:3]=(np.asarray([.19,.082,.034])[None,None,:]*(1+.018*field+grain)[:,:,None])**(1/2.2)
    image=shader.inputs['Base Color'].links[0].from_node.image
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    pixels[:,:,:3]=vectors*.5+.5
    normal=shader.inputs['Normal'].links[0].from_node
    image=normal.inputs['Color'].links[0].from_node.image
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    normal.inputs['Strength'].default_value=.30
    shader.inputs['Roughness'].default_value=.44
    shader.inputs['Metallic'].default_value=.82


def closed_grid(surface,stations,angles,point,row,holes=(),wrap=False):
    base=len(surface.vertices)
    n,m=len(stations),len(angles)
    for layer in range(2):
        for t in stations:
            for a in angles:
                surface.vertex(point(t,a,layer),row,(a/math.tau*4+layer*.003,t*3+layer*.003))
    borders={}
    for j in range(n-1):
        for k in range(m if wrap else m-1):
            q=(k+1)%m
            center_a=(angles[k]+(angles[q] if q else math.tau))/2
            if any(lo<(stations[j]+stations[j+1])/2<hi and left<center_a<right for lo,hi,left,right in holes):
                continue
            cell=(j*m+k,j*m+q,(j+1)*m+q,(j+1)*m+k)
            surface.faces.extend([tuple(base+i for i in reversed(cell)),tuple(base+n*m+i for i in cell)])
            for a,b in zip(cell,cell[1:]+cell[:1]):
                if (b,a) in borders:
                    del borders[b,a]
                    continue
                borders[a,b]=True
    surface.faces.extend((base+a,base+b,base+n*m+b,base+n*m+a) for a,b in borders)


def finish(surface,name,c,material,rig):
    obj=surface.build(name,c,material,rig)
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.delete(mesh,geom=[v for v in mesh.verts if not v.link_faces],context='VERTS')
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    mesh.to_mesh(obj.data)
    mesh.free()
    return obj


def make_bracers(c,rig,mats,skin):
    outer,window=contour(OUTLINE),contour(WINDOW)
    for side in ['L','R']:
        elbow=rig.data.bones['lowerarm01.'+side].head_local
        wrist=rig.data.bones['wrist.'+side].head_local
        axis=(wrist-elbow).normalized()
        u=axis.cross(Vector((0,1,0))).normalized()
        v=axis.cross(u).normalized()
        row={'lowerarm02.'+side:1}

        def at(t,a,lift):
            direction=u*math.cos(a)+v*math.sin(a)
            hit,_,_,_=skin.ray_cast(elbow.lerp(wrist,t),direction,.15)
            return hit+direction*lift

        def plate(s,a,lift):
            front=(.5+.5*math.cos(a-math.pi/2))**6
            t=.50+.37*s-.012*front*(1-s)**8+.008*front*s**8
            height=.0063+.00065*front*math.sin(math.pi*s)+.00035*(math.exp(-((s-.02)/.022)**2)+math.exp(-((s-.98)/.022)**2))
            return at(t,a,height+lift)

        metal=Surface()
        angles=[-math.pi/4+math.pi*1.5*i/96 for i in range(97)]
        closed_grid(metal,[i/32 for i in range(33)],angles,lambda s,a,l:plate(s,a,0 if l else -.0018),row)
        obj=finish(metal,'火祭饰_铜护臂.'+side,c,mats['赤铜'],rig)
        bevel=obj.modifiers.new('护臂薄缘倒角','BEVEL')
        bevel.width=.00015
        bevel.segments=3
        bevel.angle_limit=.65
        obj['薄壁厚度米']=.0018
        obj['背侧开口弧度']=math.pi/2
        obj['壁厚探针']=[[list(plate(s,a,-.0009)),list(u*math.cos(a)+v*math.sin(a))] for s in [.2,.4,.6,.8] for a in [-.3,.7,1.7,2.7,3.5]]

        trim=Surface()
        for lo,hi in [(0,.014),(.986,1)]:
            closed_grid(trim,[lo,hi],angles,lambda s,a,l:plate(s,a,-.00010+.00045*l),row)
        for center,start,length,width in [(math.pi/2,.14,.70,.34),(math.pi/2-.61,.23,.46,.20),(math.pi/2+.61,.23,.46,.20)]:
            base=len(trim.vertices)
            for lift in [-.00010,.00045]:
                for outline in [outer,window]:
                    for a,t in outline:
                        s=start+length*t
                        trim.vertex(plate(s,center+width*a+.055*t*t,lift),row,(a*.35+.5,t))
            count=len(outer)
            for i in range(count):
                q=(i+1)%count
                trim.faces.extend([(base+i,base+q,base+count+q,base+count+i),
                                   (base+2*count+i,base+3*count+i,base+3*count+q,base+2*count+q),
                                   (base+i,base+2*count+i,base+2*count+q,base+q),
                                   (base+count+i,base+count+q,base+3*count+q,base+3*count+i)])
        obj=finish(trim,'火祭饰_护臂焰铭.'+side,c,mats['鎏线'],rig)
        obj['镂空焰纹数']=3

        lining=Surface()
        closed_grid(lining,[i/24 for i in range(25)],[-math.pi/4-.025+(math.pi*1.5+.05)*i/96 for i in range(97)],
                    lambda s,a,l:at(.485+.400*s,a,.0018+.0014*l),row)
        hole_probes=[]
        for t in [.56,.81]:
            centers=[4.30,4.45,4.60,4.75]
            cuts=[(t-.004,t+.004,a-.026,a+.026) for a in centers]
            stations=[t-.020,t-.014,t-.004,t+.004,t+.014,t+.020]
            buckle_angles=sorted({*[math.tau*i/96 for i in range(96)],*[a+d for a in centers for d in [-.026,.026]]})
            closed_grid(lining,stations,buckle_angles,lambda s,a,l:at(s,a,.0032+.0012*l),row,cuts,True)
            hole_probes.extend([list(at(t,a,.0038)),list(u*math.cos(a)+v*math.sin(a))] for a in centers)
        obj=finish(lining,'火祭饰_护臂革衬.'+side,c,mats['革'],rig)
        obj['扣带孔探针']=hole_probes
        obj['扣带孔数']=8

        buckles=Surface()
        for t in [.56,.81]:
            path=[]
            for k in range(4):
                center_s=t+(.013 if k in [0,3] else -.013)
                center_a=4.57+(.165 if k<2 else -.165)
                for i in range(9):
                    angle=(k*math.pi/2+i/8*math.pi/2)
                    s=center_s+.004*math.cos(angle)
                    a=center_a+.035*math.sin(angle)
                    path.append(at(s,a,.0055))
            rings=[]
            for i,p in enumerate(path):
                tangent=(path[(i+1)%len(path)]-path[i-1]).normalized()
                normal=(p-elbow.lerp(wrist,t)).normalized()
                cross=tangent.cross(normal).normalized()*.00065
                rings.append((p,cross,tangent.cross(cross.normalized()).normalized()*.00065))
            start=len(buckles.vertices)
            buckles.loft(rings,lambda j,a:row,8,cap=False)
            last=start+(len(path)-1)*8
            buckles.faces.extend((last+i,last+(i+1)%8,start+(i+1)%8,start+i) for i in range(8))
            points=[at(t,4.37+.23*j/12,.0057-.0023*(j/12)**4) for j in range(13)]
            stroke(buckles,points,.00042,lambda j:row,8)
            for delta in [-.013,.013]:
                normal=u*math.cos(4.37)+v*math.sin(4.37)
                center=at(t+delta,4.37,.0044)
                cross=normal.cross(axis).normalized()
                rings=[(center+normal*(.00012+.00058*math.cos(math.pi-math.pi*j/8)),cross*.0011*math.sin(.014+(math.pi-.028)*j/8),axis*.0011*math.sin(.014+(math.pi-.028)*j/8)) for j in range(9)]
                buckles.loft(rings,lambda j,a:row,12)
        finish(buckles,'火祭饰_护臂双扣.'+side,c,mats['鎏线'],rig)
