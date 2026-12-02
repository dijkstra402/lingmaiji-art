"""按眼球弧面绘制眼睑权重，固定内外眦并保留向眼窝返折的皮肤。"""
import math

import bpy
import numpy as np
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree

from eye_surface import eye_sampler


def _smooth(value):
    t=max(0,min(1,value))
    return t*t*(3-2*t)


def _hermite(t,start,end,start_slope,end_slope,width):
    return ((2*t**3-3*t*t+1)*start+(t**3-2*t*t+t)*width*start_slope+
            (-2*t**3+3*t*t)*end+(t**3-t*t)*width*end_slope)


def _angular_shift(point,center,xs,lower,upper):
    if point.y>center.y or point.x<xs[0]-.002 or point.x>xs[-1]+.002:
        return 0.
    # 眼球周围的软组织随睑板滑动，外层眉弓保持骨性支撑。
    socket=_smooth((.0255-(point-center).length)/.005)
    anchor=socket*_smooth((point.x-xs[0]+.002)/.003)*_smooth((xs[-1]+.002-point.x)/.003)
    lo=float(np.interp(point.x,xs,lower))-.055
    hi=float(np.interp(point.x,xs,upper))+.055
    angle=math.atan2(point.z-center.z,center.y-point.y)
    # 返折层仍需正的角向间隔。闭合缝偏向下睑，上睑承担约三分之二行程。
    compression=.04
    contact=lo+(hi-lo)*.33
    if lo<=angle<=hi:
        return (contact-angle)*(1-compression)*anchor
    if lo-.62<angle<lo:
        dest=contact+(lo-contact)*compression
        return (_hermite((angle-lo+.62)/.62,lo-.62,dest,1,compression,.62)-angle)*anchor
    if hi<angle<hi+.85:
        dest=contact+(hi-contact)*compression
        return (_hermite((angle-hi)/.85,dest,hi+.85,compression,1,.85)-angle)*anchor
    return 0.


def _visible_sections(eye,skin,sample,columns=65,rows=113):
    sections=[]
    for x in np.linspace(eye.x-.020,eye.x+.020,columns):
        visible=[]
        for z in np.linspace(eye.z-.009,eye.z+.009,rows):
            origin=Vector((x,-.35,z))
            globe=sample(origin)
            if globe is None:
                continue
            flesh=skin.ray_cast(origin,Vector((0,1,0)),.6)[0]
            if flesh is None or globe.y<flesh.y-.0001:
                visible.append(globe)
        if visible:
            sections.append((float(x),visible[0],visible[-1]))
    return sections


def calibrate_lids(body,eyes,rig):
    graph=bpy.context.evaluated_depsgraph_get()
    sample=eye_sampler(eyes,graph)
    skin=BVHTree.FromObject(body,graph)
    groups=body.vertex_groups
    head=groups['head'].index
    for side,sign in [('L',1),('R',-1)]:
        eye=rig.data.bones['eye.'+side].head_local
        cloud=[]
        for j in range(25):
            for i in range(41):
                hit=sample(Vector((eye.x-.022+.044*i/40,-.35,eye.z-.018+.034*j/24)))
                if hit is not None:
                    cloud.append(hit[:])
        cloud=np.array(cloud)
        mean=cloud.mean(axis=0)
        centered=cloud-mean
        sphere=np.linalg.lstsq(np.column_stack((2*centered,np.ones(len(cloud)))),
                               np.sum(centered**2,axis=1),rcond=None)[0]
        center=Vector(mean+sphere[:3])
        sections=_visible_sections(eye,skin,sample)
        xs=[x for x,_,_ in sections]
        lower=[math.atan2(p.z-center.z,center.y-p.y) for _,p,_ in sections]
        upper=[math.atan2(p.z-center.z,center.y-p.y) for _,_,p in sections]
        vertices=[v for v in body.data.vertices if v.co.x*sign>0]
        shifts=[_angular_shift(v.co,center,xs,lower,upper) for v in vertices]
        angles=(-min(shifts),-max(shifts))
        rig['眼睑拟合轴心_'+side]=center[:]
        rig['眼睑闭合弧度_'+side]=angles
        upper_id=groups['orbicularis03.'+side].index
        lower_id=groups['orbicularis04.'+side].index
        for vertex,shift in zip(vertices,shifts):
            row={g.group:g.weight for g in vertex.groups if groups[g.group].name in rig.data.bones}
            if not shift and upper_id not in row and lower_id not in row:
                continue
            static=sorted(((i,w) for i,w in row.items() if i not in (upper_id,lower_id) and w>0),
                          key=lambda pair:-pair[1])[:3] or [(head,1.)]
            angle=angles[0] if shift<0 else angles[1]
            tangent=math.tan(-shift/2)
            # 四元数归一化线性插值的反函数，得到此点沿闭合弧线所需的骨骼权重。
            weight=min(1,max(0,tangent/(math.sin(angle/2)+tangent*(1-math.cos(angle/2)))))
            total=sum(w for _,w in static)
            for index in row:
                groups[index].remove([vertex.index])
            if weight<1:
                for index,value in static:
                    groups[index].add([vertex.index],value/total*(1-weight),'REPLACE')
            if weight>0:
                groups[upper_id if shift<0 else lower_id].add([vertex.index],weight,'REPLACE')
    bpy.context.view_layer.update()


