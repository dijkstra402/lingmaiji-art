"""导出角色与场景，保留骨骼、权重和标准材质。"""
import argparse
import sys
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--format',choices=['glb','fbx'],default='glb')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_首批资产.blend'))
scene=bpy.data.scenes['青云庭院']
bpy.context.window.scene=scene
root=bpy.data.collections['灵脉纪_资产库']
scene.view_layers[0].layer_collection.children[root.name].exclude=False
out=ROOT/('assets/runtime' if args.format=='glb' else 'exports')
out.mkdir(exist_ok=True)
for c in root.children:
    rigs=[obj for obj in c.objects if obj.type=='ARMATURE']
    if not rigs:
        continue
    rig=rigs[0]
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
    if args.format=='glb':
        bpy.ops.export_scene.gltf(filepath=str(out/(c.name+'.glb')),export_format='GLB',use_selection=True,
                                  export_skins=True,export_animations=True,export_anim_single_armature=False,
                                  export_animation_mode='ACTIONS',export_yup=True,export_apply=False)
    if args.format=='fbx':
        bpy.ops.export_scene.fbx(filepath=str(out/(c.name+'.fbx')),use_selection=True,
                                 object_types={'MESH','ARMATURE'},add_leaf_bones=False,bake_anim=False,
                                 axis_forward='-Z',axis_up='Y',apply_unit_scale=True,use_mesh_modifiers=True,
                                 path_mode='COPY',embed_textures=True)
    print(c['名称']+'的游戏模型已导出。')
