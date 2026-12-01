"""从实际游戏文件静音渲染指定距离层级。"""
import argparse
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_library import scene_settings

parser=argparse.ArgumentParser()
parser.add_argument('--lod',type=int,choices=[0,1,2],default=0)
parser.add_argument('--view',choices=['front','face','hairline','profile'],default='front')
parser.add_argument('--format',choices=['glb','fbx'],default='glb')
parser.add_argument('--pose',choices=['站立','微笑','眨眼','凝神'],default='站立')
parser.add_argument('--frame',type=int,choices=range(1,26),default=1)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
if args.format=='glb':
    bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime/characters/CHR_M01_EM01.glb'))
if args.format=='fbx':
    bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports/CHR_M01_EM01/CHR_M01_EM01.fbx'))
scene=bpy.data.scenes.new('游戏模型本地预览')
bpy.context.window.scene=scene
for obj in list(bpy.data.objects):
    if obj.name.startswith('CHR_M01_EM01_LOD'):
        scene.collection.objects.link(obj)
        obj.hide_render=not obj.name.endswith(str(args.lod))
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
scene.collection.objects.link(rig)
rig.animation_data_create()
rig.animation_data.action=next(a for a in bpy.data.actions if a.name.endswith('_'+args.pose))
rig.animation_data.action_slot=rig.animation_data.action.slots[0]
for track in rig.animation_data.nla_tracks:
    track.mute=True
scene.frame_set(args.frame)
scene_settings(scene)
camera_name='峨嵋正面相机' if args.view=='front' else '峨嵋剑修_头脸_相机'
light_names=['峨嵋主光','峨嵋补光','峨嵋轮廓光'] if args.view=='front' else ['峨嵋剑修_头脸_主光','峨嵋剑修_头脸_轮廓光']
with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_峨嵋剑修.blend')) as (source,target):
    target.objects=[camera_name,*light_names,'展示台']
for obj in target.objects:
    scene.collection.objects.link(obj)
scene.camera=bpy.data.objects[camera_name]
if args.view in ['hairline','profile']:
    target=Vector((0,-.035,1.751))
    scene.camera.location=(.20,-.67,1.80) if args.view=='hairline' else (.61,-.28,1.78)
    scene.camera.rotation_euler=(target-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera.data.lens=85
scene.cycles.samples=16
scene.render.resolution_percentage=80
(ROOT/'preview').mkdir(exist_ok=True)
pose='' if args.pose=='站立' and args.frame==1 else '-'+args.pose+'-'+str(args.frame)
scene.render.filepath=str(ROOT/'preview'/f'emei-{args.format}-lod{args.lod}-{args.view}{pose}.jpg')
bpy.ops.render.render(write_still=True)
