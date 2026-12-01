"""制作叠合革鞓、真实穿孔、贴缝革袢与曲面火纹带钩。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import convex_hull_2d,intersect_line_line_2d

from earthgod_costume import lined_panel
from geometry import Surface,stroke
from zhurong_crown import OUTLINE,WINDOW,contour


def make_belt(c,rig,mats,skin):
    row={'root':1}
    start=-math.pi/2-.17
    extent=math.tau+.35
    graph=bpy.context.evaluated_depsgraph_get()
    clothing=[BVHTree.FromObject(o,graph) for o in c.objects if o.name.startswith(('火祭衣_前斜帛','火祭衣_背斜帛','火祭衣_裙片_','训练内衫与长裤_'))]
    sections=[]
    for j in range(17):
        z=1.008+.058*j/16
        blend=min(1,max(0,(z-1.028)/.030))
        blend=blend*blend*(3-2*blend)
        padding=.013-.009*blend
        points=[]
        for i in range(128):
            direction=Vector((math.cos(math.tau*i/128),math.sin(math.tau*i/128),0))
            radius=skin.ray_cast((0,0,z),direction,.4)[0].xy.length+padding
            for tree in clothing:
                for offset in [-.0018,0,.0018]:
                    hit=tree.ray_cast(Vector((0,0,z+offset))+direction*.45,-direction,.45)[0]
                    if hit is not None:
                        radius=max(radius,hit.xy.length+.0025)
            points.append(direction.xy*radius)
        hull=[points[i] for i in convex_hull_2d(points)]
        radii=[]
        for i in range(257):
            direction=Vector((math.cos(math.tau*i/256),math.sin(math.tau*i/256)))
            hits=[hit.length for k,a in enumerate(hull) if (hit:=intersect_line_line_2d(Vector((0,0)),direction*.5,a,hull[(k+1)%len(hull)])) is not None]
            radii.append(max(hits))
        sections.append(radii)
    sections=np.asarray(sections)
    limit=sections.copy()
    for _ in range(12):
        sections[1:-1]=np.maximum(limit[1:-1],.5*(sections[:-2]+sections[2:]))

    def at(angle,z,lift):
        along=(z-1.008)/.058*16
        around=angle%math.tau/math.tau*256
        j,i=min(15,int(along)),min(255,int(around))
        s,t=along-j,around-i
        radius=(sections[j][i]*(1-t)+sections[j][i+1]*t)*(1-s)+(sections[j+1][i]*(1-t)+sections[j+1][i+1]*t)*s
        normal=Vector((math.cos(angle),math.sin(angle),0))
        return Vector((0,0,z))+normal*(radius-.013+lift),normal

    def sample(t,v,height):
        angle=start+extent*t
        blend=min(1,max(0,(angle-start-math.tau+.35)/.35))
        blend=blend*blend*(3-2*blend)
        half=.029-.015*blend
        z=1.037+half*v
        angle-=.055*v*v*t**40
        lift=.013+.0013*math.sin(math.pi*(z-1.008)/.058)+.0037*blend+height
        return at(angle,z,lift)[0]

    columns=sorted({-1,-.95,-.92,-.88,-.80,-.60,-.50,0,.50,.60,.80,.88,.92,.95,1,*[j/8 for j in range(-7,8)]})
    profile=[(v,float(np.interp(abs(v),[0,.92,1],[0,0,.00045]))) for v in columns]
    profile.extend((v,float(np.interp(abs(v),[0,.50,.80,.88,.95,1],[.0034,.0033,.0031,.0030,.0028,.0023]))) for v in reversed(columns))
    belt=Surface()
    for j in range(257):
        for v,h in profile:
            belt.vertex(sample(j/256,v,h),row,(j/256*6,.5+v*.42+h*4))
    count=len(profile)
    for j in range(256):
        for i in range(count):
            q=(i+1)%count
            belt.faces.append((j*count+i,j*count+q,(j+1)*count+q,(j+1)*count+i))
    for j in [0,256]:
        for i in range(len(columns)-1):
            face=(j*count+i,j*count+i+1,j*count+count-i-2,j*count+count-i-1)
            belt.faces.append(tuple(reversed(face)) if j==0 else face)
    obj=belt.build('火祭衣_束腰',c,mats['革'])
    for polygon in obj.data.polygons[-2*(len(columns)-1):]:
        for index in polygon.loop_indices:
            v,h=profile[obj.data.loops[index].vertex_index%count]
            obj.data.uv_layers.active.data[index].uv=(.5+v*.42,.70+h*20)

    cutters=Surface()
    hole_angles=[-.095,-.035,.025,.085]
    probes=[]
    for a in hole_angles:
        point,normal=at(-math.pi/2+a,1.037,0)
        up=(Vector((0,0,1))-normal*normal.z).normalized()
        across=normal.cross(up).normalized()
        cutters.loft([(point+normal*.008,up*.0018,across*.0018),(point+normal*.030,up*.0018,across*.0018)],lambda j,a:row,32)
        probes.append([list(point+normal*.020),list(normal)])
    cutter=cutters.build('束腰穿孔刀具',c,mats['革'])
    for candidate in [obj,cutter]:
        bm=bmesh.new()
        bm.from_mesh(candidate.data)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(candidate.data)
        bm.free()
    bpy.context.view_layer.objects.active=obj
    modifier=obj.modifiers.new('原生带端穿孔','BOOLEAN')
    modifier.operation='DIFFERENCE'
    modifier.solver='EXACT'
    modifier.object=cutter
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    data=cutter.data
    bpy.data.objects.remove(cutter,do_unlink=True)
    bpy.data.meshes.remove(data)
    obj.vertex_groups.new(name='root').add(list(range(len(obj.data.vertices))),1,'REPLACE')
    obj.parent=rig
    modifier=obj.modifiers.new('腰骨承托','ARMATURE')
    modifier.object=rig
    modifier.use_deform_preserve_volume=True
    obj['叠合穿孔探针']=probes
    obj['叠合角度弧度']=.35
    obj['主体厚度米']=.0034
    obj['设计带端间隙米']=.0003
    obj['带端根梢']=[list(sample(0,0,.0017)),list(sample(1,0,.0017))]
    obj['壁厚探针']=[[list(sample(t,0,.0017)),list(at(start+extent*t,1.037,0)[1])] for t in [.16,.28,.40,.55,.70,.82]]
    obj['叠合间隙探针']=[list(at(-math.pi/2-.13,1.046,.020)[0]),list(at(-math.pi/2-.13,1.046,0)[1])]

    stitches=Surface()
    for v in [-.79,.79]:
        for j in range(190):
            points=[sample((j+.12+.60*k/2)/190,v,.00355+.00030*math.sin(math.pi*k/2)) for k in range(3)]
            rings=[]
            for k,p in enumerate(points):
                tangent=(points[min(k+1,2)]-points[max(k-1,0)]).normalized()
                outward=Vector((p.x,p.y,0)).normalized()
                across=tangent.cross(outward).normalized()*.00022
                rings.append((p,across,tangent.cross(across).normalized()*.00022))
            stitches.loft(rings,lambda j,a:row,6)
    stitches.build('火祭衣_束腰鞍缝',c,mats['麻缝'],rig)

    def keeper(t,u):
        z=1.037+.023*(2*t-1)
        point,normal=at(-math.pi/2+.14+u*.017,z,.0164+.0057*(1-abs(2*t-1)**8))
        return point,normal,row

    obj=lined_panel('束腰贴缝革袢',c,rig,mats['革'],keeper,33,7,.0011)
    obj.name='火祭衣_束腰革袢'
    obj.data.name=obj.name
    obj['根部探针']=[list(keeper(t,0)[0]) for t in [0,1]]

    copper=Surface()
    trim=Surface()
    outer,window=contour(OUTLINE),contour(WINDOW)

    def clasp(x,t,lift):
        return at(-math.pi/2+x*.17,1.010+.052*t,lift)[0]

    for lift in [.0235,.0247]:
        for outline in [outer,window]:
            for a,t in outline:
                copper.vertex(clasp(a,t,lift),row,(a*.35+.5,t))
    n=len(outer)
    for i in range(n):
        q=(i+1)%n
        copper.faces.extend([(i,q,n+q,n+i),(2*n+i,3*n+i,3*n+q,2*n+q),
                             (i,2*n+i,2*n+q,q),(n+i,n+q,3*n+q,3*n+i)])
    for outline in [outer,window]:
        path=outline[47:]+outline[:34]
        stroke(trim,[clasp(a,t,.02485) for a,t in path],.00016,lambda j:row,6)
    rings=[]
    for j in range(17):
        a=-.055+.11*j/16
        p,normal=at(-math.pi/2+a,1.037,.0241)
        up=(Vector((0,0,1))-normal*normal.z).normalized()
        rings.append((p,up*.0014,normal*.00065))
    copper.loft(rings,lambda j,a:row,8)
    base,normal=at(-math.pi/2+.025,1.037,0)
    up=(Vector((0,0,1))-normal*normal.z).normalized()
    path=[base+normal*(.0241-(.0241-.0158)*j/8) for j in range(9)]
    center=base+normal*.0158+up*.0022
    path.extend(center-up*(.0022*math.cos(math.pi*j/24))-normal*(.0022*math.sin(math.pi*j/24)) for j in range(1,13))
    path.extend([base+normal*.0136+up*.0030,base+normal*.0136+up*.0038])
    stroke(copper,path,.00085,lambda j:row,10)
    obj=copper.build('火祭饰_焰形带扣',c,mats['赤铜'],rig)
    obj['带钩接触探针']=list(path[-1])
    obj['钩首孔序号']=2
    trim.build('火祭饰_带钩金错纹',c,mats['鎏线'],rig)
    for obj in [o for o in c.objects if o.name in ['火祭衣_束腰','火祭衣_束腰鞍缝','火祭衣_束腰革袢','火祭饰_焰形带扣','火祭饰_带钩金错纹']]:
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        if obj.name=='火祭衣_束腰':
            # 布尔孔壁必须保留稳定的美化分面，耳切会重复连接细小返折边。
            bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='SHORT_EDGE',ngon_method='BEAUTY')
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(obj.data)
        bm.free()