def _posed_vertices(obj,graph):
    vertices=obj.evaluated_get(graph).data.vertices
    points=np.empty((len(vertices),3),dtype=np.float32)
    vertices.foreach_get('co',points.ravel())
    return points.astype(np.float64)


def _corneal_offset(x,z,y,cornea):
    globe,normal,_,_=cornea.ray_cast(Vector((x,-.35,z)),Vector((0,1,0)),.6)
    if globe is None:
        return 0.
    offset=globe.y-.0006-y
    return offset*.83*_smooth((-normal.y-.22)/.43)*_smooth((.036-abs(offset))/.017)


def _closure_depth(point,cornea,skin,rig,sections):
    height=rig.get('眼睑高度偏移',0.)
    depth=rig.get('眼睑深度偏移',0.)
    if point.y>-.108+depth or not 1.678+height<point.z<1.718+height:
        return 0.
    side='L' if point.x>0 else 'R'
    center=rig['眼睑拟合轴心_'+side][0]
    strength=_smooth((.017-abs(point.x-center))/.004)*_smooth((.020-abs(point.z-1.698-height))/.008)
    if not strength:
        return 0.
    # 内眦下缘固定在泪阜旁，保留前后间距，避免返折的内层与外层贴穿。
    medial=(center-point.x)*(1 if center>0 else -1)
    strength*=(1-.65*_smooth((medial-.003)/.006)*_smooth((1.700+height-point.z)/.003))
    original=strength*_corneal_offset(point.x,point.z,point.y,cornea)
    xs,lower,upper=sections[side]
    x=max(xs[0],min(xs[-1],point.x))
    z=max(float(np.interp(x,xs,lower)),min(float(np.interp(x,xs,upper)),point.z))
    blend=_smooth((abs(point.z-z)-.001)/.003)
    if not blend:
        return original
    # 延续睑裂边缘的组织厚度，使眉弓与眼下软组织平顺衔接。
    distance=math.hypot((point.x-x)/.006,(point.z-z)/.009)
    if distance>=1:
        return original*(1-blend)
    here=skin.ray_cast(Vector((point.x,-.35,point.z)),Vector((0,1,0)),.6)[0]
    rim=skin.ray_cast(Vector((x,-.35,z)),Vector((0,1,0)),.6)[0]
    if here is None or rim is None:
        return 0.
    extension=strength*_smooth(1-distance)*_corneal_offset(x,z,point.y+rim.y-here.y,cornea)
    return original*(1-blend)+extension*blend


