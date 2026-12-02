"""分开肩甲实体，制作贯穿叠层的铆扣与贴合实物的回云鎏饰。"""
import math

import bmesh
import bpy
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree

from geometry import Surface
from rushou_armor import finish


def tailor_shoulders(c,rig,mats):
    for side,sign in [('L',1),('R',-1)]:
        shoulder=rig.data.bones['upperarm01.'+side].head_local
        axis=(rig.data.bones['lowerarm01.'+side].head_local-shoulder).normalized()
        up=Vector((sign*.7,0,.7))
        up=(up-axis*up.dot(axis)).normalized()
        front=axis.cross(up).normalized()
        row={'upperarm01.'+side:1}
        panels=[]
        controls=[]
        trees=[]
        for layer in range(3):
            obj=c.objects['蓐收甲_叠片肩甲_'+side+'_'+str(layer)]
            for candidate in [obj,c.objects['蓐收甲_肩缘包金_'+side+'_'+str(layer)]]:
                for vertex in candidate.data.vertices:
                    offset=vertex.co-shoulder
                    radial=(offset-axis*offset.dot(axis)).normalized()
                    vertex.co+=radial*(.007*layer)
                candidate.data.update()
            controls.append([v.co.copy() for v in obj.data.vertices[-231:]])
            bpy.context.view_layer.objects.active=obj
            for modifier in list(obj.modifiers):
                bpy.ops.object.modifier_apply(modifier=modifier.name)
            bm=bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
            bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
            bm.to_mesh(obj.data)
            bm.free()
            obj.data.calc_loop_triangles()
            trees.append(BVHTree.FromPolygons([v.co for v in obj.data.vertices],[tuple(t.vertices) for t in obj.data.loop_triangles],all_triangles=True))
            panels.append(obj)
            old=c.objects['蓐收甲_肩缘铆钉_'+side+'_'+str(layer)]
            data=old.data
            bpy.data.objects.remove(old,do_unlink=True)
            bpy.data.meshes.remove(data)

        cutters=Surface()
        pins=[Surface() for _ in range(3)]
        probes=[]
        for layer in range(3):
            for k in [3,10,16,22,29]:
                a=-1.3+k/32*2.6
                direction=up*math.cos(a)+front*math.sin(a)
                origin=shoulder+axis*(.015+layer*.045+.085*.94)
                hits=[hit for tree in trees if (hit:=tree.ray_cast(origin+direction*.4,-direction,.4))[0] is not None]
                point,normal,_,_=max(hits,key=lambda hit:(hit[0]-origin).dot(direction))
                outside=[hit[0] for tree in trees if (hit:=tree.ray_cast(point+normal*.008,-normal,.05))[0] is not None]
                inside=[hit[0] for tree in trees if (hit:=tree.ray_cast(point-normal*.04,normal,.05))[0] is not None]
                outer=max(outside,key=lambda p:p.dot(normal))
                inner=min(inside,key=lambda p:p.dot(normal))
                u=(axis-normal*axis.dot(normal)).normalized()
                v=normal.cross(u).normalized()
                cutters.loft([(inner-normal*.004,u*.00115,v*.00115),(outer+normal*.004,u*.00115,v*.00115)],lambda j,a:{},24)
                profile=[(inner+normal*.0003,.00065),(inner+normal*.0008,.00085),
                         (outer+normal*.00005,.00085),(outer+normal*.00013,.0024),
                         (outer+normal*.00035,.00275),(outer+normal*.00080,.00245),
                         (outer+normal*.00115,.0016),(outer+normal*.00130,.00015)]
                pins[layer].loft([(p,u*r,v*r) for p,r in profile],lambda j,a:row,16)
                start=outer+normal*.008
                probes.append([*start,*(-normal),(outer-inner).dot(normal)+.016])
        cutter=finish(cutters.build('肩甲铆孔刀具_'+side,c,mats['metal']),Matrix.Identity(4))
        c['肩甲穿孔轴.'+side]=probes
        for layer,obj in enumerate(panels):
            obj['设计通孔数']=sum(trees[layer].ray_cast(Vector(p[:3]),Vector(p[3:6]),p[6])[0] is not None for p in probes)
            bpy.context.view_layer.objects.active=obj
            modifier=obj.modifiers.new('叠片实际铆孔','BOOLEAN')
            modifier.operation='DIFFERENCE'
            modifier.solver='EXACT'
            modifier.object=cutter
            bpy.ops.object.modifier_apply(modifier=modifier.name)
            finish(obj,Matrix.Identity(4))
            obj.vertex_groups.clear()
            obj.vertex_groups.new(name='upperarm01.'+side).add(list(range(len(obj.data.vertices))),1,'REPLACE')
            bevel=obj.modifiers.new('孔口圆钝收边','BEVEL')
            bevel.width=.00012
            bevel.segments=3
            bevel.angle_limit=1.0
            normal=obj.modifiers.new('肩甲面积法线','WEIGHTED_NORMAL')
            normal.mode='FACE_AREA'
            normal.keep_sharp=True
            arm=obj.modifiers.new('上臂实际承托','ARMATURE')
            arm.object=rig
            arm.use_deform_preserve_volume=True
            obj['运行时保留薄层']=True
            finish(pins[layer].build('蓐收甲_肩缘铆钉_'+side+'_'+str(layer),c,mats['gold'],rig),Matrix.Identity(4))['运行时保留薄层']=True

            def sample(s,a):
                along=s*6
                around=(a+1.3)/2.6*32
                j,k=min(5,int(along)),min(31,int(around))
                f,g=along-j,around-k
                p=controls[layer][j*33+k].lerp(controls[layer][j*33+k+1],g).lerp(controls[layer][(j+1)*33+k].lerp(controls[layer][(j+1)*33+k+1],g),f)
                delta=p-shoulder
                radial=(delta-axis*delta.dot(axis)).normalized()
                point,normal,_,_=trees[layer].ray_cast(p+radial*.04,-radial,.08)
                return point+normal*.00015,normal

            clouds=Surface()
            for center in [-.72,0,.72]:
                points=[]
                normals=[]
                for j in range(57):
                    t=j/56
                    a=math.tau*1.12*t
                    r=1-.82*t
                    p,n=sample(.22+.085*r*math.sin(a),center+.18*r*math.cos(a))
                    points.append(p)
                    normals.append(n)
                rings=[]
                for j,p in enumerate(points):
                    tangent=(points[min(j+1,56)]-points[max(j-1,0)]).normalized()
                    u=tangent.cross(normals[j]).normalized()
                    rings.append((p,u*.00055,tangent.cross(u).normalized()*.00020))
                clouds.loft(rings,lambda j,a:row,8)
            obj=finish(clouds.build('蓐收饰_肩甲回云_'+side+'_'+str(layer),c,mats['gold'],rig),Matrix.Identity(4))
            obj['运行时整理线段']=True
            obj['远景移除']=True
        data=cutter.data
        bpy.data.objects.remove(cutter,do_unlink=True)
        bpy.data.meshes.remove(data)
