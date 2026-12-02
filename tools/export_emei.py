"""分别导出峨嵋角色与原点明确的独立云岫剑。"""
import argparse
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from runtime_emei import prepare_runtime,separate_lod_scenes,write_fbx_materials

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--asset',choices=['emei','female'],default='emei')
parser.add_argument('--format',choices=['glb','fbx'],default='glb')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
title='峨嵋剑修' if args.asset=='emei' else '成女精修'
asset='CHR_M01_EM01' if args.asset=='emei' else 'BODY_AdultFemaleRefined'
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/('灵脉纪_'+title+'.blend')))
bpy.context.window.scene=bpy.data.scenes[title+'_编辑']
c=bpy.data.collections[asset]
rig=next(o for o in c.objects if o.type=='ARMATURE')
levels=prepare_runtime(c,rig)
for level in levels:
    level.data.name=level.name
rig.animation_data_create()
for action in bpy.data.actions:
    if not action.name.startswith(rig.name+'_'):
        continue
    track=rig.animation_data.nla_tracks.new()
    track.name=action.name
    strip=track.strips.new(action.name,1,action)
    strip.action_slot=action.slots[0]
    track.mute=True
bpy.ops.object.select_all(action='DESELECT')
for obj in c.objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active=rig
out=ROOT/('assets/runtime/characters' if args.format=='glb' else 'exports/'+asset)
out.mkdir(parents=True,exist_ok=True)
if args.format=='glb':
    path=out/(c.name+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,export_skins=True,
                             use_active_scene=True,export_animations=True,export_anim_single_armature=False,
                             export_animation_mode='ACTIONS',export_force_sampling=True,export_optimize_animation_size=args.asset=='emei',export_apply=False,export_vertex_color='NONE')
    separate_lod_scenes(path,title)
    catalog=json.loads((ROOT/'catalogs'/(args.asset+'.json')).read_text())
    catalog['运行时']={'层级三角面':[len(o.data.loop_triangles) for o in levels],'蒙皮网格数':3,
                       '每次显示网格数':1,'皮肤底色':'2048 像素青年皮肤与局部艺术色合成','Unity导入器':'unity/Editor/LingMaiJiImport.cs'}
    (ROOT/'catalogs'/(args.asset+'.json')).write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
if args.format=='fbx':
    write_fbx_materials(levels,out)
    for track in rig.animation_data.nla_tracks:
        track.mute=False
    bpy.ops.export_scene.fbx(filepath=str(out/(c.name+'.fbx')),use_selection=True,object_types={'MESH','ARMATURE'},
                            add_leaf_bones=False,bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=True,bake_anim_use_all_actions=False,
                            bake_anim_simplify_factor=0,axis_forward='-Z',axis_up='Y',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
                            use_mesh_modifiers=True,path_mode='COPY',embed_textures=True)
if args.format=='glb' and args.asset=='emei':
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.window.scene=bpy.data.scenes['云岫剑_编辑']
    bpy.ops.object.select_all(action='SELECT')
    out=ROOT/'assets/runtime/weapons'
    out.mkdir(exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out/'WPN_SW_EM01.glb'),export_format='GLB',use_selection=True,export_skins=False,
                             use_active_scene=True,export_animations=False,export_apply=True)
print(title+'三级角色与十一种动作的'+args.format+'已导出。')
