"""玄青波锦、镂空霜冠、叠冰肩饰与闭合水滴玉佩。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from geometry import Surface
from earthgod_costume import fit_weave_pitch
from human_topology import normalized
from zhurong_costume import reference,thin_shell


def materials():
    mats={}
    for key,label,color,roughness in [
        ('robe','玄青波锦',(.012,.035,.060),.66),
        ('lining','冰绡领袖',(.10,.18,.23),.57),
        ('under','深海内衫',(.012,.019,.029),.82)]:
        mat=bpy.data.materials['峨嵋_月白绢' if key!='under' else '峨嵋_墨青内衫'].copy()
        mat.name='玄冥_'+label
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Specular IOR Level'].default_value=.28
        shader.inputs['Emission Strength'].default_value=0
        shader.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=.30
        y,x=np.mgrid[:256,:256]/256
        wave=np.sin(math.tau*(y*3+.13*np.sin(math.tau*x*2)))
        grain=1+.028*wave+.009*np.sin(math.tau*(x*61+y*17))
        pixels=np.ones((256,256,4),dtype=np.float32)
        pixels[:,:,:3]=np.asarray(color)*grain[:,:,None]
        image=bpy.data.images.new(mat.name+'_底色',256,256,alpha=False)
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        shader.inputs['Base Color'].links[0].from_node.image=image
        mats[key]=mat
    for key,label,color,roughness,metal in [
        ('silver','寒锻银',(.32,.39,.43),.34,.82),
        ('jade','玄水青玉',(.025,.16,.22),.24,.06),
        ('leather','玄色鞣革',(.018,.023,.028),.76,0),
        ('light','寒轮神光',(.075,.32,.46),.30,.12)]:
        mat=bpy.data.materials.new('玄冥_'+label)
        mat.use_nodes=True
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Metallic'].default_value=metal
        shader.inputs['Emission Strength'].default_value=0
        if key=='light':
            shader.inputs['Emission Color'].default_value=(.05,.32,.5,1)
            shader.inputs['Emission Strength'].default_value=1.25
        mats[key]=mat
    return mats


def clothe(c,rig,body,mats):
    palette={'峨嵋_月白绢':'robe','峨嵋_青黛绫':'lining','峨嵋_墨青内衫':'under',
             '镇脉_月白绢':'robe','镇脉_墨青内衫':'under',
             '镇脉_鞣革':'lining','镇脉_鎏金边':'silver',
             'gold':'silver','峨嵋_暖金绣线':'silver','峨嵋_silver':'silver','峨嵋_steel':'silver','leather':'leather',
             '祝融_炭布':'under','祝融_朱绢':'robe','祝融_革':'leather','祝融_麻缝':'lining','祝融_鎏线':'silver','祝融_赤铜':'silver'}
    donor,_,skin,_,_=reference(body,rig)
    for obj in c.objects:
        if not obj.name.startswith(('玄冥衣_','玄冥履_','玄冥发_缚尾绦','训练内衫与长裤_')):
            continue
        for index,mat in enumerate(obj.data.materials):
            obj.data.materials[index]=mats[palette[mat.name.split('.')[0]]]
        if obj.name.startswith('玄冥衣_') and obj.name!='玄冥衣_交领上衣':
            for vertex in obj.data.vertices:
                p,n,_,_=skin.find_nearest(vertex.co)
                vertex.co+=n*max(0,.012-(vertex.co-p).dot(n))
            obj.data.update()
    tail=c.objects['玄冥发_分束长发']
    for j in range(37):
        vertices=[tail.data.vertices[k*37*7+j*7+i] for k in range(12) for i in range(7)]
        shift=0
        for vertex in vertices:
            p,_,_,_=skin.ray_cast((vertex.co.x,.6,vertex.co.z),(0,-1,0),1.2)
            if p is not None:
                shift=max(shift,p.y+.008-vertex.co.y)
        for vertex in vertices:
            vertex.co.y+=shift
    tail.data.update()
    bpy.data.objects.remove(donor,do_unlink=True)
    visible=body.vertex_groups['服装可见区域']
    for vertex in body.data.vertices:
        hand=sum(g.weight for g in vertex.groups if body.vertex_groups[g.group].name.startswith(('wrist.','finger','metacarpal')))
        visible.add([vertex.index],1 if vertex.co.z>1.50 or hand>.05 else 0,'REPLACE')
    mask=body.modifiers.new('玄寒法衣内皮肤裁切','MASK')
    mask.vertex_group=visible.name
    mask.use_smooth=True
    mask.threshold=.5
    coat=c.objects['玄冥衣_交领上衣']
    donor,project,tree,_,_=reference(coat,rig)
    lapel=Surface()
    threads=Surface()
    for sign in [-1,1]:
        base=len(lapel.vertices)
        edges=[[],[]]
        edge_weights=[[],[]]
        for j in range(97):
            t=j/96*(.52 if sign<0 else 1)
            z=1.515-.460*t
            x=sign*(.075-.145*t)
            width=.034*(1-.20*t)
            for k in range(9):
                p,n,_,_=tree.ray_cast((x+(k/8-.5)*width,-.55,z),(0,1,0),.9)
                assert p is not None,'交领未落在连续武服上'
                point=p+n*(.0030+(.0018 if sign>0 else 0))
                row=project(p)
                lapel.vertex(point,row,(k/8,t*4))
                if k in [0,8]:
                    edge_index=0 if k==0 else 1
                    edges[edge_index].append((point+n*.00075,n))
                    edge_weights[edge_index].append(row)
        lapel.faces.extend((base+j*9+k,base+(j+1)*9+k,base+(j+1)*9+k+1,base+j*9+k+1) for j in range(96) for k in range(8))
        for points,weights in zip(edges,edge_weights):
            rings=[]
            for j,(p,n) in enumerate(points):
                tangent=(points[min(j+1,96)][0]-points[max(0,j-1)][0]).normalized()
                u=(n-tangent*n.dot(tangent)).normalized()*.0005
                rings.append((p,u,tangent.cross(u).normalized()*.0005))
            threads.loft(rings,lambda j,a:weights[j],8)
    obj=lapel.build('玄冥衣_双层交领',c,mats['lining'],rig)
    thin_shell(obj,.0014)
    threads.build('玄冥衣_领边金线',c,mats['silver'],rig)
    motif=Surface()
    for sign in [-1,1]:
        for band in range(3):
            rings=[]
            weights=[]
            for j in range(97):
                t=j/96
                x=sign*(.055+.060*t)
                z=1.412+.013*band+.011*math.sin(math.pi*t*2)-.010*t
                p,n,_,_=tree.ray_cast((x,-.55,z),(0,1,0),.9)
                assert p is not None,'玄水胸纹未落在连续衣面上'
                rings.append((p+n*.00034,n))
                weights.append(project(p))
            oriented=[]
            for j,(p,n) in enumerate(rings):
                tangent=(rings[min(j+1,96)][0]-rings[max(j-1,0)][0]).normalized()
                u=(n-tangent*n.dot(tangent)).normalized()*.00022
                oriented.append((p,u,tangent.cross(u).normalized()*.00022))
            motif.loft(oriented,lambda j,a:weights[j],6)
    motif.build('玄冥衣_水纹绣_胸前六潮',c,mats['silver'],rig)
    bpy.data.objects.remove(donor,do_unlink=True)
    for obj in [o for o in c.objects if o.name.startswith('玄冥衣_独立袍片_')]:
        assert len(obj.data.vertices)==29*33,'层袍控制网格与既有裁片版本不符'
        embroidery=Surface()
        for band in range(3):
            rings=[]
            weights=[]
            for j in range(129):
                s=.04+.92*j/128
                t=.77+.075*band+.016*math.sin(s*math.tau*3+band*.8)
                point,normal,row=panel_point(obj,s,t)
                rings.append((point+normal*.00036,normal*.00024,Vector((0,0,.00024))))
                weights.append(row)
            for j,(point,u,_) in enumerate(rings):
                tangent=(rings[min(j+1,128)][0]-rings[max(j-1,0)][0]).normalized()
                normal=(u-tangent*u.dot(tangent)).normalized()*.00024
                rings[j]=(point,normal,tangent.cross(normal).normalized()*.00024)
            embroidery.loft(rings,lambda j,a:weights[j],6)
        obj=embroidery.build('玄冥衣_水纹绣_'+obj.name.rsplit('_',1)[1],c,mats['silver'],rig)
        obj['部位']='三重水纹刺绣'
    for obj in c.objects:
        if obj.type=='MESH' and obj.name.startswith(('玄冥衣_','玄冥履_')) and any(mat in [mats['robe'],mats['lining'],mats['under']] for mat in obj.data.materials):
            fit_weave_pitch(obj,(64,64),(.38,.42))


def panel_point(obj,s,t):
    j=min(27,int(t*28))
    i=min(31,int(s*32))
    u,v=s*32-i,t*28-j
    ids=[j*33+i,j*33+i+1,(j+1)*33+i,(j+1)*33+i+1]
    factors=[(1-u)*(1-v),u*(1-v),(1-u)*v,u*v]
    points=[obj.data.vertices[k].co for k in ids]
    point=sum((p*w for p,w in zip(points,factors)),Vector())
    tangent=(points[1]-points[0]).lerp(points[3]-points[2],v)
    down=(points[2]-points[0]).lerp(points[3]-points[1],u)
    normal=tangent.cross(down).normalized()
    if normal.dot(Vector((point.x,point.y,0)))<0:
        normal=-normal
    row={}
    for k,factor in zip(ids,factors):
        for group in obj.data.vertices[k].groups:
            name=obj.vertex_groups[group.group].name
            row[name]=row.get(name,0)+group.weight*factor
    return point,normal,normalized(row)


def envelope(c):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    mask=next(m for m in body.modifiers if m.type=='MASK')
    mask.show_viewport=False
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    points=[]
    faces=[]
    for obj in [o for o in c.objects if o.type=='MESH' and not o.name.startswith(('双眼_','剑修口腔_'))]:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        offset=len(points)
        points.extend(obj.matrix_world@v.co for v in mesh.vertices)
        faces.extend(tuple(offset+i for i in t.vertices) for t in mesh.loop_triangles)
        evaluated.to_mesh_clear()
    mask.show_viewport=True
    bpy.context.view_layer.update()
    return BVHTree.FromPolygons(points,faces,all_triangles=True)


def droplet(surface,center,across,up,width,height,depth,row,hole=False):
    """同一闭合水滴轮廓用于冠孔、玉石与腰佩，内孔保留真实孔壁。"""
    across,up=Vector(across).normalized(),Vector(up).normalized()
    normal=across.cross(up).normalized()
    center=Vector(center)
    count=64
    start=len(surface.vertices)
    scales=[1,.73] if hole else [1,.86,.63,.36,.12]
    rings=len(scales)
    for side in [-1,1]:
        for scale in scales:
            for i in range(count):
                a=math.tau*i/count
                x=math.sin(a)*(1-.35*math.cos(a))*width*.5*scale
                z=math.cos(a)*height*.5*scale
                bulge=0 if hole else depth*.50*(1-scale**2)
                surface.vertex(center+across*x+up*z+normal*side*(depth*.5+bulge),row,((.25 if side<0 else .75)+x/width*.4,.5+z/height*.9))
    for i in range(count):
        n=(i+1)%count
        for ring in range(rings-1):
            back=start+ring*count
            front=start+(rings+ring)*count
            surface.faces.extend([(back+i,back+n,back+count+n,back+count+i),
                                  (front+i,front+count+i,front+count+n,front+n)])
        surface.faces.append((start+i,start+rings*count+i,start+rings*count+n,start+n))
        if hole:
            back=start+(rings-1)*count
            front=start+(2*rings-1)*count
            surface.faces.append((back+i,back+n,front+n,front+i))
    if not hole:
        surface.faces.append(tuple(start+(rings-1)*count+i for i in range(count)))
        surface.faces.append(tuple(start+(2*rings-1)*count+i for i in reversed(range(count))))


def finish(obj,bevel=.0002):
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    mesh.to_mesh(obj.data)
    mesh.free()
    modifier=obj.modifiers.new('寒银薄边倒角','BEVEL')
    modifier.width=bevel
    modifier.segments=3
    modifier.angle_limit=.65
    armature=next(m for m in obj.modifiers if m.type=='ARMATURE')
    bpy.context.view_layer.objects.active=obj
    while obj.modifiers.find(armature.name)<len(obj.modifiers)-1:
        bpy.ops.object.modifier_move_down(modifier=armature.name)


def adornments(c,rig,mats):
    tree=envelope(c)
    band=Surface()
    center_y=rig.data.bones['head'].tail_local.y+.010
    radii=np.zeros((9,128))
    for j in range(9):
        z=1.775+.027*j/8
        for i in range(128):
            a=math.tau*i/128
            direction=Vector((math.cos(a),math.sin(a),0))
            p,n,_,_=tree.ray_cast(Vector((0,center_y,z))+direction*.30,-direction,.5)
            assert p is not None,'霜冠承托未命中真实头部外包面'
            radii[j,i]=(p-Vector((0,center_y,z))).dot(direction)+.005
    for iteration in range(64):
        padded=np.pad(radii,((1,1),(0,0)),mode='edge')
        average=(padded[:-2]+padded[2:]+np.roll(radii,1,axis=1)+np.roll(radii,-1,axis=1))*.25
        radii=np.maximum(radii,average)
    for j in range(9):
        for i in range(128):
            angle=math.tau*i/128
            band.vertex(Vector((0,center_y,1.775+.027*j/8))+Vector((math.cos(angle),math.sin(angle),0))*radii[j,i],{'head':1},(i/128,j/8))
    band.faces=[(j*128+i,j*128+(i+1)%128,(j+1)*128+(i+1)%128,(j+1)*128+i) for j in range(8) for i in range(128)]
    obj=band.build('玄冥饰_寒银冠箍',c,mats['silver'],rig)
    thin_shell(obj,.0014)
    bpy.context.view_layer.update()
    seat=BVHTree.FromObject(obj,bpy.context.evaluated_depsgraph_get())
    crown=Surface()
    gems=Surface()
    for k in range(5):
        x=(k-2)*.026
        z=1.791
        p,_,_,_=seat.ray_cast((x,-.4,z),(0,1,0),.7)
        assert p is not None,'霜冠镂片没有落在冠箍上'
        height=.070+.045*(1-abs(k-2)/2)
        center=p+Vector((0,-.001,height*.50))
        droplet(crown,center,(1,0,0),(0,0,1),.024,height,.0014,{'head':1},True)
        droplet(gems,center+Vector((0,.001,0)),(1,0,0),(0,0,1),.024*.77,height*.77,.003,{'head':1})
    finish(crown.build('玄冥饰_五重镂冰冠',c,mats['silver'],rig))
    finish(gems.build('玄冥饰_冠上冰玉',c,mats['jade'],rig),.00012)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for side in ['L','R']:
        a=rig.data.edit_bones['upperarm01.'+side].head.copy()
        axis=(rig.data.edit_bones['lowerarm01.'+side].head-a).normalized()
        for layer in range(3):
            bone=rig.data.edit_bones.new(f'ice_shoulder{layer}.'+side)
            bone.head=a+axis*(.055+.035*layer)
            bone.tail=bone.head+axis*.035
            bone.parent=rig.data.edit_bones[('upperarm01.' if layer==0 else 'upperarm02.')+side]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    for side in ['L','R']:
        a=rig.data.bones['upperarm01.'+side].head_local
        axis=(rig.data.bones['lowerarm01.'+side].head_local-a).normalized()
        up=Vector((0,0,1))
        up=(up-axis*up.dot(axis)).normalized()
        front=axis.cross(up).normalized()
        radii=np.zeros((49,49))
        for j in range(49):
            center=a+axis*(.055+.122*j/48)
            for i in range(49):
                angle=-1.10+2.20*i/48
                direction=up*math.cos(angle)+front*math.sin(angle)
                p,n,_,_=tree.ray_cast(center+direction*.22,-direction,.44)
                assert p is not None,'叠冰肩饰未命中实际衣肩'
                radii[j,i]=(p-center).dot(direction)+.006
        # 叠片共用同一承托曲面，独立整理每片会在重合区产生不同曲率。
        for iteration in range(64):
            padded=np.pad(radii,1,mode='edge')
            average=(padded[:-2,1:-1]+padded[2:,1:-1]+padded[1:-1,:-2]+padded[1:-1,2:])*.25
            radii=np.maximum(radii,average)
        plates=Surface()
        for layer in range(3):
            base=len(plates.vertices)
            for j in range(13):
                t=j/12
                center=a+axis*(.055+.035*layer+.052*t)
                sample=(.035*layer+.052*t)/.122*48
                row=min(47,int(sample))
                blend=sample-row
                for i in range(49):
                    angle=-1.10+2.20*i/48
                    direction=up*math.cos(angle)+front*math.sin(angle)
                    radius=radii[row,i]*(1-blend)+radii[row+1,i]*blend+.005*layer
                    plates.vertex(center+direction*radius,{f'ice_shoulder{layer}.'+side:1},(i/48,t))
            plates.faces.extend((base+j*49+i,base+(j+1)*49+i,base+(j+1)*49+i+1,base+j*49+i+1) for j in range(12) for i in range(48))
        obj=plates.build('玄冥饰_三叠冰肩.'+side,c,mats['silver'],rig)
        thin_shell(obj,.0014)
        obj['叠片数']=3
        obj['部位']='刚性冰肩'
    for name,z,width,height in [('玄冥饰_玄水腰佩',1.031,.040,.065),('玄冥饰_胸前寒璧',1.390,.028,.045)]:
        p,n,_,_=tree.ray_cast((0,-.65,z),(0,1,0),1)
        assert p is not None,'水滴佩没有真实衣面承托'
        center=p+n*.004
        frame=Surface()
        gem=Surface()
        row={'root':1} if z<1.1 else {'spine02':1}
        droplet(frame,center,(1,0,0),(0,0,1),width,height,.002,row,True)
        droplet(gem,center-n*.0015,(1,0,0),(0,0,1),width*.77,height*.77,.004,row)
        finish(frame.build(name+'_银托',c,mats['silver'],rig))
        finish(gem.build(name+'_青玉',c,mats['jade'],rig),.00012)


def awakening(c,rig,mats):
    surface=Surface()
    for radius in [.44,.52]:
        count,sides=192,12
        base=len(surface.vertices)
        for i in range(count):
            a=math.tau*i/count
            radial=Vector((math.sin(a),0,math.cos(a)))
            center=Vector((0,.23,1.47))+radial*(radius+.008*math.sin(a*6))
            for j in range(sides):
                b=math.tau*j/sides
                surface.vertex(center+.004*(radial*math.cos(b)+Vector((0,1,0))*math.sin(b)),{'spine01':1},(i/count,j/sides))
        for i in range(count):
            for j in range(sides):
                surface.faces.append((base+i*sides+j,base+((i+1)%count)*sides+j,base+((i+1)%count)*sides+(j+1)%sides,base+i*sides+(j+1)%sides))
    surface.build('玄冥觉醒_双重寒轮',c,mats['light'],rig)
    gems=Surface()
    for i in range(8):
        a=math.tau*i/8
        radial=Vector((math.sin(a),0,math.cos(a)))
        tangent=Vector((math.cos(a),0,-math.sin(a)))
        center=Vector((0,.23,1.47))+radial*.48
        droplet(gems,center,tangent,radial,.032,.062,.008,{'spine01':1})
    finish(gems.build('玄冥觉醒_八枚寒渊玉',c,mats['jade'],rig),.0002)
