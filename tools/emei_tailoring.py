"""按实际臂部关节制作开放袖筒、内衬、袖口织带与缉线。"""
import math

import bpy
from mathutils import Vector
from mathutils.geometry import interpolate_bezier

from geometry import Surface,stroke


def tailor_sleeves(c,rig,mats,skin_tree):
    for obj in list(c.objects):
        if obj.name.startswith(('守脉袍_肩部裁片','守脉袍_肩部压线','守脉袍_宽袖.','守脉袍_袖缘.')):
            bpy.data.objects.remove(obj,do_unlink=True)
    for side in ['L','R']:
        shoulder=rig.data.bones['upperarm01.'+side].head_local
        elbow=rig.data.bones['lowerarm01.'+side].head_local
        wrist=rig.data.bones['wrist.'+side].head_local
        start=Vector((shoulder.x*.50,shoulder.y,shoulder.z-.010))
        end=elbow.lerp(wrist,.77)
        middle=(end-start)/6
        centers=interpolate_bezier(start,start+(elbow-start)/3,elbow-middle,elbow,21)[:-1]
        centers+=interpolate_bezier(elbow,elbow+middle,end-(end-elbow)/3,end,21)

        def point(t,a,lift=0):
            index=min(39,int(t*40))
            center=centers[index].lerp(centers[index+1],t*40-index)
            tangent=(centers[min(40,index+1)]-centers[max(0,index-1)]).normalized()
            up=(Vector((0,0,1))-tangent*tangent.z).normalized()
            across=up.cross(tangent)
            radius=.082-.003*math.exp(-((t-.52)/.20)**2)+.004*t**3
            fold=(.0026*math.sin(a*7+1.3*t)*math.sin(t*math.pi)**2+
                  .0012*math.sin(a*13-2*t)*math.exp(-((t-.55)/.20)**2))
            radius+=fold
            result=center+across*radius*math.cos(a)+up*(radius*math.sin(a)-.010*math.sin(t*math.pi)*max(0,-math.sin(a))**2)
            if t>.25:
                hit,normal,index,distance=skin_tree.find_nearest(result)
                ease=.018+.006*math.exp(-((t-.53)/.13)**2)
                result+=normal*max(0,ease-(result-hit).dot(normal))
            result.z+=.005*math.exp(-((t-.56)/.13)**2)
            return result+(across*math.cos(a)+up*math.sin(a))*lift

        def weights(t):
            support=max(0,1-abs(t-.5)/.26)
            support=support*support*(3-2*support)
            twist=max(0,min(1,(t-.66)/.34))*.6
            return {'upperarm02.'+side:1-support if t<.5 else 0,
                    'lowerarm01.'+side:(1-support)*(1-twist) if t>=.5 else 0,
                    'lowerarm02.'+side:(1-support)*twist if t>=.5 else 0,
                    'sleeve_elbow.'+side:support}

        sleeve=Surface()
        for j in range(41):
            t=j/40
            for k in range(64):
                a=k/64*math.tau
                p=point(t,a)
                sleeve.vertex(p,weights(t),(k/64,t))
        sleeve.faces=[(j*64+k,j*64+(k+1)%64,(j+1)*64+(k+1)%64,(j+1)*64+k) for j in range(40) for k in range(64)]
        obj=sleeve.build('守脉袍_宽袖.'+side,c,mats['moon_silk'],rig)
        group=obj.vertex_groups.new(name='肘部曲面整理')
        for vertex in obj.data.vertices:
            t=(vertex.index//64)/40
            if .3<t<.8:
                group.add([vertex.index],math.sin(math.pi*(t-.3)/.5)**2,'REPLACE')
        smooth=obj.modifiers.new('肘部曲面整理','SMOOTH')
        smooth.vertex_group=group.name
        smooth.factor=.8
        smooth.iterations=6
        bpy.context.view_layer.objects.active=obj
        bpy.ops.object.modifier_move_up(modifier=smooth.name)
        bpy.ops.object.modifier_apply(modifier=smooth.name)
        obj.vertex_groups.remove(obj.vertex_groups['肘部曲面整理'])
        lengths=[[0] for k in range(64)]
        for j in range(1,41):
            for k in range(64):
                lengths[k].append(lengths[k][-1]+(obj.data.vertices[j*64+k].co-obj.data.vertices[(j-1)*64+k].co).length)
        uv=obj.data.uv_layers.active.data
        for loop in obj.data.loops:
            j,k=divmod(loop.vertex_index,64)
            uv[loop.index].uv.y=lengths[k][j]/lengths[k][-1]
        obj.data.materials.append(mats['ink_cloth'])
        obj['部位']='上衣'
        obj['袖口结构']='开放袖口与独立内衬，无端面封盖'
        thickness=obj.modifiers.new('袖料与内衬厚度','SOLIDIFY')
        thickness.thickness=.0015
        thickness.offset=-1
        thickness.material_offset=1
        thickness.material_offset_rim=1
        band=Surface()
        for j in range(5):
            t=.86+.14*j/4
            for k in range(64):
                a=k/64*math.tau
                band.vertex(point(t,a,.0018),weights(t),(k/64,j/4))
        band.faces=[(j*64+k,j*64+(k+1)%64,(j+1)*64+(k+1)%64,(j+1)*64+k) for j in range(4) for k in range(64)]
        band.build('守脉袍_袖缘.'+side,c,mats['mountain_blue'],rig)
        seams=Surface()
        for t in [.865,.995]:
            points=[point(t,k/64*math.tau,.0031) for k in range(65)]
            rows=[weights(t) for k in range(65)]
            stroke(seams,points,.0008,lambda j:rows[j],6)
        seams.build('守脉袍_袖口缉线.'+side,c,mats['gold'],rig)
