"""后土的透雕山冠、温玉组佩与六峰地脉觉醒法相。"""
import math

import bpy
import numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree

from geometry import Surface,stroke
from natural_rocks import stone as sculpt_rock
from xuanming_costume import droplet,envelope,finish


def ring(surface,center,across,up,rx,ry,width,depth,row,segments=96):
    center,across,up=Vector(center),Vector(across).normalized(),Vector(up).normalized()
    normal=across.cross(up).normalized()
    base=len(surface.vertices)
    for i in range(segments):
        a=math.tau*i/segments
        radial=(across*math.cos(a)+up*math.sin(a)).normalized()
        point=center+across*(rx*math.cos(a))+up*(ry*math.sin(a))
        for k in range(12):
            b=math.tau*k/12
            surface.vertex(point+radial*(width*math.cos(b))+normal*(depth*math.sin(b)),row,(i/segments,k/12))
    surface.faces.extend((base+i*12+k,base+((i+1)%segments)*12+k,base+((i+1)%segments)*12+(k+1)%12,base+i*12+(k+1)%12) for i in range(segments) for k in range(12))


def ornaments(c,rig,mats):
    tree=envelope(c)
    head_y=rig.data.bones['head'].tail_local.y
    band=Surface()
    points=[]
    normals=[]
    for i in range(129):
        a=math.tau*i/128
        direction=Vector((math.cos(a),math.sin(a),0))
        p,n,_,_=tree.ray_cast(Vector((0,head_y,1.662))+direction*.30,-direction,.6)
        assert p is not None,'后土冠箍未落在头部外包面'
        points.append(p+n*.003)
        normals.append(n)
    for i in range(128):
        tangent=(points[(i+1)%128]-points[(i-1)%128]).normalized()
        up=(normals[i]-tangent*normals[i].dot(tangent)).normalized()
        across=up.cross(tangent).normalized()
        for j in range(12):
            a=math.tau*j/12
            band.vertex(points[i]+.0016*(up*math.cos(a)+across*math.sin(a)),{'head':1},(i/128,j/12))
    band.faces=[(i*12+j,((i+1)%128)*12+j,((i+1)%128)*12+(j+1)%12,i*12+(j+1)%12) for i in range(128) for j in range(12)]
    band.build('后土冠_贴合盘发冠箍',c,mats['gold'],rig)
    frames,stones,veins=Surface(),Surface(),Surface()
    span=max(abs(p.x) for p in points)*.78
    for k in range(-2,3):
        root=tree.ray_cast(Vector((k/2*span,-.5,1.666)),Vector((0,1,0)),.8)[0]
        assert root is not None,'后土山冠根部未找到发面'
        height=.100-.012*abs(k)
        center=root+Vector((0,-.004,height*.44))
        droplet(frames,center,(1,0,0),(0,0,1),span*.42,height,.0024,{'head':1},hole=True)
        droplet(stones,center+Vector((0,-.0018,0)),(1,0,0),(0,0,1),span*.23,height*.61,.0032,{'head':1})
        for side in [-1,1]:
            path=[center+Vector((side*(.001+.006*t),-.005,-height*.22+height*.43*t)) for t in np.linspace(0,1,25)]
            stroke(veins,path,.00030,lambda j:{'head':1},6)
    finish(frames.build('后土冠_五叶透雕山冠',c,mats['gold'],rig),.00015)
    finish(stones.build('后土冠_五嵌黄玉',c,mats['jade'],rig),.00012)
    veins.build('后土冠_山叶细金脉',c,mats['gold'],rig)
    anchors={}
    brackets=Surface()
    for side,sign in [('L',1),('R',-1)]:
        for label,root,drop,rx,ry,bone in [
            ('冠垂',Vector((sign*.087,head_y-.004,1.667)),.078,.007,.011,'crown_tassel.'+side),
            ('耳珰',Vector((sign*.082,head_y+.005,1.568)),.061,.009,.013,'ear_hanger.'+side),
            ('腰璧',Vector((sign*.033,-.170,c.objects['后土衣_玉组束腰']['佩饰挂点高度'])),.103,.016,.024,'waist_jade.'+side)]:
            up=Vector((0,0,1))
            if label=='腰璧':
                p,n,_,_=tree.ray_cast(Vector((root.x,-.5,root.z)),Vector((0,1,0)),1)
                assert p is not None,'后土腰璧未落在束带上'
                root=p+n*.004
                supports=[]
                for offset in np.linspace(.015,drop+2.2*ry,25):
                    for x in [root.x-rx-.004,root.x,root.x+rx+.004]:
                        p=tree.ray_cast(Vector((x,-.5,root.z-offset)),Vector((0,1,0)),1)[0]
                        assert p is not None,'后土悬佩前方没有实际衣裙'
                        supports.append((root.y-p.y+.006)/offset)
                up=Vector((0,max(0,max(supports)),1)).normalized()
            if label=='耳珰':
                p,n,_,_=tree.find_nearest(root)
                root=p+n*.0025
            if label=='冠垂':
                support=points[0 if side=='L' else 64]
                stroke(brackets,[support,support.lerp(root,.5)+Vector((0,0,.008)),root],.00085,lambda j:{'head':1},8)
            anchors[bone]=(root,root-up*(drop+2*ry))
            metal,jade=Surface(),Surface()
            if label=='腰璧':
                outward=Vector((1,0,0)).cross(up).normalized()
                metal.loft([(root+outward*offset,Vector((radius,0,0)),up*radius)
                            for offset,radius in [(-.004,.0026),(-.0037,.003),(-.0032,.0027),(-.003,.0012),
                                                  (.0008,.0012),(.0012,.0029),(.0018,.0032),(.0022,.0027)]],
                           lambda j,a:{'root':1},24)
            count=2*math.ceil((drop/.0048+1)/2)
            for j in range(count):
                ring(metal,root-up*(j*.0048),(1,0,0) if j%2==0 else Vector((1,0,0)).cross(up),up,.0024,.0033,.00065,.00065,{bone:1},24)
            center=root-up*((count-1)*.0048+ry*.6)
            ring(jade,center,(1,0,0),up,rx,ry,.0030 if label=='腰璧' else .0018,.0023,{bone:1},64)
            ring(metal,center,(1,0,0),up,rx+.0032,ry+.0032,.0008,.0010,{bone:1},64)
            metal.build('后土佩_'+label+'贯通链与包金.'+side,c,mats['gold'],rig)
            jade.build('后土佩_'+label+'闭合温玉.'+side,c,mats['jade'],rig)
    brackets.build('后土冠_双侧步摇承托',c,mats['gold'],rig)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for name,(root,tail) in anchors.items():
        bone=rig.data.edit_bones[name]
        bone.head=root
        bone.tail=tail
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)


