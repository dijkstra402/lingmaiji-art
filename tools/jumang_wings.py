"""为句芒制作八关节觉醒羽翼、闭合羽片和共享羽枝图集。"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import interpolate_bezier

from foliage import LeafMesh
from geometry import Surface


def feather_materials():
    size=1024
    y,x=np.mgrid[:size,:size]/size
    u=(x*4)%1
    v=(y*2)%1
    family=(x*4).astype(int)
    shade=(y*2).astype(int)
    shaft=.465
    rib=np.exp(-((u-shaft)/.015)**2)
    barbs=(.5+.5*np.cos(math.tau*(v*61-abs(u-shaft)*8+.12*np.sin(v*math.tau*3))))**10
    fiber=.008*np.sin(math.tau*(u*97+v*143))
    height=.42*rib+.085*barbs+fiber
    dx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*.5
    dy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*.5
    vectors=np.stack((-dx*4,-dy*4,np.ones_like(x)),axis=2)
    vectors/=np.linalg.norm(vectors,axis=2)[:,:,None]
    roots=np.asarray([(.018,.070,.031),(.026,.088,.040),(.042,.095,.040),(.024,.065,.039)])[family]
    tips=np.asarray([(.19,.32,.13),(.31,.39,.19),(.48,.45,.30),(.13,.24,.15)])[family]
    blend=np.clip((v-.50)/.46,0,1)**2
    color=(roots*(1-blend[:,:,None])+tips*blend[:,:,None])*(.94+.10*shade[:,:,None])
    color*=1+.07*barbs[:,:,None]-.15*(abs(u-shaft)*2)[:,:,None]+fiber[:,:,None]
    mat=bpy.data.materials.new('句芒_青羽羽枝')
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.76
    shader.inputs['Specular IOR Level'].default_value=.22
    for normal in [False,True]:
        pixels=np.ones((size,size,4),dtype=np.float32)
        pixels[:,:,:3]=vectors*.5+.5 if normal else np.clip(color,0,1)**(1/2.2)
        image=bpy.data.images.new('句芒_羽枝'+('法线' if normal else '底色'),size,size,alpha=False)
        image.colorspace_settings.name='Non-Color' if normal else 'sRGB'
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        texture=mat.node_tree.nodes.new('ShaderNodeTexImage')
        texture.image=image
        if not normal:
            mat.node_tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])
        if normal:
            mapping=mat.node_tree.nodes.new('ShaderNodeNormalMap')
            mapping.inputs['Strength'].default_value=.4
            mat.node_tree.links.new(texture.outputs['Color'],mapping.inputs['Color'])
            mat.node_tree.links.new(mapping.outputs['Normal'],shader.inputs['Normal'])
    rachis=bpy.data.materials.new('句芒_温玉羽轴')
    rachis.use_nodes=True
    shader=rachis.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(.25,.24,.12,1)
    shader.inputs['Roughness'].default_value=.65
    shader.inputs['Specular IOR Level'].default_value=.2
    shader.inputs['Emission Color'].default_value=(.02,.14,.04,1)
    shader.inputs['Emission Strength'].default_value=.35
    return mat,rachis


def add_wing_bones(rig):
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    path=[(.08,.22,1.48),(.35,.27,1.64),(.66,.31,1.62),(.88,.34,1.39),(1.04,.37,1.16)]
    for side,sign in [('L',1),('R',-1)]:
        for i,part in enumerate(['root','arm','hand','tip']):
            bone=rig.data.edit_bones.new('wing_'+part+'.'+side)
            bone.head=(sign*path[i][0],*path[i][1:])
            bone.tail=(sign*path[i+1][0],*path[i+1][1:])
            bone.parent=rig.data.edit_bones['spine02' if i==0 else 'wing_'+['root','arm','hand'][i-1]+'.'+side]
            bone.use_connect=i>0
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)


def make_wings(c,rig):
    add_wing_bones(rig)
    feather_mat,shaft_mat=feather_materials()
    flight=LeafMesh(0)
    coverts=LeafMesh(0)
    shafts=Surface()
    skeleton=Surface()
    for side,sign in [('L',1),('R',-1)]:
        for part in ['root','arm','hand','tip']:
            bone=rig.data.bones['wing_'+part+'.'+side]
            axis=(bone.tail_local-bone.head_local).normalized()
            up=Vector((0,-1,0))
            up=(up-axis*up.dot(axis)).normalized()
            across=axis.cross(up).normalized()
            skeleton.loft([(bone.head_local.lerp(bone.tail_local,t),up*(.020-.008*t),across*(.020-.008*t)) for t in np.linspace(0,1,12)],
                          lambda j,a:{bone.name:1},12)
        designs=[]
        for k in range(14):
            t=k/13
            part='hand' if t<.5 else 'tip'
            bone=rig.data.bones['wing_'+part+'.'+side]
            start=bone.head_local.lerp(bone.tail_local,t*2 if t<.5 else (t-.5)*2)
            direction=Vector((sign*(.23+.18*t),.04,-.40+.10*t)).normalized()
            length=.35+.12*math.sin(t*math.pi)
            designs.append((start,start+direction*length,.085-.015*t,.008,bone.name,k%4,True))
        for k in range(10):
            t=k/9
            bone=rig.data.bones['wing_arm.'+side]
            start=bone.head_local.lerp(bone.tail_local,t)
            direction=Vector((sign*(-.12+.14*t),.025,-.35)).normalized()
            designs.append((start,start+direction*(.30+.06*t),.080,.006,bone.name,1+k%2,True))
        for part in ['root','arm','hand']:
            bone=rig.data.bones['wing_'+part+'.'+side]
            for layer in range(3):
                for k in range(8):
                    t=(k+.20*(layer%2))/7.2
                    start=bone.head_local.lerp(bone.tail_local,t)+Vector((0,-.024-.006*layer,.018-.018*layer))
                    direction=Vector((sign*.18,-.02,-.22)).normalized()
                    designs.append((start,start+direction*(.12+.03*layer+.015*t),.060+.003*layer,.003,bone.name,k%2,False))
        for index,(start,end,width,bend,bone,family,quill) in enumerate(designs):
            blades=flight if quill else coverts
            first=len(blades.surface.vertices)
            blades.add_oriented(start,end,width,bend,index%2,(0,-1,0),{bone:1})
            forward=(end-start).normalized()
            up=Vector((0,-1,0))
            up=(up-forward*up.dot(forward)).normalized()
            across=up.cross(forward).normalized()
            for i in range(first,len(blades.surface.vertices)):
                u,v=blades.surface.uvs[i]
                blades.surface.uvs[i]=((family+u*4)/4,v)
                point=Vector(blades.surface.vertices[i])
                offset=(point-start).dot(across)
                if quill and offset*sign>0:
                    blades.surface.vertices[i]=tuple(point-across*offset*.25)
            if not quill:
                continue
            forward=(end-start).normalized()
            up=Vector((0,-1,0))
            up=(up-forward*up.dot(forward)).normalized()
            across=forward.cross(up).normalized()
            points=interpolate_bezier(start,start+(end-start)*.27+up*bend,start+(end-start)*.72+up*(bend*.9),end,13)
            shafts.loft([(p+up*.00035,up*(.00085-.0006*t),across*(.00085-.0006*t)) for p,t in zip(points[:12],np.linspace(0,1,12))],
                        lambda j,a:{bone:1},6)
    for builder,name,subdivide in [(flight,'句芒觉醒_四十八片飞羽',True),(coverts,'句芒觉醒_一百四十四片覆羽',False)]:
        obj=builder.surface.build(name,c,feather_mat,rig)
        obj['羽片根索引']=builder.roots
        obj['羽片尖索引']=builder.tips
        obj['羽片数']=len(builder.roots)
        if subdivide:
            smooth=obj.modifiers.new('近景连续羽面','SUBSURF')
            smooth.levels=1
            smooth.render_levels=1
            bpy.context.view_layer.objects.active=obj
            bpy.ops.object.modifier_move_up(modifier=smooth.name)
    shafts.build('句芒觉醒_四十八根羽轴',c,shaft_mat,rig)
    skeleton.build('句芒觉醒_八段翼根承托',c,feather_mat,rig)
