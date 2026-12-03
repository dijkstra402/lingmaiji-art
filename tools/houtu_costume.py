"""后土的赭金礼服、四合云肩、长褶裙与独立垂帛。"""
import math

import bpy
import numpy as np
from mathutils import Vector

from earthgod_costume import fit_weave_pitch
from geometry import Surface,stroke
from guardian_tailoring import fit_outside
from houtu_drape import drape
from houtu_embroidery import embroider_cloud,embroider_skirt
from zhurong_costume import reference,thin_shell


def materials():
    mats={}
    for key,label,color,roughness in [('robe','赭金织锦',(.23,.12,.035),.68),('ivory','月米素绢',(.52,.40,.25),.68),
                                      ('skirt','赤褐长绫',(.10,.027,.013),.75),('under','深棕内衫',(.025,.019,.014),.86)]:
        mat=bpy.data.materials['峨嵋_月白绢' if key!='under' else '峨嵋_墨青内衫'].copy()
        mat.name='后土_'+label
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Specular IOR Level'].default_value=.23
        shader.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=.32
        y,x=np.mgrid[:256,:256]/256
        grain=1+.018*np.sin(math.tau*(x*13+y*7))+.010*np.cos(math.tau*(y*53-x*9))
        rgba=np.ones((256,256,4),dtype=np.float32)
        rgba[:,:,:3]=np.asarray(color)[None,None,:]**(1/2.2)*grain[:,:,None]
        image=bpy.data.images.new(mat.name+'_染色',256,256,alpha=False)
        image.pixels.foreach_set(rgba.ravel())
        image.pack()
        shader.inputs['Base Color'].links[0].from_node.image=image
        mats[key]=mat
    for key,label,color,roughness,metal in [('gold','哑鎏金',(.36,.24,.09),.42,.78),('jade','温润黄玉',(.34,.27,.10),.30,.03),
                                           ('leather','棕革',(.045,.025,.014),.82,0),('aura','地脉金光',(.25,.15,.035),.50,.20)]:
        mat=bpy.data.materials.new('后土_'+label)
        mat.use_nodes=True
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Metallic'].default_value=metal
        shader.inputs['Specular IOR Level'].default_value=.28
        if key=='aura':
            shader.inputs['Emission Color'].default_value=(.28,.13,.023,1)
            shader.inputs['Emission Strength'].default_value=.65
        mats[key]=mat
    return mats


def edge(surface,points,normals,rows,radius):
    rings=[]
    for j,(p,n) in enumerate(zip(points,normals)):
        tangent=(points[min(j+1,len(points)-1)]-points[max(0,j-1)]).normalized()
        across=(n-tangent*n.dot(tangent)).normalized()*radius
        rings.append((p,across,tangent.cross(across).normalized()*radius))
    surface.loft(rings,lambda j,a:rows[j],8)


