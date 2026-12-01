"""裁制祝融的火祭斜帛、分片祭衣、赤铜护具和束冠。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import convex_hull_2d,intersect_line_line_2d

from earthgod_costume import fit_weave_pitch,lined_panel
from geometry import Surface,stroke
from human_topology import bind_surface,normalized,surface_projector


def materials():
    result={}
    source=bpy.data.materials['镇脉_月白绢']
    for name,color,roughness in [('朱绢',(.14,.006,.004),.76),('炭布',(.016,.012,.010),.88),('麻缝',(.32,.21,.095),.83)]:
        mat=source.copy()
        mat.name='祝融_'+name
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Specular IOR Level'].default_value=.23
        shader.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=.32
        shader.inputs['Sheen Weight'].default_value=1
        shader.inputs['Sheen Tint'].default_value=(*[.018+.09*v for v in color],1)
        y,x=np.mgrid[:128,:128]/128
        grain=1+.026*np.sin(37*x+7*y)+.012*np.cos(47*y-3*x)+.008*np.sin(101*x)
        pixels=np.ones((128,128,4),dtype=np.float32)
        pixels[:,:,:3]=np.asarray(color)[None,None,:]**(1/2.2)*grain[:,:,None]
        image=bpy.data.images.new(mat.name+'_染色',128,128,alpha=False)
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        shader.inputs['Base Color'].links[0].from_node.image=image
        result[name]=mat
    for name,source_name in [('赤铜','镇脉_旧铜甲'),('鎏线','镇脉_鎏金边'),('革','镇脉_鞣革')]:
        mat=bpy.data.materials[source_name].copy()
        mat.name='祝融_'+name
        result[name]=mat
    mat=bpy.data.materials.new('祝融_丹髓')
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(.25,.018,.005,1)
    shader.inputs['Roughness'].default_value=.26
    shader.inputs['Metallic'].default_value=.16
    shader.inputs['Emission Color'].default_value=(.32,.035,.004,1)
    shader.inputs['Emission Strength'].default_value=.28
    result['丹髓']=mat
    return result


def reference(body,rig):
    graph=bpy.context.evaluated_depsgraph_get()
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[v.co[:] for v in mesh.vertices]
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    rows=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in mesh.vertices]
    data=bpy.data.meshes.new('祝融贴合参照')
    data.from_pydata(points,[],triangles)
    donor=bpy.data.objects.new('祝融贴合参照',data)
    project,tree=surface_projector(donor,rows,triangles)
    evaluated.to_mesh_clear()
    return donor,project,tree,points,rows


def thin_shell(obj,thickness,material=None):
    solid=obj.modifiers.new('实体薄壁','SOLIDIFY')
    solid.thickness=thickness
    solid.offset=-1
    if material:
        obj.data.materials.append(material)
        solid.material_offset=1
        solid.material_offset_rim=1
    bevel=obj.modifiers.new('圆钝收口','BEVEL')
    bevel.width=thickness*.22
    bevel.segments=2
    bevel.angle_limit=.65


def flame_leaf(surface,base,height,width,depth,weights,lean=0):
    rings=[]
    for j in range(21):
        t=j/20
        taper=math.sin(math.pi*(.035+.965*t))**.8
        center=Vector(base)+Vector((lean*t*t+width*.32*math.sin(t*math.tau),0,height*t))
        rings.append((center,Vector((width*taper+.00012,0,0)),Vector((0,depth*(.5+.5*taper),0))))
    surface.loft(rings,lambda j,a:weights,10)


def costume(c,rig,mats,project,skin,points,rows):
    under=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_'))
    under.data.materials.clear()
    under.data.materials.append(mats['炭布'])
    for modifier in list(under.modifiers):
        if modifier.type=='MASK':
            under.modifiers.remove(modifier)
    bm=bmesh.new()
    bm.from_mesh(under.data)
    bmesh.ops.subdivide_edges(bm,edges=[e for e in bm.edges if any(.84<v.co.z<1.10 for v in e.verts)],cuts=2,use_grid_fill=True)
    bm.to_mesh(under.data)
    bm.free()
    for vertex in under.data.vertices:
        if not .84<vertex.co.z<1.12:
            continue
        p,n,_,_=skin.find_nearest(vertex.co)
        vertex.co=p+n*.006
        # 后裆跨过臀沟，保留已在旅衣中验证的坐围余量。
        vertex.co.y+=.024*math.exp(-(vertex.co.x/.036)**2-((vertex.co.z-.921)/.047)**2)*min(1,max(0,(vertex.co.y-.025)/.04))
    under.data.update()
    under.vertex_groups.clear()
    bind_surface(under,project)
    for vertex in under.data.vertices:
        if not .97<vertex.co.z<1.08:
            continue
        hold=min(1,(vertex.co.z-.97)/.03)
        hold=hold*hold*(3-2*hold)
        weights={name:weight*(1-hold) for name,weight in project(vertex.co).items()}
        weights['root']=weights.get('root',0)+hold
        for index in [g.group for g in vertex.groups]:
            under.vertex_groups[index].remove([vertex.index])
        for name,weight in normalized(weights).items():
            if weight>0:
                (under.vertex_groups.get(name) or under.vertex_groups.new(name=name)).add([vertex.index],weight,'REPLACE')
    visible=under.vertex_groups.new(name='火祭长裤显示')
    for vertex in under.data.vertices:
        visible.add([vertex.index],1 if vertex.co.z<1.045 and abs(vertex.co.x)<.32 else 0,'REPLACE')
    mask=under.modifiers.new('仅保留长裤','MASK')
    mask.vertex_group=visible.name
    mask.use_smooth=True
    mask.threshold=.5
    for obj in c.objects:
        if not obj.name.startswith('守脉袍_云履'):
            continue
        for index,mat in enumerate(obj.data.materials):
            obj.data.materials[index]=mats['赤铜'] if mat.name in ['gold','镇脉_鎏金边'] else mats['炭布']

    def sash_point(t,u,back):
        target=Vector((.120-.230*t,.4 if back else -.4,1.485-.460*t))+Vector((.88,0,-.476))*u*.037
        hit,n,_,_=skin.ray_cast(target,Vector((0,-1 if back else 1,0)),.8)
        pleat=.00065*math.sin(22*t+u*.7)*math.sin(math.pi*(u+1)/2)**2
        ease=(.007*math.exp(-((t-.10)/.10)**2)+.006*math.exp(-((t-.075)/.10)**2)) if not back else 0
        return hit+n*(.0065+pleat+ease),n,project(hit)
    for back in [False,True]:
        name='火祭衣_'+('背斜帛' if back else '前斜帛')
        obj=lined_panel(name,c,rig,mats['朱绢'],lambda t,u:sash_point(t,u,back),49,11,.0012)
        obj.name=name
        obj.data.name=name
        fit_weave_pitch(obj,(64,64),(.38,.42))
        seams=Surface()
        for u in [-.96,.96]:
            samples=[sash_point(j/48,u,back) for j in range(49)]
            stroke(seams,[p+n*.0014 for p,n,w in samples],.00028,lambda j:samples[j][2],5)
        seams.build(name+'_缉边',c,mats['麻缝'],rig)

    def bridge(t,u):
        front,back=sash_point(0,u,False),sash_point(0,u,True)
        if t==0:
            return front
        if t==1:
            return back
        a,b=front[0]+Vector((0,0,.055)),back[0]+Vector((0,0,.055))
        p=front[0]*(1-t)**3+a*3*(1-t)**2*t+b*3*(1-t)*t*t+back[0]*t**3
        center=(front[0]+back[0])/2
        hit,n,_,_=skin.ray_cast(center,(p-center).normalized(),.30)
        blend=min(1,t/.18,(1-t)/.18)
        blend=blend*blend*(3-2*blend)
        weights={name:weight*(1-blend) for name,weight in project(hit).items()}
        weights['clavicle.L']=weights.get('clavicle.L',0)+blend
        return hit+n*(.012+.003*math.sin(math.pi*t)),n,normalized(weights)
    obj=lined_panel('火祭衣_过肩帛',c,rig,mats['朱绢'],bridge,17,11,.0012)
    obj.name='火祭衣_过肩帛'
    obj.data.name=obj.name
    fit_weave_pitch(obj,(64,64),(.38,.42))
    seam=Surface()
    for u in [-.96,.96]:
        samples=[bridge(j/16,u) for j in range(17)]
        stroke(seam,[p+n*.0014 for p,n,w in samples],.00028,lambda j:samples[j][2],5)
    seam.build('火祭衣_过肩帛_缉边',c,mats['麻缝'],rig)

    belt=Surface()
    n=128
    for j in range(7):
        z=1.008+.058*j/6
        for i in range(n):
            a=math.tau*i/n
            radial=Vector((math.cos(a),math.sin(a),0))
            p,normal,_,_=skin.ray_cast(Vector((0,0,z)),radial,.40)
            belt.vertex(p+normal*(.016+.0013*math.sin(j*math.pi/6)),project(p),(i/n*6,j/6))
    belt.faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(6) for i in range(n)]
    thin_shell(belt.build('火祭衣_束腰',c,mats['革'],rig),.003)
    p,_,_,_=skin.ray_cast(Vector((0,0,1.008)),Vector((0,-1,0)),.4)
    buckle=Surface()
    flame_leaf(buckle,p+Vector((0,-.019,0)),.050,.018,.003,{'root':1},.003)
    buckle.build('火祭饰_焰形带扣',c,mats['赤铜'],rig)

    leg_points=[Vector(p) for p,w in zip(points,rows) if sum(v for name,v in w.items() if name.startswith(('root','pelvis','upperleg','lowerleg')))>.3]
    radii=[]
    for j in range(29):
        t=j/28
        z=1.026-.66*t
        section=[Vector((p.x,p.y)) for p in leg_points if abs(p.z-z)<.027]
        hull=[section[i] for i in convex_hull_2d(section)]
        values=[]
        for k in range(129):
            a=math.tau*k/128
            direction=Vector((math.cos(a)*.8,math.sin(a)*.8))
            hits=[hit for i,p in enumerate(hull) if (hit:=intersect_line_line_2d(Vector((0,0)),direction,p,hull[(i+1)%len(hull)])) is not None]
            fit=max(hit.length for hit in hits)+.020
            flow=1/math.sqrt((math.cos(a)/(.17+.09*t))**2+(math.sin(a)/(.145+.07*t))**2)
            p,_,_,_=skin.ray_cast(Vector((0,0,z if t<.12 else 1.026)),Vector((math.cos(a),math.sin(a),0)),.4)
            blend=min(1,t/.12)
            blend=blend*blend*(3-2*blend)
            values.append((math.hypot(p.x,p.y)+.011)*(1-blend)+max(fit,flow)*blend)
        radii.append(values)
    for start,end,side,label in [(-math.pi/2+.07,-.07,'L','front'),(.07,math.pi/2-.07,'L','back'),(math.pi/2+.07,math.pi-.07,'R','back'),(math.pi+.07,math.pi*1.5-.07,'R','front')]:
        panel=Surface()
        def sample(t,a):
            k=min(127,int(a%math.tau/math.tau*128))
            j=min(27,int(t*28))
            u=a%math.tau/math.tau*128-k
            v=t*28-j
            radius=(radii[j][k]*(1-u)+radii[j][k+1]*u)*(1-v)+(radii[j+1][k]*(1-u)+radii[j+1][k+1]*u)*v
            radius+=.0038*math.sin(a*18+t)*math.sin(math.pi*t*.8)
            p=Vector((radius*math.cos(a),radius*math.sin(a),1.026-.66*t+.020*math.cos(a*4)*t**5))
            row=project(p)
            waist=max(0,1-t/.16)
            waist=waist*waist*(3-2*waist)
            upper=sum(w for key,w in row.items() if key.startswith('upperleg'))*(1-waist)
            lower=sum(w for key,w in row.items() if key.startswith(('lowerleg','foot','toe')))*(1-waist)
            return p,{'root':1-upper-lower,f'cloth_{label}0.{side}':upper,f'cloth_{label}1.{side}':lower}
        for j in range(29):
            for i in range(33):
                t,a=j/28,start+(end-start)*i/32
                p,w=sample(t,a)
                panel.vertex(p,w,(i/32,t))
        panel.faces=[(j*33+i,(j+1)*33+i,(j+1)*33+i+1,j*33+i+1) for j in range(28) for i in range(32)]
        obj=panel.build('火祭衣_裙片_'+label+'.'+side,c,mats['朱绢'] if label=='front' else mats['炭布'],rig)
        thin_shell(obj,.0018,mats['炭布'])
        obj['袍骨']='cloth_'+label+'0.'+side
        fit_weave_pitch(obj,(64,64),(.38,.42))
        trim=Surface()
        for a in [start,end]:
            values=[sample(j/28,a) for j in range(29)]
            stroke(trim,[p+Vector((p.x,p.y,0)).normalized()*.001 for p,w in values],.00075,lambda j:values[j][1],6)
        values=[sample(1,start+(end-start)*j/40) for j in range(41)]
        stroke(trim,[p+Vector((p.x,p.y,0)).normalized()*.001 for p,w in values],.00075,lambda j:values[j][1],6)
        trim.build('火祭衣_裙边_'+label+'.'+side,c,mats['鎏线'],rig)
        embroidery=Surface()
        for k in range(7):
            center=start+(end-start)*(k+.5)/7
            for sign in [-1,1]:
                coords=[]
                weights=[]
                for j in range(25):
                    t=j/24
                    a=center+sign*.045*math.sin(t*math.pi)*(.4+.6*t)+.018*math.sin(t*math.tau)
                    p,w=sample(.98-.16*t,a)
                    coords.append(p+Vector((p.x,p.y,0)).normalized()*.002)
                    weights.append(w)
                stroke(embroidery,coords,.00035,lambda j:weights[j],5)
        embroidery.build('火祭衣_焰绣_'+label+'.'+side,c,mats['鎏线'],rig)


def ornaments(c,rig,mats,project,skin):
    for side in ['L','R']:
        elbow=rig.data.bones['lowerarm01.'+side].head_local
        wrist=rig.data.bones['wrist.'+side].head_local
        axis=(wrist-elbow).normalized()
        u=axis.cross(Vector((0,1,0))).normalized()
        v=axis.cross(u).normalized()
        surface=Surface()
        samples=[]
        for j in range(13):
            t=.52+.34*j/12
            center=elbow.lerp(wrist,t)
            ring=[]
            for i in range(64):
                a=math.tau*i/64
                p,n,_,_=skin.ray_cast(center,u*math.cos(a)+v*math.sin(a),.15)
                point=p+n*(.005+.0008*math.sin(j*math.pi/12))
                ring.append(point)
                surface.vertex(point,{'lowerarm02.'+side:1},(i/64*3,j/12))
            samples.append(ring)
        surface.faces=[(j*64+i,j*64+(i+1)%64,(j+1)*64+(i+1)%64,(j+1)*64+i) for j in range(12) for i in range(64)]
        obj=surface.build('火祭饰_铜护臂.'+side,c,mats['赤铜'],rig)
        thin_shell(obj,.0022)
        veins=Surface()
        for k in range(8):
            points=[]
            for j in range(13):
                col=(k*8+round(2*math.sin(j*math.pi/12)))%64
                radial=(samples[j][col]-elbow.lerp(wrist,.52+.34*j/12)).normalized()
                points.append(samples[j][col]+radial*.0005)
            stroke(veins,points,.00045,lambda j:{'lowerarm02.'+side:1},6)
        veins.build('火祭饰_护臂焰铭.'+side,c,mats['鎏线'],rig)

    ring=Surface()
    center_y=rig.data.bones['head'].tail_local.y+.010
    for j in range(5):
        z=1.765+.025*j/4
        for i in range(128):
            a=math.tau*i/128
            p,n,_,_=skin.ray_cast(Vector((0,center_y,z)),Vector((math.cos(a),math.sin(a),0)),.25)
            ring.vertex(p+n*.006,{'head':1},(i/128*5,j/4))
    ring.faces=[(j*128+i,j*128+(i+1)%128,(j+1)*128+(i+1)%128,(j+1)*128+i) for j in range(4) for i in range(128)]
    thin_shell(ring.build('火祭饰_束发冠箍',c,mats['赤铜'],rig),.0024)
    leaves=Surface()
    veins=Surface()
    for k in range(7):
        x=(k-3)*.019
        z=1.785-.012*(x/.057)**2
        p,n,_,_=skin.ray_cast(Vector((x,-.4,z)),Vector((0,1,0)),.7)
        base=p+Vector((0,-.008,0))
        height=.080+.040*(1-abs(k-3)/3)
        width=.010+.003*(1-abs(k-3)/3)
        lean=(k-3)*.006
        flame_leaf(leaves,base,height,width,.0028,{'head':1},lean)
        stroke(veins,[base+Vector((lean*t*t+width*.32*math.sin(t*math.tau),-.0032,height*t)) for t in np.linspace(.03,.92,21)],.00045,lambda j:{'head':1},6)
    leaves.build('火祭饰_七焰祭冠',c,mats['赤铜'],rig)
    veins.build('火祭饰_冠焰鎏脉',c,mats['鎏线'],rig)
    studs=Surface()
    for i in range(13):
        a=math.pi+.18+(math.pi-.36)*i/12
        p,n,_,_=skin.ray_cast(Vector((0,center_y,1.776)),Vector((math.cos(a),math.sin(a),0)),.25)
        rings=[]
        for j in range(9):
            phi=.005+(math.pi-.010)*j/8
            rings.append((p+n*.0075+Vector((0,0,.0018*math.cos(phi))),Vector((.0018*math.sin(phi),0,0)),Vector((0,-.0018*math.sin(phi),0))))
        studs.loft(rings,lambda j,a:{'head':1},10)
    studs.build('火祭饰_冠箍鎏钉',c,mats['鎏线'],rig)
    p,n,_,_=skin.ray_cast(Vector((0,-.4,1.774)),Vector((0,1,0)),.7)
    seal=Surface()
    flame_leaf(seal,p+Vector((0,-.009,-.009)),.026,.007,.002,{'head':1},.001)
    seal.build('火祭饰_额心丹焰',c,mats['丹髓'],rig)

    beads=Surface()
    cord=Surface()
    centers=[]
    weights=[]
    for i in range(64):
        a=math.tau*i/64
        z=1.545-.105*max(0,-math.sin(a))**2
        p,n,_,_=skin.ray_cast(Vector((0,0,z)),Vector((math.cos(a),math.sin(a),0)),.3)
        centers.append(p+n*.010)
        weights.append(project(p))
        if i%4:
            continue
        rings=[]
        for j in range(9):
            phi=.005+(math.pi-.010)*j/8
            rings.append((p+n*.010+Vector((0,0,.0045*math.cos(phi))),Vector((.0045*math.sin(phi),0,0)),Vector((0,-.0045*math.sin(phi),0))))
        beads.loft(rings,lambda j,a:project(p),12)
    rings=[]
    for j,p in enumerate(centers):
        tangent=(centers[(j+1)%64]-centers[(j-1)%64]).normalized()
        u=tangent.cross(Vector((0,0,1))).normalized()*.0011
        rings.append((p,u,tangent.cross(u).normalized()*.0011))
    cord.loft(rings,lambda j,a:weights[j],6,cap=False)
    cord.faces.extend((63*6+i,63*6+(i+1)%6,(i+1)%6,i) for i in range(6))
    beads.build('火祭饰_丹髓项珠',c,mats['丹髓'],rig)
    obj=cord.build('火祭饰_项珠绳',c,mats['革'],rig)
    for polygon in obj.data.polygons[-6:]:
        for index in polygon.loop_indices:
            if obj.data.loops[index].vertex_index<6:
                obj.data.uv_layers.active.data[index].uv.y=64/63
