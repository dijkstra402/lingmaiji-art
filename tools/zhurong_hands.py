"""拟合皮肤内的指关节与局部蒙皮，并在既有肤质图中细化掌指浅褶。"""
import math

import bpy
import numpy as np
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree
from human_topology import normalized


def hand_frame(rig,side):
    origin=rig.data.bones['wrist.'+side].head_local
    forward=(rig.data.bones['finger3-1.'+side].head_local-origin).normalized()
    across=rig.data.bones['finger2-1.'+side].head_local-rig.data.bones['finger5-1.'+side].head_local
    across=(across-forward*across.dot(forward)).normalized()
    return origin,across,forward,forward.cross(across)*(1 if side=='R' else -1)


def refit_hand_joints(body,rig):
    """在中立皮肤内拟合指关节，保留网格与手腕以上的骨架。"""
    evaluation=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluation.to_mesh()
    mesh.calc_loop_triangles()
    points=[v.co.copy() for v in mesh.vertices]
    rows=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in mesh.vertices]
    faces=[tuple(t.vertices) for t in mesh.loop_triangles]
    evaluation.to_mesh_clear()
    hand={i for i,row in enumerate(rows) if sum(w for n,w in row.items() if n.startswith(('wrist.','metacarpal','finger')) and n.endswith('.R'))>.1}
    surface=BVHTree.FromPolygons(points,[t for t in faces if all(i in hand for i in t)],all_triangles=True)
    dorsal=hand_frame(rig,'R')[3]
    heads={}
    tails={}
    axes={b.name:b.matrix_local.to_3x3().col[2].copy() for b in rig.data.bones if b.name.startswith(('finger','metacarpal'))}
    for finger in range(1,6):
        ids={i for i,row in enumerate(rows) if sum(w for n,w in row.items() if n.startswith(f'finger{finger}-') and n.endswith('.R'))>.3}
        segment=BVHTree.FromPolygons(points,[t for t in faces if all(i in ids for i in t)],all_triangles=True)
        for joint in range(1,5):
            bone=rig.data.bones[f'finger{finger}-{min(joint,3)}.R']
            tangent=(bone.tail_local-bone.head_local).normalized()
            normal=(dorsal-tangent*dorsal.dot(tangent)).normalized()
            point=bone.head_local.copy() if joint<4 else bone.head_local.lerp(bone.tail_local,.8)
            original=point.copy()
            # 末节在甲床内部取截面，再沿相同轴线延伸，避免在指尖端盖外查询空截面。
            for axis in ([normal] if joint==1 else [normal,tangent.cross(normal).normalized(),normal]):
                tree=surface if joint==1 else segment
                a=tree.ray_cast(point+axis*.04,-axis,.08)[0]
                b=tree.ray_cast(point-axis*.04,axis,.08)[0]
                assert a is not None and b is not None,'关节截面未命中真实皮肤：'+str((finger,joint))
                point=(a+b)/2
            if joint<4:
                heads[f'finger{finger}-{joint}.R']=point
                continue
            tails[f'finger{finger}-3.R']=bone.tail_local+point-original
    body['指关节拟合最大位移米']=max((p-rig.data.bones[n].head_local).length for n,p in heads.items())
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for side in ['R','L']:
        for finger in range(1,6):
            for joint in range(1,4):
                key=f'finger{finger}-{joint}.R'
                bone=rig.data.edit_bones[f'finger{finger}-{joint}.'+side]
                a=heads[key]
                b=heads[f'finger{finger}-{joint+1}.R'] if joint<3 else tails[key]
                bone.head=Vector((-a.x,a.y,a.z)) if side=='L' else a
                bone.tail=Vector((-b.x,b.y,b.z)) if side=='L' else b
                bone.align_roll(axes[bone.name])
                if joint==1 and finger>1:
                    bone.parent.tail=bone.head
                    bone.parent.align_roll(axes[bone.parent.name])
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()