def clothe(c,rig,body,mats,scene,sculpt):
    keep=('守脉袍_交领上衣','守脉袍_宽袖.','守脉袍_袖缘.','守脉袍_袖口缉线.',
          '守脉袍_双层交领','守脉袍_领边金线','守脉袍_束腕.','守脉袍_腕箍.','守脉袍_云履')
    palette={'峨嵋_月白绢':'robe','峨嵋_青黛绫':'ivory','峨嵋_墨青内衫':'under','gold':'gold',
             '峨嵋_暖金绣线':'gold','峨嵋_silver':'gold','jade':'jade','leather':'leather'}
    for obj in list(c.objects):
        if obj.name.startswith('守脉袍_') and not obj.name.startswith(keep):
            bpy.data.objects.remove(obj,do_unlink=True)
            continue
        if obj.name.startswith(('守脉袍_','训练内衫与长裤_','束发玉簪_')):
            for i,mat in enumerate(obj.data.materials):
                obj.data.materials[i]=mats[palette[mat.name]]
            obj.name=obj.name.replace('守脉袍_','后土衣_').replace('训练内衫与长裤_成男','后土衣_深棕内衫')
    coat=c.objects['后土衣_交领上衣']
    masks=[m for m in body.modifiers if m.type=='MASK']
    for modifier in masks:
        modifier.show_viewport=False
    bpy.context.view_layer.update()
    skin_donor,skin_project,skin,_points,_rows=reference(body,rig)
    donor,project,tree,_points,_rows=reference(coat,rig)
    seams=Surface()
    for front in [True,False]:
        for sign,side in [(1,'L'),(-1,'R')]:
            panel=Surface()
            edges=[[],[]]
            normals=[[],[]]
            rows=[[],[]]
            for j in range(49):
                t=j/48
                z=1.410-.161*t
                width=.012+.031*math.sin(math.pi*t)**.65
                for k in range(13):
                    u=k/12*2-1
                    x=sign*(.042+.100*t)+u*width
                    origin=Vector((x,-.5 if front else .5,z))
                    direction=Vector((0,1 if front else -1,0))
                    p,n,_,_=tree.ray_cast(origin,direction,1)
                    assert p is not None,'后土云肩裁片离开衣面'
                    point=p+n*(.004+.001*math.sin(math.pi*t))
                    flesh,normal,_,_=skin.find_nearest(point)
                    point+=normal*max(0,.012-(point-flesh).dot(normal))
                    row=skin_project(flesh)
                    panel.vertex(point,row,(k/12,t*4))
                    if k in [0,12]:
                        index=0 if k==0 else 1
                        edges[index].append(point+n*.0008)
                        normals[index].append(n)
                        rows[index].append(row)
            panel.faces=[(j*13+k,j*13+k+1,(j+1)*13+k+1,(j+1)*13+k) for j in range(48) for k in range(12)]
            if front:
                panel.faces=[tuple(reversed(face)) for face in panel.faces]
            obj=panel.build('后土衣_四合云肩_'+('前' if front else '后')+'.'+side,c,mats['ivory'],rig)
            thin_shell(obj,.0011)
            obj['运行时保留薄层']=True
            embroider_cloud(obj,c,rig,mats['gold'])
            for points,ns,weights in zip(edges,normals,rows):
                edge(seams,points,ns,weights,.00065)
    seams.build('后土衣_云肩细滚边',c,mats['gold'],rig)
    waist=rig.data.bones['root'].head_local.z+.052
    under=c.objects['后土衣_深棕内衫']
    visible=under.vertex_groups['服装可见区域']
    for vertex in under.data.vertices:
        if vertex.co.z<waist+.025:
            visible.add([vertex.index],0,'REPLACE')
    skirt=Surface()
    n,m=192,48
    for j in range(m+1):
        t=j/m
        z=waist-(waist-.105)*t
        for i in range(n):
            a=math.tau*i/n
            direction=Vector((math.cos(a),math.sin(a),0))
            fit=skin.ray_cast(direction*.75+Vector((0,0,z)),-direction,1.5)[0]
            support=max(0,fit.dot(direction))+.019 if fit is not None else 0
            hit=tree.ray_cast(Vector((0,0,waist)),direction,.6)[0]
            assert hit is not None,'后土裙腰未落在完整上衣截面'
            start=hit.dot(direction)+.007
            flow=1/math.sqrt((math.cos(a)/(.155+.168*t**.78))**2+(math.sin(a)/(.122+.142*t**.78))**2)
            blend=min(1,t/.16)
            blend=blend*blend*(3-2*blend)
            radius=start*(1-blend)+max(flow,support)*blend
            radius+=(.0050*math.sin(a*24+.13*math.sin(a*5)+.35*t)+.0012*math.sin(a*7+t*8))*t**.75
            side='L' if math.cos(a)>=0 else 'R'
            root=max(0,1-t/.16)
            knee=max(0,min(1,(t-.47)/.31))
            row={'root':root,f'cloth_front0.{side}':(1-root)*(1-knee),f'cloth_front1.{side}':(1-root)*knee}
            skirt.vertex(Vector((0,0,z))+direction*radius,row,(i/n*12,t*16))
    skirt.faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(m) for i in range(n)]
    obj=skirt.build('后土衣_地母长褶裙',c,mats['skirt'],rig)
    for polygon in obj.data.polygons:
        if polygon.index%n!=n-1:
            continue
        for loop in polygon.loop_indices:
            if obj.data.uv_layers.active.data[loop].uv.x<1:
                obj.data.uv_layers.active.data[loop].uv.x+=12
    drape(obj,body,rig,scene,sculpt)
    fit_outside(obj,body,.019)
    obj.vertex_groups.clear()
    for name in ['root',*[f'cloth_front{j}.{side}' for side in ['L','R'] for j in [0,1]],*['cloth_back1.'+side for side in ['L','R']]]:
        obj.vertex_groups.new(name=name)
    for vertex in obj.data.vertices:
        row=skin_project(vertex.co)
        upper=sum(w for name,w in row.items() if name.startswith('upperleg'))
        lower=sum(w for name,w in row.items() if name.startswith(('lowerleg','foot.','toe')))
        side='L' if vertex.co.x>=0 else 'R'
        root=1-upper-lower
        knee=max(0,min(1,(rig.data.bones['lowerleg01.'+side].head_local.z+.10-vertex.co.z)/.16))
        lower=max(lower,(1-root)*knee*knee*(3-2*knee))
        upper=1-root-lower
        back=max(0,min(1,(vertex.co.y/math.hypot(vertex.co.x,vertex.co.y)+.25)/.50))
        for name,weight in [('root',root),(f'cloth_front0.{side}',upper),(f'cloth_front1.{side}',lower*(1-back)),(f'cloth_back1.{side}',lower*back)]:
            if weight>0:
                obj.vertex_groups[name].add([vertex.index],weight,'REPLACE')
    thin_shell(obj,.00045)
    obj['运行时保留薄层']=True
    embroider_skirt(obj,c,rig,mats['gold'])
    for modifier in masks:
        modifier.show_viewport=True
    skirt_donor,skirt_project,skirt_tree,_points,_rows=reference(obj,rig)
    belt=Surface()
    for j in range(17):
        z=waist-.022+.048*j/16
        for i in range(128):
            a=math.tau*i/128
            direction=Vector((math.cos(a),math.sin(a),0))
            hits=[hit for shape in [tree,skirt_tree] if (hit:=shape.ray_cast(direction*.7+Vector((0,0,z)),-direction,1.4)[0]) is not None]
            assert hits,'后土束带没有找到衣装承托'
            p=max(hits,key=lambda hit:hit.dot(direction))+direction*.003
            belt.vertex(p,{'root':1},(i/128*8,j/16))
    belt.faces=[(j*128+i,j*128+(i+1)%128,(j+1)*128+(i+1)%128,(j+1)*128+i) for j in range(16) for i in range(128)]
    belt_obj=belt.build('后土衣_玉组束腰',c,mats['ivory'],rig)
    belt_obj.data.materials.append(mats['gold'])
    for face in belt_obj.data.polygons:
        face.material_index=1 if face.index//128 in [0,15] else 0
    thin_shell(belt_obj,.0020)
    belt_obj['运行时保留薄层']=True
    for side,sign in [('L',1),('R',-1)]:
        ribbon=Surface()
        for j in range(65):
            t=j/64
            center=Vector((sign*(.085+.040*t),-.175-.025*math.sin(t*math.pi),1.365-1.15*t))
            hit=(tree if center.z>waist else skirt_tree).ray_cast(Vector((center.x,-.5,center.z)),Vector((0,1,0)),1)[0]
            if hit is not None:
                center.y=hit.y-.008
            width=.021+.006*math.sin(t*math.pi)
            lower=max(0,min(1,(t-.48)/.32))
            for k in range(9):
                u=k/8*2-1
                row={f'ribbon0.{side}':1-lower,f'ribbon1.{side}':lower}
                point=center+Vector((u*width,0,.003*u*u*t))
                hit=(tree if point.z>waist else skirt_tree).ray_cast(Vector((point.x,-.5,point.z)),Vector((0,1,0)),1)[0]
                assert hit is not None,'后土垂帛边缘未落在连续衣裙外表面：'+str((side,j,k,point[:]))
                point.y=hit.y-.009-.0012*math.cos(u*math.pi)
                flesh=skin.ray_cast(Vector((point.x,-.5,point.z)),Vector((0,1,0)),1)[0]
                if flesh is not None:
                    point.y=min(point.y,flesh.y-.014)
                ribbon.vertex(point,row,(k/8,t*12))
        ribbon.faces=[(j*9+k,(j+1)*9+k,(j+1)*9+k+1,j*9+k+1) for j in range(64) for k in range(8)]
        obj=ribbon.build('后土衣_双垂帛.'+side,c,mats['ivory'],rig)
        obj.vertex_groups.clear()
        for j in range(65):
            vertices=obj.data.vertices[j*9:(j+1)*9]
            center=sum((v.co for v in vertices),Vector())/9
            row={}
            for name,weight in (project if center.z>waist else skirt_project)(center).items():
                target=f'ribbon0.{side}' if name.startswith(('upperleg','cloth_front0','cloth_back0')) else f'ribbon1.{side}' if name.startswith(('lowerleg','foot.','toe','cloth_front1','cloth_back1')) else name
                row[target]=row.get(target,0)+weight
            for name,weight in row.items():
                (obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)).add([v.index for v in vertices],weight,'REPLACE')
        thin_shell(obj,.00045)
        obj['运行时保留薄层']=True
    data=skin_donor.data
    bpy.data.objects.remove(skin_donor,do_unlink=True)
    bpy.data.meshes.remove(data)
    data=donor.data
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(data)
    data=skirt_donor.data
    bpy.data.objects.remove(skirt_donor,do_unlink=True)
    bpy.data.meshes.remove(data)
    for obj in c.objects:
        if obj.type=='MESH' and obj.name.startswith('后土衣_') and any(mat in [mats['robe'],mats['ivory'],mats['skirt'],mats['under']] for mat in obj.data.materials):
            fit_weave_pitch(obj,(64,64),(.38,.42))
