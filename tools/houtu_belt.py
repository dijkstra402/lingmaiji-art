"""跨过真实衣褶裁制后土绢带，保留圆钝织边与实际腰骨承托。"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import convex_hull_2d,intersect_line_plane

from geometry import Surface
from zhurong_costume import thin_shell


def make_belt(c,rig,mats,coat,skirt,waist):
    support=[coat,skirt,*[BVHTree.FromObject(c.objects[name],bpy.context.evaluated_depsgraph_get())
                         for name in ['后土衣_双层交领','后土衣_领边金线']]]
    sections=[]
    for z in np.linspace(waist-.022,waist+.026,33):
        points=[]
        for i in range(256):
            direction=Vector((math.cos(math.tau*i/256),math.sin(math.tau*i/256),0))
            hits=[hit for tree in support for shift in [-.002,0,.002]
                  if (hit:=tree.ray_cast(direction*.7+Vector((0,0,z+shift)),-direction,1.4)[0]) is not None]
            assert hits,'后土绢带截面没有实际衣裙承托'
            points.append(direction.xy*max(hit.dot(direction) for hit in hits))
        hull=[points[i] for i in convex_hull_2d(points)]
        radii=[]
        for i in range(256):
            direction=Vector((math.cos(math.tau*i/256),math.sin(math.tau*i/256),0))
            hits=[]
            for k,point in enumerate(hull):
                edge=hull[(k+1)%len(hull)]-point
                hit=intersect_line_plane(Vector(),direction,Vector((point.x,point.y,0)),Vector((edge.y,-edge.x,0)))
                if hit is not None and hit.dot(direction)>0:
                    hits.append(hit.length)
            radii.append(min(hits))
        sections.append(radii)
    sections=np.asarray(sections)
    limit=sections.copy()
    for _ in range(24):
        sections[1:-1]=np.maximum(limit[1:-1],.5*(sections[:-2]+sections[2:]))
    belt=Surface()
    for j in range(33):
        for i in range(256):
            angle=math.tau*i/256
            radius=sections[j,i]+.0045+.00065*math.sin(math.pi*j/32)
            belt.vertex(Vector((0,0,waist-.022+.048*j/32))+Vector((math.cos(angle),math.sin(angle),0))*radius,
                        {'root':1},(i/256*8,j/32))
    belt.faces=[(j*256+i,j*256+(i+1)%256,(j+1)*256+(i+1)%256,(j+1)*256+i) for j in range(32) for i in range(256)]
    obj=belt.build('后土衣_玉组束腰',c,mats['ivory'],rig)
    obj.data.materials.append(mats['gold'])
    for face in obj.data.polygons:
        face.material_index=int(face.index//256 in [0,31])
    thin_shell(obj,.002)
    obj['运行时保留薄层']=True
    obj['佩饰挂点高度']=waist+.005
    obj['部位']='真实衣裙外包络承托的双层绢带，圆钝边缘与腰骨单影响'
    return obj