def refine_hand_weights(body,rig):
    donor=body.copy()
    donor.data=body.data.copy()
    bpy.context.scene.collection.objects.link(donor)
    original=[{donor.vertex_groups[g.group].name:g.weight for g in v.groups if donor.vertex_groups[g.group].name in rig.data.bones} for v in donor.data.vertices]
    bpy.ops.object.select_all(action='DESELECT')
    donor.select_set(True)
    bpy.context.view_layer.objects.active=donor
    donor.data.use_paint_mask_vertex=True
    updates={}
    for side in ['L','R']:
        for finger in range(1,6):
            names=[f'finger{finger}-{j}.'+side for j in range(1,4)]
            names.append(rig.data.bones[names[0]].parent.name)
            ids={i for i,row in enumerate(original) if sum(w for n,w in row.items() if n.startswith(f'finger{finger}-') and n.endswith('.'+side))>.05 and max(range(1,6),key=lambda f:sum(w for n,w in row.items() if n.startswith(f'finger{f}-') and n.endswith('.'+side)))==finger}
            for vertex in donor.data.vertices:
                vertex.select=vertex.index in ids
            bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
            for name in names:
                donor.vertex_groups.active_index=donor.vertex_groups[name].index
                bpy.ops.object.vertex_group_smooth(group_select_mode='ACTIVE',factor=.65,repeat=10)
            bpy.ops.object.mode_set(mode='OBJECT')
            for i in ids:
                kept={n:w for n,w in original[i].items() if n not in names}
                moving={donor.vertex_groups[g.group].name:g.weight for g in donor.data.vertices[i].groups if donor.vertex_groups[g.group].name in names}
                total=sum(moving.values())
                assert total>0,'原生平滑没有保留指骨权重'
                updates[i]=normalized({**kept,**{n:w*(1-sum(kept.values()))/total for n,w in moving.items()}})
    for name in {n for i,row in updates.items() for n in set(row)|set(original[i])}:
        body.vertex_groups[name].remove(list(updates))
    for i,row in updates.items():
        for name,weight in row.items():
            body.vertex_groups[name].add([i],weight,'REPLACE')
    data=donor.data
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(data)
    bpy.context.view_layer.objects.active=body
    body.select_set(True)
    body['指节权重']='逐指骨链原生平滑，保留原近端承托与四影响，不向邻指增加骨骼影响'
    bpy.context.view_layer.update()


