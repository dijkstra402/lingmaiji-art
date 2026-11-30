"""分别导出峨嵋角色与原点明确的独立云岫剑。"""
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
c=bpy.data.collections['CHR_M01_EM01']
rig=next(o for o in c.objects if o.type=='ARMATURE')
rig.animation_data_clear()
rig.animation_data_create()
for action in bpy.data.actions:
    if not action.name.startswith(rig.name+'_'):
        continue
    track=rig.animation_data.nla_tracks.new()
    track.name=action.name
    track.strips.new(action.name,1,action)
bpy.ops.object.select_all(action='DESELECT')
for obj in c.objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active=rig
out=ROOT/'assets/runtime/characters'
out.mkdir(exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(out/(c.name+'.glb')),export_format='GLB',use_selection=True,export_skins=True,
                          use_active_scene=True,export_animations=True,export_anim_single_armature=False,export_animation_mode='ACTIONS',export_apply=True)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.window.scene=bpy.data.scenes['云岫剑_编辑']
bpy.ops.object.select_all(action='SELECT')
out=ROOT/'assets/runtime/weapons'
out.mkdir(exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(out/'WPN_SW_EM01.glb'),export_format='GLB',use_selection=True,export_skins=False,
                          use_active_scene=True,export_animations=False,export_apply=True)
print('峨嵋角色和独立云岫剑已分别导出，保留角色动作及内嵌贴图。')
