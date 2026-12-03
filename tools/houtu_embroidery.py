"""沿真实裁片曲面制作山河纹、连山裙缘与闭合细金线。"""
import math

from mathutils import Vector

from geometry import Surface,stroke
from human_topology import normalized


def surface_point(obj,u,v,columns,rows,wrap=False):
    x=(u%1 if wrap else u)*(columns if wrap else columns-1)
    y=v*(rows-1)
    i,j=min(int(x),columns-1 if wrap else columns-2),min(int(y),rows-2)
    a,b=x-i,y-j
    ids=[j*columns+i,j*columns+(i+1)%columns,(j+1)*columns+i,(j+1)*columns+(i+1)%columns]
    factors=[(1-a)*(1-b),a*(1-b),(1-a)*b,a*b]
    point=sum((obj.data.vertices[k].co*w for k,w in zip(ids,factors)),Vector())
    normal=sum((obj.data.vertices[k].normal*w for k,w in zip(ids,factors)),Vector()).normalized()
    row={}
    for k,factor in zip(ids,factors):
        for group in obj.data.vertices[k].groups:
            name=obj.vertex_groups[group.group].name
            row[name]=row.get(name,0)+group.weight*factor
    return point+normal*.00065,normal,normalized(row)


def embroider_cloud(panel,c,rig,material):
    gold=Surface()
    for band in range(3):
        points=[]
        weights=[]
        for j in range(97):
            t=j/96
            u=.16+.68*t
            v=.40+.135*band-.07*math.sin(math.pi*t)-.018*math.sin(math.pi*t*5)
            point,_normal,row=surface_point(panel,u,v,13,49)
            points.append(point)
            weights.append(row)
        stroke(gold,points,.00032,lambda j:weights[j],8)
    obj=gold.build(panel.name.replace('四合云肩','云肩山河绣'),c,material,rig)
    obj['运行时整理线段']=True
    obj['远景移除']=True


def embroider_skirt(skirt,c,rig,material):
    gold=Surface()
    for band in range(2):
        points=[]
        weights=[]
        normals=[]
        for j in range(768):
            u=j/768
            v=.885+.055*band
            point,_normal,row=surface_point(skirt,u,v,192,49,True)
            points.append(point)
            normals.append(_normal)
            weights.append(row)
        base=len(gold.vertices)
        for j,point in enumerate(points):
            tangent=(points[(j+1)%768]-points[(j-1)%768]).normalized()
            across=(normals[j]-tangent*normals[j].dot(tangent)).normalized()
            up=tangent.cross(across).normalized()
            for k in range(8):
                a=math.tau*k/8
                gold.vertex(point+.00036*(across*math.cos(a)+up*math.sin(a)),weights[j],(j/768,k/8))
        gold.faces.extend((base+j*8+k,base+j*8+(k+1)%8,base+((j+1)%768)*8+(k+1)%8,base+((j+1)%768)*8+k) for j in range(768) for k in range(8))
    for peak in range(24):
        points=[]
        weights=[]
        for j in range(65):
            t=j/64
            u=(peak+t)/24
            v=.882-.042*math.sin(math.pi*t)**1.25
            point,_normal,row=surface_point(skirt,u,v,192,49,True)
            points.append(point)
            weights.append(row)
        stroke(gold,points,.00030,lambda j:weights[j],8)
    obj=gold.build('后土衣_连山纹裙缘细绣',c,material,rig)
    obj['部位']='二十四连山纹与双道裙缘，继承真实裙摆四影响权重'
    obj['运行时整理线段']=True
    obj['远景移除']=True
