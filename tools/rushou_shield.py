"""守衡前臂盾的弧面板、闭合金缘、实际束臂带与独立武器资产。"""
import math

import bpy
import numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import interpolate_bezier

from build_library import camera,light,scene_settings
from emei_weapon import attach_sword
from geometry import Surface,collection,stroke
from guardian_armor import studs
from human_topology import normalized,surface_projector
from rushou_armor import beast,finish


def outline(angle,scale=1):
    z=math.sin(angle)
    x=math.copysign(abs(math.cos(angle))**.8,math.cos(angle))*.21*(.85+.15*z)
    return Vector((x*scale,0,z*.34*scale))


def make_shield(c,rig,mats):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    mask=next(m for m in body.modifiers if m.type=='MASK')
    mask.show_viewport=False
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    points=[]
    faces=[]
    weights=[]
    for obj in [o for o in c.objects if o.type=='MESH']:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        base=len(points)
        points.extend(obj.matrix_world@v.co for v in mesh.vertices)
        faces.extend(tuple(base+i for i in t.vertices) for t in mesh.loop_triangles)
        groups={g.index:g.name for g in obj.vertex_groups if g.name in rig.data.bones}
        weights.extend(normalized({groups[g.group]:g.weight for g in v.groups if g.group in groups and g.weight>0}) for v in mesh.vertices)
        evaluated.to_mesh_clear()
    donor_data=bpy.data.meshes.new('守衡盾前臂衣料承托')
    donor_data.from_pydata(points,[],faces)
    donor=bpy.data.objects.new('守衡盾前臂衣料承托',donor_data)
    project,envelope=surface_projector(donor,weights,faces)
    mask.show_viewport=True
    bpy.context.view_layer.update()
    elbow=rig.data.bones['lowerarm01.L'].head_local
    wrist=rig.data.bones['wrist.L'].head_local
    axis=(elbow-wrist).normalized()
    up=axis
    radial=Vector((1,0,0))
    radial=(radial-axis*radial.dot(axis)).normalized()
    # 前臂径向外偏三十度通过实际动作拟合，不能直接套用世界正面朝向。
    front=radial*math.cos(-math.pi/6)+axis.cross(radial)*math.sin(-math.pi/6)
    across=(-front).cross(up).normalized()
    matrix=Matrix((across,-front,up)).transposed().to_4x4()
    center_arm=wrist.lerp(elbow,.50)
    matrix.translation=center_arm+front*.094
    strap_u=axis.cross(Vector((0,0,1))).normalized()
    strap_v=axis.cross(strap_u).normalized()
    inverse=matrix.inverted()
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    bone=rig.data.edit_bones.new('shield_mount.L')
    bone.head=matrix.translation
    bone.tail=bone.head+up*.08
    bone.parent=rig.data.edit_bones['lowerarm02.L']
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    god_scene=bpy.context.scene
    scene=bpy.data.scenes.new('守衡盾_编辑')
    bpy.context.window.scene=scene
    scene_settings(scene)
    weapon=collection('WPN_SH_RS01')
    weapon['名称']='守衡盾'
    weapon['原点']='弧面盾中心，盾顶朝正Z，正面朝负Y'
    weapon['类型']='独立前臂盾'
    plate=Surface()
    scales=[1,.85,.60,.30,.08]
    n=128
    for side in range(2):
        for radius in scales:
            for i in range(n):
                p=outline(i/n*math.tau,radius)
                p.y=-.008-.024*(1-radius*radius)+.007*side
                plate.vertex(p,{},((.25 if side==0 else .75)+p.x/.42*.45,.5+p.z/.68*.9))
    for i in range(n):
        j=(i+1)%n
        for ring in range(4):
            a=ring*n
            b=(5+ring)*n
            plate.faces.extend([(a+i,a+j,a+n+j,a+n+i),(b+i,b+n+i,b+n+j,b+j)])
        plate.faces.append((i,5*n+i,5*n+j,j))
    plate.faces.extend([tuple(4*n+i for i in range(n)),tuple(9*n+i for i in reversed(range(n)))])
    panel=finish(plate.build('守衡盾_七毫米弧面盾板',weapon,mats['dark']),Matrix.Identity(4))
    bpy.context.view_layer.update()
    plate_surface=BVHTree.FromObject(panel,bpy.context.evaluated_depsgraph_get())

    def on_plate(x,z):
        p,normal,_,_=plate_surface.ray_cast((x,-.4,z),(0,1,0),.5)
        assert p is not None,'錾纹超出真实盾面'
        return p+normal*.00045
    rim=Surface()
    for depth in [-.004,.001]:
        for radius in [.99,.91]:
            for i in range(n):
                p=outline(i/n*math.tau,radius)
                p.y=-.008-.024*(1-radius*radius)+depth
                rim.vertex(p,{},((p.x+.21)/.42,(p.z+.34)/.68))
    for i in range(n):
        j=(i+1)%n
        rim.faces.extend([(i,j,n+j,n+i),(2*n+i,3*n+i,3*n+j,2*n+j),(i,2*n+i,2*n+j,j),(n+i,n+j,3*n+j,3*n+i)])
    finish(rim.build('守衡盾_环形鎏金包边',weapon,mats['gold']),Matrix.Identity(4))
    rivets=Surface()
    for i in range(20):
        p=outline((i+.5)/20*math.tau,.95)
        p.y=-.008-.024*(1-.95**2)-.005
        studs(rivets,p,.003,{})
    finish(rivets.build('守衡盾_二十枚金铆',weapon,mats['gold']),Matrix.Identity(4))
    badge=Matrix.Identity(4)
    badge.translation=(0,-.037,.065)
    beast(weapon,mats,'守衡盾_兽面',badge,1)
    engraving=Surface()
    for sign in [-1,1]:
        for level in range(3):
            points=[]
            for j in range(81):
                t=j/80
                a=t*math.tau*1.15
                r=.031*(1-.84*t)
                x=sign*(.063+level*.008+r*math.cos(a))
                z=-.060-level*.052+r*math.sin(a)
                points.append(on_plate(x,z))
            stroke(engraving,points,.00085,lambda j:{},8)
    finish(engraving.build('守衡盾_六道回云錾纹',weapon,mats['gold']),Matrix.Identity(4))
    meander=Surface()
    for k in range(48):
        a=(k+.5)/48*math.tau
        center=outline(a,.84)
        tangent=(outline(a+.001,.84)-outline(a-.001,.84)).normalized()
        inward=Vector((-tangent.z,0,tangent.x))
        if inward.dot(-center)<0:
            inward=-inward
        corners=[(-.006,-.0025),(.006,-.0025),(.006,.0025),(-.002,.0025),(-.002,.0003),(.003,.0003)]
        corners=[Vector(p) for p in corners]
        path=[corners[0]]
        for i in range(1,len(corners)-1):
            incoming=(corners[i]-corners[i-1]).normalized()
            outgoing=(corners[i+1]-corners[i]).normalized()
            start=corners[i]-incoming*.0009
            end=corners[i]+outgoing*.0009
            previous=path[-1]
            path.extend(previous.lerp(start,float(t)) for t in np.linspace(0,1,13)[1:])
            path.extend(interpolate_bezier(start,start+incoming*.000497,end-outgoing*.000497,end,13)[1:])
        previous=path[-1]
        path.extend(previous.lerp(corners[-1],float(t)) for t in np.linspace(0,1,13)[1:])
        points=[]
        for p in path:
            world=center+tangent*p.x+inward*p.y
            points.append(on_plate(world.x,world.z))
        stroke(meander,points,.00038,lambda j:{},6)
    finish(meander.build('守衡盾_四十八段内缘回纹',weapon,mats['gold']),Matrix.Identity(4))
    straps=Surface()
    rows,columns=7,96
    centers=[]
    for center_z in [-.035,.035]:
        base=len(straps.vertices)
        centers.append([])
        radial=[]
        for j in range(rows):
            z=center_z+(j/(rows-1)-.5)*.022
            center=center_arm+axis*z
            ring=[]
            for i in range(columns):
                angle=i/columns*math.tau
                direction=strap_u*math.cos(angle)+strap_v*math.sin(angle)
                p,normal,_,_=envelope.ray_cast(center+direction*.16,-direction,.30)
                assert p is not None,'盾带未命中实际前臂或衣料'
                ring.append((p-center).dot(direction))
            radial.append(ring)
        radial=np.asarray(radial)
        frequency=np.fft.rfft(radial,axis=1)
        frequency[:,9:]=0
        smooth=np.fft.irfft(frequency,n=columns,axis=1)
        # 低阶环向曲线跨过衣料分片接缝，整体抬离外包络，皮带不复制甲边折痕。
        smooth+=np.max(radial+.0045-smooth)
        for j in range(rows):
            z=center_z+(j/(rows-1)-.5)*.022
            center=center_arm+axis*z
            for i in range(columns):
                angle=i/columns*math.tau
                direction=strap_u*math.cos(angle)+strap_v*math.sin(angle)
                world=center+direction*float(smooth[j,i])
                local=inverse@world
                straps.vertex(local,{},(i/columns*3,j/(rows-1)))
                if j==rows//2:
                    centers[-1].append(local)
        straps.faces.extend((base+j*columns+i,base+j*columns+(i+1)%columns,base+(j+1)*columns+(i+1)%columns,base+(j+1)*columns+i) for j in range(rows-1) for i in range(columns))
    obj=straps.build('守衡盾_双束臂革带',weapon,mats['leather'])
    solid=obj.modifiers.new('束臂带实体厚度','SOLIDIFY')
    solid.thickness=.0018
    solid.offset=-1
    bevel=obj.modifiers.new('皮带圆边','BEVEL')
    bevel.width=.00025
    bevel.segments=2
    bridges=Surface()
    for level,center_z in enumerate([-.035,.035]):
        for sign in [-1,1]:
            end=max(centers[level],key=lambda p:sign*p.x)
            start=Vector((sign*.055,-.007,center_z))
            path=interpolate_bezier(start,start+Vector((0,.025,0)),end-Vector((0,.025,0)),end,25)
            rings=[]
            for i,p in enumerate(path):
                tangent=(path[min(i+1,24)]-path[max(i-1,0)]).normalized()
                u=Vector((0,0,1))
                rings.append((p,u*.0035,tangent.cross(u).normalized()*.0035))
            bridges.loft(rings,lambda j,a:{},12)
    finish(bridges.build('守衡盾_四座承托拱桥',weapon,mats['dark']),Matrix.Identity(4))
    for obj in weapon.objects:
        bpy.context.view_layer.objects.active=obj
        for modifier in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        finish(obj,Matrix.Identity(4))
        obj['资源标识']=weapon.name
        obj['部位']='武器'
    camera('守衡盾编辑相机',(1.1,-1.9,.8),(0,0,0),65)
    light('守衡盾主光',(-2,-3,3),500,(1,.94,.82),2)
    bpy.context.window.scene=god_scene
    god_scene.collection.children.link(weapon)
    bpy.context.view_layer.update()
    attach_sword(weapon,c,rig,matrix,'shield_mount.L')
    for obj in c.objects:
        if obj.name.startswith('守衡盾_兽面_'):
            obj['运行时保留薄层']=True
        if not obj.name.startswith('守衡盾_双束臂革带_持握'):
            continue
        obj.vertex_groups.clear()
        for vertex in obj.data.vertices:
            for name,weight in project(vertex.co).items():
                group=obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
                group.add([vertex.index],weight,'REPLACE')
        obj['运行时保留薄层']=True
    god_scene.collection.children.unlink(weapon)
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(donor_data)
    return weapon,matrix
