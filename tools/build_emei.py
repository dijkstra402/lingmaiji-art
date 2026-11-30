"""制作峨嵋成男剑修、守脉袍与可独立使用的云岫剑。"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from build_library import camera,instance,light,scene_settings
from emei_costume import add_costume_bones,dress
from emei_head import add_expressions,refine_head
from emei_hands import grip_rotations,refine_hands
from emei_skin import refine_skin
from emei_weapon import attach_sword,make_scabbard,make_sword,weapon_matrix
from geometry import box,collection


def secondary_actions(rig,actions,scene):
    graph=bpy.context.evaluated_depsgraph_get()
    grip=grip_rotations(rig)
    for action in actions:
        label=action.name.rsplit('_',1)[1]
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in range(1,26):
            scene.frame_set(frame)
            phase=(frame-1)/24*math.tau
            for sign,side in [(1,'L'),(-1,'R')]:
                stride=math.sin(phase)*sign if label in ['行走','奔跑'] else 0
                for region in ['front','back']:
                    for j in [0,1]:
                        name=f'cloth_{region}{j}.{side}'
                        rig.pose.bones[name].rotation_mode='QUATERNION'
                        rig.pose.bones[name].rotation_quaternion=(1,0,0,0)
                        strength=1.6 if label=='奔跑' else 1
                        rotate_world(rig,name,(1,0,0),stride*.32*strength if j==0 else max(0,-stride)*.65*strength)
                        if label=='关节检查' and side=='L' and j==1:
                            rotate_world(rig,name,(1,0,0),math.sin((frame-1)/24*math.pi)*math.radians(65))
                        if label=='倒地' and j==1:
                            rotate_world(rig,name,(1,0,0),min(1,(frame-1)/18)*.5)
                        rig.pose.bones[name].keyframe_insert('rotation_quaternion',frame=frame,group=name)
                for j in [0,1]:
                    name=f'sash{j}.{side}'
                    rig.pose.bones[name].rotation_mode='QUATERNION'
                    rig.pose.bones[name].rotation_quaternion=(1,0,0,0)
                    rotate_world(rig,name,(1,0,0),math.sin(phase)*sign*(.07 if j==0 else .10))
                    rig.pose.bones[name].keyframe_insert('rotation_quaternion',frame=frame,group=name)
            for name,rotation in grip.items():
                rig.pose.bones[name].rotation_mode='QUATERNION'
                rig.pose.bones[name].rotation_quaternion=rotation
                rig.pose.bones[name].keyframe_insert('rotation_quaternion',frame=frame,group=name)
            if label=='倒地':
                bpy.context.view_layer.update()
                lowest=[]
                for obj in rig.children:
                    evaluated=obj.evaluated_get(graph)
                    mesh=evaluated.to_mesh()
                    lowest.append(min((obj.matrix_world@v.co).z for v in mesh.vertices))
                    evaluated.to_mesh_clear()
                rig.pose.bones['root_motion'].location+=rig.data.bones['root_motion'].matrix_local.to_3x3().inverted()@Vector((0,0,-min(lowest)))
                rig.pose.bones['root_motion'].keyframe_insert('location',frame=frame,group='root_motion')
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.rotation_mode='QUATERNION'
        bone.rotation_quaternion=(1,0,0,0)
        bone.location=(0,0,0)
    scene.frame_set(1)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.name='峨嵋剑修_正面'
    scene_settings(scene)
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_四体型.blend'),link=False) as (source,target):
        target.collections=['BODY_AdultMale']
        target.actions=[name for name in source.actions if name.startswith('BODY_AdultMale_Rig_')]
    library=collection('峨嵋_资产库')
    c=target.collections[0]
    library.children.link(c)
    c.name='CHR_M01_EM01'
    c['名称']='峨嵋守脉剑修'
    c['状态']='待近景与动作美术验收'
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.name=c.name+'_Rig'
    add_costume_bones(rig)
    mats={key:bpy.data.materials[key] for key in ['ivory','jade_cloth','blue_cloth','gold','jade','leather','hair','eyebrow']}
    for key,label,color in [('moon_silk','峨嵋_月白绢',(.68,.72,.70)),('mountain_blue','峨嵋_青黛绫',(.025,.12,.145)),('ink_cloth','峨嵋_墨青内衫',(.018,.035,.045))]:
        mat=mats['ivory'].copy()
        mat.name=label
        texture=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
        pixels=np.array(texture.image.pixels[:],dtype=np.float32).reshape(256,256,4)
        grain=1+(pixels[:,:,0]/float(np.mean(pixels[:,:,0]))-1)*.28
        pixels[:,:,:3]=np.clip(np.array(color)[None,None,:]**(1/2.2)*grain[:,:,None],0,1)
        image=bpy.data.images.new(label+'_织理',256,256,alpha=False)
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        texture.image=image
        mats[key]=mat
    for key,color,roughness in [('steel',(.48,.57,.59),.24),('silver',(.38,.43,.44),.32)]:
        mat=bpy.data.materials.new('峨嵋_'+key)
        mat.use_nodes=True
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Metallic'].default_value=.85
        shader.inputs['Roughness'].default_value=roughness
        mats[key]=mat
    dress(c,rig,mats)
    under=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_'))
    under.vertex_groups['服装可见区域'].add([v.index for v in under.data.vertices if .285<v.co.z<1.0],1,'REPLACE')
    refine_head(c,rig,mats)
    refine_hands(c,rig)
    refine_skin(c)
    sword=make_sword(library,mats)
    hand=rig.data.bones['weapon_hand.R']
    matrix=weapon_matrix(hand.head_local+(hand.tail_local-hand.head_local).normalized()*.075,hand.tail_local-hand.head_local)
    attach_sword(sword,c,rig,matrix,'weapon_hand.R')
    back=rig.data.bones['weapon_back']
    make_scabbard(c,rig,mats,weapon_matrix(back.head_local,back.tail_local-back.head_local),'weapon_back')
    for action in target.actions:
        action.name=rig.name+'_'+action.name.rsplit('_',1)[1]
        action.use_fake_user=True
    print('守脉袍分层、云山绣纹与云岫剑已制作，正在检查动作裁片。',flush=True)
    secondary_actions(rig,target.actions,scene)
    expressions=add_expressions(rig,target.actions,scene)
    floor=collection('峨嵋_展示')
    box('展示台',(0,0,-.05),(6,6,.08),mats['leather'],floor,.012)
    instance(c,(0,0,0),target=floor)
    library_layer=scene.view_layers[0].layer_collection.children[library.name]
    library_layer.exclude=True
    camera('峨嵋正面相机',(3.0,-6.0,2.9),(0,0,1.0),82)
    light('峨嵋主光',(-3,-4,5),650,(1,.89,.77),3)
    light('峨嵋补光',(3,-2,3),160,(.7,.82,1),3)
    light('峨嵋轮廓光',(2,3,4),800,(.55,.76,1),3)
    for name,position,target_point,lens in [('峨嵋剑修_背面',(-2.7,5.5,2.8),(0,0,1.0),82),
                                          ('峨嵋剑修_上身',(1.8,-3.6,1.95),(0,0,1.37),95),
                                          ('峨嵋剑修_腰绣',(1.4,-3.0,1.1),(0,-.05,.69),100),
                                          ('峨嵋剑修_头脸',(.32,-1.1,1.75),(0,-.04,1.72),70),
                                          ('峨嵋剑修_侧脸',(.95,-.35,1.75),(0,-.02,1.71),70)]:
        new=bpy.data.scenes.new(name)
        bpy.context.window.scene=new
        scene_settings(new)
        new.collection.children.link(floor)
        camera(name+'_相机',position,target_point,lens)
        light(name+'_主光',(-3,-4,5),650,(1,.89,.77),3)
        light(name+'_轮廓光',(2,3,4),850,(.55,.76,1),3)
    edit=bpy.data.scenes.new('峨嵋剑修_编辑')
    edit.collection.children.link(c)
    scene_settings(edit)
    bpy.context.window.scene=edit
    camera('峨嵋编辑相机',(2,-4,2.5),(0,0,1.0),60)
    weapon_scene=bpy.data.scenes.new('云岫剑_编辑')
    weapon_scene.collection.children.link(sword)
    scene_settings(weapon_scene)
    bpy.context.window.scene=weapon_scene
    camera('云岫剑相机',(.8,-2.4,.35),(0,0,.35),55)
    light('云岫剑主光',(-2,-3,4),450,(1,.9,.8),3)
    light('云岫剑轮廓光',(2,2,3),500,(.6,.8,1),3)
    bpy.context.window.scene=scene
    rig.animation_data_create()
    rig.animation_data.action=bpy.data.actions[rig.name+'_站立']
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    scene.frame_set(1)
    grip=(rig.pose.bones['wrist.R'].head+rig.pose.bones['finger3-3.R'].tail)/2
    left=rig.pose.bones['finger3-1.L'].head
    for name,position,target_point in [('峨嵋剑修_握剑',grip+Vector((-.12,-.42,.23)),grip),
                                       ('峨嵋剑修_手背',left+Vector((.38,.04,.27)),left),
                                       ('峨嵋剑修_云履',(.75,-1.1,.44),(.10,-.04,.15))]:
        new=bpy.data.scenes.new(name)
        bpy.context.window.scene=new
        scene_settings(new)
        new.render.resolution_x=960
        new.render.resolution_y=960
        new.collection.children.link(floor)
        camera(name+'_相机',position,target_point,70)
        light(name+'_主光',(-2,-3,4),450,(1,.9,.8),2)
        light(name+'_补光',(2,2,3),350,(.7,.8,1),2)
    bpy.context.window.scene=scene
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'),compress=True)
    manifest={'角色':c.name,'名称':c['名称'],'骨骼数':len(rig.data.bones),'人体基础':'BODY_AdultMale',
              '服装':'月白守脉袍','武器':sword.name,'新增关节':'前后袍片、袖肘支撑、飘带、发束、手部持剑与背鞘挂点',
              '动作':[a.name.rsplit('_',1)[1] for a in [*target.actions,*expressions]],
              '头脸':'眉丝、自然闭唇、口腔、侧扫束发及七处发束关节',
              '部位':['上衣','腰带','下装','鞋','武器'],'状态':'待近景与动作美术验收'}
    (ROOT/'catalogs/emei.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print('峨嵋成男剑修和独立云岫剑源文件已保存。')


if __name__=='__main__':
    main()
