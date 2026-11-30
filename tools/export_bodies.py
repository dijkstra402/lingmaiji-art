"""导出四体型角色，包含完整蒙皮、面部绘色与基础动作。"""
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_四体型.blend'))
bpy.context.window.scene=bpy.data.scenes['四体型展示']
root=bpy.data.collections['四体型_资产库']
bpy.context.scene.view_layers[0].layer_collection.children[root.name].exclude=False
out=ROOT/'assets/runtime/bodies'
out.mkdir(exist_ok=True)
for c in root.children:
    rig=next(o for o in c.objects if o.type=='ARMATURE')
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
    bpy.ops.export_scene.gltf(filepath=str(out/(c.name+'.glb')),export_format='GLB',use_selection=True,
                              export_skins=True,export_animations=True,export_anim_single_armature=False,
                              export_animation_mode='ACTIONS',export_yup=True,export_apply=True)
    print(c['名称']+'的连续人体与基础动作已导出。',flush=True)
