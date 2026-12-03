"""静音渲染成女精修底模的真实源文件与表情。"""
import argparse
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_library import camera
from guardian_playback import play_action
from build_bodies import rotate_world

parser=argparse.ArgumentParser(description='成女底模静音近景')
parser.add_argument('--asset',choices=['female','houtu'],default='female')
parser.add_argument('--awakening',action='store_true')
parser.add_argument('--view',choices=['face','profile','blink','smile','body','jaw'],default='face')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
title='后土' if args.asset=='houtu' else '成女精修'
asset='GOD_HT' if args.asset=='houtu' else 'BODY_AdultFemaleRefined'
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/('灵脉纪_'+title+'.blend')))
scene=bpy.data.scenes[title+'_编辑']
bpy.context.window.scene=scene
rig=bpy.data.objects[asset+'_Rig']
if args.asset=='houtu':
    for obj in bpy.data.collections['GOD_HT_AWK'].objects:
        obj.hide_set(not args.awakening)
        obj.hide_render=not args.awakening
play_action(rig,[],{'blink':'眨眼','smile':'微笑'}.get(args.view,'站立'),'source')
scene.frame_set(13 if args.view in ['blink','smile'] else 1)
if args.view=='jaw':
    rig.animation_data_clear()
    rotate_world(rig,'jaw',(1,0,0),.35)
    bpy.context.view_layer.update()
eye=(rig.pose.bones['eye.L'].head+rig.pose.bones['eye.R'].head)/2
offset=Vector((.30,-.95,.05))
target=eye+Vector((0,0,.015))
if args.view=='profile':
    offset=Vector((.85,-.38,.04))
if args.view=='body':
    target=Vector((0,0,.89))
    offset=Vector((2,-4,1.0))
camera('成女检查相机',target+offset,target,76)
scene.render.resolution_x=960
scene.render.resolution_y=960
scene.cycles.samples=32
out=ROOT/'preview'/(args.asset+'-'+args.view+('-awakening' if args.awakening else '')+'.jpg')
out.parent.mkdir(exist_ok=True)
scene.render.filepath=str(out)
bpy.ops.render.render(write_still=True)
print('成女实际源文件近景已保存：'+out.name)
