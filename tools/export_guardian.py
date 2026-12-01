"""导出神将三级距离模型、共用身体的觉醒外观与独立长戟。"""
import argparse
import json
import struct
import sys
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from runtime_emei import prepare_runtime,triangulate_mesh,write_fbx_materials

parser=argparse.ArgumentParser(description='导出镇脉神将与镇关长戟')
parser.add_argument('--format',choices=['glb','fbx'],default='glb')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_镇脉神将.blend'))
bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
c=bpy.data.collections['GOD_ZM']
rig=next(o for o in c.objects if o.type=='ARMATURE')
levels=prepare_runtime(c,rig)
# 带形态动画的网格在 Blender 回读时按数据块命名，层级名称应与场景节点一致。
for level in levels:
    level.data.name=level.name
bpy.data.images['剑修_皮肤底色'].name='镇脉_皮肤底色'
bpy.data.materials['剑修_皮肤'].name='镇脉_皮肤'
awakening=bpy.data.collections['GOD_ZM_AWK']
for obj in awakening.objects:
    obj.hide_set(False)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    for modifier in list(obj.modifiers):
        if modifier.type=='ARMATURE':
            obj.modifiers.remove(modifier)
            continue
        bpy.ops.object.modifier_apply(modifier=modifier.name)
bpy.ops.object.select_all(action='DESELECT')
for obj in awakening.objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active=awakening.objects[0]
bpy.ops.object.join()
aura=bpy.context.view_layer.objects.active
aura.name='GOD_ZM_AWKFX'
triangulate_mesh(aura)
modifier=aura.modifiers.new('共享神将骨架','ARMATURE')
modifier.object=rig
modifier.use_deform_preserve_volume=False
rig.animation_data_create()
for action in bpy.data.actions:
    if not action.name.startswith(rig.name+'_'):
        continue
    track=rig.animation_data.nla_tracks.new()
    track.name=action.name
    track.strips.new(action.name,1,action).action_slot=action.slots[0]
    track.mute=args.format=='glb'
bpy.ops.object.select_all(action='DESELECT')
for obj in [rig,*levels,aura]:
    obj.select_set(True)
bpy.context.view_layer.objects.active=rig
out=ROOT/'assets/runtime/gods' if args.format=='glb' else ROOT/'exports/GOD_ZM'
out.mkdir(parents=True,exist_ok=True)
if args.format=='glb':
    path=out/'GOD_ZM.glb'
    # 原生近似常量优化会抹除小于零点一毫米的睑骨轴心补偿。
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,use_active_scene=True,
                             export_skins=True,export_animations=True,export_animation_mode='ACTIONS',
                             export_morph=True,export_morph_animation=True,export_try_sparse_sk=True,export_try_omit_sparse_sk=True,
                             export_anim_single_armature=False,export_force_sampling=True,export_optimize_animation_size=False,export_apply=False,export_vertex_color='NONE')
    raw=path.read_bytes()
    length=struct.unpack_from('<I',raw,12)[0]
    data=json.loads(raw[20:20+length])
    mesh_nodes=[i for i,node in enumerate(data['nodes']) if 'mesh' in node]
    roots=data['scenes'][0]['nodes']
    for node in data['nodes']:
        if 'children' in node:
            node['children']=[i for i in node['children'] if i not in mesh_nodes]
    base=[i for i in roots if i not in mesh_nodes]
    effect=next(i for i in mesh_nodes if data['nodes'][i]['name']=='GOD_ZM_AWKFX')
    lods=[next(i for i in mesh_nodes if data['nodes'][i]['name']=='GOD_ZM_LOD'+str(level)) for level in range(3)]
    data['scenes']=[{'name':'镇脉神将_'+('觉醒' if awakened else '正常')+'_LOD'+str(level),
                     'nodes':base+[node]+([effect] if awakened else [])} for awakened in [False,True] for level,node in enumerate(lods)]
    data['scene']=0
    chunk=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()
    chunk+=b' '*((-len(chunk))%4)
    binary=raw[20+length:]
    path.write_bytes(struct.pack('<4sII',b'glTF',2,20+len(chunk)+len(binary))+struct.pack('<I4s',len(chunk),b'JSON')+chunk+binary)
    catalog=json.loads((ROOT/'catalogs/guardian.json').read_text())
    catalog['运行时']={'层级三角面':[len(o.data.loop_triangles) for o in levels],'觉醒附加三角面':len(aura.data.loop_triangles),
                       '场景':'正常与觉醒各三级，共用同一组身体网格、骨骼、动作与图片','动作数':len(data.get('animations',[])),
                       '材质分段':[len(o.data.materials) for o in levels]}
    (ROOT/'catalogs/guardian.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
if args.format=='fbx':
    write_fbx_materials([*levels,aura],out)
    spec=json.loads((out/'materials.json').read_text())
    spec['lods']=[o.name for o in levels]
    spec['lodTriangleCounts']=[len(o.data.loop_triangles) for o in levels]
    spec['awakeningMesh']=aura.name
    for record in spec['materials']:
        shader=bpy.data.materials[record['name']].node_tree.nodes.get('Principled BSDF')
        record['emissionColor']=list(shader.inputs['Emission Color'].default_value[:3])
        record['emissionStrength']=shader.inputs['Emission Strength'].default_value
    (out/'materials.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n')
    bpy.ops.export_scene.fbx(filepath=str(out/'GOD_ZM.fbx'),use_selection=True,object_types={'MESH','ARMATURE'},
                            add_leaf_bones=False,bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=True,
                            bake_anim_use_all_actions=False,bake_anim_simplify_factor=0,axis_forward='-Z',axis_up='Y',
                            apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',use_mesh_modifiers=True,path_mode='COPY',embed_textures=True)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.window.scene=bpy.data.scenes['镇关长戟_编辑']
weapon=bpy.data.collections['WPN_JI_ZM01']
for obj in weapon.objects:
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    for modifier in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    triangulate_mesh(obj)
out=ROOT/'assets/runtime/weapons' if args.format=='glb' else ROOT/'exports/WPN_JI_ZM01'
out.mkdir(parents=True,exist_ok=True)
if args.format=='glb':
    bpy.ops.export_scene.gltf(filepath=str(out/'WPN_JI_ZM01.glb'),export_format='GLB',use_selection=True,use_active_scene=True,export_skins=False,export_animations=False)
if args.format=='fbx':
    write_fbx_materials(list(weapon.objects),out)
    bpy.ops.export_scene.fbx(filepath=str(out/'WPN_JI_ZM01.fbx'),use_selection=True,object_types={'MESH'},add_leaf_bones=False,
                            bake_anim=False,axis_forward='-Z',axis_up='Y',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',path_mode='COPY',embed_textures=True)
print('神将正常与觉醒、三级距离网格及独立长戟的'+args.format+'导出完成。')
