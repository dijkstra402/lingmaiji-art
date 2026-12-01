"""细化剑修头脸、口腔、眉毛与带关节的侧扫束发。"""
import json
import math

import bpy
import numpy as np
from mathutils import Quaternion,Vector

from build_bodies import rotate_world
from eye_surface import eye_sampler
from emei_brows import refine_brows
from emei_groom import groom
from geometry import Surface,ellipsoid,stroke
from hair import make_hair
from human_topology import load_data,surface_projector


def refine_head(c,rig,mats):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    eye=rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)
    body.vertex_groups['服装可见区域'].add([v.index for v in body.data.vertices if v.co.z>rig.data.bones['neck01'].head_local.z-.010],1,'REPLACE')
    for vertex in body.data.vertices:
        p=vertex.co
        if p.z<eye.z-.155 or p.y>eye.y+.075:
            continue
        front=math.exp(-((p.y-eye.y+.017)/.065)**4)
        p.x*=1-.065*math.exp(-((p.z-eye.z+.095)/.053)**2)*front
        p.y-=.0024*math.exp(-(p.x/.014)**2-((p.z-eye.z+.021)/.035)**2)*front
        p.y-=.0022*math.exp(-((abs(p.x)-.052)/.027)**2-((p.z-eye.z+.026)/.026)**2)*front
        p.y-=.0025*math.exp(-(p.x/.035)**2-((p.z-eye.z+.125)/.025)**2)*front
        wing=math.exp(-((abs(p.x)-.020)/.016)**2-((p.z-1.649)/.018)**2)*front
        p.x*=1-.075*wing
        p.y+=.0010*wing
        mouth=math.exp(-(p.x/.033)**4-((p.z-1.619)/.014)**2)*front
        p.z=1.619+(p.z-1.619)*(1-.08*mouth)
        p.y-=.0006*math.exp(-(p.x/.025)**4-((p.z-1.612)/.005)**2)*front
        p.z+=.0007*math.exp(-((abs(p.x)-.026)/.009)**2-((p.z-1.618)/.009)**2)*front
        lid=math.exp(-((abs(p.x)-.035)/.025)**2)
        p.z-=.0007*lid*math.exp(-((p.z-eye.z-.008)/.010)**2)*front
    body.data.update()
    body.data.calc_loop_triangles()
    weights=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in body.data.vertices]
    project,tree=surface_projector(body,weights,[tuple(t.vertices) for t in body.data.loop_triangles])
    for obj in list(c.objects):
        if obj.name.startswith(('分层束发_','发髻束环_','束发玉簪_','玉簪包金_','细眉发丝_')):
            bpy.data.objects.remove(obj,do_unlink=True)
    make_hair('剑修',c,rig,tree,1.82,mats,rig.data.bones['head'].tail_local.y+.010)
    bun_center=Vector((0,rig.data.bones['head'].tail_local.y+.010,1.846))
    for obj in c.objects:
        if obj.name.startswith(('分层束发_盘','发髻束环_')):
            for vertex in obj.data.vertices:
                p=vertex.co-bun_center
                vertex.co=bun_center+Vector((p.x*.85,p.y*.85,p.z*.80))
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for j,(a,b) in enumerate([((0,.010,1.825),(.012,.105,1.68)),((.012,.105,1.68),(.028,.17,1.48)),((.028,.17,1.48),(.022,.19,1.265))]):
        bone=rig.data.edit_bones.new('hair_tail'+str(j))
        bone.head,bone.tail=a,b
        bone.parent=rig.data.edit_bones['head' if j==0 else 'hair_tail'+str(j-1)]
    for side in ['L','R']:
        sign=1 if side=='L' else -1
        for j,(a,b) in enumerate([((sign*.025,-.065,1.81),(sign*.065,-.14,1.75)),((sign*.065,-.14,1.75),(sign*.087,-.13,1.68))]):
            bone=rig.data.edit_bones.new(f'hair_fringe{j}.{side}')
            bone.head,bone.tail=a,b
            bone.parent=rig.data.edit_bones['head' if j==0 else f'hair_fringe0.{side}']
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    for key,color,roughness in [('tooth',(.72,.68,.56),.30),('gum',(.32,.072,.068),.55),('tongue',(.40,.11,.10),.52)]:
        mat=bpy.data.materials.new('剑修_'+key)
        mat.use_nodes=True
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Roughness'].default_value=roughness
        mats[key]=mat

    for sign,label,bone,z in [(1,'上颌','head',1.6265),(-1,'下颌','jaw',1.6155)]:
        teeth=Surface()
        gums=Surface()
        for i in range(16):
            a=(i-7.5)/7.5*1.40
            center=Vector((.026*math.sin(a),-.104-.05*math.cos(a),z))
            tangent=Vector((.026*math.cos(a),.05*math.sin(a),0)).normalized()
            depth=Vector((-tangent.y,tangent.x,0))
            width=(.0048+.0048*abs(math.sin(a)))*.48
            thickness=.0028+.001*abs(math.sin(a))
            height=.0075-.0015*abs(math.sin(a))
            rows=[]
            for j in range(7):
                t=j/6
                rounded=.70+.28*math.sin(t*math.pi)**.45
                rows.append((center+Vector((0,0,(t-.5)*height)),tangent*width*rounded,depth*thickness*rounded))
            teeth.loft(rows,lambda j,a:{bone:1},12)
        gum_rows=[]
        for j in range(45):
            a=-1.45+2.9*j/44
            center=Vector((.026*math.sin(a),-.098-.05*math.cos(a),z+sign*.0045))
            tangent=Vector((.026*math.cos(a),.05*math.sin(a),0)).normalized()
            normal=Vector((0,0,1)).cross(tangent).normalized()
            gum_rows.append((center,normal*.004,Vector((0,0,.0035))))
        gums.loft(gum_rows,lambda j,a:{bone:1},10)
        obj=teeth.build('剑修口腔_'+label+'牙列',c,mats['tooth'],rig)
        obj['牙齿数量']=16
        gums.build('剑修口腔_'+label+'牙龈',c,mats['gum'],rig)
    tongue=Surface()
    tongue.loft([((0,y,z),(width,0,0),(0,0,.0035)) for y,z,width in [(-.095,1.610,.015),(-.120,1.610,.018),(-.141,1.609,.014),(-.148,1.609,.003)]],
                lambda j,a:{'tongue01':1} if j<2 else {'tongue04':1},16)
    tongue.build('剑修口腔_舌部',c,mats['tongue'],rig)

    brow=Surface()
    strands=Surface()
    for side,sign in [('L',1),('R',-1)]:
        base=len(brow.vertices)
        for j in range(41):
            t=j/40
            x=sign*(.013+.057*t)
            z=eye.z+.025+.006*math.sin(t*math.pi*.85)+.003*t
            width=.0001+(.001+.0045*math.sin(math.pi*(.08+.88*t))**.7*(1-.5*t))*(1-t)**.35
            for k in range(5):
                p,n,index,distance=tree.ray_cast(Vector((x,eye.y-.22,z+(k/4-.5)*width)),Vector((0,1,0)),.5)
                p+=n*.00025
                brow.vertex(p,project(p),(k/4,t))
        brow.faces.extend((base+j*5+k,base+(j+1)*5+k,base+(j+1)*5+k+1,base+j*5+k+1) if sign==1 else
                          (base+j*5+k,base+j*5+k+1,base+(j+1)*5+k+1,base+(j+1)*5+k) for j in range(40) for k in range(4))
        for j in range(96):
            t=j/95
            x=sign*(.014+.055*t)
            z=eye.z+.0247+.006*math.sin(t*math.pi*.85)+.003*t+.0006*math.sin(j*2.4)
            p,n,index,distance=tree.ray_cast(Vector((x,eye.y-.22,z)),Vector((0,1,0)),.5)
            tip=p+Vector((sign*.0014,0,.0016+.0009*math.sin(t*math.pi)))
            stroke(strands,[p+n*.00045,p.lerp(tip,.65)+n*.00055,tip+n*.00035],.00012,lambda k:project(p),4)
    brow.build('剑修眉形_底色',c,mats['eyebrow'],rig)
    strands.build('剑修眉形_细丝',c,mats['eyebrow'],rig)
    lashes=Surface()
    bpy.context.view_layer.update()
    sample_eye=eye_sampler(next(o for o in c.objects if o.name.startswith('双眼_')),bpy.context.evaluated_depsgraph_get())
    for side,sign in [('L',1),('R',-1)]:
        center=rig.data.bones['eye.'+side].head_local
        points=[]
        rows=[]
        for j in range(33):
            x=center.x-.018+.036*j/32
            previous=None
            for k in range(97):
                z=center.z+.016-.034*k/96
                origin=Vector((x,-.35,z))
                skin,n,index,distance=tree.ray_cast(origin,Vector((0,1,0)),.6)
                hit=sample_eye(origin)
                if hit is not None and hit.y<skin.y-.0001:
                    p,normal=previous
                    points.append(p+normal*.00018)
                    rows.append(project(p))
                    break
                previous=(skin,n)
        stroke(lashes,points,.0001,lambda j:rows[j],6)
        for j in range(2,len(points)-2,2):
            p=points[j]
            tip=p+Vector((sign*.00045,-.0014-.0006*math.sin(j*.3),.00025))
            stroke(lashes,[p,p.lerp(tip,.6),tip],.000055,lambda k:rows[j],4)
    lashes.build('剑修眼睑_睫缘细丝',c,mats['eyebrow'],rig)
    for polygon in body.data.polygons:
        for i in polygon.loop_indices:
            p=body.data.vertices[body.data.loops[i].vertex_index].co
            color=Vector((.57,.32,.21))
            if p.z>1.56 and p.y<-.105:
                lips=max(math.exp(-(p.x/.027)**4-((p.z-1.624)/.0045)**2),
                         math.exp(-(p.x/.027)**4-((p.z-1.612)/.0045)**2))
                cheek=math.exp(-((abs(p.x)-.052)/.029)**2-((p.z-1.667)/.027)**2)
                color=color.lerp(Vector((.42,.19,.15)),lips*.48)
                color=color.lerp(Vector((.60,.28,.20)),cheek*.12)
            body.data.color_attributes['面部艺术色'].data[i].color=(*color,1)
    shader=body.data.materials[0].node_tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.50
    shader.inputs['Specular IOR Level'].default_value=.30
    shader.inputs['Subsurface Weight'].default_value=.065
    make_long_hair(c,rig,tree,mats)
    groom(c,rig,tree,mats)
    refine_brows(c,mats['eyebrow'])
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    for name,rotation in face_units()['lowerLipUp'].items():
        bone=rig.pose.bones[name]
        rest=bone.bone.matrix_local.to_quaternion()
        bone.rotation_mode='QUATERNION'
        bone.rotation_quaternion=rest.inverted()@Quaternion().slerp(rotation,.5)@rest
    mask=next(m for m in body.modifiers if m.type=='MASK')
    mask.show_viewport=False
    graph=bpy.context.evaluated_depsgraph_get()
    for obj in [body,*[o for o in c.objects if o.name.startswith('剑修口腔_')]]:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        coordinates=[axis for vertex in mesh.vertices for axis in vertex.co]
        evaluated.to_mesh_clear()
        obj.data.vertices.foreach_set('co',coordinates)
        obj.data.update()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    mask.show_viewport=True
    bpy.context.view_layer.update()
    refine_lips(body)


