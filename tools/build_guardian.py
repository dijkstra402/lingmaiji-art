"""在精修连续人体上制作镇脉神将，正常与觉醒共用身体和骨架。"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_library import camera,instance,light,scene_settings
from build_bodies import rotate_world
from emei_hands import grip_rotations
from emei_weapon import attach_sword,weapon_matrix
from geometry import box,collection
from guardian_armor import build_armor,build_awakening,build_halberd,build_helmet,make_materials
from guardian_eyelids import bake_blink
from guardian_face import refine_face
from guardian_harness import build_harness
from guardian_tailoring import bake_shoulders,tailor


def god_actions(rig,scene):
    grip=grip_rotations(rig)
    graph=bpy.context.evaluated_depsgraph_get()
    feet=[o for o in rig.children if o.name.startswith('守脉袍_云履纳底.')]
    footlevel=min(min(v.co.z for v in obj.data.vertices) for obj in feet)
    for label in ['破阵','军魂','守关']:
        rig.animation_data_clear()
        for frame in range(1,26):
            strength=math.sin((frame-1)/24*math.pi)**2
            for bone in rig.pose.bones:
                bone.rotation_mode='QUATERNION'
                bone.rotation_quaternion=(1,0,0,0)
                bone.location=(0,0,0)
            for side,sign in [('L',1),('R',-1)]:
                rotate_world(rig,'upperarm01.'+side,(0,1,0),sign*math.radians(18))
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.1)
            for name,rotation in grip.items():
                rig.pose.bones[name].rotation_quaternion=rotation
            if label=='破阵':
                rotate_world(rig,'upperarm01.R',(0,1,0),strength*1.35)
                rotate_world(rig,'lowerarm01.R',(1,0,0),-strength*.65)
                rotate_world(rig,'spine02',(0,0,1),strength*.22)
                rotate_world(rig,'upperarm01.L',(1,0,0),strength*.25)
            if label=='军魂':
                rotate_world(rig,'upperarm01.L',(0,1,0),-strength*.85)
                rotate_world(rig,'lowerarm01.L',(1,0,0),-strength*.75)
                rotate_world(rig,'head',(1,0,0),-strength*.08)
                for finger in range(1,6):
                    for joint in range(1,4):
                        name=f'finger{finger}-{joint}.L'
                        direction=rig.data.bones[name].tail_local-rig.data.bones[name].head_local
                        rotate_world(rig,name,direction.normalized().cross(Vector((0,-1,0))).normalized(),strength*.60)
            if label=='守关':
                rotate_world(rig,'upperarm01.L',(1,0,0),strength*.55)
                rotate_world(rig,'lowerarm01.L',(1,0,0),-strength*.8)
                rotate_world(rig,'upperarm01.R',(0,1,0),strength*.38)
                rotate_world(rig,'spine02',(1,0,0),strength*.035)
                for side in ['L','R']:
                    rotate_world(rig,'upperleg01.'+side,(1,0,0),-strength*.15)
                    rotate_world(rig,'lowerleg01.'+side,(1,0,0),strength*.30)
            for region in ['front','back']:
                for side in ['L','R']:
                    if label=='守关':
                        rotate_world(rig,f'cloth_{region}0.{side}',(1,0,0),-strength*.15)
            if label=='守关':
                bpy.context.view_layer.update()
                lowest=[]
                for obj in feet:
                    evaluated=obj.evaluated_get(graph)
                    mesh=evaluated.to_mesh()
                    lowest.append(min(v.co.z for v in mesh.vertices))
                    evaluated.to_mesh_clear()
                rig.pose.bones['root_motion'].location=rig.data.bones['root_motion'].matrix_local.to_3x3().inverted()@Vector((0,0,footlevel-min(lowest)))
            for bone in rig.pose.bones:
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)
        action=rig.animation_data.action
        action.name=rig.name+'_'+label
        action.use_fake_user=True
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    scene.frame_set(1)


def main():
    parser=argparse.ArgumentParser(description='制作镇脉神将可编辑源文件')
    parser.add_argument('--sculpt-cloth',action='store_true',help='重新求解并固化连续武服衣褶')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.name='镇脉神将_正面'
    scene_settings(scene)
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'),link=False) as (source,target):
        target.collections=['CHR_M01_EM01']
        target.actions=[name for name in source.actions if name.startswith('CHR_M01_EM01_Rig_')]
    library=collection('镇脉神将_资产库')
    c=target.collections[0]
    library.children.link(c)
    c.name='GOD_ZM'
    c['名称']='镇脉神将'
    c['类型']='土系守脉盟神灵'
    c['状态']='待近景与动作美术验收'
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.name='GOD_ZM_Rig'
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    keep=('连续人体_','双眼_','训练内衫与长裤_','守脉袍_交领上衣','守脉袍_宽袖.',
          '守脉袍_袖缘.','守脉袍_袖口缉线.','守脉袍_双层交领','守脉袍_领边金线',
          '守脉袍_束腕.','守脉袍_腕箍.','守脉袍_云履','剑修口腔_','剑修眉形_','剑修眼睑_',
          '分层束发_底发_','分层束发_发际细丝_')
    for obj in list(c.objects):
        if obj.type=='MESH' and not obj.name.startswith(keep):
            bpy.data.objects.remove(obj,do_unlink=True)
    mats=make_materials()
    fabrics={}
    for name,color in [('峨嵋_月白绢',(.16,.036,.022)),('峨嵋_青黛绫',(.055,.038,.026)),('峨嵋_墨青内衫',(.022,.026,.029))]:
        material=bpy.data.materials[name].copy()
        material.name='镇脉_'+name.split('_',1)[1]
        shader=material.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=.72
        shader.inputs['Specular IOR Level'].default_value=.30
        texture=shader.inputs['Base Color'].links[0].from_node
        image=texture.image.copy()
        values=np.array(image.pixels[:]).reshape(image.size[1],image.size[0],4)
        grain=values[:,:,:3].mean(axis=2)
        grain/=grain.mean()
        values[:,:,:3]=np.array(color)[None,None,:]**(1/2.2)*grain[:,:,None]
        image.name=material.name+'_底色'
        image.pixels.foreach_set(values.astype(np.float32).ravel())
        image.pack()
        texture.image=image
        fabrics[name]=material
    mats['plume']=fabrics['峨嵋_月白绢']
    mats['cloth']=fabrics['峨嵋_月白绢']
    mats['lining']=fabrics['峨嵋_墨青内衫']
    for obj in c.objects:
        if obj.type!='MESH':
            continue
        for i,material in enumerate(obj.data.materials):
            if material.name in fabrics:
                obj.data.materials[i]=fabrics[material.name]
            if material.name=='gold':
                obj.data.materials[i]=mats['gold']
            if material.name=='峨嵋_silver':
                obj.data.materials[i]=mats['bronze']
    bpy.context.view_layer.update()
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    mask=next(m for m in body.modifiers if m.type=='MASK')
    mask.show_viewport=False
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    skin=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    evaluated.to_mesh_clear()
    mask.show_viewport=True
    bpy.context.view_layer.update()
    tailor(c,rig,mats,skin,args.sculpt_cloth)
    skin=refine_face(c,rig)
    build_armor(c,rig,mats,skin)
    build_harness(c,rig)
    build_helmet(c,rig,mats,skin)
    weapon=build_halberd(library,mats)
    hand=rig.data.bones['weapon_hand.R']
    attach_sword(weapon,c,rig,weapon_matrix(hand.head_local+(hand.tail_local-hand.head_local).normalized()*.075,hand.tail_local-hand.head_local),'weapon_hand.R')
    awakening=collection('GOD_ZM_AWK',library)
    awakening['名称']='镇脉神将·八方镇脉'
    awakening['类型']='共享身体的觉醒附加外观'
    build_awakening(awakening,rig,mats)
    for action in target.actions:
        action.name=rig.name+'_'+action.name.rsplit('_',1)[1]
        action.use_fake_user=True
    god_actions(rig,scene)
    bake_blink(rig,scene)
    bake_shoulders(rig,scene)
    display=collection('镇脉神将_展示')
    box('神将展示台',(0,0,-.05),(8,8,.08),mats['lacquer'],display,.015)
    instance(c,(0,0,0),target=display)
    library_layer=scene.view_layers[0].layer_collection.children[library.name]
    library_layer.exclude=True
    camera('神将正面相机',(3.4,-7,3.1),(0,0,1.1),72)
    light('神将主光',(-3,-4,5),720,(1,.88,.69),3)
    light('神将补光',(3,-3,3),180,(.69,.81,1),3)
    light('神将轮廓光',(2,3,4),900,(.48,.69,1),3)
    for label,position,target_point in [('背面',(3,5,2.9),(0,0,1.1)),('头盔',(.4,-1.3,1.85),(0,0,1.80)),('胸甲',(.38,-1.35,1.45),(0,-.06,1.33))]:
        new=bpy.data.scenes.new('镇脉神将_'+label)
        bpy.context.window.scene=new
        scene_settings(new)
        new.collection.children.link(display)
        camera('神将'+label+'相机',position,target_point,70)
        light('神将'+label+'主光',(-2,-3,4),500,(1,.88,.72),2)
        light('神将'+label+'轮廓光',(2,2,3),550,(.65,.8,1),2)
    awakened=bpy.data.scenes.new('镇脉神将_觉醒')
    bpy.context.window.scene=awakened
    scene_settings(awakened)
    awakened.collection.children.link(display)
    aura_display=collection('镇脉觉醒_展示')
    instance(awakening,(0,0,0),target=aura_display)
    camera('神将觉醒相机',(3.4,-7,3.1),(0,0,1.1),72)
    light('神将觉醒主光',(-3,-4,5),720,(1,.88,.69),3)
    light('神将觉醒轮廓光',(2,3,4),900,(.48,.69,1),3)
    edit=bpy.data.scenes.new('镇脉神将_编辑')
    scene_settings(edit)
    edit.collection.children.link(c)
    edit.collection.children.link(awakening)
    for obj in awakening.objects:
        obj.hide_set(True,view_layer=edit.view_layers[0])
    weapon_edit=bpy.data.scenes.new('镇关长戟_编辑')
    scene_settings(weapon_edit)
    weapon_edit.collection.children.link(weapon)
    bpy.context.window.scene=scene
    rig.animation_data_create()
    rig.animation_data.action=bpy.data.actions[rig.name+'_站立']
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    scene.frame_set(1)
    bpy.data.orphans_purge(do_recursive=True)
    output=ROOT/'assets/灵脉纪_镇脉神将.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    catalog={'标识':c.name,'名称':c['名称'],'属性':'土','阵营':'守脉盟','获取':'守脉盟战阶12',
             '人体基底':'精修连续成男人体、连续武服与既有云履','骨骼数':len(rig.data.bones),
             '基础网格数':len([o for o in c.objects if o.type=='MESH']),'觉醒附加网格数':len(awakening.objects),
             '觉醒':'八方镇脉神环、八方镇印','神技动作':['破阵','军魂','守关'],
             '武器':weapon.name,'状态':'待近景与动作美术验收'}
    (ROOT/'catalogs/guardian.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
    print('镇脉神将、独立镇关长戟和共享身体的觉醒附加外观已保存，等待真实变形与近景检查。')


if __name__=='__main__':
    main()