def refine_hand_shape(body,rig):
    """沿实际掌指骨塑造连续手背，保留指腹、甲床与全部面部差量。"""
    mesh=body.data
    points=np.asarray([v.co[:] for v in mesh.vertices])
    normals=np.asarray([v.normal[:] for v in mesh.vertices])
    shift=np.zeros_like(points)
    for side in ['L','R']:
        origin,_,_,dorsal=hand_frame(rig,side)
        region=np.asarray([sum(g.weight for g in v.groups if body.vertex_groups[g.group].name.startswith(('wrist.','metacarpal','finger')) and body.vertex_groups[g.group].name.endswith('.'+side)) for v in mesh.vertices])
        facing=np.clip((np.einsum('ij,j->i',normals,np.asarray(dorsal))-.3)/.5,0,1)
        facing=facing*facing*(3-2*facing)*(region>.5)
        for finger in range(2,6):
            head=rig.data.bones[f'finger{finger}-1.'+side].head_local
            start=origin+(head-origin)*.18
            direction=(head-start).normalized()
            length=(head-start).length
            delta=points-np.asarray(start)
            along=np.einsum('ij,j->i',delta,np.asarray(direction))/length
            lateral=np.einsum('ij,j->i',delta,np.asarray(direction.cross(dorsal).normalized()))
            # 肌腱在掌背内渐起渐收，避免在腕口与指根形成细管或截断的硬脊。
            t=np.clip((along-.05)/.90,0,1)
            height=.00055*np.sin(t*math.pi)**2*np.exp(-(lateral/.0035)**2)
            shift+=height[:,None]*np.asarray(dorsal)*facing[:,None]
            family=np.asarray([sum(g.weight for g in v.groups if body.vertex_groups[g.group].name.startswith(f'finger{finger}-') and body.vertex_groups[g.group].name.endswith('.'+side)) for v in mesh.vertices])
            for joint,amplitude,width in [(1,.00125 if finger<4 else .00105,.006),(2,.00055,.0038),(3,.00030,.0028)]:
                bone=rig.data.bones[f'finger{finger}-{joint}.'+side]
                tangent=(bone.tail_local-bone.head_local).normalized()
                normal=(dorsal-tangent*dorsal.dot(tangent)).normalized()
                delta=points-np.asarray(bone.head_local)
                along=np.einsum('ij,j->i',delta,np.asarray(tangent))
                lateral=np.einsum('ij,j->i',delta,np.asarray(tangent.cross(normal).normalized()))
                support=(region>.5) if joint==1 else (family>.5)
                height=amplitude*np.exp(-(along/width)**2-(lateral/.0055)**2)*facing*support
                shift+=height[:,None]*np.asarray(normal)
    nails={i for polygon,tag in zip(mesh.polygons,mesh.attributes['指甲归属'].data) if tag.value for i in polygon.vertices}
    shift[list(nails)]=0
    # 全部相对笼形共享静止差量，眨眼和表情的原有相对坐标保持不变。
    for key in mesh.shape_keys.key_blocks:
        values=np.asarray([v.co[:] for v in key.data])
        key.data.foreach_set('co',(values+shift).astype(np.float32).ravel())
    mesh.vertices.foreach_set('co',(points+shift).astype(np.float32).ravel())
    mesh.update()
    body['手背连续塑形']='沿掌骨渐隐的肌腱、四指掌指与指间关节低幅体积，指腹及甲床不参与'
    body['手背塑形最大位移米']=float(np.max(np.linalg.norm(shift,axis=1)))
    bpy.context.view_layer.update()


def bake_fist(rig,action,scene):
    """把实际双蒙皮标定的拳形烘成原骨架动作，不保留制作控制器。"""
    peaks={
        'finger1-1.R':(0.8068534732,-0.2978020608,-0.4472462535,-0.2455042899),
        'finger1-2.R':(0.9876883626,0,0,-0.1564344168),
        'finger1-3.R':(0.9702957273,0,0,-0.2419219464),
        'metacarpal1.R':(1,0,0,0),
        'finger2-1.R':(0.8411272764,0.1216194481,0.04857709259,-0.5247418284),
        'finger2-2.R':(0.7660444379,0,0,-0.6427875757),
        'finger2-3.R':(0.8870108128,0,0,-0.4617486298),
        'metacarpal2.R':(1,0,0,0),
        'finger3-1.R':(0.789457798,-0.02239827998,-0.03224951401,-0.6125476956),
        'finger3-2.R':(0.7372773886,0,0,-0.6755901575),
        'finger3-3.R':(0.8660253882,0,0,-0.5),
        'metacarpal3.R':(0.9990482926,-0.007035791874,-0.0006450116634,-0.04304336384),
        'finger4-1.R':(0.8628213406,-0.08514349163,-0.07563452423,-0.4925132394),
        'finger4-2.R':(0.7660444379,0,0,-0.6427875757),
        'finger4-3.R':(0.8191520572,0,0,-0.5735764503),
        'metacarpal4.R':(0.9981347919,0.001782692969,-0.02241453528,-0.05675682425),
        'finger5-1.R':(0.827105999,-0.1641729325,-0.1507390141,-0.5159658194),
        'finger5-2.R':(0.7660444975,0,0,-0.6427876353),
        'finger5-3.R':(0.9063077569,0,0,-0.4226182997),
    }
    peaks={name:Quaternion(values) for name,values in peaks.items()}
    rig.animation_data_create()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    for bone in rig.pose.bones:
        if bone.name.startswith(('finger','metacarpal')):
            bone.rotation_mode='QUATERNION'
    for frame in range(1,26):
        scene.frame_set(frame)
        strength=math.sin((frame-1)/24*math.pi)**2
        # 四指先收拢，拇指随后覆盖；松开时逆序，避免拇指扫过尚未弯曲的食指。
        thumb=max(0,(strength-.85)/.15)
        for name,peak in peaks.items():
            right=rig.pose.bones[name]
            right.rotation_quaternion=Quaternion().slerp(peak,thumb if name.startswith('finger1-') else strength)
            right.keyframe_insert('rotation_quaternion',frame=frame,group=right.name)
            reference=right.bone.matrix_local.to_quaternion()
            rotation=reference@right.rotation_quaternion@reference.inverted()
            axis,angle=rotation.to_axis_angle()
            left=rig.pose.bones[name[:-1]+'L']
            reference=left.bone.matrix_local.to_quaternion()
            left.rotation_quaternion=reference.inverted()@Quaternion((axis.x,-axis.y,-axis.z),angle)@reference
            left.keyframe_insert('rotation_quaternion',frame=frame,group=left.name)
    for layer in action.layers:
        for strip in layer.strips:
            for curve in strip.channelbag(action.slots[0]).fcurves:
                if curve.data_path.startswith(('pose.bones["finger','pose.bones["metacarpal')):
                    for key in curve.keyframe_points:
                        key.interpolation='LINEAR'