def refine_lips(body):
    mesh=body.data
    base=np.array([v.co[:] for v in mesh.vertices])
    x,y,z=base.T
    ax=abs(x)
    shift=np.zeros_like(base)
    def _fade(value):
        t=np.clip(value,0,1)
        return t*t*(3-2*t)
    seam=1.6192-.0012*(ax/.023)**2
    lip=np.exp(-(ax/.029)**4-((z-seam)/.014)**4)*_fade((-.148-y+19*x*x)/.014)
    shift[:,1]+=.0046*lip
    shift[:,2]-=.40*(z-seam)*lip
    # 旧笼形的上下唇在返折处交叠。按原口轮匝骨的上下唇归属整理内层。
    row=np.array([sum(g.weight*(1 if mesh_group.startswith(('oris03','oris05')) else -1)
                      for g in v.groups if (mesh_group:=body.vertex_groups[g.group].name).startswith('oris'))
                  for v in mesh.vertices])
    contact=np.exp(-((z-seam)/.0037)**2)*_fade((.025-ax)/.004)*_fade((-.135-y)/.010)
    shift[:,2]+=.00065*np.tanh(row*4.5)*contact
    # 返折从唇正面向口内下斜，合口时能挡住牙列，张口后仍可自然分离。
    inner=np.exp(-((z-seam)/.0055)**4)*_fade((.031-ax)/.007)*_fade((-.138-y+19*x*x)/.012)
    shift[:,2]-=.82*(y+.158-19*x*x)*inner
    # 嘴角上、下两层共同系于提唇肌和口轮匝肌，四权重截断后仍有一致的铰接点。
    commissure=_fade((.008-abs(ax-.020))/.0045)*_fade((.010-abs(z-seam))/.006)*_fade((-.132-y)/.010)
    bones=body.find_armature().data.bones
    lower_jaw={b.name for b in bones['jaw'].children_recursive}|{'jaw'}
    sulcus=_fade((.017-ax)/.007)*_fade((.011-abs(z-1.605))/.006)*_fade((-.131-y)/.014)
    for index in np.flatnonzero(sulcus):
        vertex=mesh.vertices[int(index)]
        static=[(body.vertex_groups[g.group],g.weight) for g in vertex.groups if body.vertex_groups[g.group].name in bones and body.vertex_groups[g.group].name not in lower_jaw]
        for group,weight in static:
            group.add([int(index)],weight*(1-sulcus[index]),'REPLACE')
        body.vertex_groups['jaw'].add([int(index)],sum(w for _,w in static)*sulcus[index],'ADD')
    for index in np.flatnonzero(commissure):
        factor=commissure[index]
        vertex=mesh.vertices[int(index)]
        weights={body.vertex_groups[g.group].name:g.weight*(1-factor) for g in vertex.groups if body.vertex_groups[g.group].name in bones}
        side='.L' if x[index]>0 else '.R'
        for name,weight in [('oris03',.32),('oris07',.27),('levator05',.41)]:
            weights[name+side]=weights.get(name+side,0)+weight*factor
        for name,weight in weights.items():
            body.vertex_groups[name].add([int(index)],weight,'REPLACE')
    mesh.vertices.foreach_set('co',(base+shift).astype(np.float32).ravel())
    mesh.update()


