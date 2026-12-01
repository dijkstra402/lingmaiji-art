"""导出角色与场景，保留骨骼、权重和标准材质。"""
import argparse
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from runtime_emei import triangulate_mesh,write_fbx_materials

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--format',choices=['glb','fbx'],default='glb')
parser.add_argument('--category',choices=['all','characters','environment'],default='all',help='只生成本批需要的角色或场景文件')
catalog=json.loads((ROOT/'catalogs/batch01.json').read_text())['资产']
parser.add_argument('--assets',nargs='+',choices=[row['标识'] for row in catalog],help='仅更新指定资产，保留其他导出文件')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
if args.assets and args.category!='all':
    conflicts=[row['标识'] for row in catalog if row['标识'] in args.assets and bool(row['骨骼数'])!=(args.category=='characters')]
    if conflicts:
        parser.error('指定资产与导出类别不一致：'+','.join(conflicts))
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_首批资产.blend'))
scene=bpy.data.scenes['青云庭院']
bpy.context.window.scene=scene
root=bpy.data.collections['灵脉纪_资产库']
scene.view_layers[0].layer_collection.children[root.name].exclude=False
scene.frame_set(1)
out=ROOT/('assets/runtime' if args.format=='glb' else 'exports')
out.mkdir(exist_ok=True)
for c in root.children:
    if args.assets and c.name not in args.assets:
        continue
    rigs=[obj for obj in c.objects if obj.type=='ARMATURE']
    if args.category=='characters' and not rigs or args.category=='environment' and rigs:
        continue
    meshes=[obj for obj in c.objects if obj.type=='MESH']
    if rigs:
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
    bpy.context.view_layer.objects.active=rigs[0] if rigs else meshes[0]
    if not rigs:
        for obj in meshes:
            bpy.context.view_layer.objects.active=obj
            for modifier in list(obj.modifiers):
                bpy.ops.object.modifier_apply(modifier=modifier.name)
            triangulate_mesh(obj)
    target=out if rigs else out/'environment'/(c.name if args.format=='fbx' else '')
    target.mkdir(parents=True,exist_ok=True)
    if args.format=='glb':
        bpy.ops.export_scene.gltf(filepath=str(target/(c.name+'.glb')),export_format='GLB',use_selection=True,use_active_scene=True,
                                  export_skins=bool(rigs),export_animations=bool(rigs),export_anim_single_armature=False,
                                  export_animation_mode='ACTIONS',export_yup=True,export_apply=False)
    if args.format=='fbx':
        if not rigs:
            write_fbx_materials(meshes,target)
        bpy.ops.export_scene.fbx(filepath=str(target/(c.name+'.fbx')),use_selection=True,
                                 object_types={'MESH','ARMATURE'},add_leaf_bones=False,bake_anim=False,
                                 axis_forward='-Z',axis_up='Y',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',use_mesh_modifiers=True,
                                 path_mode='COPY',embed_textures=True)
    print(c['名称']+'的游戏模型已导出。')
