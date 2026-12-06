"""制作后土地母礼服、玉冠组佩、三神技与六峰觉醒法相。"""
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
from build_library import camera,light
from geometry import collection
from houtu_costume import clothe,materials
from houtu_ornaments import awakening,ornaments
from houtu_motion import apply_motion
from houtu_groom import groom


def prepare():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_成女精修.blend'))
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.data.scenes['成女精修_编辑']
    scene.name='后土_编辑'
    bpy.context.window.scene=scene
    c=bpy.data.collections['BODY_AdultFemaleRefined']
    c.name='GOD_HT'
    c['名称']='后土'
    c['类型']='土系团队辅助神灵'
    c['状态']='待近景与动作美术验收'
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.name='GOD_HT_Rig'
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    for action in bpy.data.actions:
        label=action.name.rsplit('_',1)[1]
        action.name=rig.name+'_'+('施法' if label=='挥剑' else label)
        action.use_fake_user=True
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for side,sign in [('L',1),('R',-1)]:
        for region in ['front','back']:
            for j,target in [(0,'upperleg01.'+side),(1,'lowerleg01.'+side)]:
                bone=rig.data.edit_bones[f'cloth_{region}{j}.{side}']
                bone.matrix=rig.data.edit_bones[target].matrix
                bone.length=rig.data.edit_bones[target].length
                bone.use_connect=False
        for j,(a,b) in enumerate([((sign*.10,-.15,1.365),(sign*.20,-.20,.80)),((sign*.20,-.20,.80),(sign*.22,-.17,.215))]):
            bone=rig.data.edit_bones.new(f'ribbon{j}.{side}')
            bone.head,bone.tail=a,b
            bone.parent=rig.data.edit_bones['root']
        for prefix,head,tail,parent in [('crown_tassel',(sign*.087,-.04,1.667),(sign*.087,-.04,1.58),'head'),
                                        ('ear_hanger',(sign*.082,-.04,1.568),(sign*.082,-.04,1.49),'head'),
                                        ('waist_jade',(sign*.061,-.17,.942),(sign*.061,-.17,.80),'root')]:
            bone=rig.data.edit_bones.new(prefix+'.'+side)
            bone.head,bone.tail=head,tail
            bone.parent=rig.data.edit_bones[parent]
    root=rig.data.edit_bones.new('aura_root')
    root.head,root.tail=(0,.34,.95),(0,.34,1.15)
    root.parent=rig.data.edit_bones['root_motion']
    for k in range(6):
        bone=rig.data.edit_bones.new('aura_mountain.'+str(k))
        sign=-1 if k<3 else 1
        order=k if k<3 else 5-k
        bone.head=(sign*(.58-.20*order),.34+.014*order,.95)
        bone.tail=bone.head+Vector((0,0,.25))
        bone.parent=root
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    for side in ['L','R']:
        for region in ['front','back']:
            for j,target in [(0,'upperleg01.'+side),(1,'lowerleg01.'+side)]:
                constraint=rig.pose.bones[f'cloth_{region}{j}.{side}'].constraints.new('COPY_TRANSFORMS' if j==0 else 'COPY_ROTATION')
                constraint.target=rig
                constraint.subtarget=target
                constraint.owner_space='WORLD' if j==0 else 'LOCAL'
                constraint.target_space='WORLD' if j==0 else 'LOCAL'
                constraint.influence=1 if j==0 else .35
    bpy.context.view_layer.update()
    return scene,c,rig,next(o for o in c.objects if o.name.startswith('连续人体_'))


def actions(rig,scene):
    for label in ['行走','奔跑','厚德','地动','归土']:
        rig.animation_data_clear()
        locomotion=label in ['行走','奔跑']
        if locomotion:
            bpy.data.actions.remove(bpy.data.actions[rig.name+'_'+label],do_unlink=True)
        for frame in range(1,26):
            strength=math.sin(math.pi*(frame-1)/24)**2
            for bone in rig.pose.bones:
                bone.rotation_mode='QUATERNION'
                bone.matrix_basis.identity()
            for side,sign in [('L',1),('R',-1)]:
                rotate_world(rig,'upperarm01.'+side,(0,1,0),sign*math.radians(18))
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.10)
                if locomotion:
                    stride=math.sin(math.tau*(frame-1)/24)*sign
                    rotate_world(rig,'upperleg01.'+side,(1,0,0),stride*(.07 if label=='行走' else .11))
                    rotate_world(rig,'lowerleg01.'+side,(1,0,0),max(0,-stride)*(.12 if label=='行走' else .18))
                    rotate_world(rig,'upperarm01.'+side,(1,0,0),-stride*(.05 if label=='行走' else .08))
                    continue
                lift={'厚德':.72,'地动':.44,'归土':.95}[label]*strength
                rotate_world(rig,'upperarm01.'+side,(0,1,0),-sign*lift)
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),-strength*(.42 if label=='归土' else .66))
                rotate_world(rig,'wrist.'+side,(0,0,1),sign*.20*strength)
            rotate_world(rig,'spine02',(1,0,0),.004*math.sin(math.tau*(frame-1)/24) if locomotion else (.12 if label=='地动' else -.035)*strength)
            rotate_world(rig,'head',(1,0,0),.002*math.sin(math.tau*(frame-1)/24) if locomotion else (.07 if label=='地动' else -.045)*strength)
            rig['合睑贴合']=0.
            rig.keyframe_insert('["合睑贴合"]',frame=frame,group='眼睑贴合')
            for bone in rig.pose.bones:
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)
        rig.animation_data.action.name=rig.name+'_'+label
        rig.animation_data.action.use_fake_user=True
    for action in [a for a in bpy.data.actions if a.name.startswith(rig.name+'_')]:
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in range(1,26):
            scene.frame_set(frame)
            phase=math.tau*(frame-1)/24
            for bone in [b for b in rig.pose.bones if b.name.startswith('cloth_')]:
                bone.rotation_quaternion=(1,0,0,0)
                bone.location=(0,0,0)
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)
            bpy.context.view_layer.update()
            for bone in [b for b in rig.pose.bones if b.name.startswith(('ribbon','crown_tassel','ear_hanger','waist_jade','aura_'))]:
                bone.rotation_quaternion=(1,0,0,0)
                bone.location=(0,0,0)
            for side,sign in [('L',1),('R',-1)]:
                for j in [0,1]:
                    bone=rig.pose.bones[f'ribbon{j}.{side}']
                    target=rig.pose.bones[f'cloth_front{j}.{side}']
                    bone.matrix=target.matrix@target.bone.matrix_local.inverted()@bone.bone.matrix_local
                    rotate_world(rig,bone.name,(1,0,0),-.003*(1-math.cos(phase)))
                for prefix in ['crown_tassel','ear_hanger','waist_jade']:
                    rotate_world(rig,prefix+'.'+side,(1,0,0),.055*math.sin(phase)*math.sin(phase/2)**2)
            for k in range(6):
                bone=rig.pose.bones['aura_mountain.'+str(k)]
                bone.location=bone.bone.matrix_local.to_3x3().inverted()@Vector((0,0,.008*math.sin(phase+k*.35)*math.sin(phase/2)**2))
            for bone in [b for b in rig.pose.bones if b.name.startswith(('ribbon','crown_tassel','ear_hanger','waist_jade','aura_'))]:
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)