def make_long_hair(c,rig,tree,mats):
    fringe=Surface()
    for side in ['L','R']:
        count=9 if side=='L' else 4
        for k in range(count):
            base=len(fringe.vertices)
            sign=1 if side=='L' else -1
            controls=[Vector((-.055+.009*k,-.06,1.805)),Vector((-.04+.009*k,-.145,1.792)),
                      Vector((sign*(.012+.007*k),-.165,1.762)),Vector((sign*(.045+.006*k),-.145,1.727-k/(count-1)*.038))]
            for j in range(33):
                t=j/32
                p=controls[0]*(1-t)**3+controls[1]*3*(1-t)**2*t+controls[2]*3*(1-t)*t*t+controls[3]*t**3
                point,normal,index,distance=tree.find_nearest(p)
                tangent=(controls[1]-controls[0])*(1-t)**2+(controls[2]-controls[1])*2*(1-t)*t+(controls[3]-controls[2])*t*t
                across=tangent.normalized().cross(normal).normalized()
                width=(.009+.002*math.sin(k*2.1))*math.sin(math.pi*(.04+.96*t))**.6+.00012
                root=max(0,1-t/.65)
                tip=max(0,(t-.65)/.35)*.7
                row={'head':root,f'hair_fringe0.{side}':1-root-tip,f'hair_fringe1.{side}':tip}
                for i in range(7):
                    u=i/6
                    lift=.00195+(.00065+.00025*math.sin(k*1.9))*math.sin(t*math.pi)**.8+.00015*math.sin(math.pi*u)
                    v=point+across*(u-.5)*width+normal*lift
                    fringe.vertex(v,row,(u,t))
            fringe.faces.extend((base+j*7+i,base+j*7+i+1,base+(j+1)*7+i+1,base+(j+1)*7+i) for j in range(32) for i in range(6))
    fringe.build('剑修束发_侧扫前发',c,mats['hair'],rig)
    tail=Surface()
    path=[Vector(p) for p in [(0,.010,1.825),(.005,.075,1.77),(.012,.115,1.68),(.024,.16,1.56),(.028,.178,1.45),(.026,.192,1.35),(.022,.19,1.265)]]

    def tail_radius(t):
        return (.018+.009*math.sin(t*math.pi))*(1-t**3)+.0005

    for k in range(12):
        base=len(tail.vertices)
        theta=math.tau*k/12
        for j in range(37):
            t=j/36
            f=t*(len(path)-1)
            index=min(len(path)-2,int(f))
            p=path[index].lerp(path[index+1],f-index)
            tangent=(path[min(index+1,len(path)-1)]-path[max(0,index-1)]).normalized()
            u=Vector((1,0,0))
            v=tangent.cross(u).normalized()
            radius=tail_radius(t)
            first=max(0,1-t/.52)
            last=max(0,(t-.52)/.48)
            row={'hair_tail0':first,'hair_tail1':1-first-last,'hair_tail2':last}
            for i in range(7):
                a=theta+(i/6-.5)*math.tau/12*1.20+.18*t
                lift=1+.035*math.sin(i/6*math.pi)
                tail.vertex(p+(u*math.cos(a)+v*math.sin(a))*radius*lift,row,(i/6,t))
        tail.faces.extend((base+j*7+i,base+j*7+i+1,base+(j+1)*7+i+1,base+(j+1)*7+i) for j in range(36) for i in range(6))
    tail.build('剑修束发_分束长发',c,mats['hair'],rig)
    ellipsoid('剑修束发_汇束发根',path[0],(.0195,.022,.0195),mats['hair'],c,rig,'hair_tail0',32,16)
    band=Surface()
    rings=[]
    tangent=(path[1]-path[0]).normalized()
    for t in [.014,.020,.026]:
        p=path[0].lerp(path[1],t*(len(path)-1))
        radius=tail_radius(t)*1.035+.0004
        rings.append((p,Vector((radius,0,0)),tangent.cross(Vector((1,0,0))).normalized()*radius))
    band.loft(rings,lambda j,a:{'hair_tail0':1},32,cap=False)
    obj=band.build('剑修束发_缚尾绦',c,mats['mountain_blue'],rig)
    thickness=obj.modifiers.new('束绦向内厚度','SOLIDIFY')
    thickness.thickness=.0006
    thickness.offset=-1


