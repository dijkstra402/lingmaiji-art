"""从已保存源文件渲染最新检查图，不重复生成资产。"""
import math
import sys
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
key=sys.argv[sys.argv.index('--')+1]
names={'courtyard':'青云庭院','characters':'角色检查','face':'头脸检查','modules':'模块总览','pose':'角色检查'}
names.update({'bodies':'四体型展示','bodies-pose':'四体型展示','male-face':'成男近景','female-face':'成女近景','hand':'手部近景','hand-back':'手背近景'})
names.update({'emei-front':'峨嵋剑修_正面','emei-back':'峨嵋剑修_背面','emei-detail':'峨嵋剑修_上身','emei-hem':'峨嵋剑修_腰绣','emei-pose':'峨嵋剑修_正面','emei-sword':'云岫剑_编辑'})
names.update({'emei-face':'峨嵋剑修_头脸','emei-profile':'峨嵋剑修_侧脸','emei-blink':'峨嵋剑修_头脸','emei-smile':'峨嵋剑修_头脸','emei-focus':'峨嵋剑修_头脸'})
names.update({'emei-grip':'峨嵋剑修_握剑','emei-hand':'峨嵋剑修_手背','emei-boots':'峨嵋剑修_云履'})
new_bodies=key in ['bodies','bodies-pose','male-face','female-face','hand','hand-back']
source='灵脉纪_峨嵋剑修.blend' if key.startswith('emei-') else '灵脉纪_四体型.blend' if new_bodies else '灵脉纪_首批资产.blend'
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/source))
bpy.context.window.scene=bpy.data.scenes[names[key]]
scene=bpy.context.scene
if key=='pose':
    for rig in [o for o in bpy.data.objects if o.type=='ARMATURE']:
        rig.pose.bones['shin.L'].rotation_mode='XYZ'
        rig.pose.bones['shin.L'].rotation_euler.x=math.radians(65)
        rig.pose.bones['forearm.L'].rotation_mode='XYZ'
        rig.pose.bones['forearm.L'].rotation_euler.x=math.radians(-65)
        rig.pose.bones['robe.L'].rotation_mode='XYZ'
        rig.pose.bones['robe.L'].rotation_euler.x=math.radians(14)
        for i in range(5):
            for j in range(3):
                bone=rig.pose.bones[f'finger{i}.{j}.R']
                bone.rotation_mode='XYZ'
                bone.rotation_euler.x=math.radians(50)
if key=='bodies-pose':
    for rig in [o for o in bpy.data.objects if o.type=='ARMATURE']:
        action=bpy.data.actions[rig.name+'_关节检查']
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
    scene.frame_set(13)
if key=='emei-pose':
    rig=bpy.data.objects['CHR_M01_EM01_Rig']
    rig.animation_data.action=bpy.data.actions[rig.name+'_关节检查']
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    scene.frame_set(13)
if key in ['emei-blink','emei-smile','emei-focus']:
    rig=bpy.data.objects['CHR_M01_EM01_Rig']
    rig.animation_data.action=bpy.data.actions[rig.name+'_'+{'emei-blink':'眨眼','emei-smile':'微笑','emei-focus':'凝神'}[key]]
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    scene.frame_set(13)
scene.cycles.samples=16
scene.render.resolution_percentage=80
(ROOT/'preview').mkdir(exist_ok=True)
scene.render.filepath=str(ROOT/'preview'/f'{key}.jpg')
bpy.ops.render.render(write_still=True)