def ground_actions(rig,scene):
    rig.animation_data_create()
    grounded=[o for o in rig.users_collection[0].objects if o.type=='MESH']
    soles=[o for o in grounded if o.name.startswith('后土衣_云履纳底.')]
    graph=bpy.context.evaluated_depsgraph_get()
    for action in [a for a in bpy.data.actions if a.name.startswith(rig.name+'_')]:
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        root_positions=[]
        for frame in range(1,26):
            scene.frame_set(frame)
            root_positions.append(rig.pose.bones['root_motion'].location.copy())
        for frame,position in enumerate(root_positions,1):
            scene.frame_set(frame)
            bone=rig.pose.bones['root_motion']
            bone.location=position
            bpy.context.view_layer.update()
            objects=grounded if action.name.endswith('_倒地') else soles
            floor=min((obj.matrix_world@v.co).z for obj in objects for v in obj.evaluated_get(graph).data.vertices)
            bone.location+=bone.bone.matrix_local.to_3x3().inverted()@Vector((0,0,-floor))
            bone.keyframe_insert('location',frame=frame,group=bone.name)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    rig['合睑贴合']=0.
    scene.frame_set(1)


def main():
    parser=argparse.ArgumentParser(description='制作后土地母完整模型')
    parser.add_argument('--sculpt-cloth',action='store_true',help='重新进行长褶裙的原生布料塑形')
    parser.add_argument('--sculpt-motion',action='store_true',help='重新制作行走、奔跑、弯膝与倒地的逐帧褶裙修形')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    scene,c,rig,body=prepare()
    groom(c,rig,body)
    mats=materials()
    clothe(c,rig,body,mats,scene,args.sculpt_cloth)
    ornaments(c,rig,mats)
    awake=collection('GOD_HT_AWK')
    awake['名称']='后土·山河归一'
    awakening(awake,rig,mats)
    for obj in awake.objects:
        obj.hide_set(True)
        obj.hide_render=True
    actions(rig,scene)
    apply_motion(c,rig,body,scene,args.sculpt_motion)
    ground_actions(rig,scene)
    for obj in list(scene.objects):
        if obj.type in ['CAMERA','LIGHT']:
            bpy.data.objects.remove(obj,do_unlink=True)
    camera('后土编辑相机',(2.4,-5.8,2.7),(0,0,1.02),76)
    light('后土柔光',(-2,-3,4),450,(1,.91,.79),3)
    light('后土补光',(2,-2,3),170,(.80,.86,1),3)
    light('后土轮廓光',(2,2,3.5),600,(1,.83,.60),3)
    for obj in c.objects:
        if obj.type=='MESH':
            obj['资源标识']='GOD_HT'
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/灵脉纪_后土.blend'),compress=True)
    catalog={'标识':'GOD_HT','名称':'后土','属性':'土','定位':'团队辅助','人体基础':'1.70米成女精修底模',
             '获取':'主线C3神迹任务，五方神任选其一','神赐':'轻功落地不受摔伤',
             '策划来源':'dijkstra402/xianxia-online@94c86439，原策划神灵表后土条目',
             '造型选择':'赭金交领礼服、四合云肩、赤褐长褶裙、五岳镂空山冠与温玉组佩',
             '神技动作':['厚德','地动','归土'],'觉醒':'山河归一（美术命名），六峰砂岩地脉共享身体与骨架',
             '武器':None,'骨骼数':len(rig.data.bones),'基础网格数':sum(o.type=='MESH' for o in c.objects),'状态':'待近景与动作美术验收'}
    (ROOT/'catalogs/houtu.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
    print('后土礼服、山冠组佩、六峰觉醒与三种神技的源文件已保存，等待近景与动作验收。',flush=True)


if __name__=='__main__':
    main()