def hand_roughness(body,rig,values):
    mesh=body.data
    for side in ['L','R']:
        dorsal=hand_frame(rig,side)[3]
        for vertex in mesh.vertices:
            if sum(g.weight for g in vertex.groups if body.vertex_groups[g.group].name.startswith(('wrist.','metacarpal','finger')) and body.vertex_groups[g.group].name.endswith('.'+side))>.4:
                values[vertex.index]=.67-.09*max(0,vertex.normal.dot(dorsal))
    result=values[np.asarray([loop.vertex_index for loop in mesh.loops])]
    for polygon,nail in zip(mesh.polygons,mesh.attributes['指甲归属'].data):
        if not nail.value:
            continue
        bone=rig.data.bones[f'finger{nail.value%10}-3.'+('R' if nail.value>10 else 'L')]
        tangent=(bone.tail_local-bone.head_local).normalized()
        for i in polygon.loop_indices:
            t=(mesh.vertices[mesh.loops[i].vertex_index].co-bone.head_local).dot(tangent)/bone.length
            result[i]=.29+.14*math.exp(-((t-.39)/.075)**2)+.035*max(0,(t-.80)/.12)
    return result


def refine_hand_detail(body,rig,scene):
    mesh=body.data
    material=mesh.materials[0]
    nodes,links=material.node_tree.nodes,material.node_tree.links
    shader=nodes.get('Principled BSDF')
    original=shader.inputs['Normal'].links[0].from_node
    source=original.inputs['Color'].links[0].from_node
    old_image=source.image
    temporary=[]
    images=[]
    position=mesh.attributes.new('祝融手部静止坐标','FLOAT_VECTOR','POINT')
    position.data.foreach_set('vector',[axis for v in mesh.vertices for axis in v.co])
    attribute=nodes.new('ShaderNodeAttribute')
    attribute.attribute_name=position.name
    region=mesh.attributes.new('祝融手部肤纹范围','FLOAT','POINT')
    region.data.foreach_set('value',[min(1,sum(g.weight for g in v.groups if body.vertex_groups[g.group].name.startswith(('wrist.','metacarpal','finger')))) for v in mesh.vertices])
    mask=nodes.new('ShaderNodeAttribute')
    mask.attribute_name=region.name
    temporary.extend([attribute,mask])
    previous=None
    for side in ['L','R']:
        origin,across,forward,dorsal=hand_frame(rig,side)
        tips=[rig.data.bones[f'finger{f}-3.'+side].tail_local-origin for f in range(1,6)]
        lower=np.array([min(p.dot(across) for p in tips)-.025,-.018])
        span=np.array([max(p.dot(across) for p in tips)+.025-lower[0],max(p.dot(forward) for p in tips)+.035])
        v,u=np.mgrid[:1024,:512]
        u=lower[0]+(u+.5)/512*span[0]
        v=lower[1]+(v+.5)/1024*span[1]
        palm=np.zeros_like(u,dtype=np.float32)
        back=np.zeros_like(palm)
        for finger in range(2,6):
            for joint in [2,3]:
                bone=rig.data.bones[f'finger{finger}-{joint}.'+side]
                delta=bone.head_local-origin
                tangent=(bone.tail_local-bone.head_local).normalized()
                direction=np.array([tangent.dot(across),tangent.dot(forward)])
                direction/=np.linalg.norm(direction)
                du,dv=u-delta.dot(across),v-delta.dot(forward)
                along=du*direction[0]+dv*direction[1]
                lateral=du*direction[1]-dv*direction[0]
                width=.007 if finger==5 else .009
                bend=along-.00065*(lateral/width)**2
                fade=np.exp(-(lateral/width)**6)
                palm-=(.13 if joint==2 else .09)*np.exp(-(bend/.00065)**2)*fade
                palm-=.035*np.exp(-((bend+.00165)/.00045)**2)*fade
                back+=.055*np.exp(-(along/.005)**2-(lateral/(width*.8))**2)
                back-=.055*np.exp(-(bend/.00060)**2)*fade
                back-=.020*np.exp(-((bend-.0018)/.00050)**2)*fade
        # 三条掌褶按掌骨长度定位，末端渐浅，避免画成等距横线。
        length=(rig.data.bones['finger3-1.'+side].head_local-origin).length
        for points,depth in [([(.033,.060),(.010,.050),(-.018,.055),(-.044,.067)],.15),
                             ([(.031,.079),(.012,.074),(-.020,.076),(-.044,.083)],.12),
                             ([(.023,.012),(.009,.027),(.012,.041),(.033,.058)],.14)]:
            controls=np.asarray(points)*length/.080
            distance=np.full_like(palm,1)
            phase=np.zeros_like(palm)
            samples=[sum(controls[k]*math.comb(3,k)*(1-t)**(3-k)*t**k for k in range(4)) for t in np.linspace(0,1,65)]
            for j,(a,b) in enumerate(zip(samples,samples[1:])):
                d=b-a
                t=np.clip(((u-a[0])*d[0]+(v-a[1])*d[1])/np.dot(d,d),0,1)
                gap=(u-a[0]-t*d[0])**2+(v-a[1]-t*d[1])**2
                closer=gap<distance
                phase[closer]=(j+t[closer])/64
                distance=np.minimum(distance,gap)
            palm-=depth*np.exp(-distance/.00075**2)*np.maximum(0,np.sin(np.pi*phase))**.8
        axes=[]
        for axis,start,size in zip([across,forward],lower,span):
            dot=nodes.new('ShaderNodeVectorMath')
            dot.operation='DOT_PRODUCT'
            dot.inputs[1].default_value=axis
            links.new(attribute.outputs['Vector'],dot.inputs[0])
            scale=nodes.new('ShaderNodeMath')
            scale.operation='MULTIPLY_ADD'
            scale.inputs[1].default_value=1/size
            scale.inputs[2].default_value=(-origin.dot(axis)-start)/size
            links.new(dot.outputs['Value'],scale.inputs[0])
            temporary.extend([dot,scale])
            axes.append(scale)
        uv=nodes.new('ShaderNodeCombineXYZ')
        for axis,field in zip(['X','Y'],axes):
            links.new(field.outputs[0],uv.inputs[axis])
        geometry=nodes.new('ShaderNodeNewGeometry')
        temporary.extend([uv,geometry])
        for label,field,normal in [('掌褶',palm,-dorsal),('指节',back,dorsal)]:
            assert np.isfinite(field).all(),'掌指高度图包含无效值：'+side+label
            image=bpy.data.images.new('临时'+side+label,512,1024,float_buffer=True)
            image.colorspace_settings.name='Non-Color'
            rgba=np.ones((1024,512,4),dtype=np.float32)
            rgba[:,:,:3]=.5+field[:,:,None]
            image.pixels.foreach_set(rgba.ravel())
            image.update()
            images.append(image)
            texture=nodes.new('ShaderNodeTexImage')
            texture.image=image
            texture.extension='CLIP'
            links.new(uv.outputs[0],texture.inputs['Vector'])
            dot=nodes.new('ShaderNodeVectorMath')
            dot.operation='DOT_PRODUCT'
            dot.inputs[1].default_value=normal
            links.new(geometry.outputs['True Normal'],dot.inputs[0])
            fade=nodes.new('ShaderNodeMapRange')
            fade.interpolation_type='SMOOTHERSTEP'
            for name,value in [('From Min',.20),('From Max',.75),('To Min',0),('To Max',1)]:
                fade.inputs[name].default_value=value
            links.new(dot.outputs['Value'],fade.inputs['Value'])
            strength=nodes.new('ShaderNodeMath')
            strength.operation='MULTIPLY'
            links.new(mask.outputs['Fac'],strength.inputs[0])
            links.new(fade.outputs['Result'],strength.inputs[1])
            coverage=nodes.new('ShaderNodeMath')
            coverage.operation='MULTIPLY'
            links.new(strength.outputs[0],coverage.inputs[0])
            links.new(texture.outputs['Alpha'],coverage.inputs[1])
            bump=nodes.new('ShaderNodeBump')
            bump.inputs['Distance'].default_value=.001
            links.new(texture.outputs['Color'],bump.inputs['Height'])
            links.new(coverage.outputs[0],bump.inputs['Strength'])
            links.new(previous.outputs['Normal'] if previous else geometry.outputs['Normal'],bump.inputs['Normal'])
            previous=bump
            temporary.extend([texture,dot,fade,strength,coverage,bump])
    links.new(previous.outputs['Normal'],shader.inputs['Normal'])
    target=bpy.data.images.new('祝融_掌指与面部切线法线',2048,2048,alpha=False)
    target.colorspace_settings.name='Non-Color'
    texture=nodes.new('ShaderNodeTexImage')
    texture.image=target
    nodes.active=texture
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active=body
    scene.render.engine='CYCLES'
    scene.cycles.samples=16
    scene.render.bake.margin=8
    scene.render.bake.normal_space='TANGENT'
    bpy.ops.object.bake(type='NORMAL')
    base=np.empty((2048,2048,4),dtype=np.float32)
    detail=np.empty_like(base)
    old_image.pixels.foreach_get(base.ravel())
    target.pixels.foreach_get(detail.ravel())
    # 沿用岁纹烘焙的重定向法线合成；无掌纹的像素保留原图，避免扰动脸部。
    for start in range(0,2048,64):
        n=base[start:start+64,:,:3]*2-1
        d=detail[start:start+64,:,:3]*2-1
        changed=(np.linalg.norm(d[:,:,:2],axis=2)>.006)&(d[:,:,2]>.5)
        n[:,:,2]+=1
        d[:,:,:2]*=-1
        combined=n*(np.sum(n*d,axis=2)/n[:,:,2])[:,:,None]-d
        combined/=np.linalg.norm(combined,axis=2,keepdims=True)
        detail[start:start+64,:,:3]=np.where(changed[:,:,None],combined*.5+.5,base[start:start+64,:,:3])
    target.pixels.foreach_set(detail.ravel())
    target.update()
    target.pack()
    links.new(original.outputs['Normal'],shader.inputs['Normal'])
    source.image=target
    for node in [*temporary,texture]:
        nodes.remove(node)
    for image in images:
        bpy.data.images.remove(image)
    if old_image.users==0:
        bpy.data.images.remove(old_image)
    mesh.attributes.remove(mesh.attributes['祝融手部静止坐标'])
    mesh.attributes.remove(mesh.attributes['祝融手部肤纹范围'])
    body['手部肤质']='沿实际指骨的指节浅褶、三条渐细掌纹与连续甲床反射，共用既有二千法线和一千粗糙度'
