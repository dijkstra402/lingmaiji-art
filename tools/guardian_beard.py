"""按唇峰与颏部曲面梳理神将短须，三片底簇与近景细丝共用眉毛图集。"""
import math

import bpy
import numpy as np
from mathutils import Vector

from geometry import Surface


def pack_groom_atlas(c,material):
    shader=material.node_tree.nodes.get('Principled BSDF')
    texture=shader.inputs['Base Color'].links[0].from_node
    pixels=np.zeros((512,512,4),dtype=np.float32)
    texture.image.pixels.foreach_get(pixels[:128].reshape(-1))
    rng=np.random.default_rng(1201)
    colors=np.array([(.123,.088,.066),(.165,.123,.089),(.196,.153,.121),(.245,.205,.164),(.34,.30,.248)])
    for i,color in enumerate(colors):
        pixels[130:140,8+i*12:18+i*12]=(*color,1)
    y=np.arange(176)[:,None]/175
    for bottom,count in [(144,520),(328,620)]:
        panel=pixels[bottom:bottom+176]
        panel[:,:,:3]=colors[1]
        for _ in range(count):
            root=rng.beta(1.55,1.45)
            begin=.015+.74*rng.beta(1.4,3.4)
            end=min(.985,begin+rng.uniform(.32,.83))
            t=np.clip((y-begin)/(end-begin),0,1)
            sweep=rng.uniform(-.017,.017)*t+rng.uniform(-.009,.009)*np.sin(np.pi*t)
            center=(root+sweep)*511
            width=rng.uniform(.60,1.19)*(.30+.70*np.sin(np.pi*t)**.65)*(1-.45*t)
            left=max(0,int(center.min())-3)
            right=min(512,int(center.max())+4)
            coverage=np.clip(width+.5-abs(np.arange(left,right)[None,:]-center),0,1)
            coverage*=np.clip((y-begin)*100,0,1)*np.clip((end-y)*70,0,1)
            section=panel[:,left:right]
            color=colors[rng.choice(5,p=(.40,.34,.18,.065,.015))]
            section[:,:,:3]=section[:,:,:3]*(1-coverage[:,:,None])+color*coverage[:,:,None]
            section[:,:,3]=1-(1-section[:,:,3])*(1-coverage)
    atlas=bpy.data.images.new('镇脉_眉髭颏须图集',512,512,alpha=True)
    atlas.pixels.foreach_set(pixels.ravel())
    atlas.pack()
    texture.image=atlas
    for obj in c.objects:
        if obj.name.startswith(('剑修眉形_','剑修眼睑_')):
            for data in obj.data.uv_layers.active.data:
                data.uv.y*=.25


def make_beard(c,rig,material,skin,project):
    pack_groom_atlas(c,material)
    cards=Surface()
    fibers=Surface()
    rng=np.random.default_rng(1867)

    def sample(side,s,u,lift):
        if side:
            root=.0008+.033*s
            x=side*(root+(.002+.008*s+.0025*math.sin(math.pi*s))*u)
            along=abs(x)/.034
            top=1.6368+.0023*math.sin(math.pi*along)-.0085*along**1.65
            z=top-(.0028+.0072*math.sin(math.pi*(.04+.90*s))**.7)*u
            point,normal,_,_=skin.ray_cast((x,-.35,z),(0,1,0),.55)
            return point+normal*lift,project(point)
        across=2*s-1
        x=.030*across*(1-.40*u)+.0005*u*u
        along=(x-.0005*u*u)/.030
        top=1.5985+.0068*math.exp(-(along/.32)**2)+.0035*along*along
        z=top-(.008+.026*(1-along*along)**1.1)*u
        # 颏尖以下转为自由须梢，沿下颌走向收束，避免继续投射到颈部。
        anchor=max(z,1.582+.004*across*across)
        point,normal,_,_=skin.ray_cast((x,-.35,anchor),(0,1,0),.55)
        return point+normal*lift+Vector((0,.23*(anchor-z),z-anchor)),project(point)

    for side in (1,-1,0):
        base=len(cards.vertices)
        columns=48 if side else 56
        depth=9
        for j in range(columns+1):
            s=j/columns
            for k in range(depth+1):
                u=k/depth
                point,row=sample(side,s,u,.00045+.00115*u**1.6)
                cards.vertex(point,row,((1.5+509*s)/512,((144 if side else 328)+1.5+173*u)/512))
        for j in range(columns):
            for k in range(depth):
                a=base+j*(depth+1)+k
                face=(a,a+1,a+depth+2,a+depth+1)
                cards.faces.append(tuple(reversed(face)) if side==-1 else face)
        for _ in range(150 if side else 210):
            s=.015+.97*rng.beta(1.4,1.45)
            begin=rng.uniform(.02,.48)
            length=rng.uniform(.30,.77)
            end=min(.995,begin+length)
            sweep=rng.uniform(-.013,.013)
            radius=rng.uniform(.000052,.000082)
            palette=rng.choice(5,p=(.37,.34,.21,.065,.015))
            rows=[]
            points=[]
            for k in range(6):
                t=k/5
                u=begin+(end-begin)*t
                point,row=sample(side,s+sweep*math.sin(t*math.pi),u,.00069+.0014*u*u+.00021*math.sin(t*math.pi))
                points.append(point)
                rows.append(row)
            rings=[]
            for k,point in enumerate(points):
                t=k/5
                tangent=(points[min(k+1,5)]-points[max(k-1,0)]).normalized()
                cross=tangent.cross(Vector((0,1,0))).normalized()
                width=radius*(.38+.62*math.sin(math.pi*(.12+.88*t))**.75)*(1-.38*t)
                rings.append((point,cross*width,tangent.cross(cross)*width))
            start=len(fibers.vertices)
            fibers.loft(rings,lambda k,a:rows[k],4)
            fibers.uvs[start:]=[((13+palette*12)/512,135/512)]*(len(fibers.vertices)-start)
    obj=cards.build('神将须_毛簇卡片',c,material,rig)
    obj['毛簇数量']=3
    obj['部位']='随唇峰向外梳理的八字髭须与渐收颏须'
    fibers.build('神将须_近景细丝',c,material,rig)
