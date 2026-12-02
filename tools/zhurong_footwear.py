"""裁制祝融的炭布火祭履、皮包头、千层底与逐针拼缝。"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import convex_hull_2d,interpolate_bezier,intersect_line_line_2d

from earthgod_costume import fit_weave_pitch
from geometry import Surface
from zhurong_bracer import finish


def panel(surface,sample,rows,cols,wrap=False):
    base=len(surface.vertices)
    count=rows*cols
    for layer in range(2):
        for j in range(rows):
            for i in range(cols):
                t,u=j/(rows-1),i/(cols if wrap else cols-1)
                p,n,w=sample(t,u,layer)
                surface.vertex(p,w,(u*3+layer*.003,t*4+layer*.003))
    borders={}
    for j in range(rows-1):
        for i in range(cols if wrap else cols-1):
            q=(i+1)%cols
            face=(j*cols+i,j*cols+q,(j+1)*cols+q,(j+1)*cols+i)
            # 两层沿同一条对角线构面，薄壁不能在变形后分别选择分面。
            for triangle in [(face[0],face[1],face[2]),(face[0],face[2],face[3])]:
                surface.faces.extend([tuple(base+k for k in reversed(triangle)),tuple(base+count+k for k in triangle)])
            for a,b in zip(face,face[1:]+face[:1]):
                if (b,a) in borders:
                    del borders[b,a]
                    continue
                borders[a,b]=True
    surface.faces.extend((base+a,base+b,base+count+b,base+count+a) for a,b in borders)


def cord(surface,samples,radius,closed=False):
    rings=[]
    for j,(p,n,w) in enumerate(samples):
        previous=samples[(j-1)%len(samples) if closed else max(0,j-1)][0]
        following=samples[(j+1)%len(samples) if closed else min(len(samples)-1,j+1)][0]
        tangent=(following-previous).normalized()
        across=tangent.cross(n).normalized()*radius
        rings.append((p,across,tangent.cross(across).normalized()*radius))
    base=len(surface.vertices)
    surface.loft(rings,lambda j,a:samples[j][2],6,cap=not closed)
    if closed:
        last=base+(len(samples)-1)*6
        surface.faces.extend((last+i,last+(i+1)%6,base+(i+1)%6,base+i) for i in range(6))


def make_boots(c,rig,mats,skin):
    bpy.context.view_layer.update()
    pants=BVHTree.FromObject(next(o for o in c.objects if o.name.startswith('训练内衫与长裤_')),bpy.context.evaluated_depsgraph_get())
    for obj in list(c.objects):
        if obj.name.startswith(('守脉袍_云履','火祭履_')):
            bpy.data.objects.remove(obj,do_unlink=True)
    profile=np.array([
        [.018,.060,-.222,.066,.005], [.030,.061,-.224,.068,.005],
        [.045,.061,-.223,.068,.004], [.062,.058,-.210,.066,.003],
        [.080,.053,-.166,.064,.001], [.102,.048,-.105,.060,-.002],
        [.130,.046,-.070,.059,-.006], [.166,.047,-.065,.061,-.011],
        [.207,.052,-.064,.066,-.016], [.252,.058,-.063,.071,-.021],
        [.302,.061,-.062,.073,-.025]])
    curve=bpy.data.curves.new('火祭履原生鞋楦曲线','CURVE')
    curve.dimensions='3D'
    for column in range(1,5):
        spline=curve.splines.new('BEZIER')
        spline.bezier_points.add(len(profile)-1)
        for point,row in zip(spline.bezier_points,profile):
            point.co=(row[0],row[column],0)
            point.handle_left_type='AUTO'
            point.handle_right_type='AUTO'
    helper=bpy.data.objects.new(curve.name,curve)
    c.objects.link(helper)
    bpy.context.view_layer.update()
    smooth=[]
    for spline in curve.splines:
        samples=[]
        for first,last in zip(spline.bezier_points,spline.bezier_points[1:]):
            samples.extend(interpolate_bezier(first.co,first.handle_right,last.handle_left,last.co,25)[:-1])
        samples.append(spline.bezier_points[-1].co)
        smooth.append(np.asarray([p[:2] for p in samples]))
    bpy.data.objects.remove(helper,do_unlink=True)
    bpy.data.curves.remove(curve)

    for sign,side in [(1,'L'),(-1,'R')]:
        foot=rig.data.bones['foot.'+side].head_local

        def shape(z,a):
            rx,front,back,dx=[float(np.interp(z,values[:,0],values[:,1])) for values in smooth]
            toe=max(0,-math.sin(a))
            square=math.exp(-((z-.035)/.045)**2)
            cosine=math.copysign(abs(math.cos(a))**(1-.16*square),math.cos(a))
            sine=math.copysign(abs(math.sin(a))**(1-.12*square),math.sin(a))
            p=Vector((foot.x+sign*dx+rx*(1-.10*toe**6*square)*cosine,(front+back)/2+(back-front)/2*sine,z))
            radial=Vector((math.cos(a),math.sin(a),0))
            for support,clearance in [(skin,.0045),(pants,.0030)]:
                for offset in ([-.0025,0,.0025] if support==pants else [0]):
                    hit=support.ray_cast(p+Vector((0,0,offset))+radial*.08,-radial,.16)[0]
                    if hit is not None:
                        p+=radial*max(0,(hit-p).dot(radial)+clearance)
            fold=0
            for center,width,amplitude,phase in [(.108,.0060,.0008,.4),(.134,.0075,-.00055,2.1),(.161,.008,.0005,4.0)]:
                fold+=amplitude*math.exp(-((z-center-.007*math.sin(a+phase)) / width)**2)*(.35+.65*toe)
            return p+radial*fold

        def at(z,a,lift=0):
            p=shape(z,a)
            normal=(shape(z,a+.001)-shape(z,a-.001)).cross(shape(min(.302,z+.0001),a)-shape(max(.018,z-.0001),a)).normalized()
            ankle=min(1,max(0,(z-.055)/.070))
            ankle=ankle*ankle*(3-2*ankle)
            instep=min(1,max(0,(p.y+.145)/.085))
            instep=instep*instep*(3-2*instep)
            lower=ankle*instep
            return p+normal*lift,normal,{'foot.'+side:1-lower,'lowerleg02.'+side:lower}

        upper=Surface()
        panel(upper,lambda t,u,l:at(.018+.284*t,math.tau*u,-.0014 if not l else 0),65,128,True)
        obj=finish(upper,'火祭履_炭布靴身.'+side,c,mats['炭布'],rig)
        fit_weave_pitch(obj,(64,64),(.30,.36))
        obj['制作行列']=[65,128]
        obj['靴面厚度米']=.0014
        obj['壁厚探针']=[[list(at(z,a,-.0007)[0]),list(at(z,a)[1])] for z in [.20,.25,.285] for a in [0,math.pi/2,math.pi,math.pi*1.5]]

        center=Vector((foot.x+sign*.005,-.078))
        footprint=[shape(z,math.tau*i/128).xy for z in [.018,.022,.026,.030,.038,.046,.055] for i in range(128)]
        hull=[footprint[i] for i in convex_hull_2d(footprint)]
        radii=[]
        for i in range(129):
            direction=Vector((math.cos(math.tau*i/128),math.sin(math.tau*i/128)))
            hits=[(hit-center).length for k,p in enumerate(hull) if (hit:=intersect_line_line_2d(center,center+direction*.5,p,hull[(k+1)%len(hull)])) is not None]
            radii.append(max(hits))

        def outline(a,spread):
            position=a%math.tau/math.tau*128
            i=min(127,int(position))
            t=position-i
            radius=radii[i]*(1-t)+radii[i+1]*t+spread
            return Vector((center.x+math.cos(a)*radius,center.y+math.sin(a)*radius,0))

        sole=Surface()
        layers=[(.000,.0012),(.002,.0022),(.004,.0025),(.008,.0025),(.009,.0028),(.013,.0028),(.014,.0025),(.018,.0025),(.020,.0016)]
        for z,spread in layers:
            for i in range(128):
                a=math.tau*i/128
                p=outline(a,spread)
                p.z=z+.004*max(0,-math.sin(a))**8
                sole.vertex(p,{'foot.'+side:1},(i/128,z/.020))
        sole.faces=[(j*128+i,j*128+(i+1)%128,(j+1)*128+(i+1)%128,(j+1)*128+i) for j in range(len(layers)-1) for i in range(128)]
        for j in [0,len(layers)-1]:
            cap_center=sum((Vector(sole.vertices[j*128+i]) for i in range(128)),Vector())/128
            index=sole.vertex(cap_center,{'foot.'+side:1},(.5,.5))
            for i in range(128):
                face=(index,j*128+i,j*128+(i+1)%128)
                sole.faces.append(tuple(reversed(face)) if j==0 else face)
        obj=finish(sole,'火祭履_千层纳底.'+side,c,mats['革'],rig)
        obj.data.materials.append(mats['炭布'])
        for polygon in obj.data.polygons:
            if polygon.index<8*128 and polygon.index//128 in [2,5]:
                polygon.material_index=1

        cap=Surface()
        def toe_cap(t,u,l):
            a=-math.pi/2+(u*2-1)*1.20
            return at(.022+t*(.051+.010*math.cos((u*2-1)*math.pi/2)),a,.00010+.0009*l)
        panel(cap,toe_cap,25,65)
        finish(cap,'火祭履_皮包头.'+side,c,mats['革'],rig)

        patches=Surface()
        def heel(t,u,l):
            a=math.pi/2+(u*2-1)*.44
            return at(.025+.205*t,a,.00015+.0008*l)
        panel(patches,heel,49,25)
        fit_weave_pitch(finish(patches,'火祭履_朱绢后襟.'+side,c,mats['朱绢'],rig),(64,64),(.30,.36))
        cuff=Surface()
        panel(cuff,lambda t,u,l:at(.278+.024*t,math.tau*u,.00020+.0008*l),9,128,True)
        fit_weave_pitch(finish(cuff,'火祭履_朱绢折口.'+side,c,mats['朱绢'],rig),(64,64),(.30,.36))

        edges=Surface()
        for z in [.279,.301]:
            cord(edges,[at(z,math.tau*i/128,.00115) for i in range(128)],.00035,True)
        cord(edges,[toe_cap(1,i/64,1) for i in range(65)],.00030)
        for u in [0,1]:
            cord(edges,[heel(i/48,u,1) for i in range(49)],.00030)
        finish(edges,'火祭履_压边.'+side,c,mats['革'],rig)

        stitches=Surface()
        for i in range(128):
            a=math.tau*i/128
            samples=[]
            for j in range(3):
                q=a+(.15+.60*j/2)*math.tau/128
                p=outline(q,.00258)
                n=Vector((math.cos(q),math.sin(q),0))
                p.z=.0145+.004*max(0,-math.sin(q))**8+.00012*math.sin(math.pi*j/2)
                samples.append((p,n,{'foot.'+side:1}))
            cord(stitches,samples,.00022)
        finish(stitches,'火祭履_纳底针脚.'+side,c,mats['麻缝'],rig)

        stitches=Surface()
        for i in range(56):
            cord(stitches,[toe_cap(.96,(i+.12+.60*j/2)/56,1) for j in range(3)],.00018)
        for u in [.06,.94]:
            for i in range(68):
                cord(stitches,[heel((i+.12+.60*j/2)/68,u,1) for j in range(3)],.00018)
        for z in [.282,.298]:
            for i in range(128):
                cord(stitches,[at(z,math.tau*(i+.12+.60*j/2)/128,.00105) for j in range(3)],.00018)
        finish(stitches,'火祭履_拼缝针脚.'+side,c,mats['麻缝'],rig)
    for obj in c.objects:
        if obj.name.startswith('火祭履_'):
            obj['部位']='鞋'
            obj['鞋履结构']='原生曲线鞋楦、炭布内衬、皮包头、后襟、折口与千层纳底'
