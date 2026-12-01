"""镇脉神将的分片重甲、兜鍪、地脉神环与独立镇关长戟。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import convex_hull_2d,interpolate_bezier,intersect_line_line_2d

from geometry import Surface,collection,ellipsoid,stroke,tube,vertical_profile


def make_materials():
    mats={}
    y,x=np.mgrid[0:512,0:512]/512
    for key,label,color,roughness,metal in [
        ('bronze','镇脉_旧铜甲',(.19,.105,.038),.43,.76),
        ('steel','镇脉_锻钢',(.30,.35,.35),.31,.88),
        ('gold','镇脉_鎏金边',(.53,.30,.085),.36,.75),
        ('lacquer','镇脉_玄漆',(.024,.031,.032),.45,.32),
        ('leather','镇脉_鞣革',(.043,.022,.014),.74,0),
        ('earth','镇脉_黄玉',(.35,.20,.042),.28,.12),
        ('light','镇脉_地脉神光',(1,.39,.045),.35,.25)]:
        material=bpy.data.materials.new(label)
        material.use_nodes=True
        shader=material.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Metallic'].default_value=metal
        if key=='light':
            shader.inputs['Emission Color'].default_value=(*color,1)
            shader.inputs['Emission Strength'].default_value=1.4
        if key in ['bronze','steel','lacquer']:
            rng=np.random.default_rng(167+len(key))
            grain=rng.normal(0,.018,(512,512))
            hammered=np.sin(math.tau*(x*23+.14*np.sin(y*math.tau*11)))*np.sin(math.tau*y*19)
            height=.035*hammered+grain*.35
            fibers=.035*np.sin(math.tau*x*103)
            value=1+.075*hammered+grain+fibers
            dx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*.5
            dy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*.5
            vectors=np.stack([-dx*2,-dy*2,np.ones_like(x)],axis=2)
            vectors/=np.linalg.norm(vectors,axis=2)[:,:,None]
            for normal in [False,True]:
                pixels=np.ones((512,512,4),dtype=np.float32)
                pixels[:,:,:3]=vectors*.5+.5 if normal else np.clip(np.array(color)[None,None,:]**(1/2.2)*value[:,:,None],0,1)
                image=bpy.data.images.new(label+('_切线法线' if normal else '_底色'),512,512,alpha=False)
                image.colorspace_settings.name='Non-Color' if normal else 'sRGB'
                image.pixels.foreach_set(pixels.ravel())
                image.pack()
                texture=material.node_tree.nodes.new('ShaderNodeTexImage')
                texture.image=image
                if not normal:
                    material.node_tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])
                if normal:
                    node=material.node_tree.nodes.new('ShaderNodeNormalMap')
                    node.inputs['Strength'].default_value=.3
                    material.node_tree.links.new(texture.outputs['Color'],node.inputs['Color'])
                    material.node_tree.links.new(node.outputs['Normal'],shader.inputs['Normal'])
        mats[key]=material
    return mats


def plate(surface,name,c,rig,material,thickness=.004,smooth=True):
    obj=surface.build(name,c,material,rig,smooth=smooth)
    solid=obj.modifiers.new('向内甲片厚度','SOLIDIFY')
    solid.thickness=thickness
    solid.offset=-1
    bevel=obj.modifiers.new('甲缘风化圆角','BEVEL')
    bevel.width=thickness*.22
    bevel.segments=3
    bevel.angle_limit=.5
    normal=obj.modifiers.new('甲片面积法线','WEIGHTED_NORMAL')
    normal.mode='FACE_AREA'
    normal.keep_sharp=True
    obj['部位']='重甲'
    obj['甲片厚度米']=thickness
    return obj


def outline(name,points,plane,depth,c,rig,material,bone=None,thickness=.008):
    area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]+points[:1]))
    points=points if area>0 else list(reversed(points))
    surface=Surface()
    for a,b in points:
        surface.vertex((a,depth,b) if plane=='XZ' else (depth,a,b),{bone:1} if bone else {},(a/.16,b/.16))
    surface.faces=[tuple(range(len(points)))]
    return plate(surface,name,c,rig,material,thickness,False)


def studs(surface,center,radius,row):
    center=Vector(center)
    surface.loft([(center-Vector((0,0,radius*math.cos(math.pi*j/6))),
                   (radius*max(.04,math.sin(math.pi*j/6)),0,0),
                   (0,radius*max(.04,math.sin(math.pi*j/6)),0)) for j in range(7)],lambda j,a:row,10)


def section_radius(hull,direction,rx,ry,padding):
    hits=[hit for i in range(len(hull)) if (hit:=intersect_line_line_2d(Vector((0,0)),direction*.8,hull[i],hull[(i+1)%len(hull)])) is not None]
    return max(max(hit.length for hit in hits)+padding,1/math.sqrt((direction.x/rx)**2+(direction.y/ry)**2))


def build_armor(c,rig,mats,skin):
    graph=bpy.context.evaluated_depsgraph_get()
    coat=next(o for o in c.objects if o.name.startswith('守脉袍_交领上衣'))
    evaluated=coat.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    coat_tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    vertices=[v.co.copy() for v in mesh.vertices]
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    evaluated.to_mesh_clear()
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    mask=next(m for m in body.modifiers if m.type=='MASK')
    mask.show_viewport=False
    bpy.context.view_layer.update()
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    base=len(vertices)
    vertices.extend(v.co.copy() for v in mesh.vertices)
    triangles.extend(tuple(base+i for i in t.vertices) for t in mesh.loop_triangles)
    envelope=BVHTree.FromPolygons(vertices,triangles,all_triangles=True)
    evaluated.to_mesh_clear()
    mask.show_viewport=True
    bpy.context.view_layer.update()
    for side,sign in [('L',1),('R',-1)]:
        shoulder=rig.data.bones['upperarm01.'+side].head_local
        elbow=rig.data.bones['lowerarm01.'+side].head_local
        axis=(elbow-shoulder).normalized()
        up=Vector((sign*.7,0,.7))
        up=(up-axis*up.dot(axis)).normalized()
        front=axis.cross(up).normalized()
        for layer in range(3):
            surface=Surface()
            trim=Surface()
            bolts=Surface()
            for j in range(7):
                d=.015+layer*.045+j/6*.085
                for k in range(33):
                    a=-1.3+k/32*2.6
                    ripple=.002*math.sin(k/32*math.pi)*math.sin(j/6*math.pi)
                    direction=up*math.cos(a)+front*math.sin(a)
                    origin=shoulder+axis*d
                    p,_,_,_=envelope.ray_cast(origin+direction*.4,-direction,.4)
                    p+=direction*(.016+layer*.002+ripple+.015*math.exp(-(d/.065)**2))
                    surface.vertex(p,{'upperarm01.'+side:1},(k/32*2,j/6))
            surface.faces=[(j*33+k,j*33+k+1,(j+1)*33+k+1,(j+1)*33+k) for j in range(6) for k in range(32)]
            if layer==0:
                dome=Surface()
                pole=shoulder-axis*.015
                delta=up*.08
                dome.vertex(pole+delta,{'upperarm01.'+side:1},(1,-.5))
                for j in range(1,5):
                    phi=j/5*math.pi/2
                    for k in range(33):
                        p=shoulder+axis*(.015-.03*math.cos(phi))+(Vector(surface.vertices[k])-shoulder-axis*.015)*math.sin(phi)+delta*(1-math.sin(phi))
                        dome.vertex(p,{'upperarm01.'+side:1},(k/32*2,(j/5-1)*.5))
                base=len(dome.vertices)
                dome.faces=[(0,1+k+1,1+k) for k in range(32)]
                dome.faces.extend((1+j*33+k,1+j*33+k+1,1+(j+1)*33+k+1,1+(j+1)*33+k) for j in range(4) for k in range(32))
                dome.vertices.extend(surface.vertices)
                dome.weights.extend(surface.weights)
                dome.uvs.extend(surface.uvs)
                dome.faces.extend(tuple(i+base for i in face) for face in surface.faces)
                surface=dome
            obj=plate(surface,'神将甲_叠片肩甲_'+side+'_'+str(layer),c,rig,mats['bronze'])
            obj['绑定关节']='upperarm01.'+side
            edge=[Vector(surface.vertices[-33+k])+(up*math.cos(-1.3+k/32*2.6)+front*math.sin(-1.3+k/32*2.6))*.0015 for k in range(33)]
            stroke(trim,edge,.0018,lambda j:{'upperarm01.'+side:1},8)
            for k in [3,10,16,22,29]:
                studs(bolts,edge[k],.003,{'upperarm01.'+side:1})
            trim.build('神将甲_肩缘包金_'+side+'_'+str(layer),c,mats['gold'],rig)
            bolts.build('神将甲_肩缘铆钉_'+side+'_'+str(layer),c,mats['gold'],rig)
    chest=Surface()
    for j in range(19):
        t=j/18
        for k in range(65):
            a=-math.pi/2+(k/64*2-1)*math.pi*.36*(1-.16*t*t)
            z=1.20+(1.455-.125*abs(math.cos(a))**2-1.20)*t
            direction=Vector((math.cos(a),math.sin(a),0))
            cloth,_,_,_=coat_tree.ray_cast(Vector((0,0,z)),direction,.6)
            flesh,_,_,_=skin.ray_cast(Vector((0,0,z)),direction,.6)
            p=max([cloth,flesh],key=lambda hit:hit.xy.length)
            chest.vertex(p+direction*(.025+.008*math.exp(-((t-.7)/.24)**2)*math.sin(a*2)**2),{'spine01':1},(k/64*3,t*2))
    chest.faces=[(j*65+k,j*65+k+1,(j+1)*65+k+1,(j+1)*65+k) for j in range(18) for k in range(64)]
    breast=plate(chest,'神将甲_弧面胸甲',c,rig,mats['lacquer'],.006)
    edging=Surface()
    fasteners=Surface()
    for indices in [list(range(65)),list(range(18*65,19*65)),[j*65 for j in range(19)],[j*65+64 for j in range(19)]]:
        points=[]
        for index in indices:
            p=Vector(chest.vertices[index])
            points.append(p+Vector((p.x,p.y,0)).normalized()*.0015)
        stroke(edging,points,.0014,lambda j:{'spine01':1},8)
    for j in [3,8,13]:
        for k in [3,61]:
            p=Vector(chest.vertices[j*65+k])
            studs(fasteners,p+Vector((p.x,p.y,0)).normalized()*.0025,.0026,{'spine01':1})
    edging.build('神将甲_胸甲包金缉缘',c,mats['gold'],rig)
    fasteners.build('神将甲_胸甲铆钉',c,mats['gold'],rig)
    back=Surface()
    for j in range(15):
        t=j/14
        for k in range(49):
            a=math.pi*.14+k/48*math.pi*.72
            z=1.20+(1.455-.05*abs(math.cos(a))**3-1.20)*t
            direction=Vector((math.cos(a),math.sin(a),0))
            cloth,_,_,_=coat_tree.ray_cast(Vector((0,0,z)),direction,.6)
            flesh,_,_,_=skin.ray_cast(Vector((0,0,z)),direction,.6)
            p=max([cloth,flesh],key=lambda hit:hit.xy.length)
            back.vertex(p+direction*.025,{'spine01':1},(k/48*3,t*2))
    back.faces=[(j*49+k,j*49+k+1,(j+1)*49+k+1,(j+1)*49+k) for j in range(14) for k in range(48)]
    plate(back,'神将甲_后背护板',c,rig,mats['bronze'],.005)
    for level in range(4):
        band=Surface()
        for j in range(5):
            z=1.055+level*.043+j/4*.05
            for k in range(65):
                a=-math.pi/2-math.pi*.43+k/64*math.pi*.86
                direction=Vector((math.cos(a),math.sin(a),0))
                p,_,_,_=coat_tree.ray_cast(Vector((0,0,z)),direction,.6)
                band.vertex(p+direction*(.022-level*.001),{'spine02' if level>1 else 'root':1},(k/64*3,j/4))
        band.faces=[(j*65+k,j*65+k+1,(j+1)*65+k+1,(j+1)*65+k) for j in range(4) for k in range(64)]
        plate(band,'神将甲_腹部札片_'+str(level),c,rig,mats['bronze'],.004)
    graph=bpy.context.evaluated_depsgraph_get()
    evaluated=breast.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    evaluated.to_mesh_clear()
    emblems=Surface()
    paths=[[(-.075,1.33),(-.042,1.40),(-.020,1.365),(0,1.442),(.020,1.365),(.042,1.40),(.075,1.33)],
           [(-.075,1.32),(.075,1.32)],[(0,1.31),(0,1.43)]]
    for path in paths:
        points=[]
        for segment,(a,b) in enumerate(zip(path,path[1:])):
            for j in range(9):
                if segment and j==0:
                    continue
                p,n,_,_=tree.ray_cast(Vector((a[0]+(b[0]-a[0])*j/8,-.5,a[1]+(b[1]-a[1])*j/8)),Vector((0,1,0)),1)
                points.append(p+n*.003)
        stroke(emblems,points,.002,lambda j:{'spine01':1},8)
    emblems.build('神将甲_三山镇脉纹',c,mats['gold'],rig)
    seal=Surface()
    points=[]
    for j in range(65):
        a=math.tau*j/64
        p,n,_,_=tree.ray_cast(Vector((.083*math.cos(a),-.5,1.374+.075*math.sin(a))),Vector((0,1,0)),1)
        points.append(p+n*.0021)
    stroke(seal,points,.0012,lambda j:{'spine01':1},8)
    seal.build('神将甲_镇脉圆印',c,mats['gold'],rig)
    scrolls=Surface()
    for sign in [-1,1]:
        for level in range(2):
            points=[]
            for j in range(65):
                t=j/64
                angle=t*math.pi*2.3
                radius=.014*(1-t)+.002
                x=sign*(.098+radius*math.sin(angle))
                z=1.253+level*.047+radius*math.cos(angle)
                p,n,_,_=tree.ray_cast(Vector((x,-.5,z)),Vector((0,1,0)),1)
                points.append(p+n*.0014)
            stroke(scrolls,points,.00085,lambda j:{'spine01':1},6)
    scrolls.build('神将甲_胸甲如意云錾纹',c,mats['gold'],rig)
    belt=Surface()
    for j in range(5):
        for k in range(64):
            a=math.tau*k/64
            belt.vertex((.202*math.cos(a),.162*math.sin(a),1.005+j/4*.054),{'root':1},(k/64*3,j/4))
    belt.faces=[(j*64+k,j*64+(k+1)%64,(j+1)*64+(k+1)%64,(j+1)*64+k) for j in range(4) for k in range(64)]
    plate(belt,'神将甲_鞶带',c,rig,mats['leather'],.005)
    outline('神将甲_镇关腰牌',[(-.042,1.055),(.042,1.055),(.052,1.025),(.025,.975),(-.025,.975),(-.052,1.025)],'XZ',-.169,c,rig,mats['gold'],'root',.007)
    ellipsoid('神将甲_腰牌黄玉',(0,-.181,1.022),(.022,.008,.028),mats['earth'],c,rig,'root',32,16)
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    leg_points=[v.co for v in body.data.vertices if .55<v.co.z<1.07 and sum(g.weight for g in v.groups if body.vertex_groups[g.group].name.startswith(('root','pelvis','upperleg','lowerleg')))>.3]
    sections={}
    for row in range(4):
        for j in range(7):
            z=1.018-row*.086-j/6*.105
            section=[Vector((p.x,p.y)) for p in leg_points if abs(p.z-z)<.027]
            sections[row,j]=[section[i] for i in convex_hull_2d(section)]
    hinges=[]
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    skirt_detail=Surface()
    for side,sign in [('L',1),('R',-1)]:
        for region,angles in [('front',(-1.49,-.10)),('back',(.10,1.49))]:
            for column in range(5):
                a=angles[0]+(angles[1]-angles[0])*(column+.5)/5-.007
                direction=Vector((sign*math.cos(a),math.sin(a)))
                radius=section_radius(sections[0,0],direction,.1985,.1575,.0355)
                name=f'armor_waist_{region}_{side}_{column}'
                bone=rig.data.edit_bones.new(name)
                bone.head=(direction.x*radius,direction.y*radius,1.018)
                bone.tail=bone.head-Vector((0,0,.14))
                bone.parent=rig.data.edit_bones['root']
                bone.align_roll(Vector((-direction.x,-direction.y,0)))
                hinges.append((name,region,side,-direction.y))
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    for name,region,side,factor in hinges:
        follow=rig.pose.bones[name].constraints.new('COPY_ROTATION')
        follow.name='随腿部向外开启的腰甲铰链'
        follow.target=rig
        follow.subtarget=f'cloth_{region}0.{side}'
        follow.target_space='LOCAL'
        follow.owner_space='LOCAL'
        follow.use_y=False
        follow.use_z=False
        follow.invert_x=factor<0
        follow.influence=abs(factor)
        limit=rig.pose.bones[name].constraints.new('LIMIT_ROTATION')
        limit.name='腰甲仅向体外开启'
        limit.owner_space='LOCAL'
        limit.use_limit_x=True
        limit.use_limit_y=True
        limit.use_limit_z=True
        limit.min_x=-1.1
        limit.max_x=0
    for side,sign in [('L',1),('R',-1)]:
        for region,angles in [('front',(-1.49,-.10)),('back',(.10,1.49))]:
            for row in range(4):
                for column in range(5):
                    surface=Surface()
                    a0=angles[0]+(angles[1]-angles[0])*column/5
                    a1=angles[0]+(angles[1]-angles[0])*(column+1)/5-.014
                    weights={f'armor_waist_{region}_{side}_{column}':1} if row==0 else {f'cloth_{region}0.{side}':1}
                    for j in range(7):
                        t=j/6
                        z=1.018-row*.086-t*.105
                        rx=.185+(1.018-z)*.14+(3-row)*.0045
                        ry=.144+(1.018-z)*.08+(3-row)*.0045
                        for k in range(7):
                            a=a0+(a1-a0)*k/6
                            direction=Vector((sign*math.cos(a),math.sin(a)))
                            hull=sections[row,j]
                            radius=section_radius(hull,direction,rx,ry,.022+(3-row)*.0045)
                            x=direction.x*radius
                            y=direction.y*radius
                            surface.vertex((x,y,z-.013*math.sin(k/6*math.pi)**1.8*t),weights,(k/6,j/6))
                    surface.faces=[(j*7+k,(j+1)*7+k,(j+1)*7+k+1,j*7+k+1) if sign==1 else (j*7+k,j*7+k+1,(j+1)*7+k+1,(j+1)*7+k) for j in range(6) for k in range(6)]
                    obj=plate(surface,f'神将甲_鱼鳞裙甲_{region}_{side}_{row}_{column}',c,rig,mats['bronze'],.003)
                    obj['札片行列']=[row,column]
                    obj['绑定关节']=next(iter(weights))
                    for indices in [[j*7 for j in range(1,7)],[j*7+6 for j in range(1,7)],list(range(42,49))]:
                        points=[]
                        for index in indices:
                            p=Vector(surface.vertices[index])
                            points.append(p+Vector((p.x,p.y,0)).normalized()*.0009)
                        stroke(skirt_detail,points,.00065,lambda j:weights,6)
                    rivets=Surface()
                    for k in [1,5]:
                        p=Vector(surface.vertices[k+7])
                        n=Vector((p.x/.185**2,p.y/.144**2,0)).normalized()
                        studs(rivets,p+n*.002,.0024,weights)
                    rivets.build(f'神将甲_裙甲铆钉_{region}_{side}_{row}_{column}',c,mats['gold'],rig)
        shin=Surface()
        cx=rig.data.bones['lowerleg01.'+side].head_local.x
        for j in range(13):
            t=j/12
            for k in range(25):
                a=-math.pi/2-.95+k/24*1.9
                shin.vertex((cx+(.063+.015*t)*math.cos(a),-.007+(.068+.006*t)*math.sin(a)-.006*math.sin(k/24*math.pi)**8*math.sin(t*math.pi),.19+t*.28),{'lowerleg01.'+side:1},(k/24,j/12*2))
        shin.faces=[(j*25+k,j*25+k+1,(j+1)*25+k+1,(j+1)*25+k) for j in range(12) for k in range(24)]
        plate(shin,'神将甲_胫甲_'+side,c,rig,mats['bronze'],.004)
        trim=Surface()
        for indices in [list(range(25)),list(range(300,325)),[j*25 for j in range(13)],[j*25+24 for j in range(13)]]:
            stroke(trim,[Vector(shin.vertices[i])+Vector((0,-.0014,0)) for i in indices],.0011,lambda j:{'lowerleg01.'+side:1},8)
        stroke(trim,[Vector(shin.vertices[j*25+12])+Vector((0,-.0014,0)) for j in range(13)],.0012,lambda j:{'lowerleg01.'+side:1},8)
        trim.build('神将甲_胫甲鎏金脊缘_'+side,c,mats['gold'],rig)
    skirt_detail.build('神将甲_裙甲压线包边',c,mats['gold'],rig)
    for obj in c.objects:
        if obj.type=='MESH' and obj.name.startswith('神将甲_'):
            obj['资源标识']='GOD_ZM'
            obj['部位']='重甲'


def build_helmet(c,rig,mats,skin):
    surface=Surface()
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    hull=bmesh.new()
    for vertex in body.data.vertices:
        if vertex.co.z>1.60:
            hull.verts.new(vertex.co)
    bmesh.ops.convex_hull(hull,input=list(hull.verts),use_existing_faces=False)
    hull.verts.index_update()
    envelope=BVHTree.FromPolygons([v.co for v in hull.verts],[tuple(v.index for v in face.verts) for face in hull.faces])
    hull.free()
    eye=rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)
    center=Vector((0,rig.data.bones['head'].tail_local.y,(max(v.co.z for v in body.data.vertices)+eye.z)/2-.015))
    pole,_,_,_=envelope.ray_cast(center+Vector((0,0,.5)),Vector((0,0,-1)),1)
    surface.vertex(pole+Vector((0,0,.082)),{'head':1},(.5,1))
    for j in range(1,25):
        for k in range(64):
            a=math.tau*k/64
            front=max(0,-math.sin(a))**4
            phi=(2.18-.73*front)*j/24
            direction=Vector((math.sin(phi)*math.cos(a),math.sin(phi)*math.sin(a),math.cos(phi)))
            p,_,_,_=envelope.ray_cast(center+direction*.5,-direction,1)
            surface.vertex(p+direction*.012+Vector((0,0,.070*max(0,direction.z)**2)),{'head':1},(k/64*2,1-j/24))
    surface.faces=[(0,1+k,1+(k+1)%64) for k in range(64)]
    surface.faces.extend((1+j*64+k,1+(j+1)*64+k,1+(j+1)*64+(k+1)%64,1+j*64+(k+1)%64) for j in range(23) for k in range(64))
    helmet=plate(surface,'神将盔_玄铜兜鍪',c,rig,mats['lacquer'],.005)
    trim=Surface()
    edge=[surface.vertices[1+23*64+k%64] for k in range(65)]
    stroke(trim,edge,.003,lambda j:{'head':1},10)
    trim.build('神将盔_盔沿包金',c,mats['gold'],rig)
    ribs=Surface()
    bolts=Surface()
    for k in [0,16,32,48]:
        points=[]
        for j in range(1,25):
            p=Vector(surface.vertices[1+(j-1)*64+k])
            points.append(p+(p-center).normalized()*.0013)
        stroke(ribs,points,.0016,lambda j:{'head':1},8)
    for k in range(0,64,4):
        p=Vector(surface.vertices[1+22*64+k])
        studs(bolts,p+(p-center).normalized()*.002,.0025,{'head':1})
    ribs.build('神将盔_四脊鎏金线',c,mats['gold'],rig)
    bolts.build('神将盔_盔沿铆接',c,mats['gold'],rig)
    bpy.context.view_layer.update()
    evaluated=helmet.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    shell=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    evaluated.to_mesh_clear()
    for side,sign in [('L',1),('R',-1)]:
        root,_,_,_=shell.ray_cast(Vector((sign*.4,.025,1.765)),Vector((-sign,0,0)),.8)
        points=[(root.x-sign*.006,1.765),(sign*.105,1.84),(sign*.13,1.935),(sign*.155,1.955),(sign*.18,1.93),(sign*.151,1.86),(sign*.126,1.76)]
        outline('神将盔_护翎_'+side,points,'XZ',.025,c,rig,mats['bronze'],'head',.012)
        filigree=Surface()
        stroke(filigree,[(x,.023,z) for x,z in points+[points[0]]],.0011,lambda j:{'head':1},8)
        for level in range(4):
            z=1.81+level*.025
            x=sign*(.118+level*.006)
            stroke(filigree,[(x-sign*.007,.022,z-.009),(x,.022,z),(x+sign*.008,.022,z+.003)],.0009,lambda j:{'head':1},6)
        filigree.build('神将盔_护翎脉纹_'+side,c,mats['gold'],rig)
        guard=Surface()
        for j in range(13):
            t=j/12
            for k in range(13):
                a=(-.25+k/12*1.0)*sign
                y=-.014+.07*math.sin(a)
                z=1.75-.15*t+.012*math.cos(a)
                p,_,_,_=skin.find_nearest(Vector((sign*.108,y,z)))
                guard.vertex((sign*max(.108+.01*math.sin(t*math.pi),abs(p.x)+.012),y,z),{'head':1},(k/12,j/12))
        guard.faces=[(j*13+k,(j+1)*13+k,(j+1)*13+k+1,j*13+k+1) for j in range(12) for k in range(12)]
        plate(guard,'神将盔_护颊_'+side,c,rig,mats['bronze'],.004)
    outline('神将盔_山形盔脊',[(.11,1.86),(.09,1.98),(.025,2.04),(-.035,2.02),(-.10,1.94),(-.11,1.84)],'YZ',.006,c,rig,mats['gold'],'head',.012)
    clouds=Surface()
    for sign in [-1,1]:
        points=[]
        for j in range(65):
            t=j/64
            a=t*math.pi*2.2
            radius=.011*(1-t)+.002
            x=sign*(.027+radius*math.sin(a))
            z=1.823+radius*math.cos(a)
            p,n,_,_=shell.ray_cast(Vector((x,-.5,z)),Vector((0,1,0)),1)
            points.append(p+n*.0014)
        stroke(clouds,points,.00075,lambda j:{'head':1},6)
    clouds.build('神将盔_额甲卷云纹',c,mats['gold'],rig)
    plume=Surface()
    for strand in range(72):
        a=strand*2.399963
        spread=.015*math.sqrt((strand+1)/72)
        points=[]
        for j in range(25):
            t=j/24
            points.append(Vector((spread*math.cos(a)*(.3+.7*t),.055+.18*t,1.975+.16*math.sin(t*math.pi*.85)))+Vector((.006*math.sin(a+t*3),0,spread*math.sin(a)*t)))
        rings=[]
        for j,p in enumerate(points):
            tangent=(points[min(24,j+1)]-points[max(0,j-1)]).normalized()
            radius=.0005+.0008*(1-j/24)
            u=tangent.cross(Vector((1,0,0))).normalized()*radius
            rings.append((p,u,tangent.cross(u).normalized()*radius))
        plume.loft(rings,lambda j,a:{'head':1},8)
    plume.build('神将盔_赤缨纤穗',c,mats['plume'],rig)
    for obj in c.objects:
        if obj.type=='MESH' and obj.name.startswith('神将盔_'):
            obj['资源标识']='GOD_ZM'
            obj['部位']='兜鍪'


def build_halberd(parent,mats):
    c=collection('WPN_JI_ZM01',parent)
    c['名称']='镇关长戟'
    c['原点']='握区前方八厘米，戟尖朝正 Z，月牙刃沿 X'
    c['类型']='独立长戟'
    vertical_profile('镇关戟_玄漆戟杆',[(z,r,r,0,0) for z,r in [(-.62,.011),(-.17,.011),(-.15,.009),(-.025,.010),(-.01,.011),(1.36,.011)]],mats['lacquer'],c,segments=32)
    vertical_profile('镇关戟_握区柄芯',[(-.15,.009,.009,0,0),(-.025,.010,.010,0,0)],mats['leather'],c,segments=32)
    wrap=Surface()
    for sign in [-1,1]:
        points=[(.0102*math.cos(sign*j/160*math.tau*9),.0102*math.sin(sign*j/160*math.tau*9),-.143+j/160*.115) for j in range(161)]
        stroke(wrap,points,.00065,lambda j:{},6)
    wrap.build('镇关戟_握区交叉缠革',c,mats['leather'])
    for z in [-.59,-.16,.01,.64,1.10,1.31]:
        vertical_profile('镇关戟_铜箍',[(z,.014,.014,0,0),(z+.025,.014,.014,0,0)],mats['gold'],c,segments=32)
    blade=Surface()
    for z,width in [(1.30,.025),(1.42,.046),(1.70,.035),(1.87,.019),(1.985,.0005)]:
        for k,(x,y) in enumerate([(-width,0),(0,-min(.007,width*.28)),(width,0),(0,min(.007,width*.28))]):
            blade.vertex((x,y,z),{},(k/4,(z-1.3)/.685))
    blade.faces=[(j*4+k,j*4+(k+1)%4,(j+1)*4+(k+1)%4,(j+1)*4+k) for j in range(4) for k in range(4)]
    blade.faces.extend([(3,2,1,0),(16,17,18,19)])
    blade.build('镇关戟_菱脊主刃',c,mats['steel'],smooth=False)
    for sign in [-1,1]:
        paths=[[(.025,1.35),(.13,1.39),(.27,1.48),(.20,1.76)],
               [(.20,1.76),(.172,1.744),(.15,1.712),(.145,1.69)],
               [(.145,1.69),(.18,1.54),(.12,1.51),(.025,1.48)]]
        points=[(sign*p.x,p.y) for path in paths for p in interpolate_bezier(*(Vector(p) for p in path),25)[:-1]]
        points.append((sign*.025,1.48))
        outline('镇关戟_月牙刃',points,'XZ',-.007,c,None,mats['steel'],thickness=.014)
        points=[(sign*x,0,z) for x,z in [(.025,1.35),(.09,1.40),(.15,1.48),(.18,1.57)]]
        tube('镇关戟_连枝镂托',points,[.012,.012,.009,.005],mats['bronze'],c,segments=16)
    vertical_profile('镇关戟_铜鐏',[(-.69,.002,.002,0,0),(-.64,.018,.018,0,0),(-.61,.015,.015,0,0)],mats['bronze'],c,segments=24)
    mark=Surface()
    for sign in [-1,1]:
        points=[(sign*(.005+.002*math.sin(j/32*math.pi*3)),-.0075,1.34+j/32*.16) for j in range(33)]
        stroke(mark,points,.0007,lambda j:{},6)
    mark.build('镇关戟_地脉铭线',c,mats['gold'])
    for obj in c.objects:
        obj['部位']='武器'
        obj['资源标识']=c.name
    return c


def build_awakening(c,rig,mats):
    rings=Surface()
    center=Vector((0,.29,1.43))
    for radius,width in [(.47,.006),(.515,.004)]:
        for sector in range(8):
            points=[center+Vector((radius*math.cos(a),0,radius*math.sin(a))) for a in [sector*math.tau/8+.045+j/36*(math.tau/8-.09) for j in range(37)]]
            stroke(rings,points,width,lambda j:{'root':1},10)
    rings.build('神将觉醒_八方地脉环',c,mats['light'],rig)
    tablets=Surface()
    marks=Surface()
    for j in range(8):
        a=j*math.tau/8
        radial=Vector((math.cos(a),0,math.sin(a)))
        tangent=Vector((-math.sin(a),0,math.cos(a)))
        origin=center+radial*.55
        rows=[(origin+radial*d,tangent*w,Vector((0,-.006,0))) for d,w in [(-.045,.027),(.028,.027),(.054,.0008)]]
        tablets.loft(rows,lambda k,t:{'root':1},8)
        for line in range(3):
            points=[origin+radial*(line*.014-.018)+tangent*x+Vector((0,-.007,0)) for x in [-.012,.012]]
            stroke(marks,points,.0015,lambda k:{'root':1},6)
    tablets.build('神将觉醒_八方镇印',c,mats['gold'],rig)
    marks.build('神将觉醒_镇印神纹',c,mats['light'],rig)
    for obj in c.objects:
        obj['部位']='觉醒外观'
        obj['资源标识']='GOD_ZM_AWK'
