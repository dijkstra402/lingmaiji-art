"""制作蓐收金系防御神、守衡盾和三关节悬衡觉醒。"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from build_library import camera,light
from geometry import collection
from guardian_tailoring import bake_shoulders
from rushou_armor import crown_and_badge,materials
from rushou_balance import make_balance
from rushou_belt import tailor_waist
from rushou_shield import make_shield
from rushou_shoulders import tailor_shoulders
from zhurong_costume import reference
from zhurong_face import refine_brows
from zhurong_hair import refine_hair


def prepare():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_玄冥.blend'))
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.data.scenes['玄冥_编辑']
    scene.name='蓐收_编辑'
    bpy.context.window.scene=scene
    c=bpy.data.collections['GOD_XM']
    c.name='GOD_RS'
    c['名称']='蓐收'
    c['类型']='金系防御神灵'
    c['状态']='待近景与动作美术验收'
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.name='GOD_RS_Rig'
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    remove=('玄冥衣_独立袍片_','玄冥衣_袍片锁边','玄冥衣_双飘带','玄冥衣_飘带缉线','玄冥衣_束腰','玄冥衣_双层交领','玄冥衣_领边金线','玄冥衣_水纹绣_')
    for obj in list(c.objects):
        if obj.name=='玄冥饰_寒银冠箍':
            obj.name='蓐收冠_兽耳冠箍'
            continue
        if obj.name.startswith(('玄冥饰_',*remove)):
            bpy.data.objects.remove(obj,do_unlink=True)
            continue
        if obj.type=='MESH':
            obj.name=obj.name.replace('玄冥衣_','蓐收衣_').replace('玄冥履_','蓐收履_').replace('玄冥发_','蓐收发_')
    old=bpy.data.collections['GOD_XM_AWK']
    for obj in list(old.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.collections.remove(old)
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for bone in list(rig.data.edit_bones):
        if bone.name.startswith('ice_shoulder'):
            rig.data.edit_bones.remove(bone)
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    for action in list(bpy.data.actions):
        label=action.name.rsplit('_',1)[1]
        if label in ['冰封','寒潮','冰狱']:
            bpy.data.actions.remove(action)
            continue
        action.name=rig.name+'_'+label
        action.use_fake_user=True
    excluded=('神将甲_三山镇脉纹','神将甲_镇脉圆印','神将甲_胸甲如意云錾纹','神将甲_镇关腰牌','神将甲_腰牌黄玉')
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_镇脉神将.blend')) as (source,target):
        target.objects=[n for n in source.objects if n.startswith('神将甲_') and not n.startswith(excluded)]
    for obj in target.objects:
        c.objects.link(obj)
        obj.parent=rig
        obj.name=obj.name.replace('神将甲_','蓐收甲_')
        for modifier in obj.modifiers:
            if modifier.type=='ARMATURE':
                modifier.object=rig
    for obj in list(bpy.data.objects):
        if obj.type=='ARMATURE' and obj!=rig:
            bpy.data.objects.remove(obj,do_unlink=True)
    for action in list(bpy.data.actions):
        if not action.name.startswith(rig.name+'_'):
            bpy.data.actions.remove(action)
    bpy.context.view_layer.update()
    return scene,c,rig


def identity(c):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    points=np.asarray([v.co[:] for v in body.data.vertices])
    x,y,z=points.T
    jaw=np.exp(-((z-1.603)/.030)**2)*np.clip((abs(x)-.020)/.040,0,1)*np.clip((-.075-y)/.040,0,1)
    for field in [np.maximum((abs(x)-.050)/.012,(abs(z-1.620)-.028)/.012),np.maximum((abs(abs(x)-.033)-.028)/.010,(abs(z-1.7025)-.031)/.012)]:
        t=np.clip(field,0,1)
        jaw*=t*t*(3-2*t)
    shift=np.column_stack((np.sign(x)*.0035*jaw,-.0006*jaw,np.zeros(len(points))))
    for key in body.data.shape_keys.key_blocks:
        key.data.foreach_set('co',(np.asarray([v.co[:] for v in key.data])+shift).astype(np.float32).ravel())
    body.data.vertices.foreach_set('co',(points+shift).astype(np.float32).ravel())
    body.data.update()
    body.data.materials[0].name='蓐收_暖玉肤色'
    for value in body.data.color_attributes['面部艺术色'].data:
        value.color=(*[v*f for v,f in zip(value.color[:3],(1/.93,.97/.95,.92))],1)
    eye=next(o for o in c.objects if o.name.startswith('双眼_')).data.materials[0]
    eye.name='蓐收_琥珀眼球'
    image=eye.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
    pixels=np.asarray(image.pixels[:],dtype=np.float32).reshape(image.size[1],image.size[0],4)
    yy,xx=np.mgrid[:image.size[1],:image.size[0]]
    xx,yy=(xx+.5)/image.size[0],(yy+.5)/image.size[1]
    for cx,cy in [(.2915,.2915),(.7065,.7015)]:
        radius=np.sqrt((xx-cx)**2+(yy-cy)**2)/.101
        mask=(radius>.31)&(radius<.98)
        tone=pixels[mask,:3].mean(axis=1)
        pixels[mask,:3]=np.column_stack((.16+tone*.62,.065+tone*.25,.018+tone*.065))
    image.name='蓐收_琥珀虹膜'
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    for old,new in [('玄冥_霜发','蓐收_银灰束发'),('玄冥_霜发绒层','蓐收_发际绒层')]:
        bpy.data.materials[old].name=new
    for image in bpy.data.images:
        if image.name.startswith('玄冥_'):
            image.name=image.name.replace('玄冥_','蓐收_')


def actions(rig,scene):
    controls=[rig.pose.bones[n] for n in ['shield_mount.L','balance_beam','balance_pan.L','balance_pan.R']]
    for action in list(bpy.data.actions):
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for bone in controls:
            bone.rotation_mode='QUATERNION'
            bone.matrix_basis.identity()
            for frame in [1,25]:
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)
    for label in ['金身','反锋','天秤']:
        rig.animation_data_clear()
        for frame in range(1,26):
            strength=math.sin((frame-1)/24*math.pi)**2
            for bone in rig.pose.bones:
                bone.matrix_basis.identity()
                bone.rotation_mode='QUATERNION'
            for side,sign in [('L',1),('R',-1)]:
                rotate_world(rig,'upperarm01.'+side,(0,1,0),sign*(.314-(.12*strength if label=='天秤' else 0)))
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.1)
                upper=(-.20 if side=='L' else -.18) if label=='金身' else (-.36 if side=='L' else -.30) if label=='反锋' else -.12
                lower=(-.50 if side=='L' else -.25) if label=='金身' else (-.45 if side=='L' else -.40) if label=='反锋' else -.32
                rotate_world(rig,'upperarm01.'+side,(1,0,0),upper*strength)
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),lower*strength)
            rotate_world(rig,'spine02',(0,0,1),(-.025 if label=='反锋' else 0)*strength)
            tilt=(.065 if label=='天秤' else -.045 if label=='反锋' else .035)*strength
            rotate_world(rig,'balance_beam',(0,1,0),tilt)
            for side in ['L','R']:
                rotate_world(rig,'balance_pan.'+side,(0,1,0),-tilt)
            rig['合睑贴合']=0.
            rig.keyframe_insert(data_path='["合睑贴合"]',frame=frame,group='眼睑矫正')
            for bone in rig.pose.bones:
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)
        rig.animation_data.action.name=rig.name+'_'+label
        rig.animation_data.action.use_fake_user=True
    bake_shoulders(rig,scene)
    rig.animation_data_create()
    rig.animation_data.action=bpy.data.actions[rig.name+'_站立']
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    scene.frame_set(1)


def main():
    scene,c,rig=prepare()
    identity(c)
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    donor,project,skin,_,_=reference(body,rig)
    refine_brows(c,rig,skin,project,silver=True)
    refine_hair(c,rig,donor,skin,project,silver=True)
    root=c.objects['蓐收发_汇束发根']
    lift=max(skin.ray_cast((v.co.x,v.co.y,2),(0,0,-1),.5)[0].z+.0015-v.co.z for v in root.data.vertices)
    for vertex in root.data.vertices:
        vertex.co.z+=lift
    root.data.update()
    root.vertex_groups.clear()
    root.vertex_groups.new(name='head').add(list(range(len(root.data.vertices))),1,'REPLACE')
    root['头皮承托调整米']=float(lift)
    data=donor.data
    bpy.data.objects.remove(donor,do_unlink=True)
    bpy.data.meshes.remove(data)
    mats=materials(c)
    tailor_shoulders(c,rig,mats)
    tailor_waist(c,rig,mats)
    crown_and_badge(c,rig,mats)
    weapon,_=make_shield(c,rig,mats)
    awake=collection('GOD_RS_AWK')
    awake['名称']='蓐收·玄衡金身'
    make_balance(awake,rig,mats)
    for obj in awake.objects:
        obj.hide_set(True)
        obj.hide_render=True
    for obj in c.objects:
        if obj.type!='MESH':
            continue
        if obj.name.startswith(('蓐收衣_交领上衣','蓐收甲_跨肩承重革带')):
            obj['运行时保留薄层']=True
        if obj.name.startswith(('蓐收甲_裙甲压线包边','蓐收衣_袖口缉线','蓐收衣_领口缉线','蓐收履_纳底针脚','蓐收履_拼缝针脚')):
            obj['运行时整理线段']=True
        if obj.name.startswith(('蓐收履_纳底针脚','蓐收履_拼缝针脚','守衡盾_四十八段内缘回纹','守衡盾_六道回云錾纹')):
            obj['远景移除']=True
    actions(rig,scene)
    for obj in list(scene.objects):
        if obj.type in ['CAMERA','LIGHT']:
            bpy.data.objects.remove(obj,do_unlink=True)
    camera('蓐收编辑相机',(2.7,-5.8,2.8),(0,0,1.10),72)
    light('蓐收柔光',(-2,-3,4),500,(1,.96,.85),2.5)
    light('蓐收轮廓光',(2,2,3),550,(.85,.9,1),2.5)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/灵脉纪_蓐收.blend'),compress=True)
    catalog={'标识':'GOD_RS','名称':'蓐收','属性':'金','定位':'防御','获取':'主线C3神迹任务，五方神任选其一',
             '策划来源':'dijkstra402/xianxia-online@94c86439，原策划第1857及1884行',
             '造型选择':'银发重甲神将、双锋兽耳冠、兽面锻金甲、守衡前臂盾与悬衡金轮',
             '腰带构造':'三组贯穿叠层调节孔、方衡扣针、双道鞍缝、二十片吊甲革袢及四十枚双端铆接',
             '兽面构造':'连续铸坯、眉鼻口凹凸、鼻孔口缝镶刻、圆钝鎏边回纹与渐收獠牙；胸盾共用',
             '眉发构造':'1024×512银灰眉图、288根渐细眉丝、64束梳发、八束耳侧鬓发、320根发际细丝与分层银发色',
             '肩甲构造':'分层实厚锻板、三十条叠层贯穿铆孔轴、三十枚锻制铆扣、十八道贴合回云鎏饰；同侧上臂承托',
             '神技动作':['金身','反锋','天秤'],'觉醒':'玄衡金身（美术命名），共享身体与三关节悬衡',
             '武器':weapon.name,'骨骼数':len(rig.data.bones),'基础网格数':sum(o.type=='MESH' for o in c.objects),
             '闭合链环数':232,'状态':'待近景与动作美术验收'}
    (ROOT/'catalogs/rushou.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
    print('蓐收重甲、独立守衡盾、三神技与悬衡觉醒源文件已保存，等待近景与真实动作检查。',flush=True)


if __name__=='__main__':
    main()