def face_units():
    files=load_data()[0]
    metadata=json.loads(files['face-poseunits.json'])
    if metadata['license']!='CC0':
        raise ValueError('面部姿态必须为已确认的 CC0 数据')
    header,motion=files['face-poseunits.bvh'].decode().split('MOTION')
    channels={}
    offset=0
    for line in header.splitlines():
        parts=line.split()
        if not parts:
            continue
        if parts[0] in ['ROOT','JOINT']:
            name=parts[1]
        if parts[0]=='CHANNELS':
            channels[name]=(offset,parts[2:])
            offset+=int(parts[1])
    frames=[list(map(float,line.split())) for line in motion.splitlines() if line.strip() and line.strip()[0] in '-0123456789']
    change=Quaternion(Vector((1,0,0)),math.pi/2)
    result={}
    for label,frame in zip(metadata['framemapping'],frames):
        pose={}
        for name,(offset,items) in channels.items():
            rotation=Quaternion()
            for channel,value in zip(items,frame[offset:offset+len(items)]):
                if channel.endswith('rotation'):
                    axis={'X':(1,0,0),'Y':(0,1,0),'Z':(0,0,1)}[channel[0]]
                    rotation=rotation@Quaternion(Vector(axis),math.radians(value))
            if rotation.angle>.00001:
                pose[name]=change@rotation@change.inverted()
        result[label]=pose
    return result


