"""制作火神祝融、火祭服饰、三种施法动作与共享身体的觉醒焰翼。"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from build_library import camera,light,scene_settings
from geometry import Surface,collection
from guardian_tailoring import bake_shoulders
from guardian_eyelids import normalize_blink_control
from zhurong_costume import costume,materials,ornaments,reference
from zhurong_face import refine_brows,refine_identity
from zhurong_eyes import add_waterline,refine_eyes,refine_lid_volume,refine_orbits
from zhurong_hair import refine_hair
from zhurong_hands import bake_fist,refine_hand_detail,refine_hand_shape,refine_hand_weights,refit_hand_joints
from zhurong_skin import refine_skin_response


def prepare():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.name='祝融_编辑'
    scene_settings(scene)
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_镇脉神将.blend')) as (source,target):
        target.collections=['GOD_ZM']
        target.actions=[name for name in source.actions if name.startswith('GOD_ZM_Rig_')]
    c=target.collections[0]
    scene.collection.children.link(c)
    c.name='GOD_ZR'
    c['名称']='祝融'
    c['类型']='火系输出神灵'
    c['状态']='待近景与动作美术验收'
    keep=('连续人体_','双眼_','剑修口腔_','剑修眉形_','剑修眼睑_','训练内衫与长裤_','守脉袍_云履','分层束发_底发_','分层束发_发际细丝_')
    for obj in list(c.objects):
        if obj.type=='MESH' and not obj.name.startswith(keep):
            bpy.data.objects.remove(obj,do_unlink=True)
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.name='GOD_ZR_Rig'
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    for modifier in list(body.modifiers):
        if modifier.type=='MASK':
            body.modifiers.remove(modifier)
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_峨嵋剑修.blend')) as (source,target):
        target.objects=[name for name in source.objects if name.startswith(('分层束发_盘髻内层_','分层束发_盘绕发束_','分层束发_梳理发束_','分层束发_鬓发_'))]
    for obj in target.objects:
        c.objects.link(obj)
        obj.parent=rig
        if obj.data.materials[0].name.startswith('hair'):
            obj.data.materials[0]=bpy.data.materials['hair']
        for mat in obj.data.materials:
            for node in mat.node_tree.nodes:
                if node.type=='TEX_IMAGE' and node.image.name.split('.')[0] in ['墨发_顺向底色','墨发_细丝法线']:
                    node.image=bpy.data.images[node.image.name.split('.')[0]]
        for modifier in obj.modifiers:
            if modifier.type=='ARMATURE':
                modifier.object=rig
    for action in list(bpy.data.actions):
        if not action.name.startswith('GOD_ZM_Rig_'):
            continue
        label=action.name.rsplit('_',1)[1]
        if label in ['破阵','军魂','守关']:
            bpy.data.actions.remove(action)
            continue
        action.name=rig.name+'_'+('施法' if label=='挥剑' else label)
        action.use_fake_user=True
    normalize_blink_control(rig)
    bpy.context.view_layer.update()
    return scene,c,rig,body


def paint_skin(body):
    material=body.data.materials[0]
    material.name='祝融_祭火肤色'
    shader=material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.60
    for item in body.data.color_attributes['面部艺术色'].data:
        item.color=(*[v*f for v,f in zip(item.color[:3],(.88,.78,.66))],1)
    y,x=np.mgrid[:1024,:1024]/1024
    x=(x-.5)*.30
    z=1.10+y*.44
    alpha=np.zeros_like(x)
    for side in [-1,1]:
        for k in range(3):
            t=np.clip((z-1.15-k*.015)/(.29-k*.027),0,1)
            center=side*(.013+.020*k+(.047-.009*k)*np.sin(t*math.pi)**1.4+.006*np.sin(9*t+k)*t*(1-t))
            line=np.exp(-((x-center)/(.0012+.0011*(1-t)))**2)*np.sin(t*math.pi)**.55
            alpha=np.maximum(alpha,line)
    rgba=np.ones((1024,1024,4),dtype=np.float32)
    rgba[:,:,:3]=(.43,.048,.012)
    rgba[:,:,3]=alpha*.88
    image=bpy.data.images.new('祝融_胸前火脉投影',1024,1024,alpha=True)
    image.pixels.foreach_set(rgba.ravel())
    image.pack()
    attr=body.data.attributes.new('火纹静止坐标','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',[a for v in body.data.vertices for a in v.co])
    nodes,links=material.node_tree.nodes,material.node_tree.links
    coordinates=nodes.new('ShaderNodeAttribute')
    coordinates.attribute_name=attr.name
    xyz=nodes.new('ShaderNodeSeparateXYZ')
    links.new(coordinates.outputs['Vector'],xyz.inputs[0])
    combine=nodes.new('ShaderNodeCombineXYZ')
    for output,axis,scale,offset in [('X','X',1/.30,.5),('Z','Y',1/.44,-1.10/.44)]:
        node=nodes.new('ShaderNodeMath')
        node.operation='MULTIPLY_ADD'
        node.inputs[1].default_value=scale
        node.inputs[2].default_value=offset
        links.new(xyz.outputs[output],node.inputs[0])
        links.new(node.outputs[0],combine.inputs[axis])
    texture=nodes.new('ShaderNodeTexImage')
    texture.image=image
    texture.extension='CLIP'
    links.new(combine.outputs[0],texture.inputs['Vector'])
    front=nodes.new('ShaderNodeMapRange')
    front.clamp=True
    for key,value in [('From Min',-.135),('From Max',-.075),('To Min',1),('To Max',0)]:
        front.inputs[key].default_value=value
    links.new(xyz.outputs['Y'],front.inputs['Value'])
    factor=nodes.new('ShaderNodeMath')
    factor.operation='MULTIPLY'
    links.new(texture.outputs['Alpha'],factor.inputs[0])
    links.new(front.outputs[0],factor.inputs[1])
    mix=nodes.new('ShaderNodeMixRGB')
    links.new(shader.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    links.new(texture.outputs['Color'],mix.inputs[2])
    links.new(factor.outputs[0],mix.inputs[0])
    links.new(mix.outputs[0],shader.inputs['Base Color'])


def anchors(rig,skin):
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    positions={}
    for side,sign in [('L',-1),('R',1)]:
        a=rig.data.bones['finger2-1.'+side].head_local
        b=rig.data.bones['finger5-1.'+side].head_local
        forward=(rig.data.bones['finger3-1.'+side].head_local-rig.data.bones['wrist.'+side].head_local).normalized()
        normal=-forward.cross((a-b).normalized()).normalized()*sign
        center=(a+b)/2-forward*.015
        p,n,_,_=skin.ray_cast(center,normal,.06)
        positions[side]=(p+normal*.004,normal)
    bpy.ops.object.mode_set(mode='EDIT')
    for side,(p,n) in positions.items():
        bone=rig.data.edit_bones.new('fx_palm.'+side)
        bone.head,bone.tail=p,p+n*.04
        bone.parent=rig.data.edit_bones['wrist.'+side]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)


def actions(rig,scene):
    base=[a for a in bpy.data.actions if a.name.startswith(rig.name+'_')]
    for action in base:
        label=action.name.rsplit('_',1)[1]
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in range(1,26):
            scene.frame_set(frame)
            for bone in rig.pose.bones:
                if bone.name.startswith('finger') and label!='握拳':
                    bone.rotation_quaternion=(1,0,0,0)
                    bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
            for side in ['L','R']:
                bone=rig.pose.bones['wrist.'+side]
                bone.rotation_quaternion=(1,0,0,0)
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
    bake_fist(rig,bpy.data.actions[rig.name+'_握拳'],scene)
    for label in ['炎爆','火环','焚天']:
        rig.animation_data_clear()
        for frame in range(1,26):
            t=(frame-1)/24
            strength=math.sin(t*math.pi)**2
            for bone in rig.pose.bones:
                bone.matrix_basis.identity()
                bone.rotation_mode='QUATERNION'
            for side,sign in [('L',1),('R',-1)]:
                rotate_world(rig,'upperarm01.'+side,(0,1,0),sign*.314)
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.10)
                if label=='炎爆':
                    rotate_world(rig,'upperarm01.'+side,(1,0,0),-.85*strength)
                    rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.55*strength)
                    rotate_world(rig,'wrist.'+side,(0,0,1),sign*.25*strength)
                if label=='火环':
                    rotate_world(rig,'upperarm01.'+side,(0,1,0),-sign*.62*strength)
                    rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.25*strength)
                    rotate_world(rig,'wrist.'+side,(1,0,0),-.20*strength)
                if label=='焚天':
                    lift=math.sin(math.pi*min(1,t/.58))**2
                    strike=math.sin(math.pi*max(0,min(1,(t-.25)/.75)))**2
                    rotate_world(rig,'upperarm01.'+side,(0,1,0),-sign*2.1*lift)
                    rotate_world(rig,'upperarm01.'+side,(1,0,0),-.95*strike)
                    rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.32*lift-.55*strike)
                for finger in range(2,6):
                    for joint in range(1,4):
                        bone=rig.data.bones[f'finger{finger}-{joint}.'+side]
                        direction=(bone.tail_local-bone.head_local).normalized()
                        rotate_world(rig,bone.name,direction.cross(Vector((0,-1,0))).normalized(),.075*strength)
            if label=='炎爆':
                rotate_world(rig,'spine02',(1,0,0),.06*strength)
            if label=='焚天':
                rotate_world(rig,'spine02',(1,0,0),.09*math.sin(math.pi*max(0,min(1,(t-.25)/.75)))**2)
            rig['合睑贴合']=0.
            rig.keyframe_insert(data_path='["合睑贴合"]',frame=frame,group='眼睑矫正')
            for bone in rig.pose.bones:
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)
        action=rig.animation_data.action
        action.name=rig.name+'_'+label
        action.use_fake_user=True
    bake_shoulders(rig,scene)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    scene.frame_set(1)


def awakening(c,rig,mats):
    outer,core=Surface(),Surface()
    for side in [-1,1]:
        for level,z,length,angle in [(0,1.24,.34,.96),(1,1.41,.43,.80),(2,1.56,.49,.55)]:
            for i in range(3):
                theta=side*(angle+.22*i)
                direction=Vector((math.sin(theta),0,math.cos(theta)))
                across=Vector((math.cos(theta),0,-math.sin(theta)))
                base=Vector((side*(.075+.028*i),.205+.020*level,z-.016*i))
                rings=[]
                cores=[]
                for j in range(25):
                    t=j/24
                    width=(.028+.003*i)*math.sin(math.pi*(.025+.975*t))**.85+.00012
                    p=base+direction*(length-.026*i)*t+across*side*(.030*math.sin(t*math.pi)**2+.012*math.sin(t*math.tau)*t)
                    p.y+=.014*math.sin(t*math.pi)*(i-1)
                    rings.append((p,across*width,Vector((0,.009*(.6+.4*math.sin(t*math.pi)),0))))
                    cores.append((p+Vector((0,-.010,0)),across*(.004*(1-t)**.8+.00008),Vector((0,.002*(1-t)+.00012,0))))
                outer.loft(rings,lambda j,a:{'spine03':1},12)
                core.loft(cores,lambda j,a:{'spine03':1},8)
    objects=[]
    for name,surface,color,power in [('赤焰外羽',outer,(.60,.045,.003),.30),('金焰火芯',core,(1,.30,.015),1.1)]:
        mat=mats['丹髓'].copy()
        mat.name='祝融_觉醒'+name
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Emission Color'].default_value=(*color,1)
        shader.inputs['Emission Strength'].default_value=power
        shader.inputs['Roughness'].default_value=.48
        objects.append(surface.build('祝融觉醒_'+name,c,mat,rig))
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.object.join()
    obj=bpy.context.view_layer.objects.active
    obj.name='祝融觉醒_三重焰翼'
    obj['焰羽数量']=18


def main(sculpt=False):
    scene,c,rig,body=prepare()
    refit_hand_joints(body,rig)
    refine_hand_weights(body,rig)
    refine_hand_shape(body,rig)
    refine_identity(body)
    refine_orbits(body,next(o for o in c.objects if o.name.startswith('双眼_')),rig)
    paint_skin(body)
    refine_eyes(c,rig)
    refine_lid_volume(body,rig,scene)
    refine_skin_response(body,rig,scene)
    refine_hand_detail(body,rig,scene)
    mats=materials()
    donor,project,skin,points,rows=reference(body,rig)
    add_waterline(c,rig,donor,project,skin)
    refine_brows(c,rig,skin,project)
    refine_hair(c,rig,donor,skin,project)
    costume(c,rig,mats,project,skin,points,rows,sculpt)
    ornaments(c,rig,mats,project,skin)
    anchors(rig,skin)
    data=donor.data
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(data)
    visible=body.vertex_groups['服装可见区域']
    for vertex in body.data.vertices:
        arms=any(body.vertex_groups[g.group].name.startswith(('lowerarm','wrist','finger')) and g.weight>.01 for g in vertex.groups)
        visible.add([vertex.index],1 if vertex.co.z>1.005 or arms else 0,'REPLACE')
    mask=body.modifiers.new('祭衣内皮肤裁切','MASK')
    mask.vertex_group=visible.name
    mask.use_smooth=True
    mask.threshold=.5
    actions(rig,scene)
    aw=collection('GOD_ZR_AWK')
    aw['名称']='祝融·焚天真身'
    awakening(aw,rig,mats)
    for obj in aw.objects:
        obj.hide_render=True
        obj.hide_set(True)
    rig.animation_data_create()
    rig.animation_data.action=bpy.data.actions[rig.name+'_站立']
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    scene.frame_set(1)
    camera('祝融编辑相机',(2.7,-5.8,2.8),(0,0,1.08),72)
    light('祝融主光',(-2,-3,4),500,(1,.86,.69),2.5)
    light('祝融轮廓光',(2,2,3),550,(.67,.80,1),2.5)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'),compress=True)
    catalog={'标识':'GOD_ZR','名称':'祝融','属性':'火','定位':'输出','获取':'主线C3神迹任务，五方神任选其一',
             '造型选择':'独立下颌颧颊与暖麦肤色，露臂火祭斜帛、朱黑分片祭衣、赤铜护臂、七焰束冠、炭布火祭履与火脉彩绘',
             '骨骼数':len(rig.data.bones),'基础网格数':len([o for o in c.objects if o.type=='MESH']),
             '神技动作':['炎爆','火环','焚天'],'觉醒':'焚天真身，三重焰翼共享身体','武器':None,
             '施法挂点':['fx_palm.L','fx_palm.R'],'状态':'待近景与动作美术验收'}
    (ROOT/'catalogs/zhurong.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
    print('祝融骨骼、火祭衣冠、三种神技动作与觉醒焰翼源文件已保存。',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='制作祝融完整模型，可重新求解斜帛衣褶')
    parser.add_argument('--sculpt',action='store_true',help='重新求解并保存原生斜帛衣褶')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    main(args.sculpt)
