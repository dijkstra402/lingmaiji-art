"""生成可编辑资产库和本地检查场景。"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from characters import make_character
from environment import build_environment
from geometry import box, collection
from materials import create_materials


def instance(c,position,scale=1,rotation=0,target=None):
    obj=bpy.data.objects.new(c.name+'_实例',None)
    obj.instance_type='COLLECTION'
    obj.instance_collection=c
    obj.location=position
    obj.scale=(scale,scale,scale)
    obj.rotation_euler.z=rotation
    (target or bpy.context.scene.collection).objects.link(obj)
    return obj


def camera(name,position,target,lens=48):
    data=bpy.data.cameras.new(name)
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location=position
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    data.lens=lens
    bpy.context.scene.camera=obj
    return obj


def light(name,position,energy,color,size):
    data=bpy.data.lights.new(name,'AREA')
    data.energy=energy
    data.color=color
    data.shape='DISK'
    data.size=size
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location=position
    obj.rotation_euler=(-obj.location+Vector((0,0,1))).to_track_quat('-Z','Y').to_euler()


def scene_settings(scene):
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=1
    scene.render.engine='CYCLES'
    scene.cycles.samples=32
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1440
    scene.render.resolution_y=1080
    scene.render.resolution_percentage=100
    scene.world=bpy.data.worlds.new(scene.name+'_环境')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.22,.29,.31,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.30
    scene.view_settings.view_transform='AgX'
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.quality=88
    scene.render.film_transparent=False
    scene.render.fps=24
    scene.frame_end=48


def make_actions(rig):
    poses={
        '关节检查':{'shin.L':(math.radians(65),0,0),'forearm.L':(math.radians(-65),0,0),
                    'upper_arm.R':(0,math.radians(25),math.radians(15)),'head':(0,0,math.radians(18)),
                    'robe.L':(math.radians(14),0,0)},
        '握剑':{f'finger{i}.{j}.R':(math.radians(50),0,0) for i in range(5) for j in range(3)},
        '迈步':{'thigh.L':(math.radians(22),0,0),'thigh.R':(math.radians(-20),0,0),
                'shin.L':(math.radians(32),0,0),'robe.L':(math.radians(-12),0,0),
                'robe.R':(math.radians(12),0,0),'upper_arm.L':(math.radians(-12),0,0),
                'upper_arm.R':(math.radians(12),0,0)},
    }
    for label,pose in poses.items():
        rig.animation_data_clear()
        for frame in [1,24,48]:
            for key,rotation in pose.items():
                b=rig.pose.bones[key]
                b.rotation_mode='XYZ'
                b.rotation_euler=rotation if frame==24 else (0,0,0)
                b.keyframe_insert(data_path='rotation_euler',frame=frame,group=key)
        action=rig.animation_data.action
        action.name=rig.name+'_'+label
        action.use_fake_user=True
    rig.animation_data_clear()
    for b in rig.pose.bones:
        b.rotation_euler=(0,0,0)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--render',choices=['courtyard','characters','face','modules'])
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    main_scene=bpy.context.scene
    main_scene.name='青云庭院'
    scene_settings(main_scene)
    assets=collection('灵脉纪_资产库')
    mats=create_materials()
    characters=[]
    for key,label,kind in [('CHR_Emei','峨嵋剑修','hero'),('NPC_LuYan','陆砚','messenger'),
                            ('NPC_PeiZhao','裴照','astronomer'),('NPC_Shouxin','守心','monk')]:
        c,rig=make_character(key,label,kind,mats,assets)
        make_actions(rig)
        characters.append((c,rig))
    env=build_environment(assets,mats)
    preview=collection('庭院展示')
    box('庭院地面',(0,1,-.13),(12,12,.20),mats['earth'],preview,.03)
    for ix in range(-3,4):
        for iy in range(-4,6):
            box('青石铺路',(ix*.61,iy*.72,-.012),(.59,.70,.07),mats['stone_light'],preview,.014)
    instance(env['山门'],(0,3.5,0),target=preview)
    instance(env['亭子'],(4.0,4.8,0),.85,target=preview)
    for side in [-1,1]:
        for y in [1.8,4.8]:
            instance(env['竹丛甲'],(side*2.1,y,0),1.1,target=preview)
        instance(env['石灯'],(side*1.8,2.5,0),target=preview)
        instance(env['大岩石'],(side*2.8,1,0),.7,target=preview)
        instance(env['灌木'],(side*2.2,.4,0),1.1,target=preview)
        for y in [-1,0,1,2,3]:
            instance(env['草簇'],(side*(1.9+.1*math.sin(y)),y,0),1.5,target=preview)
    instance(characters[0][0],(0,-.3,.03),target=preview)
    camera('庭院相机',(3.0,-5.7,2.8),(0,1,1.35),47)
    light('庭院主光',(-3,-4,6),1100,(1,.83,.63),5)
    light('庭院轮廓光',(3,4,5),1450,(.50,.77,1),4)
    light('庭院补光',(1,-3,3),260,(.65,.86,1),3)
    main_scene.view_layers[0].layer_collection.children[assets.name].exclude=True
    for key in ['characters','face','modules']:
        scene=bpy.data.scenes.new({'characters':'角色检查','face':'头脸检查','modules':'模块总览'}[key])
        bpy.context.window.scene=scene
        scene_settings(scene)
        display=collection(scene.name+'_展示')
        box('检查地面',(0,0,-.08),(35,35,.12),mats['leather'],display,.02)
        light('检查主光',(-3,-4,6),950,(1,.83,.68),5)
        light('检查轮廓光',(4,3,5),1450,(.50,.78,1),3)
        light('检查填充光',(2,-4,3),300,(.7,.84,1),4)
        if key=='characters':
            for j,(c,rig) in enumerate(characters):
                instance(c,((j-1.5)*1.5,0,0),target=display)
            camera('角色检查相机',(3.3,-8,3.0),(0,0,1.0),52)
        if key=='face':
            instance(characters[0][0],(0,0,0),target=display)
            camera('头脸检查相机',(.48,-1.25,1.76),(0,-.02,1.66),80)
        if key=='modules':
            for j,c in enumerate(env.values()):
                instance(c,((j%6-2.5)*4.6,(j//6)*4.8,0),target=display)
            camera('模块检查相机',(23,-29,27),(0,9,0),45)
    bpy.context.window.scene=main_scene
    # 模型库仅存一份网格，展示场景通过集合实例引用。
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
                area.spaces.active.clip_end=500
    (ROOT/'assets').mkdir(exist_ok=True)
    output=ROOT/'assets/灵脉纪_首批资产.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    manifest=[]
    for c in assets.children:
        meshes=[o for o in c.objects if o.type=='MESH']
        rigs=[o for o in c.objects if o.type=='ARMATURE']
        manifest.append({'标识':c.name,'名称':c['名称'],'类型':c['类型'],
                         '网格数':len(meshes),'顶点数':sum(len(o.data.vertices) for o in meshes),
                         '骨骼数':sum(len(o.data.bones) for o in rigs),'状态':c['状态']})
    (ROOT/'catalogs/batch01.json').write_text(json.dumps({'资产':manifest,'共享材质数':len(mats)},ensure_ascii=False,indent=2)+'\n')
    print('已生成四位带骨骼角色和二十六项场景模块，等待可视与变形验收。')
    if args.render:
        bpy.context.window.scene=bpy.data.scenes[{'courtyard':'青云庭院','characters':'角色检查','face':'头脸检查','modules':'模块总览'}[args.render]]
        (ROOT/'preview').mkdir(exist_ok=True)
        bpy.context.scene.render.filepath=str(ROOT/'preview'/f'{args.render}.jpg')
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    main()
