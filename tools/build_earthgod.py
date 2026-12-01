"""制作行脚土地、山枣木杖和共享身体的行商觉醒外观。"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from build_library import camera,instance,light,scene_settings
from emei_hands import grip_rotations
from emei_weapon import attach_sword,weapon_matrix
from earthgod_props import make_staff,make_travel_props,prop_materials
from geometry import Surface,collection
from guardian_tailoring import bake_shoulders
from guardian_eyelids import normalize_blink_control


def prepare():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.name='行脚土地_编辑'
    scene_settings(scene)
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_镇脉神将.blend'),link=False) as (source,target):
        target.collections=['GOD_ZM']
        target.actions=[name for name in source.actions if name.startswith('GOD_ZM_Rig_')]
    c=target.collections[0]
    scene.collection.children.link(c)
    c.name='GOD_TD'
    c['名称']='行脚土地'
    c['类型']='土系中立神灵'
    c['状态']='待近景与动作美术验收'
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.name='GOD_TD_Rig'
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    for obj in list(c.objects):
        if obj.type=='MESH' and (obj.get('部位') in ['重甲','兜鍪','武器'] or obj.name.startswith(('神将甲_','神将盔_'))):
            bpy.data.objects.remove(obj,do_unlink=True)
    actions=[]
    for action in target.actions:
        label=action.name.rsplit('_',1)[1]
        if label in ['破阵','军魂','守关']:
            bpy.data.actions.remove(action)
            continue
        action.name=rig.name+'_'+('挥杖' if label=='挥剑' else label)
        action.use_fake_user=True
        actions.append(action)
    normalize_blink_control(rig)
    return scene,c,rig,actions


def divine_actions(rig,scene):
    grip=grip_rotations(rig)
    for label in ['缩地','招财','土遁']:
        rig.animation_data_clear()
        for frame in range(1,26):
            t=(frame-1)/24
            strength=math.sin(t*math.pi)**2
            for bone in rig.pose.bones:
                bone.matrix_basis.identity()
                bone.rotation_mode='QUATERNION'
            for side,sign in [('L',1),('R',-1)]:
                rotate_world(rig,'upperarm01.'+side,(0,1,0),sign*math.radians(18))
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.1)
            for name,rotation in grip.items():
                rig.pose.bones[name].rotation_quaternion=rotation
            if label=='缩地':
                rotate_world(rig,'upperarm01.R',(1,0,0),-.22*strength)
                rotate_world(rig,'lowerarm01.R',(1,0,0),-.32*strength)
                rotate_world(rig,'spine02',(0,0,1),.12*strength)
                rotate_world(rig,'head',(1,0,0),.06*strength)
            if label=='招财':
                rotate_world(rig,'upperarm01.L',(1,0,0),.22*strength)
                rotate_world(rig,'lowerarm01.L',(1,0,0),-.58*strength)
                rotate_world(rig,'wrist.L',(0,1,0),.17*strength)
                rotate_world(rig,'head',(0,0,1),-.07*strength)
            if label=='土遁':
                rotate_world(rig,'spine02',(1,0,0),.075*strength)
                rotate_world(rig,'upperarm01.L',(1,0,0),.34*strength)
                rotate_world(rig,'lowerarm01.L',(1,0,0),-.44*strength)
                rotate_world(rig,'upperarm01.R',(0,1,0),.12*strength)
            rig['合睑贴合']=0.0
            rig.keyframe_insert(data_path='["合睑贴合"]',frame=frame,group='眼睑矫正')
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
    bake_shoulders(rig,scene)


def awakening(c,rig,mats):
    # 方孔穿过铜钱的前后面，轮廓和内孔均有实厚，合为单个共享蒙皮部件。
    surface=Surface()
    for k in range(8):
        a=math.tau*k/8
        center=Vector((.325*math.sin(a),.17,1.45+.325*math.cos(a)))
        base=len(surface.vertices)
        n=48
        for side in [-1,1]:
            for outer in [False,True]:
                for i in range(n):
                    theta=math.tau*i/n
                    radius=.038 if outer else .011/max(abs(math.sin(theta)),abs(math.cos(theta)))
                    surface.vertex(center+Vector((radius*math.cos(theta),side*.0025,radius*math.sin(theta))),{'spine01':1},(i/n,float(outer)))
        for i in range(n):
            j=(i+1)%n
            surface.faces += [
                (base+i,base+j,base+n+j,base+n+i),
                (base+2*n+i,base+3*n+i,base+3*n+j,base+2*n+j),
                (base+n+i,base+n+j,base+3*n+j,base+3*n+i),
                (base+i,base+2*n+i,base+2*n+j,base+j)]
    surface.faces=[tuple(reversed(face)) for face in surface.faces]
    divine=mats['copper'].copy()
    divine.name='行脚_通商暖光'
    shader=divine.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Emission Color'].default_value=(.43,.19,.033,1)
    shader.inputs['Emission Strength'].default_value=.65
    surface.build('行商觉醒_八枚方孔通宝',c,divine,rig)
    orbit=Surface()
    segments,sides=160,8
    for radius in [.275,.372]:
        base=len(orbit.vertices)
        for i in range(segments):
            a=math.tau*i/segments
            radial=Vector((math.sin(a),0,math.cos(a)))
            center=Vector((0,.17,1.45))+radius*radial
            for j in range(sides):
                b=math.tau*j/sides
                orbit.vertex(center+.0022*(radial*math.cos(b)+Vector((0,1,0))*math.sin(b)),{'spine01':1},(i/segments,j/sides))
        for i in range(segments):
            for j in range(sides):
                orbit.faces.append((base+i*sides+j,base+((i+1)%segments)*sides+j,
                                    base+((i+1)%segments)*sides+(j+1)%sides,base+i*sides+(j+1)%sides))
    orbit.build('行商觉醒_钱轮弦线',c,divine,rig)


def main():
    parser=argparse.ArgumentParser(description='制作行脚土地源文件')
    parser.add_argument('--render',action='store_true',help='静音渲染正面与背面')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    from earthgod_costume import build_costume
    from earthgod_face import refine_face
    scene,c,rig,actions=prepare()
    build_costume(c,rig)
    refine_face(c,rig)
    mats=prop_materials()
    make_travel_props(c,rig,mats)
    weapon=make_staff(scene.collection,mats)
    bone=rig.data.bones['weapon_hand.R']
    attach_sword(weapon,c,rig,weapon_matrix(bone.head_local+(bone.tail_local-bone.head_local).normalized()*.075,bone.tail_local-bone.head_local),'weapon_hand.R')
    divine_actions(rig,scene)
    aw=collection('GOD_TD_AWK')
    aw['名称']='行脚土地·八路通商'
    awakening(aw,rig,mats)
    for obj in aw.objects:
        obj.hide_render=True
        obj.hide_set(True)
    rig.animation_data_create()
    rig.animation_data.action=bpy.data.actions[rig.name+'_站立']
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    scene.frame_set(1)
    weapon_scene=bpy.data.scenes.new('山枣木杖_编辑')
    scene_settings(weapon_scene)
    scene.collection.children.unlink(weapon)
    weapon_scene.collection.children.link(weapon)
    display=collection('行脚土地_展示')
    instance(c,(0,0,0),target=display)
    for label,position,target_point,lens in [
        ('正面',(2.6,-5.8,2.8),(0,0,1.08),74),
        ('背面',(-2.7,4.6,2.7),(0,0,1.08),74),
        ('脸部',(.27,-1.05,1.77),(0,-.05,1.64),66),
        ('旅囊',(.85,1.3,1.48),(0,.03,1.23),66)]:
        view=bpy.data.scenes.new('行脚土地_'+label)
        bpy.context.window.scene=view
        scene_settings(view)
        view.collection.children.link(display)
        camera('土地'+label+'相机',position,target_point,lens)
        light('土地'+label+'主光',(-2,-3,4),420,(1,.88,.72),2.5)
        light('土地'+label+'反光',(2,2,3),480,(.69,.82,1),2.5)
    scene.collection.children.unlink(display)
    bpy.context.window.scene=scene
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/灵脉纪_行脚土地.blend'),compress=True)
    catalog={'标识':c.name,'名称':c['名称'],'属性':'土','阵营':'中立','获取':'行旅者商阶12',
             '造型选择':'灰白须发行商老者、旧旅衣、扎口包袱、绳缚葫芦与曲木杖',
             '神技动作':['缩地','招财','土遁'],'觉醒':'八路通商钱轮，共享正常身体',
             '骨骼数':len(rig.data.bones),'基础网格数':len([o for o in c.objects if o.type=='MESH']),
             '武器':weapon.name,'状态':'待近景与动作美术验收'}
    (ROOT/'catalogs/earthgod.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
    if args.render:
        for label in ['正面','背面','脸部','旅囊']:
            view=bpy.data.scenes['行脚土地_'+label]
            bpy.context.window.scene=view
            view.cycles.samples=24
            view.render.resolution_percentage=75
            view.render.filepath=str(ROOT/'preview'/('earthgod-source-'+label+'.jpg'))
            bpy.ops.render.render(write_still=True)
    print('行脚土地、山枣木杖与觉醒钱轮已保存，等待实际变形和近景验收。')


if __name__=='__main__':
    main()
