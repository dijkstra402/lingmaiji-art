"""从神将源文件或实际游戏文件静音预览正常、觉醒与动作近景。"""
import argparse
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_library import camera,light,scene_settings
from geometry import box
from guardian_playback import play_action
from runtime_emei import disconnect_fbx_bones
from god_assets import GODS

parser=argparse.ArgumentParser(description='镇脉神将本地静音预览')
parser.add_argument('--asset',choices=GODS,default='guardian')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
parser.add_argument('--view',choices=['front','back','face','portrait','profile','eyes','crown','bracer','bracer-back','belt','belt-back','belt-clasp','footwear','footwear-back','armor','shoulder','grip','hand-palm','hand-back','weapon','awakening'],default='front')
parser.add_argument('--pose',choices=sorted({'站立','行走','奔跑','受击','倒地','关节检查','握拳','眨眼','微笑','凝神'}|{god['attack'] for god in GODS.values()}|{skill for god in GODS.values() for skill in god['skills']}),default='站立')
parser.add_argument('--skin-normal',choices=['on','off'],default='on',help='肤质法线着色对照')
parser.add_argument('--frame',type=int,choices=range(1,26),default=1)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
earth=args.asset=='earthgod'
god=GODS[args.asset]
title=god['title']
asset=god['id']
prefix=args.asset
if args.view=='weapon' and god['weapon'] is None:
    parser.error(god['title']+'使用双掌施法，没有独立武器。')
weapon=god['weapon'][0] if god['weapon'] else None
path=ROOT/'assets'/('灵脉纪_'+title+'.blend') if args.format=='source' else ROOT/'assets/runtime/gods'/(asset+'.glb') if args.format=='glb' else ROOT/'exports'/asset/(asset+'.fbx')
if args.view=='weapon' and args.format!='source':
    path=ROOT/'assets/runtime/weapons'/(weapon+'.glb') if args.format=='glb' else ROOT/'exports'/weapon/(weapon+'.fbx')
if not path.is_file():
    parser.error('缺少神将模型，请先制作源文件或导出对应游戏格式。')
if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(path))
    bpy.context.window.scene=bpy.data.scenes[(god['weapon'][1] if args.view=='weapon' else title)+'_编辑']
    for obj in bpy.data.collections[asset+'_AWK'].objects:
        obj.hide_render=args.view!='awakening'
        if args.view!='weapon':
            obj.hide_set(False)
if args.format=='glb':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True)
    if args.view!='weapon':
        preview=bpy.data.scenes.new('神将游戏静音预览')
        for obj in bpy.data.objects:
            if obj.type=='ARMATURE' or (obj.type=='MESH' and obj.data.name==asset+'_LOD0') or (args.view=='awakening' and obj.type=='MESH' and obj.name==asset+'_AWKFX'):
                preview.collection.objects.link(obj)
        bpy.context.window.scene=preview
if args.format=='fbx':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    for rig in [o for o in bpy.context.scene.objects if o.type=='ARMATURE']:
        disconnect_fbx_bones(rig)
    for obj in bpy.context.scene.objects:
        if obj.type!='MESH':
            continue
        obj.hide_render=obj.name.endswith(('_LOD1','_LOD2')) or (obj.name==asset+'_AWKFX' and args.view!='awakening')
scene=bpy.context.scene
if args.skin_normal=='off' and args.asset!='houtu':
    material=next(m for m in bpy.data.materials if m.name in ['镇脉_风霜肤色','镇脉_皮肤','行脚_皮肤','行脚_风霜肤色','祝融_祭火肤色','祝融_皮肤','玄冥_清寒肤色','玄冥_皮肤','句芒_春和肤色','句芒_皮肤','蓐收_暖玉肤色','蓐收_皮肤'])
    material.node_tree.nodes.get('Principled BSDF').inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=0
if args.view!='weapon':
    rig=next(o for o in scene.objects if o.type=='ARMATURE')
    play_action(rig,[o for o in scene.objects if o.type=='MESH'],args.pose,args.format)
    scene.frame_set(args.frame)
height_offset=(rig.matrix_world@rig.data.bones['eye.L'].head_local).z-1.70 if args.asset=='houtu' else 0.
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
points=[]
for obj in scene.objects:
    if obj.type!='MESH' or obj.hide_render:
        continue
    if args.view in ['face','portrait','profile','armor'] and obj.name.startswith('镇关戟_'):
        continue
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    if args.view=='shoulder':
        mesh.calc_loop_triangles()
        ids={i for t in mesh.loop_triangles if mesh.materials[t.material_index].name.split('.')[0]=='蓐收_锻金甲' for i in t.vertices}
        points.extend(obj.matrix_world@mesh.vertices[i].co for i in ids if any(obj.vertex_groups[g.group].name=='upperarm01.R' and g.weight>.999 for g in mesh.vertices[i].groups))
        evaluated.to_mesh_clear()
        continue
    if args.view in ['hand-palm','hand-back']:
        points.extend(obj.matrix_world@v.co for v in mesh.vertices if any(obj.vertex_groups[g.group].name.startswith(('wrist.','metacarpal','finger')) and obj.vertex_groups[g.group].name.endswith('.R') and g.weight>.1 for g in v.groups))
        evaluated.to_mesh_clear()
        continue
    points.extend(obj.matrix_world@v.co for v in mesh.vertices if args.view not in ['face','portrait','profile','armor'] or not any(obj.vertex_groups[g.group].name=='weapon_hand.R' and g.weight>.5 for g in v.groups))
    evaluated.to_mesh_clear()
floor=min(p.z for p in points)
if args.view in ['footwear','footwear-back']:
    ankle=rig.matrix_world@rig.pose.bones['foot.R'].head
    points=[p for p in points if (p-ankle).length<.24]
