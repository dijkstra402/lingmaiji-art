"""制作青黛云履的鞋楦、开放靴口、拼接片与独立纳底。"""
import math

import bpy
import numpy as np
from mathutils import Vector

from geometry import Surface,stroke


def make_boots(c,rig,mats,skin_tree):
    for obj in list(c.objects):
        if obj.name.startswith(('守脉袍_云履.','守脉袍_靴口绣边.')):
            bpy.data.objects.remove(obj,do_unlink=True)
    for sign,side in [(1,'L'),(-1,'R')]:
        foot=rig.data.bones['foot.'+side].head_local
        profile=np.array([
            [.018,.058,-.216,.065,.005], [.025,.061,-.220,.068,.005],
            [.040,.062,-.222,.068,.004], [.055,.059,-.217,.067,.004],
            [.070,.055,-.190,.065,.002], [.090,.049,-.130,.062,0],
            [.115,.046,-.085,.058,-.003], [.145,.045,-.068,.059,-.007],
            [.180,.047,-.067,.062,-.012], [.215,.052,-.065,.066,-.016],
            [.250,.057,-.064,.070,-.020], [.285,.059,-.062,.071,-.023],
            [.302,.060,-.062,.072,-.025]])

        def weights(z):
            t=max(0,min(1,(z-.055)/.065))
            t=t*t*(3-2*t)
            return {'foot.'+side:1-t,'lowerleg02.'+side:t}

        def point(z,a,lift=0):
            rx,front,back,dx=[float(np.interp(z,profile[:,0],profile[:,i])) for i in range(1,5)]
            toe=max(0,-math.sin(a))
            boxy=max(0,1-(z-.055)/.065)
            cosine=math.copysign(abs(math.cos(a))**(1-.20*boxy),math.cos(a))
            sine=math.copysign(abs(math.sin(a))**(1-.14*boxy),math.sin(a))
            radius=rx*(1-.12*toe**6*boxy)
            fold=.0015*math.sin(z*145+1.5*a)*math.exp(-((z-.125)/.035)**2)*toe**2
            p=Vector((foot.x+sign*dx+radius*cosine,(front+back)/2+(back-front)/2*sine,z))
            normal=Vector((math.cos(a),math.sin(a),0))
            p+=normal*fold
            if z>.028:
                hit,n,index,distance=skin_tree.find_nearest(p)
                p+=n*max(0,.003-(p-hit).dot(n))
            return p+normal*lift

        upper=Surface()
        for j in range(49):
            z=.018+(.302-.018)*j/48
            for k in range(96):
                p=point(z,k/96*math.tau)
                upper.vertex(p,weights(z),(k/96,j/48))
        upper.faces=[(j*96+k,j*96+(k+1)%96,(j+1)*96+(k+1)%96,(j+1)*96+k) for j in range(48) for k in range(96)]
        obj=upper.build('守脉袍_云履.'+side,c,mats['ink_cloth'],rig)
        obj.data.materials.append(mats['leather'])
        lining=obj.modifiers.new('靴面与内衬厚度','SOLIDIFY')
        lining.thickness=.0014
        lining.offset=-1
        lining.material_offset=1
        lining.material_offset_rim=1
        sole=Surface()
        for z,spread in [(0,.0015),(.003,.003),(.014,.003),(.020,.0018)]:
            points=[]
            for k in range(96):
                a=k/96*math.tau
                p=point(.018,a,spread)
                p.z=z+.004*max(0,-math.sin(a))**8
                points.append(p)
            for k,p in enumerate(points):
                sole.vertex(p,{'foot.'+side:1},(k/96,z/.020))
        sole.faces=[(j*96+k,j*96+(k+1)%96,(j+1)*96+(k+1)%96,(j+1)*96+k) for j in range(3) for k in range(96)]
        sole.faces.extend([tuple(reversed(range(96))),tuple(288+k for k in range(96))])
        sole.build('守脉袍_云履纳底.'+side,c,mats['leather'],rig)
        cuff=Surface()
        for j in range(7):
            z=.268+.034*j/6
            for k in range(96):
                a=k/96*math.tau
                cuff.vertex(point(z,a,.0018),weights(z),(k/96,j/6))
        cuff.faces=[(j*96+k,j*96+(k+1)%96,(j+1)*96+(k+1)%96,(j+1)*96+k) for j in range(6) for k in range(96)]
        cuff.build('守脉袍_云履折口.'+side,c,mats['mountain_blue'],rig)
        seam=Surface()
        for z in [.271,.300]:
            points=[point(z,k/96*math.tau,.003) for k in range(97)]
            stroke(seam,points,.00065,lambda j:weights(z),6)
        points=[]
        for k in range(97):
            a=k/96*math.tau
            p=point(.018,a,.0035)
            p.z=.017+.004*max(0,-math.sin(a))**8
            points.append(p)
        stroke(seam,points,.00085,lambda j:{'foot.'+side:1},6)
        panel=Surface()
        for j in range(29):
            z=.100+.161*j/28
            for k in range(9):
                a=-.86+1.15*k/8+.12*math.sin(j/28*math.pi)
                a=a if sign==1 else math.pi-a
                panel.vertex(point(z,a,.0017),weights(z),(k/8,j/28))
        panel.faces=[(j*9+k,j*9+k+1,(j+1)*9+k+1,(j+1)*9+k) for j in range(28) for k in range(8)]
        if sign==-1:
            panel.faces=[tuple(reversed(face)) for face in panel.faces]
        panel.build('守脉袍_云履侧襟.'+side,c,mats['mountain_blue'],rig)
        for k in [0,8]:
            points=[Vector(panel.vertices[j*9+k]) for j in range(29)]
            points=[p+Vector((sign*.0009,0,0)) for p in points]
            stroke(seam,points,.00065,lambda j:weights(.100+.161*j/28),6)
        stitches=Surface()
        for k in range(112):
            a=k/112*math.tau
            points=[]
            for t in [0,.5,1]:
                p=point(.018,a+(t-.5)*.028,.0044)
                p.z=.010+.004*max(0,-math.sin(a))**8+.0012*math.sin(t*math.pi)
                points.append(p)
            stroke(stitches,points,.00032,lambda j:{'foot.'+side:1},5)
        stitches.build('守脉袍_云履纳底针脚.'+side,c,mats['moon_silk'],rig)
        seam.build('守脉袍_云履缉边.'+side,c,mats['moon_silk'],rig)
        clouds=Surface()
        for z0,scale in [(.175,1),(.216,.65)]:
            points=[]
            rows=[]
            for k in range(49):
                t=k/48*math.pi*1.85
                a=-.22+.25*scale*math.sin(t)
                a=a if sign==1 else math.pi-a
                z=z0+.014*scale*math.cos(t)
                points.append(point(z,a,.0031))
                rows.append(weights(z))
            stroke(clouds,points,.00055,lambda j:rows[j],6)
        clouds.build('守脉袍_云履卷云绣.'+side,c,mats['gold'],rig)
    for obj in c.objects:
        if obj.name.startswith('守脉袍_云履'):
            obj['部位']='鞋'
            obj['鞋履结构']='开放靴口、独立内衬、拼接侧襟与纳底'
