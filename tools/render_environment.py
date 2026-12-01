"""直接从场景游戏文件生成静音预览，按真实尺寸自动取景。"""
import argparse
import json
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_library import camera,light,scene_settings
from geometry import box

entries=[row for row in json.loads((ROOT/'catalogs/batch01.json').read_text())['资产'] if row['骨骼数']==0]
parser=argparse.ArgumentParser()
parser.add_argument('--asset',choices=[row['标识'] for row in entries],default='SM_Roof')
parser.add_argument('--format',choices=['glb','fbx'],default='glb')
parser.add_argument('--view',choices=['full','front','eave','underside','foliage'],default='full')
parser.add_argument('--normal-off',action='store_true',help='关闭图片法线，检查轮廓与着色伪影')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
path=ROOT/'assets/runtime/environment'/(args.asset+'.glb') if args.format=='glb' else ROOT/'exports/environment'/args.asset/(args.asset+'.fbx')
if not path.is_file():
    parser.error('缺少游戏模型，请先运行 tools/export_batch.py 生成对应格式。')
bpy.ops.wm.read_factory_settings(use_empty=True)
if args.format=='glb':
    bpy.ops.import_scene.gltf(filepath=str(path))
if args.format=='fbx':
    bpy.ops.import_scene.fbx(filepath=str(path))
if args.normal_off:
    for material in bpy.data.materials:
        for node in material.node_tree.nodes:
            if node.type=='NORMAL_MAP':
                node.inputs['Strength'].default_value=0
bpy.context.view_layer.update()
points=[obj.matrix_world@v.co for obj in bpy.context.scene.objects if obj.type=='MESH' for v in obj.data.vertices]
floor_z=min(p.z for p in points)
if args.view=='eave':
    points=[obj.matrix_world@v.co for obj in bpy.context.scene.objects if obj.type=='MESH' and obj.name.startswith('青云檐端_') for v in obj.data.vertices]
    if not points:
        parser.error('檐口近景适用于带青云分片瓦的建筑。')
    max_x=max(p.x for p in points)
    min_y=min(p.y for p in points)
    points=[p for p in points if p.x>max_x-.08 and p.y<min_y+.65]
if args.view=='underside':
    points=[obj.matrix_world@v.co for obj in bpy.context.scene.objects if obj.type=='MESH' and obj.name.startswith('青云木构_') for v in obj.data.vertices]
    if not points:
        parser.error('檐下近景适用于带青云椽檩的建筑。')
if args.view=='foliage':
    leaf_points=[obj.matrix_world@v.co for obj in bpy.context.scene.objects if obj.type=='MESH' and obj.name.startswith('草木_闭合叶片') for v in obj.data.vertices]
    if not leaf_points:
        parser.error('枝叶近景适用于带闭合叶片的草木。')
    anchor=max(leaf_points,key=lambda p:p.dot(Vector((1.4,-1.8,1.2))))
    points=[p for p in points if (p-anchor).length<.32]
low=Vector(tuple(min(p[axis] for p in points) for axis in range(3)))
high=Vector(tuple(max(p[axis] for p in points) for axis in range(3)))
center=(low+high)/2
size=max(high-low)
scene=bpy.context.scene
scene.name=next(row['名称'] for row in entries if row['标识']==args.asset)+'_游戏文件预览'
scene_settings(scene)
material=bpy.data.materials.new('预览背景')
material.use_nodes=True
shader=material.node_tree.nodes.get('Principled BSDF')
shader.inputs['Base Color'].default_value=(.055,.065,.065,1)
shader.inputs['Roughness'].default_value=.9
box('预览地面',(center.x,center.y,floor_z-.0205),(size*8,size*8,.04),material,scene.collection,.005)
direction=Vector({'full':(1.4,-1.8,1.2),'front':(0,-1,.03),'eave':(1.8,-1.4,.7),'underside':(1.4,-1.8,-.5),'foliage':(1.4,-1.8,1.2)}[args.view]).normalized()
camera('场景模块相机',center+direction*size*2,center,58)
corners=[Vector((x,y,z)) for x in [low.x,high.x] for y in [low.y,high.y] for z in [low.z,high.z]]
frame=scene.camera.data.view_frame(scene=scene)
tan_x=max(abs(p.x/p.z) for p in frame)
tan_y=max(abs(p.y/p.z) for p in frame)
rotation=scene.camera.rotation_euler.to_quaternion().inverted()
local=[rotation@(p-center) for p in corners]
distance=max(p.z+max(abs(p.x)/(tan_x*.90),abs(p.y)/(tan_y*.90)) for p in local)
scene.camera.location=center+direction*distance
bpy.context.view_layer.update()
assert all(.049<p.x<.951 and .049<p.y<.951 and p.z>0 for p in [world_to_camera_view(scene,scene.camera,v) for v in corners]),'场景模块取景超出画面'
for name,direction,power,color in [('场景主光',(-1.2,-1.4,1.8),100,(1,.88,.72)),('场景轮廓光',(1,1,1.4),130,(.55,.78,1))]:
    light(name,center+Vector(direction)*size,power*size*size,color,size)
    obj=bpy.data.objects[name]
    obj.rotation_euler=(center-obj.location).to_track_quat('-Z','Y').to_euler()
scene.cycles.samples=16
scene.render.resolution_percentage=80
(ROOT/'preview').mkdir(exist_ok=True)
scene.render.filepath=str(ROOT/'preview'/('environment-'+args.asset+'-'+args.format+('' if args.view=='full' else '-'+args.view)+('-no-normal' if args.normal_off else '')+'.jpg'))
bpy.ops.render.render(write_still=True)
print('场景游戏文件静音预览已生成：'+args.asset+'。')