def add_expressions(rig,actions,scene):
    units=face_units()
    choices={'眨眼':[('LeftUpperLidClosed',1),('RightUpperLidClosed',1),('LeftLowerLidUp',.65),('RightLowerLidUp',.65)],
             '微笑':[('MouthLeftPullUp',.10),('MouthRightPullUp',.10),('MouthLeftPullSide',.05),('MouthRightPullSide',.05)],
             '凝神':[('LeftBrowDown',.45),('RightBrowDown',.45),('LeftUpperLidClosed',.15),('RightUpperLidClosed',.15)]}
    face=[b.name for b in rig.data.bones['head'].children_recursive if not b.name.startswith('hair_')]
    for action in actions:
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            phase=(frame-1)/24*math.tau
            for j in range(3):
                name='hair_tail'+str(j)
                rig.pose.bones[name].rotation_mode='QUATERNION'
                rig.pose.bones[name].rotation_quaternion=(1,0,0,0)
                rotate_world(rig,name,(1,0,0),math.sin(phase)*(.012+j*.008))
                rig.pose.bones[name].keyframe_insert('rotation_quaternion',frame=frame,group=name)
            if frame in [1,25]:
                for name in face:
                    bone=rig.pose.bones[name]
                    bone.location=(0,0,0)
                    bone.keyframe_insert('location',frame=frame,group=name)
    result=[]
    for label in ['眨眼','微笑','凝神']:
        action=bpy.data.actions[rig.name+'_站立'].copy()
        action.name=rig.name+'_'+label
        action.use_fake_user=True
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in [1,5,9,13,17,21,25]:
            scene.frame_set(frame)
            strength=max(0,1-abs(frame-13)/4) if label=='眨眼' else math.sin((frame-1)/24*math.pi)**2
            for name in face:
                rig.pose.bones[name].rotation_quaternion=(1,0,0,0)
                rig.pose.bones[name].location=(0,0,0)
            for unit,factor in choices[label]:
                for name,rotation in units[unit].items():
                    bone=rig.pose.bones[name]
                    rest=bone.bone.matrix_local.to_quaternion()
                    bone.rotation_quaternion=bone.rotation_quaternion@(rest.inverted()@Quaternion().slerp(rotation,strength*factor)@rest)
            if label=='微笑':
                # 嘴角沿原有肌肉骨上提，保持内外唇在同一铰接区运动。
                for side,sign in [('L',1),('R',-1)]:
                    displacement=Vector((.0012*sign,.0002,.0017))*strength
                    for name in ('oris03','oris07','levator05'):
                        bone=rig.pose.bones[name+'.'+side]
                        bone.location=bone.bone.matrix_local.to_3x3().inverted()@displacement
            for name in face:
                rig.pose.bones[name].keyframe_insert('rotation_quaternion',frame=frame,group=name)
                rig.pose.bones[name].keyframe_insert('location',frame=frame,group=name)
        action.asset_mark()
        result.append(action)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.rotation_quaternion=(1,0,0,0)
        bone.location=(0,0,0)
    scene.frame_set(1)
    return result