if args.view=='face':
    points=[p for p in points if abs(p.x)<.25 and 1.57+height_offset<p.z<2.17+height_offset]
if args.view in ['portrait','profile']:
    points=[p for p in points if abs(p.x)<.14 and (1.43 if earth else 1.57)+height_offset<p.z<(1.86 if earth else 1.76)+height_offset and p.y<.02]
if args.view=='eyes':
    eye=rig.matrix_world@rig.pose.bones['eye.L'].head.lerp(rig.pose.bones['eye.R'].head,.5)
    points=[p for p in points if abs(p.x-eye.x)<.078 and abs(p.z-eye.z)<.035 and p.y<eye.y+.02]
if args.view=='armor':
    points=[p for p in points if abs(p.x)<.40 and 1.02+height_offset<p.z<1.57+height_offset]
if args.view=='crown':
    points=[p for p in points if abs(p.x)<(.28 if args.asset=='jumang' else .16) and 1.755+height_offset<p.z<(2.16 if args.asset=='jumang' else 1.98)+height_offset]
if args.view=='grip':
    center=rig.matrix_world@rig.pose.bones['wrist.R'].head
    points=[p for p in points if (p-center).length<.17]
if args.view in ['bracer','bracer-back']:
    center=rig.matrix_world@rig.pose.bones['lowerarm01.R'].head.lerp(rig.pose.bones['wrist.R'].head,.70)
    points=[p for p in points if (p-center).length<.095]
if args.view in ['belt','belt-back','belt-clasp']:
    root=rig.pose.bones['root']
    center=rig.matrix_world@root.matrix@root.bone.matrix_local.inverted()@Vector((0,0,.88 if args.asset=='houtu' else 1.037+height_offset))
    points=[p for p in points if abs(p.z-center.z)<(.12 if args.asset=='houtu' else .075) and abs(p.x-center.x)<(.09 if args.view=='belt-clasp' else .25) and (args.view!='belt-clasp' or p.y<center.y-.055)]
low=Vector(tuple(min(p[axis] for p in points) for axis in range(3)))
high=Vector(tuple(max(p[axis] for p in points) for axis in range(3)))
center=(low+high)/2
size=max(high-low)
scene_settings(scene)
material=bpy.data.materials.new('神将预览背景')
material.use_nodes=True
material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.045,.05,.055,1)
material.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.9
if args.view not in ['hand-palm','hand-back','shoulder']:
    box('神将预览地面',(center.x,center.y,floor-.021),(max(8,size*6),max(8,size*6),.04),material,scene.collection,.005)
direction=Vector((-.65,2,-.2) if args.view=='bracer-back' else (.65,2,.5) if args.view in ['back','belt-back','footwear-back'] else (2,-.65,.2) if args.view=='profile' else (.18,-2,.14) if args.view in ['eyes','belt-clasp'] else (.65,-2,.5)).normalized()
if args.view=='shoulder':
    direction=Vector((-.95,-1.35,.35)).normalized()
if args.view in ['hand-palm','hand-back']:
    forward=(rig.pose.bones['finger3-1.R'].head-rig.pose.bones['wrist.R'].head).normalized()
    across=(rig.pose.bones['finger2-1.R'].head-rig.pose.bones['finger5-1.R'].head).normalized()
    dorsal=forward.cross(across).normalized()
    direction=(rig.matrix_world.to_3x3()@(dorsal*(1 if args.view=='hand-back' else -1)+forward*.12+across*.12)).normalized()
camera('神将自动取景相机',center+direction*size*2,center,65)
corners=[Vector((x,y,z)) for x in [low.x,high.x] for y in [low.y,high.y] for z in [low.z,high.z]]
frame=scene.camera.data.view_frame(scene=scene)
tan_x=max(abs(p.x/p.z) for p in frame)
tan_y=max(abs(p.y/p.z) for p in frame)
rotation=scene.camera.rotation_euler.to_quaternion().inverted()
local=[rotation@(p-center) for p in corners]
distance=max(p.z+max(abs(p.x)/(tan_x*.90),abs(p.y)/(tan_y*.90)) for p in local)
scene.camera.location=center+direction*distance
bpy.context.view_layer.update()
assert all(.049<p.x<.951 and .049<p.y<.951 and p.z>0 for p in [world_to_camera_view(scene,scene.camera,p) for p in corners]),'神将预览取景超出画面'
for name,offset,power,color in [('神将预览主光',(-1.2,-1.5,1.7),105,(1,.88,.71)),('神将预览轮廓光',(1,1.2,1.5),145,(.57,.77,1))]:
    light(name,center+Vector(offset)*size,power*size*size,color,size)
    obj=bpy.data.objects[name]
    obj.rotation_euler=(center-obj.location).to_track_quat('-Z','Y').to_euler()
scene.cycles.samples=16
scene.render.resolution_percentage=80
(ROOT/'preview').mkdir(exist_ok=True)
scene.render.filepath=str(ROOT/'preview'/(f'{prefix}-{args.format}-{args.view}-{args.pose}-{args.frame}'+('-无肤质法线' if args.skin_normal=='off' else '')+'.jpg'))
bpy.ops.render.render(write_still=True)
if args.view in ['hand-palm','hand-back']:
    rendered=bpy.data.images.load(scene.render.filepath,check_existing=False)
    pixels=np.empty(len(rendered.pixels),dtype=np.float32)
    rendered.pixels.foreach_get(pixels)
    assert float(pixels.reshape(-1,4)[:,:3].std())>.03,'手部预览被遮挡或没有显示有效模型'
    bpy.data.images.remove(rendered)
print(title+args.view+'静音预览已生成。')
