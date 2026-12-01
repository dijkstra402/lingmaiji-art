"""塑造行脚土地的颊囊、风霜肤纹、银鬓与分层长须。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

from geometry import Surface
from human_topology import surface_projector


def _fade(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)


def age_relief(x,z):
    h=np.zeros(np.broadcast_shapes(x.shape,z.shape),dtype=np.float32)
    for i,(level,span) in enumerate(((1.737,.048),(1.746,.054),(1.755,.045),(1.763,.032))):
        axis=level+.0023*(x/span)**2+.0009*np.sin(87*x+i*.7)+.00045*np.sin(218*x+i)
        d=(z-axis)/(.00065+i*.00007)
        h+=(.25-.023*i)*np.maximum(0,1-(x/span)**2)**2*(.36*np.exp(-((d-1.4)/1.4)**2)-np.exp(-d*d))
    for side in (-1,1):
        sx=side*x
        for j in range(4):
            t=np.clip((sx-.046)/(.025-.002*j),0,1)
            line=1.698+(j-1.5)*.00095+(j-1.6)*.005*t+.0014*t*t
            d=(z-line)/(.00056+.00032*t)
            h+=.18*np.sin(t*np.pi)**1.3*(.30*np.exp(-((d-1.5)/1.5)**2)-np.exp(-d*d))
        t=np.clip((sx-.013)/.046,0,1)
        for drop,strength in ((.0,.28),(.004,.15)):
            curve=1.687-(.0077+drop*.32)*np.sin(t*np.pi)+.0007*np.sin(2.4*t+side)-drop*(.58+.50*t)
            d=(z-curve)/(.0011+.0004*t)
            fade=np.sin(t*np.pi)**1.1 if drop==0 else _fade((t-.23)/.38)*np.sin(t*np.pi)**1.3
            h+=strength*fade*(.52*np.exp(-((d-1.5)/1.6)**2)-np.exp(-d*d))
        for start,length,root,spread in ((1.654,.053,.017,.025),(1.622,.032,.032,.011),(1.685,.029,.054,.012)):
            t=np.clip((start-z)/length,0,1)
            line=root+spread*(1-(1-t)**1.7)+side*.0007*np.sin(t*np.pi)
            d=(sx-line)/(.0012+.0008*t)
            h+=.48*np.sin(t*np.pi)**1.4*(.38*np.exp(-((d-1.6)/1.6)**2)-np.exp(-d*d))
    return h


def _sculpt(body):
    mesh=body.data
    base=np.array([v.co[:] for v in mesh.vertices])
    x,y,z=base.T
    ax=abs(x)
    def pad(cx,cz,rx,rz):
        return np.exp(-((ax-cx)/rx)**2-((z-cz)/rz)**2)
    orbit=np.maximum((abs(ax-.033)-.028)/.012,(abs(z-1.702)-.030)/.011)
    mouth=np.maximum((ax-.041)/.014,(abs(z-1.621)-.028)/.011)
    influence=_fade((-.087-y)/.035)*_fade(orbit)*_fade(mouth)*_fade((z-1.574)/.017)
    jowl=pad(.056,1.612,.018,.026)
    hollow=pad(.057,1.658,.017,.024)
    temple=pad(.079,1.719,.014,.025)
    shift=np.column_stack((np.sign(x)*(.0033*jowl-.0050*temple-.0014*hollow),
                           .0044*hollow-.0027*jowl+.0018*temple,
                           -.0056*jowl-.0028*hollow))*influence[:,None]
    front=_fade((-.087-y)/.034)*_fade((1.672-z)/.008)*_fade((z-1.574)/.017)
    buccal=pad(.047,1.646,.029,.027)
    low_cheek=pad(.052,1.610,.020,.021)
    line=np.clip((1.652-z)/.044,0,1)
    fold=np.sin(np.pi*line)**1.2*np.exp(-((ax-.019-.018*(1-(1-line)**1.7))/.0055)**2)
    shift[:,0]+=np.sign(x)*(-.0026*buccal+.0012*low_cheek)*front
    shift[:,1]+=(.0040*buccal+.0015*fold-.0015*low_cheek)*front
    shift[:,2]-=(.0028*buccal+.0024*low_cheek)*front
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
    # 中立和矫正笼形采用相同骨相改动，完整保留闭眼修形的差量。
    for key in mesh.shape_keys.key_blocks:
        points=np.array([v.co[:] for v in key.data])
        key.data.foreach_set('co',(points+shift).astype(np.float32).ravel())
    mesh.vertices.foreach_set('co',(base+shift).astype(np.float32).ravel())
    mesh.update()
    attr=mesh.color_attributes['面部艺术色']
    colors=np.empty((len(attr.data),4),dtype=np.float32)
    attr.data.foreach_get('color',colors.ravel())
    ids=np.empty(len(mesh.loops),dtype=np.int32)
    mesh.loops.foreach_get('vertex_index',ids)
    weather=_fade((-.09-y)/.041)*(pad(.047,1.670,.026,.019)+.63*pad(.014,1.748,.047,.023)+.4*pad(.012,1.655,.009,.018))
    colors[:,:3]*=1-weather[ids,None]*np.array([.018,.104,.162])
    front=_fade((-.098-y)/.031)
    t=np.clip((ax-.012)/.047,0,1)
    bag=front*np.sin(np.pi*t)**1.2*np.exp(-((z-1.686+.0075*np.sin(np.pi*t))/.0034)**2)
    t=np.clip((1.653-z)/.052,0,1)
    fold=front*np.sin(np.pi*t)**1.15*np.exp(-((ax-.017-.025*(1-(1-t)**1.7))/.0033)**2)
    colors[:,:3]*=1-(.47*bag+.68*fold)[ids,None]*np.array([.19,.27,.32])
    lips=front*(pad(.008,1.623,.026,.0043)+.73*pad(.009,1.614,.026,.0048))
    colors[:,:3]=colors[:,:3]*(1-.26*lips[ids,None])+np.array([.35,.225,.16])*.26*lips[ids,None]
    attr.data.foreach_set('color',colors.ravel())


def _bake_wrinkles(body):
    material=body.data.materials[0].copy()
    material.name='行脚_风霜肤色'
    body.data.materials[0]=material
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    shader=nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.63
    normal=shader.inputs['Normal'].links[0].from_node
    source=normal.inputs['Color'].links[0].from_node
    grid=(np.arange(640,dtype=np.float32)+.5)/640
    response=age_relief((grid[None,:]-.5)*.19,1.58+grid[:,None]*.20)
    rgba=np.ones((640,640,4),dtype=np.float32)
    rgba[:,:,:3]=response[:,:,None]
    height=bpy.data.images.new('行脚_岁纹烘焙高度',640,640,float_buffer=True)
    height.colorspace_settings.name='Non-Color'
    height.pixels.foreach_set(rgba.ravel())
    coordinates=body.data.attributes.new('行脚岁纹静止位置','FLOAT_VECTOR','POINT')
    coordinates.data.foreach_set('vector',[a for v in body.data.vertices for a in v.co])
    attribute=nodes.new('ShaderNodeAttribute')
    attribute.attribute_name=coordinates.name
    mapping=nodes.new('ShaderNodeMapping')
    mapping.inputs['Rotation'].default_value=(-math.pi/2,0,0)
    mapping.inputs['Scale'].default_value=(1/.19,1,1/.20)
    mapping.inputs['Location'].default_value=(.5,-1.58/.20,0)
    links.new(attribute.outputs['Vector'],mapping.inputs['Vector'])
    pattern=nodes.new('ShaderNodeTexImage')
    pattern.image=height
    pattern.extension='EXTEND'
    links.new(mapping.outputs['Vector'],pattern.inputs['Vector'])
    xyz=nodes.new('ShaderNodeSeparateXYZ')
    links.new(attribute.outputs['Vector'],xyz.inputs[0])
    front=nodes.new('ShaderNodeMapRange')
    front.interpolation_type='SMOOTHERSTEP'
    for key,val in [('From Min',-.134),('From Max',-.099),('To Min',1),('To Max',0)]:
        front.inputs[key].default_value=val
    links.new(xyz.outputs['Y'],front.inputs['Value'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00135
    links.new(front.outputs[0],bump.inputs['Strength'])
    links.new(pattern.outputs['Color'],bump.inputs['Height'])
    links.new(bump.outputs['Normal'],shader.inputs['Normal'])
    target=bpy.data.images.new('行脚_岁纹切线法线',2048,2048,alpha=False)
    target.colorspace_settings.name='Non-Color'
    image_node=nodes.new('ShaderNodeTexImage')
    image_node.image=target
    nodes.active=image_node
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active=body
    mask=next(m for m in body.modifiers if m.type=='MASK')
    mask.show_viewport=False
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=16
    scene.render.bake.margin=8
    scene.render.bake.normal_space='TANGENT'
    bpy.ops.object.bake(type='NORMAL')
    base=np.empty((2048,2048,4),dtype=np.float32)
    detail=np.empty_like(base)
    source.image.pixels.foreach_get(base.ravel())
    target.pixels.foreach_get(detail.ravel())
    # 先烘焙岁纹，再把局部方向重定向到原皮肤法线，UV 留白沿用原图。
    for start in range(0,2048,64):
        n=base[start:start+64,:,:3]*2-1
        d=detail[start:start+64,:,:3]*2-1
        d[np.linalg.norm(d,axis=2)<.5]=(0,0,1)
        n[:,:,2]+=1
        d[:,:,:2]*=-1
        combined=n*(np.sum(n*d,axis=2)/n[:,:,2])[:,:,None]-d
        combined/=np.linalg.norm(combined,axis=2,keepdims=True)
        detail[start:start+64,:,:3]=combined*.5+.5
    target.pixels.foreach_set(detail.ravel())
    target.pack()
    mask.show_viewport=True
    for node in (attribute,mapping,pattern,xyz,front,bump,image_node):
        nodes.remove(node)
    source.image=target
    links.new(normal.outputs['Normal'],shader.inputs['Normal'])
    bpy.data.images.remove(height)
    body.data.attributes.remove(coordinates)


def _silver_groom(c):
    material=next(o for o in c.objects if o.name.startswith('剑修眉形_')).data.materials[0].copy()
    material.name='行脚_霜眉银须'
    shader=material.node_tree.nodes.get('Principled BSDF')
    tex=shader.inputs['Base Color'].links[0].from_node
    atlas=tex.image.copy()
    atlas.name='行脚_霜眉银须图集'
    rgba=np.empty((512,512,4),dtype=np.float32)
    tex.image.pixels.foreach_get(rgba.ravel())
    y,x=np.mgrid[:512,:512]
    light=np.clip((rgba[:,:,:3].mean(axis=2)-.085)/.22,0,1)
    silver=np.clip(.45+.36*light+.09*np.sin(x*.57+y*.016)+.05*np.sin(x*2.41-y*.008),.23,.91)
    silver[:128]=np.clip(.26+.18*np.sin(x[:128]*.39+y[:128]*.053)+.19*y[:128]/127,.12,.74)
    rgba[:,:,:3]=silver[:,:,None]*np.array([1,.975,.91])
    rgba[130:140,92:104]=(.057,.047,.038,1)
    for k,t in enumerate((.21,.34,.47,.62,.79)):
        rgba[130:140,8+k*12:18+k*12]=(*[t*f for f in (1,.975,.91)],1)
    atlas.pixels.foreach_set(rgba.ravel())
    atlas.pack()
    tex.image=atlas
    shader.inputs['Roughness'].default_value=.67
    for obj in c.objects:
        if obj.name.startswith(('剑修眉形_','剑修眼睑_','神将须_')):
            obj.data.materials[0]=material
        if obj.name.startswith('剑修眼睑_'):
            for uv in obj.data.uv_layers.active.data:
                uv.uv=(97/512,135/512)
        if obj.name=='剑修眉形_细丝':
            for loop in obj.data.loops:
                palette=(loop.vertex_index//16*17)%5
                obj.data.uv_layers.active.data[loop.index].uv=((13+palette*12)/512,135/512)
    hair_objects=[o for o in c.objects if o.name.startswith(('分层束发_底发_','分层束发_发际细丝_'))]
    for mat in {o.data.materials[0] for o in hair_objects}:
        silver_mat=mat.copy()
        silver_mat.name='行脚_花白梳发'
        tex=silver_mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node
        image=bpy.data.images.new('行脚_花白梳向底色',tex.image.size[0],tex.image.size[1],alpha=True)
        pixels=np.empty((image.size[1],image.size[0],4),dtype=np.float32)
        tex.image.pixels.foreach_get(pixels.ravel())
        y,x=np.mgrid[:image.size[1],:image.size[0]]
        phase=x*.075+.53*np.sin(y*.012)
        strand=np.clip(.36+.046*np.sin(phase)+.032*np.cos(phase*3.3)+.018*np.sin(x*.021+y*.009),.23,.57)
        pixels[:,:,:3]=strand[:,:,None]*np.array([1,.98,.94])
        # 发际的透明断口逐丝错开，同一轮廓内混合长、中、短三档发梢。
        grain=np.random.default_rng(310).random(image.size[0])
        ends=.950+.043*(.46*grain+.34*np.roll(grain,1)+.20*np.roll(grain,2))+.004*np.sin(x[0]*.101)
        pixels[:,:,3]=np.clip((ends[None,:]-y/image.size[1])*540+.5,0,1)
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        tex.image=image
        hair_shader=silver_mat.node_tree.nodes.get('Principled BSDF')
        cutoff=silver_mat.node_tree.nodes.new('ShaderNodeMath')
        cutoff.operation='GREATER_THAN'
        cutoff.inputs[1].default_value=.5
        silver_mat.node_tree.links.new(tex.outputs['Alpha'],cutoff.inputs[0])
        silver_mat.node_tree.links.new(cutoff.outputs[0],hair_shader.inputs['Alpha'])
        silver_mat['透明方式']='MASK'
        hair_shader.inputs['Roughness'].default_value=.79
        hair_shader.inputs['Specular IOR Level'].default_value=.20
        hair_shader.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=.075
        for obj in hair_objects:
            if obj.data.materials[0]==mat:
                obj.data.materials[0]=silver_mat
    return material


def _hairline(c,rig,material,skin):
    scalp=next(o for o in c.objects if o.name.startswith('分层束发_底发_')).data
    for uv in scalp.uv_layers.active.data:
        uv.uv.x*=.30
    rim=[v.co.copy() for v in scalp.vertices[-192:]]
    inner=[v.co.copy() for v in scalp.vertices[-384:-192]]
    for i,(p,q) in enumerate(zip(rim,inner)):
        direction=(p-q).normalized()
        hit,normal,_,_=skin.find_nearest(p+direction*(.0011*math.sin(i*1.7)+.0007*math.sin(i*.35)))
        scalp.vertices[len(scalp.vertices)-192+i].co=hit+normal*.00025
    scalp.update()
    short=Surface()
    rng=np.random.default_rng(1202)
    for k in range(260):
        a=rng.uniform(0,192)
        i=int(a)
        j=(i+1)%192
        p=rim[i].lerp(rim[j],a-i)
        back=inner[i].lerp(inner[j],a-i)
        across=(rim[j]-rim[i]).normalized()
        direction=(p-back).normalized()
        sweep=rng.uniform(-.0028,.0022)
        reach=rng.uniform(.0012,.0058)
        width=rng.uniform(.000055,.00012)
        palette=int(rng.integers(0,5))
        rings=[]
        for u in np.linspace(0,1,6):
            probe=p+direction*(-.0032+(.0032+reach)*u)+across*sweep*u**1.5
            hit,n,_,_=skin.find_nearest(probe)
            r=width*(1-.90*u)
            cross=direction.cross(n).normalized()*r
            rings.append((hit+n*(.00035+.00092*(1-u)),cross,n*r))
        start=len(short.vertices)
        short.loft(rings,lambda k,a:{'head':1},3)
        short.uvs[start:]=[((13+palette*12)/512,135/512)]*18
    short.build('行脚鬓_发际绒丝',c,material,rig)
    fringe=Surface()
    for k in range(84):
        a=k/84*192
        i=int(a)
        j=(i+1)%192
        p=rim[i].lerp(rim[j],a-i)
        direction=(p-inner[i].lerp(inner[j],a-i)).normalized()
        across=(rim[j]-rim[i]).normalized()
        reach=rng.uniform(.0005,.0028)
        arc=rng.uniform(-.0018,.0013)
        start=len(fringe.vertices)
        for row in range(7):
            t=row/6
            for col in range(5):
                u=col/4-.5
                probe=p+direction*(-.009+(reach+.009)*t)+across*(arc*t*t+u*.009*(1-.91*t))
                hit,n,_,_=skin.find_nearest(probe)
                fringe.vertex(hit+n*(.00056+.00105*(1-t)),{'head':1},((2+507*col/4)/512,(330+171*t)/512))
        for row in range(6):
            for col in range(4):
                a=start+row*5+col
                fringe.faces.append((a,a+5,a+6,a+1))
    fringe.build('行脚鬓_发际过渡',c,material,rig)


def _long_beard(c,rig,material,skin,project,refit):
    for obj in [o for o in c.objects if o.name.startswith('神将须_')]:
        mesh=bmesh.new()
        mesh.from_mesh(obj.data)
        bmesh.ops.delete(mesh,geom=[v for v in mesh.verts if v.co.z<1.612],context='VERTS')
        mesh.to_mesh(obj.data)
        mesh.free()
        obj.name=obj.name.replace('神将须','行脚髭')
    for obj in c.objects:
        if obj.name.startswith(('行脚髭_','剑修眉形_')):
            refit(obj)
    cards=Surface()
    fibers=Surface()
    rng=np.random.default_rng(318)
    for layer,count in enumerate((11,8)):
        for j in range(count):
            s=(j+.5)/count*2-1
            x=.035*s
            z=1.598+.007*s*s-.0026*layer+.0012*math.cos(j*1.7)
            center,center_normal,_,_=skin.ray_cast((x,-.35,z),(0,1,0),.6)
            length=.105+.050*(1-abs(s)**1.3)-.015*layer+.006*math.sin(j*2.19)
            width=(.0049+.0011*(1-abs(s)))*(1-.11*layer)
            def strand(u,t,lift):
                root_x=x+u*width
                root,normal,_,_=skin.ray_cast((root_x,-.35,z),(0,1,0),.6)
                sweep=.006*math.sin(4.8*t+j*.83)*t+.006*s*math.sin(t*math.pi)
                pos=(center+center_normal*(.0008+.0014*layer)).lerp(root+normal*(.0008+.0014*layer),(1-t)**.7)
                pos.x=(1-.63*t)*x+sweep+u*width*(1-t)**.70
                pos.y-=.015*math.sin(t*math.pi*.78)+.009*t+(.004+.012*layer)*(1-s*s)*math.sin(t*math.pi)
                pos.y-=(1-u*u)*.0016*math.sin(t*math.pi)+lift
                pos.z-=length*t
                return pos,project(root)
            start=len(cards.vertices)
            for k in range(17):
                t=.996*k/16
                for i in range(6):
                    u=i/5*2-1
                    p,row=strand(u,t,0)
                    cards.vertex(p,row,((2+507*i/5)/512,(330+171*t)/512))
            for k in range(16):
                for i in range(5):
                    a=start+k*6+i
                    cards.faces.append((a,a+6,a+7,a+1))
            for i in range(12):
                across=rng.uniform(-.99,.99)
                end=rng.uniform(.90,1.0)
                radius=rng.uniform(.000058,.000106)
                palette=int(rng.integers(0,5))
                pts=[];rows=[]
                for k in range(10):
                    t=end*k/9
                    p,row=strand(across+.045*math.sin(5*t+i),t,.00028+.0008*t*t)
                    pts.append(p);rows.append(row)
                rings=[]
                for k,p in enumerate(pts):
                    tangent=(pts[min(9,k+1)]-pts[max(0,k-1)]).normalized()
                    cross=tangent.cross(Vector((0,1,0))).normalized()*radius*(1-.84*(k/9)**1.3)
                    rings.append((p,cross,tangent.cross(cross)))
                first=len(fibers.vertices)
                fibers.loft(rings,lambda k,a:rows[k],4)
                fibers.uvs[first:]=[((13+palette*12)/512,135/512)]*(len(fibers.vertices)-first)
    cards.build('行脚须_毛簇卡片',c,material,rig)
    fibers.build('行脚须_近景细丝',c,material,rig)
    temples=Surface()
    fine=Surface()
    for side in (-1,1):
        for j in range(9):
            start=len(temples.vertices)
            spread=(j-4)/4
            length=.061+.022*(1-abs(spread)**1.6)+.009*math.sin(j*2.1)
            top=1.757+.006*math.cos(j*2.12)
            def side_hair(u,t):
                y=-.079+.014*spread+.006*math.sin(t*math.pi*1.2+.5*spread)*t
                y+=(-.009-.008*spread+.007*math.sin(j*1.76))*t*t
                y+=u*.011*(.45+.55*math.sin(t*.9*math.pi+.2))*(1-.93*t)**.75
                hit,n,_,_=skin.find_nearest(Vector((side*.085,y,top-length*t)))
                return hit,n
            for k in range(15):
                t=.995*k/14
                for i in range(5):
                    u=i/4-.5
                    hit,normal=side_hair(u,t)
                    temples.vertex(hit+normal*(.0012+.00013*(j%4)+.0003*(1-4*u*u)*(1-t)),project(hit),
                                   ((2+507*i/4)/512,(330+171*t)/512))
            for k in range(14):
                for i in range(4):
                    a=start+k*5+i
                    face=(a,a+5,a+6,a+1)
                    temples.faces.append(face if side==1 else tuple(reversed(face)))
            for h in range(10):
                u=rng.uniform(-.90,.90)
                curl=rng.uniform(-.22,.32)
                end=rng.uniform(.80,1.12)
                palette=int(rng.integers(0,5))
                radius=rng.uniform(.000061,.00011)
                rings=[];rows=[]
                for k in range(8):
                    t=k/7
                    hit,n=side_hair(u+curl*math.sin(t*math.pi),min(end*t,.999))
                    tangent=Vector((0,.18*math.sin(j+h),-1))
                    r=radius*(1-.86*t)
                    cross=tangent.cross(n).normalized()*r
                    rings.append((hit+n*(.00188+.00050*math.sin(t*math.pi)),cross,n*r))
                    rows.append(project(hit))
                start=len(fine.vertices)
                fine.loft(rings,lambda k,a:rows[k],3)
                fine.uvs[start:]=[((13+palette*12)/512,135/512)]*24
    temples.build('行脚鬓_耳前霜鬓',c,material,rig)
    fine.build('行脚鬓_耳前散丝',c,material,rig)
    _hairline(c,rig,material,skin)


def refine_face(c,rig):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    source=body.evaluated_get(graph).data
    source.calc_loop_triangles()
    before=[v.co.copy() for v in source.vertices]
    triangles=[tuple(t.vertices) for t in source.loop_triangles]
    previous=BVHTree.FromPolygons(before,triangles,all_triangles=True)
    _sculpt(body)
    _bake_wrinkles(body)
    material=_silver_groom(c)
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=graph)
    mesh.calc_loop_triangles()
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    reference=bpy.data.meshes.new('行脚须鬓细分参照')
    reference.from_pydata([v.co[:] for v in mesh.vertices],[],triangles)
    donor=bpy.data.objects.new('行脚须鬓细分参照',reference)
    rows=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in mesh.vertices]
    project,skin=surface_projector(donor,rows,triangles)
    after=[v.co.copy() for v in mesh.vertices]
    def refit(obj):
        for vertex in obj.data.vertices:
            hit,n,i,d=previous.find_nearest(vertex.co)
            a,b,c=triangles[i]
            anchor=barycentric_transform(hit,before[a],before[b],before[c],after[a],after[b],after[c])
            normal=(after[b]-after[a]).cross(after[c]-after[a]).normalized()
            vertex.co=anchor+normal*(vertex.co-hit).dot(n)
            for index in [g.group for g in vertex.groups]:
                obj.vertex_groups[index].remove([vertex.index])
            for name,weight in project(anchor).items():
                group=obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
                group.add([vertex.index],weight,'REPLACE')
        obj.data.update()
    _long_beard(c,rig,material,skin,project,refit)
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(reference)
    evaluated.to_mesh_clear()
    scene=bpy.context.scene
    rig.animation_data_create()
    action=bpy.data.actions[rig.name+'_微笑']
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    scene.frame_set(13)
    muscles=[rig.pose.bones[b.name] for b in rig.data.bones['head'].children_recursive
             if not b.name.startswith('hair_') and rig.pose.bones[b.name].rotation_quaternion.angle>.0001]
    # 顺着原动作保留嘴角上提与外展，重新配合较薄的唇缘接触面积。
    for frame in range(1,26,4):
        scene.frame_set(frame)
        for bone in muscles:
            bone.rotation_quaternion=Quaternion().slerp(bone.rotation_quaternion,.25)
            bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
        strength=math.sin(math.pi*(frame-1)/24)**2
        for side,sign in [('L',1),('R',-1)]:
            displacement=Vector((.0012*sign,.0002,.0017))*strength
            for name in ('oris03','oris07','levator05'):
                bone=rig.pose.bones[name+'.'+side]
                bone.location=bone.bone.matrix_local.to_3x3().inverted()@displacement
                bone.keyframe_insert('location',frame=frame,group=bone.name)
    scene.frame_set(1)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
