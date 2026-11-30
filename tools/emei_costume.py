"""峨嵋月白守脉袍的分层裁片、云山绣纹与关节饰件。"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import convex_hull_2d,intersect_line_line_2d

from geometry import Surface,box,ellipsoid,stroke
from human_topology import normalized,surface_projector
from emei_tailoring import tailor_sleeves
from emei_footwear import make_boots
from emei_drape import drape_coat,prepare_coat


def add_costume_bones(rig):
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for sign,side in [(1,'L'),(-1,'R')]:
        elbow=rig.data.edit_bones['lowerarm01.'+side]
        support=rig.data.edit_bones.new('sleeve_elbow.'+side)
        support.head=elbow.head
        support.tail=elbow.tail
        support.roll=elbow.roll
        support.parent=elbow.parent
        for label in ['front','back']:
            parent='root'
            hip=rig.data.edit_bones['upperleg01.'+side].head.copy()
            knee=rig.data.edit_bones['lowerleg01.'+side].head.copy()
            ankle=rig.data.edit_bones['foot.'+side].head.copy()
            for j,(a,b) in enumerate([(hip,knee),(knee,ankle)]):
                bone=rig.data.edit_bones.new(f'cloth_{label}{j}.{side}')
                bone.head,bone.tail=a,b
                bone.parent=rig.data.edit_bones[parent]
                parent=bone.name
        for j in range(2):
            bone=rig.data.edit_bones.new(f'sash{j}.{side}')
            reference=rig.data.edit_bones[f'cloth_front{j}.{side}']
            bone.head,bone.tail=reference.head,reference.tail
            bone.roll=reference.roll
            bone.parent=rig.data.edit_bones['root' if j==0 else f'sash0.{side}']
    direction=(rig.data.edit_bones['finger2-1.R'].head-rig.data.edit_bones['finger5-1.R'].head).normalized()
    grip=rig.data.edit_bones['finger3-1.R'].head+Vector((.04346162,.01562268,-.00682092))
    bone=rig.data.edit_bones.new('weapon_hand.R')
    bone.head,bone.tail=grip,grip+direction*.18
    bone.parent=rig.data.edit_bones['wrist.R']
    bone=rig.data.edit_bones.new('weapon_back')
    bone.head,bone.tail=(.19,.18,1.52),(-.16,.18,.64)
    bone.parent=rig.data.edit_bones['spine01']
    bpy.ops.object.mode_set(mode='OBJECT')
    for side in ['L','R']:
        constraint=rig.pose.bones['sleeve_elbow.'+side].constraints.new('COPY_ROTATION')
        constraint.name='袖肘半角支撑'
        constraint.target=rig
        constraint.subtarget='lowerarm01.'+side
        constraint.target_space='LOCAL'
        constraint.owner_space='LOCAL'
        constraint.influence=.5
    rig.select_set(False)


def dress(c,rig,mats):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    body.data.calc_loop_triangles()
    weights=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in body.data.vertices]
    project,tree=surface_projector(body,weights,[tuple(t.vertices) for t in body.data.loop_triangles])
    for obj in list(c.objects):
        if obj.name.startswith(('训练服_开衩袍片','训练服_袍边','训练服_交领','训练服_领缘','训练服_玉扣')) and not obj.name.startswith('训练服_交领上衣'):
            bpy.data.objects.remove(obj,do_unlink=True)
    for obj in c.objects:
        if obj.name.startswith(('训练服_交领上衣','训练服_宽袖')):
            obj.data.materials[0]=mats['moon_silk']
            obj['部位']='上衣'
        if obj.name.startswith(('训练服_肩部裁片','训练服_袖缘')):
            obj.data.materials[0]=mats['mountain_blue']
            obj['部位']='上衣'
        if obj.name.startswith('训练服_束腰'):
            obj.data.materials[0]=mats['mountain_blue']
            obj['部位']='腰带'
        if obj.name.startswith('训练内衫与长裤_'):
            obj.data.materials[0]=mats['ink_cloth']
            obj['部位']='内衫与下装'
        if obj.name.startswith('训练服_云履'):
            obj['部位']='鞋'
        if obj.name.startswith('训练服_'):
            obj.name=obj.name.replace('训练服_','守脉袍_')
    tailor_sleeves(c,rig,mats,tree)
    coat=next(o for o in c.objects if o.name.startswith('守脉袍_交领上衣'))
    prepare_coat(coat,rig)
    drape_coat(coat)
    coat.vertex_groups.clear()
    # 覆在肩外的躯干衣片不能被上臂直接拉入抬臂动作。
    torso_weights=[]
    for row in weights:
        torso={}
        for name,weight in row.items():
            target='clavicle.'+name[-1] if name.startswith(('upperarm','lowerarm','wrist')) else name
            torso[target]=torso.get(target,0)+weight
        torso_weights.append(torso)
    coat_bind,_=surface_projector(body,torso_weights,[tuple(t.vertices) for t in body.data.loop_triangles])
    for vertex in coat.data.vertices:
        row=coat_bind(vertex.co)
        waist=max(0,min(1,(1.11-vertex.co.z)/.06))
        waist=waist*waist*(3-2*waist)
        row={name:weight*(1-waist) for name,weight in row.items()}
        row['root']=row.get('root',0)+waist
        for name,weight in normalized(row).items():
            if weight==0:
                continue
            group=coat.vertex_groups.get(name) or coat.vertex_groups.new(name=name)
            group.add([vertex.index],weight,'REPLACE')
    coat.data.calc_loop_triangles()
    coat_weights=[{coat.vertex_groups[g.group].name:g.weight for g in v.groups} for v in coat.data.vertices]
    coat_project,coat_tree=surface_projector(coat,coat_weights,[tuple(t.vertices) for t in coat.data.loop_triangles])
    lapels=Surface()
    seams=Surface()
    for sign in [-1,1]:
        base=len(lapels.vertices)
        edge=[]
        for j in range(32):
            t=j/31*(.5 if sign==-1 else 1)
            z=1.507-.486*t
            x=sign*(.085-.177*t)
            for k in range(7):
                u=k/6
                point,normal,index,distance=coat_tree.ray_cast(Vector((x+(u-.5)*.043,-.5,z)),Vector((0,1,0)),1)
                point+=normal*(.0045+(.0015 if sign==1 else 0))
                lapels.vertex(point,coat_project(point),(u,t))
                if k in [0,6]:
                    edge.append((k,point.copy(),coat_project(point)))
        lapels.faces.extend((base+j*7+k,base+(j+1)*7+k,base+(j+1)*7+k+1,base+j*7+k+1) for j in range(31) for k in range(6))
        for k in [0,6]:
            points=[p+Vector((0,-.001,0)) for owner,p,row in edge if owner==k]
            rows=[row for owner,p,row in edge if owner==k]
            stroke(seams,points,.0013,lambda j:rows[j],6)
    lapel=lapels.build('守脉袍_双层交领',c,mats['mountain_blue'],rig)
    mod=lapel.modifiers.new('布料厚度','SOLIDIFY')
    mod.thickness=.002
    seams.build('守脉袍_领边金线',c,mats['gold'],rig)
    back_yoke=Surface()
    for j in range(25):
        t=j/24
        for k in range(64):
            a=k/64*math.tau
            hem=1.342-.018*math.cos(a*4)-.014*max(0,-math.sin(a))**4
            z=hem+(1.55-hem)*t
            direction=Vector((math.cos(a),math.sin(a),0))
            point,normal,index,distance=coat_tree.ray_cast(Vector((0,.015,z)),direction,1)
            point+=normal*(.012+.0012*math.sin(a*6)**2*math.sin(t*math.pi))
            back_yoke.vertex(point,coat_project(point),(k/64,t))
    back_yoke.faces=[(j*64+k,j*64+(k+1)%64,(j+1)*64+(k+1)%64,(j+1)*64+k) for j in range(24) for k in range(64)]
    cape=back_yoke.build('守脉袍_后肩覆片',c,mats['mountain_blue'],rig)
    modifier=cape.modifiers.new('云肩厚度','SOLIDIFY')
    modifier.thickness=.0015
    modifier.offset=0
    cape.data.calc_loop_triangles()
    cape_project,cape_tree=surface_projector(cape,back_yoke.weights,[tuple(t.vertices) for t in cape.data.loop_triangles])
    thread=mats['gold'].copy()
    thread.name='峨嵋_暖金绣线'
    shader=thread.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Metallic'].default_value=.28
    shader.inputs['Roughness'].default_value=.54
    shader.inputs['Base Color'].default_value=(.48,.29,.105,1)
    edge=Surface()
    stroke(edge,[Vector(back_yoke.vertices[k%64])+cape.data.vertices[k%64].normal*.0018 for k in range(65)],.0012,
           lambda j:back_yoke.weights[j%64],8)
    edge.build('守脉袍_云肩缉边',c,thread,rig)
    crest=Surface()
    motifs=[[(0,1.474),(0,1.375)],[(-.018,1.445),(0,1.438),(.018,1.445)],
            [(-.059,1.382),(-.035,1.421),(-.018,1.400),(0,1.439),(.018,1.400),(.035,1.421),(.059,1.382)]]
    for motif in motifs:
        points=[]
        rows=[]
        for segment,(a,b) in enumerate(zip(motif,motif[1:])):
            for j in range(13):
                if segment>0 and j==0:
                    continue
                x=a[0]+(b[0]-a[0])*j/12
                z=a[1]+(b[1]-a[1])*j/12
                point,normal,index,distance=cape_tree.ray_cast(Vector((x,-.5,z)),Vector((0,1,0)),1)
                point+=normal*.0024
                points.append(point)
                rows.append(cape_project(point))
        stroke(crest,points,.0014,lambda j:rows[j],8)
    crest.build('守脉袍_护山剑纹',c,thread,rig)
    halo=Surface()
    points=[]
    rows=[]
    for j in range(65):
        a=math.tau*j/64
        point,normal,index,distance=cape_tree.ray_cast(Vector((.062*math.cos(a),-.5,1.425+.062*math.sin(a))),Vector((0,1,0)),1)
        point+=normal*.0019
        points.append(point)
        rows.append(cape_project(point))
    stroke(halo,points,.0008,lambda j:rows[j],6)
    halo.build('守脉袍_门徽金绣',c,thread,rig)

    embroidery=Surface()
    for sign in [-1,1]:
        for level in range(3):
            points=[]
            rows=[]
            for j in range(27):
                a=j/26*math.pi*1.7
                radius=.2+.8*j/26
                x=sign*(.095+.019*math.sin(a)*radius)
                z=1.27-level*.055+.017*math.cos(a)*radius
                point,normal,index,distance=coat_tree.ray_cast(Vector((x,-.5,z)),Vector((0,1,0)),1)
                point+=normal*.0028
                points.append(point)
                rows.append(coat_project(point))
            stroke(embroidery,points,.0008,lambda j:rows[j],5)
    embroidery.build('守脉袍_胸前卷云绣',c,thread,rig)

    piping=Surface()
    pattern=Surface()
    bands=Surface()
    under=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_'))
    for vertex in under.data.vertices:
        if .285<vertex.co.z<1.0:
            point,normal,index,distance=tree.find_nearest(vertex.co)
            vertex.co=point+normal*.006
    cuff=under.vertex_groups.new(name='内袖收口')
    cuff.add(list(range(len(under.data.vertices))),1,'REPLACE')
    for side in ['L','R']:
        elbow=rig.data.bones['lowerarm01.'+side].head_local
        wrist=rig.data.bones['wrist.'+side].head_local
        axis=(wrist-elbow).normalized()
        for vertex in under.data.vertices:
            d=vertex.co-elbow
            t=d.dot(axis)/(wrist-elbow).length
            radius=(d-axis*d.dot(axis)).length
            if not .70<t<1.8 or radius>.12:
                continue
            if t>=1.15:
                cuff.add([vertex.index],0,'REPLACE')
                continue
            point,normal,index,distance=tree.find_nearest(vertex.co)
            blend=min(1,(t-.70)/.08)
            blend=blend*blend*(3-2*blend)
            vertex.co=vertex.co.lerp(point+normal*.0025,blend)
            for index in [g.group for g in vertex.groups if under.vertex_groups[g.group].name in rig.data.bones]:
                under.vertex_groups[index].remove([vertex.index])
            for name,weight in project(point).items():
                group=under.vertex_groups.get(name) or under.vertex_groups.new(name=name)
                group.add([vertex.index],weight,'REPLACE')
            cuff.add([vertex.index],max(0,min(1,.5+.955-(vertex.co-elbow).dot(axis)/(wrist-elbow).length)),'REPLACE')
    cutoff=under.modifiers.new('内袖在护腕内收口','MASK')
    cutoff.vertex_group=cuff.name
    cutoff.threshold=.5
    cutoff.use_smooth=True
    under.data.update()
    leg_coords=[vertex.co for vertex,row in zip(body.data.vertices,weights)
                if sum(w for name,w in row.items() if name.startswith(('root','pelvis','upperleg','lowerleg')))>.3]
    radii=[]
    for j in range(29):
        t=j/28
        section=[Vector((p.x,p.y)) for p in leg_coords if abs(p.z-(.991-.72*t))<.027]
        hull=[section[i] for i in convex_hull_2d(section)]
        row=[]
        for k in range(129):
            a=k/128*math.tau
            end=Vector((math.cos(a)*.8,math.sin(a)*.8))
            hits=[hit for i in range(len(hull)) if (hit:=intersect_line_line_2d(Vector((0,0)),end,hull[i],hull[(i+1)%len(hull)])) is not None]
            fit=max(hit.length for hit in hits)+.019
            flow=1/math.sqrt((math.cos(a)/(.176+.111*t))**2+(math.sin(a)/(.147+.072*t))**2)
            waist,normal,index,distance=coat_tree.ray_cast(Vector((0,0,.991)),Vector((math.cos(a),math.sin(a),0)),1)
            blend=min(1,t/.08)
            blend=blend*blend*(3-2*blend)
            row.append((math.hypot(waist.x,waist.y)+.004)*(1-blend)+max(fit,flow)*blend)
        radii.append(row)
    panels=[(-math.pi/2+.07,-.07,'L','front'),(.07,math.pi/2-.07,'L','back'),
            (math.pi/2+.07,math.pi-.07,'R','back'),(math.pi+.07,math.pi*1.5-.07,'R','front')]
    for start,end,side,label in panels:
        surface=Surface()
        def point(t,angle,lift=0):
            a=angle%math.tau
            k=min(127,int(a/math.tau*128))
            j=min(27,int(t*28))
            u=a/math.tau*128-k
            v=t*28-j
            radius=(radii[j][k]*(1-u)+radii[j][k+1]*u)*(1-v)+(radii[j+1][k]*(1-u)+radii[j+1][k+1]*u)*v
            fold=.0045*math.sin(angle*20+t*.8)*math.sin(t*math.pi*.8)
            return Vector(((radius+fold+lift)*math.cos(angle),(radius+fold+lift)*math.sin(angle),.991-.72*t+.016*math.cos(angle*2)*t*t))
        def row_weight(t,angle):
            row=project(point(t,angle))
            waist=max(0,1-t/.16)
            waist=waist*waist*(3-2*waist)
            upper=sum(w for name,w in row.items() if name.startswith('upperleg'))*(1-waist)
            lower=sum(w for name,w in row.items() if name.startswith(('lowerleg','foot','toe')))*(1-waist)
            return {'root':1-upper-lower,f'cloth_{label}0.{side}':upper,f'cloth_{label}1.{side}':lower}
        for j in range(29):
            t=j/28
            for k in range(33):
                a=start+(end-start)*k/32
                surface.vertex(point(t,a),row_weight(t,a),(k/32,t))
        surface.faces=[(j*33+k,(j+1)*33+k,(j+1)*33+k+1,j*33+k+1) for j in range(28) for k in range(32)]
        obj=surface.build('守脉袍_独立袍片_'+label+'.'+side,c,mats['moon_silk'] if label=='front' else mats['mountain_blue'],rig)
        obj['部位']='下装'
        obj['袍骨']=f'cloth_{label}0.{side}'
        mod=obj.modifiers.new('布料厚度','SOLIDIFY')
        mod.thickness=.002
        for a in [start,end]:
            stroke(piping,[point(j/28,a,.002) for j in range(29)],.0015,lambda j:row_weight(j/28,a),6)
        stroke(piping,[point(1,start+(end-start)*j/40,.002) for j in range(41)],.0015,lambda j:row_weight(1,start+(end-start)*j/40),6)
        base=len(bands.vertices)
        for j in range(4):
            t=.88+.10*j/3
            for k in range(41):
                a=start+(end-start)*k/40
                bands.vertex(point(t,a,.0018),row_weight(t,a),(k/40,j/3))
        bands.faces.extend((base+j*41+k,base+(j+1)*41+k,base+(j+1)*41+k+1,base+j*41+k+1) for j in range(3) for k in range(40))
        for k in range(7):
            mid=start+(end-start)*(k+.5)/7
            for sign in [-1,1]:
                samples=[(mid+sign*.042*math.sin(j*math.tau*1.1/28)*(.2+.8*j/28),
                          .908+.022*math.cos(j*math.tau*1.1/28)*(.2+.8*j/28)) for j in range(29)]
                stroke(pattern,[point(t,a,.0037) for a,t in samples],.0007,lambda j:row_weight(samples[j][1],samples[j][0]),5)
        peaks=[(start+(end-start)*j/40,.84+.022*math.sin(j*math.pi/5)) for j in range(41)]
        stroke(pattern,[point(t,a,.0024) for a,t in peaks],.0008,lambda j:row_weight(peaks[j][1],peaks[j][0]),5)
    piping.build('守脉袍_袍片锁边',c,mats['gold'],rig)
    bands.build('守脉袍_云山织锦底',c,mats['ink_cloth'],rig)
    pattern.build('守脉袍_云山绣纹',c,mats['gold'],rig)

    sash=Surface()
    sash_trim=Surface()
    for sign,side in [(1,'L'),(-1,'R')]:
        base=len(sash.vertices)
        panel=bpy.data.objects['守脉袍_独立袍片_front.'+side]
        panel.data.calc_loop_triangles()
        panel_weights=[{panel.vertex_groups[g.group].name:g.weight for g in vertex.groups} for vertex in panel.data.vertices]
        front_project,front_tree=surface_projector(panel,panel_weights,[tuple(t.vertices) for t in panel.data.loop_triangles])

        def sash_point(t,u):
            top=Vector((sign*.159+(u-.5)*.052,-.123,.998-.018*math.cos((u-.5)*math.pi)))
            point,normal,index,distance=coat_tree.ray_cast(Vector((sign*.112+(u-.5)*.052,-.5,1.014)),Vector((0,1,0)),1)
            anchor=point+normal*.0085
            blend=min(1,t/.14)
            blend=1-blend*blend*(3-2*blend)
            hanging=Vector((sign*(.159+.092*t+.009*math.sin(t*math.tau))+(u-.5)*.052,
                            -.123-.063*t-.007*math.sin(t*math.pi),.998-.57*t-.018*math.cos((u-.5)*math.pi)))
            result=hanging+(anchor-top)*blend
            point,normal,index,distance=front_tree.find_nearest(result)
            result+=normal*max(0,.012-(result-point).dot(normal))
            if result.z>=.987:
                point,normal,index,distance=coat_tree.ray_cast(Vector((result.x,-.5,result.z)),Vector((0,1,0)),1)
                result=point+normal*.0085
            return result

        def sash_weight(t):
            point=sash_point(t,.5)
            if point.z>=.985:
                return {'root':1}
            return {name.replace('cloth_front','sash'):weight for name,weight in front_project(point).items()}

        for j in range(29):
            t=j/28
            for k in range(7):
                u=k/6
                point=sash_point(t,u)
                sash.vertex(point,sash_weight(t),(u,t))
        sash.faces.extend((base+j*7+k,base+(j+1)*7+k,base+(j+1)*7+k+1,base+j*7+k+1) for j in range(28) for k in range(6))
        for k in [0,6]:
            points=[Vector(sash.vertices[base+j*7+k])+Vector((0,-.001,0)) for j in range(29)]
            rows=[sash.weights[base+j*7+k] for j in range(29)]
            stroke(sash_trim,points,.001,lambda j:rows[j],6)
    obj=sash.build('守脉袍_双飘带',c,mats['mountain_blue'],rig)
    obj['部位']='腰带'
    obj['带端结构']='带端藏入腰带，根部固定于腰骨，向下平滑过渡至双段飘带关节'
    thickness=obj.modifiers.new('飘带向内厚度','SOLIDIFY')
    thickness.thickness=.0012
    thickness.offset=-1
    sash_trim.build('守脉袍_飘带缉线',c,mats['silver'],rig)

    belt_obj=next(o for o in c.objects if o.name.startswith('守脉袍_束腰'))
    bpy.data.objects.remove(belt_obj,do_unlink=True)
    waistband=Surface()
    for j in range(9):
        z=.987+.061*j/8
        for k in range(64):
            a=k/64*math.tau
            point,normal,index,distance=coat_tree.ray_cast(Vector((0,.015,z)),Vector((math.cos(a),math.sin(a),0)),1)
            waistband.vertex(point+normal*.014,{'root':1},(k/64,j/8))
    waistband.faces=[(j*64+k,j*64+(k+1)%64,(j+1)*64+(k+1)%64,(j+1)*64+k) for j in range(8) for k in range(64)]
    belt_obj=waistband.build('守脉袍_束腰',c,mats['mountain_blue'],rig)
    belt_obj['部位']='腰带'
    thickness=belt_obj.modifiers.new('束腰向内厚度','SOLIDIFY')
    thickness.thickness=.002
    thickness.offset=-1
    belt=Surface()
    for ring in [0,8]:
        vertices=[belt_obj.data.vertices[ring*64+j%64] for j in range(65)]
        points=[v.co+v.normal*.0018 for v in vertices]
        rows=[{belt_obj.vertex_groups[g.group].name:g.weight for g in v.groups} for v in vertices]
        stroke(belt,points,.0015,lambda j:rows[j],8)
    belt.build('守脉袍_束腰边嵌',c,mats['gold'],rig)
    point,normal,index,distance=coat_tree.ray_cast(Vector((0,-.5,1.012)),Vector((0,1,0)),1)
    buckle_y=point.y-.022
    box('守脉袍_山形腰牌',(0,buckle_y,1.012),(.078,.014,.044),mats['silver'],c,.008,rig,'root')
    ellipsoid('守脉袍_腰牌玉心',(0,buckle_y-.011,1.012),(.021,.005,.015),mats['jade'],c,rig,'root',32,16)
    cords=Surface()
    for sign in [-1,1]:
        stroke(cords,[(sign*(.045+.019*math.sin(t)),buckle_y-.008,.98-.08*t/math.pi) for t in [j*math.pi/36 for j in range(37)]],.0022,lambda j:{'root':1},8)
    cords.build('守脉袍_腰结垂绦',c,mats['mountain_blue'],rig)

    for side in ['L','R']:
        shoulder=rig.data.bones['upperarm01.'+side].head_local
        elbow=rig.data.bones['lowerarm01.'+side].head_local
        wrist=rig.data.bones['wrist.'+side].head_local
        direction=(elbow-shoulder).normalized()
        u=direction.cross(Vector((0,1,0))).normalized()
        v=direction.cross(u).normalized()
        if side=='L':
            sleeve=bpy.data.objects['守脉袍_宽袖.'+side]
            sleeve.data.calc_loop_triangles()
            sleeve_weights=[{sleeve.vertex_groups[g.group].name:g.weight for g in vertex.groups} for vertex in sleeve.data.vertices]
            sleeve_project,sleeve_tree=surface_projector(sleeve,sleeve_weights,[tuple(t.vertices) for t in sleeve.data.loop_triangles])
            armor=Surface()
            trim=Surface()
            for j,clearance in enumerate([.010,.008,.0095]):
                first=len(armor.vertices)
                centers=[shoulder.lerp(elbow,t) for t in [.04+j*.12,.21+j*.12]]
                armor.loft([(p,u*(.101-j*.003),v*(.101-j*.003)) for p in centers],lambda k,a:project(centers[k]),24,-.55,1.65,False)
                for index in range(first,len(armor.vertices)):
                    p,n,face,distance=sleeve_tree.find_nearest(Vector(armor.vertices[index]))
                    armor.vertices[index]=p+n*clearance
                    armor.weights[index]=sleeve_project(p)
                angles=[-.55+k*2.2/24 for k in range(25)]
                basis=np.array([[1,math.cos(a),math.sin(a)] for a in angles])
                for ring in range(2):
                    start=first+ring*25
                    fitted=np.linalg.lstsq(basis,np.array([tuple(p) for p in armor.vertices[start:start+25]]),rcond=None)[0]
                    center,arc_u,arc_v=[Vector(row) for row in fitted]
                    for k,a in enumerate(angles):
                        armor.vertices[start+k]=center+arc_u*math.cos(a)+arc_v*math.sin(a)
                shared={}
                for row in armor.weights[first:]:
                    for name,weight in row.items():
                        shared[name]=shared.get(name,0)+weight
                shared=normalized(shared)
                for index in range(first,len(armor.vertices)):
                    armor.weights[index]=shared
                curve=[]
                for k in range(33):
                    a=-.55+k*2.2/32
                    radial=arc_u*math.cos(a)+arc_v*math.sin(a)
                    curve.append(center+radial+radial.normalized()*.002)
                stroke(trim,curve,.0016,lambda k:shared,6)
            plate=armor.build('守脉袍_叠叶肩甲',c,mats['silver'],rig)
            thickness=plate.modifiers.new('甲片厚度','SOLIDIFY')
            thickness.thickness=.0016
            normals=plate.modifiers.new('甲片面积加权法线','WEIGHTED_NORMAL')
            normals.mode='FACE_AREA'
            trim.build('守脉袍_肩甲包边',c,mats['gold'],rig)
        u=(wrist-elbow).normalized().cross(Vector((0,1,0))).normalized()
        v=(wrist-elbow).normalized().cross(u).normalized()
        surface=Surface()
        surface.loft([(elbow.lerp(wrist,t),u*r,v*r) for t,r in [(.86,.043),(.91,.044),(1,.039)]],lambda j,a:{'lowerarm02.'+side:1},32,cap=False)
        bracer=surface.build('守脉袍_束腕.'+side,c,mats['ink_cloth'],rig)
        lining=bracer.modifiers.new('束腕向内厚度','SOLIDIFY')
        lining.thickness=.0014
        lining.offset=-1
        for t in [.87,.985]:
            surface=Surface()
            surface.loft([(elbow.lerp(wrist,x),u*(float(np.interp(x,[.86,.91,1],[.043,.044,.039]))+.0012),v*(float(np.interp(x,[.86,.91,1],[.043,.044,.039]))+.0012)) for x in [t,t+.016]],lambda j,a:{'lowerarm02.'+side:1},32,cap=False)
            ring=surface.build('守脉袍_腕箍.'+side,c,mats['silver'],rig)
            thickness=ring.modifiers.new('腕箍向内厚度','SOLIDIFY')
            thickness.thickness=.001
            thickness.offset=-1
    make_boots(c,rig,mats,tree)
    for obj in c.objects:
        if obj.name.startswith('守脉袍_'):
            obj['门派']='峨嵋'