def _sculpt_closure(rig,scene):
    scene.frame_set(1)
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    objects=rig.users_collection[0].objects
    body=next(o for o in objects if o.name.startswith('连续人体_'))
    eyes=next(o for o in objects if o.name.startswith('双眼_'))
    lashes=next(o for o in objects if o.name.startswith('剑修眼睑_'))
    open_skin=BVHTree.FromObject(body,graph)
    sample=eye_sampler(eyes,graph)
    sections={}
    for side in ('L','R'):
        edges=_visible_sections(rig.data.bones['eye.'+side].head_local,open_skin,sample)
        sections[side]=([x for x,_,_ in edges],[lo.z for _,lo,_ in edges],[hi.z for _,_,hi in edges])
    scene.frame_set(13)
    bpy.context.view_layer.update()
    cornea=BVHTree.FromObject(eyes,graph)
    skin=BVHTree.FromObject(body,graph)
    rig['合睑贴合']=1.
    for obj in (body,lashes):
        modifiers=[m for m in obj.modifiers if m.show_viewport and m.type in ('MASK','SUBSURF')]
        for modifier in modifiers:
            modifier.show_viewport=False
        bpy.context.view_layer.update()
        posed=_posed_vertices(obj,graph)
        original=np.array([v.co[:] for v in obj.data.vertices])
        change=np.zeros_like(posed)
        for i,position in enumerate(posed):
            point=Vector(position)
            if obj==lashes:
                point=skin.find_nearest(point)[0]
            change[i,1]=_closure_depth(point,cornea,skin,rig,sections)
        obj.shape_key_add(name='基形',from_mix=False)
        key=obj.shape_key_add(name='合睑贴合',from_mix=False)
        key.value=1.
        # 分别沿三轴平移笼形，取得 Blender 当前蒙皮的实际局部变换，再把峰值修形还原到静止空间。
        axes=[]
        for axis in range(3):
            trial=original.copy()
            trial[:,axis]+=.005
            key.data.foreach_set('co',trial.astype(np.float32).ravel())
            obj.data.update()
            bpy.context.view_layer.update()
            axes.append((_posed_vertices(obj,graph)-posed)/.005)
        moving=np.flatnonzero(np.abs(change[:,1])>1.e-9)
        original[moving]+=np.linalg.solve(np.stack(axes,axis=2)[moving],change[moving,:,None])[:,:,0]
        key.data.foreach_set('co',original.astype(np.float32).ravel())
        driver=key.driver_add('value').driver
        driver.type='SUM'
        control=driver.variables.new()
        control.type='SINGLE_PROP'
        control.targets[0].id=rig
        control.targets[0].data_path='["合睑贴合"]'
        obj.data.update()
        for modifier in modifiers:
            modifier.show_viewport=True


def normalize_blink_control(rig):
    rig['合睑贴合']=0.0
    count=0
    for action in bpy.data.actions:
        if not action.name.startswith(rig.name+'_'):
            continue
        for layer in action.layers:
            for strip in layer.strips:
                for curve in strip.channelbag(action.slots[0]).fcurves:
                    if curve.data_path=='["合睑贴合"]':
                        # 自定义属性早期为整数时，曲线会保留取整标志。
                        curve.update_autoflags(rig)
                        count+=1
    return count


def bake_blink(rig,scene):
    action=bpy.data.actions[rig.name+'_眨眼']
    rig.animation_data_create()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    for frame in range(1,26):
        scene.frame_set(frame)
        strength=max(0,1-abs(frame-13)/4)
        for side in ['L','R']:
            center=Vector(rig['眼睑拟合轴心_'+side])
            for name,angle in zip(('orbicularis03.','orbicularis04.'),rig['眼睑闭合弧度_'+side]):
                bone=rig.pose.bones[name+side]
                rest=bone.bone.matrix_local.to_quaternion()
                turn=Quaternion((1,0,0),angle*strength)
                offset=bone.bone.head_local-center
                bone.rotation_quaternion=rest.inverted()@turn@rest
                bone.location=rest.inverted()@(turn@offset-offset)
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)
    _sculpt_closure(rig,scene)
    for clip in [a for a in bpy.data.actions if a.name.startswith(rig.name+'_')]:
        rig.animation_data.action=clip
        rig.animation_data.action_slot=clip.slots[0]
        for frame in (range(1,26) if clip==action else (1,25)):
            rig['合睑贴合']=max(0.0,1-abs(frame-13)/4) if clip==action else 0.0
            rig.keyframe_insert('["合睑贴合"]',frame=frame,group='眼睑贴合')
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    rig['合睑贴合']=0.
    normalize_blink_control(rig)
    scene.frame_set(1)