def awakening(c,rig,mats):
    stone=bpy.data.materials.new('后土_山岳砂岩')
    stone.use_nodes=True
    shader=stone.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.85
    shader.inputs['Specular IOR Level'].default_value=.20
    y,x=np.mgrid[:512,:512]/512
    strata=np.sin(math.tau*(y*19+.09*np.sin(x*math.tau*3)))
    grain=.035*strata+.014*np.sin(math.tau*(x*61+y*43))
    height=.000035*strata+.000012*np.sin(math.tau*(x*61+y*43))
    dy,dx=np.gradient(height,1/512)
    vectors=np.stack((-dx/.20,-dy/.65,np.ones_like(x)),axis=2)
    vectors/=np.linalg.norm(vectors,axis=2)[:,:,None]
    for normal in [False,True]:
        pixels=np.ones((512,512,4),dtype=np.float32)
        pixels[:,:,:3]=vectors*.5+.5 if normal else (np.array((.16,.10,.046))[None,None,:]*(1+grain[:,:,None]))**(1/2.2)
        image=bpy.data.images.new('后土_砂岩'+('法线' if normal else '底色'),512,512,alpha=False)
        image.colorspace_settings.name='Non-Color' if normal else 'sRGB'
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        texture=stone.node_tree.nodes.new('ShaderNodeTexImage')
        texture.image=image
        if not normal:
            stone.node_tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])
        if normal:
            mapping=stone.node_tree.nodes.new('ShaderNodeNormalMap')
            mapping.inputs['Strength'].default_value=.6
            stone.node_tree.links.new(texture.outputs['Color'],mapping.inputs['Color'])
            stone.node_tree.links.new(mapping.outputs['Normal'],shader.inputs['Normal'])
    rocks=[]
    for k,(x,height,width) in enumerate([(-.57,.39,.23),(-.36,.64,.25),(-.15,.88,.27),(.16,.91,.26),(.37,.61,.24),(.57,.43,.22)]):
        obj=sculpt_rock('后土地脉_六峰岩嶂.'+str(k),c,{'mountain_rock_source':stone},
                        size=(width,.19,height),center=(x,.36+.035*abs(x),.91),seed=317+k,
                        rotation=(.035*math.sin(k),-.10*x,0))
        bpy.context.view_layer.update()
        obj.data.transform(obj.matrix_world)
        obj.matrix_world=Matrix.Identity(4)
        obj.parent=rig
        group=obj.vertex_groups.new(name='aura_mountain.'+str(k))
        group.add(list(range(len(obj.data.vertices))),1,'REPLACE')
        modifier=obj.modifiers.new('山嶂共享人物骨架','ARMATURE')
        modifier.object=rig
        modifier.use_deform_preserve_volume=True
        obj['山峰序号']=k
        rocks.append(obj)
    obj=sculpt_rock('后土地脉_承山根岩',c,{'mountain_rock_source':stone},size=(1.36,.20,.13),center=(0,.38,.85),seed=329)
    bpy.context.view_layer.update()
    obj.data.transform(obj.matrix_world)
    obj.matrix_world=Matrix.Identity(4)
    obj.parent=rig
    obj.vertex_groups.new(name='aura_root').add(list(range(len(obj.data.vertices))),1,'REPLACE')
    obj.modifiers.new('根岩共享人物骨架','ARMATURE').object=rig
    rocks.append(obj)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in rocks:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=rocks[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(45),island_margin=.02,area_weight=.3)
    bpy.ops.object.mode_set(mode='OBJECT')
    trace=Surface()
    for k,obj in enumerate(rocks[:6]):
        obj.data.calc_loop_triangles()
        tree=BVHTree.FromPolygons([v.co for v in obj.data.vertices],[tuple(t.vertices) for t in obj.data.loop_triangles],all_triangles=True)
        low=min(v.co.z for v in obj.data.vertices)
        high=max(v.co.z for v in obj.data.vertices)
        center=sum((v.co for v in obj.data.vertices),Vector())/len(obj.data.vertices)
        for branch in [-1,0,1]:
            points=[]
            for j in range(65):
                t=j/64
                x=center.x+branch*.017+.009*math.sin(t*math.pi*3+k)
                z=low+(high-low)*(.12+.66*t)
                p,n,_,_=tree.ray_cast(Vector((x,-.5,z)),Vector((0,1,0)),1.2)
                assert p is not None,'地脉金线未落在真实岩嶂上'
                points.append(p+n*.0009)
            stroke(trace,points,.00045,lambda j:{'aura_mountain.'+str(k):1},8)
    trace.build('后土地脉_十八道岩中金脉',c,mats['aura'],rig)
