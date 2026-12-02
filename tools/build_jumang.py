"""制作句芒春木神君、独立枝叶衣冠与带八处关节的觉醒青羽。"""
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
from jumang_costume import materials,ornaments
from jumang_wings import make_wings


def prepare():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_玄冥.blend'))
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.data.scenes['玄冥_编辑']
    scene.name='句芒_编辑'
    bpy.context.window.scene=scene
    c=bpy.data.collections['GOD_XM']
    c.name='GOD_JM'
    c['名称']='句芒'
    c['类型']='木系治疗神灵'
    c['状态']='待近景与动作美术验收'
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.name='GOD_JM_Rig'
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    crown=[c.objects['玄冥饰_寒银冠箍'].data.vertices[4*128+i].co.copy() for i in range(128)]
    shoulders={side:[v.co.copy() for v in c.objects['玄冥饰_三叠冰肩.'+side].data.vertices] for side in ['L','R']}
    for obj in list(c.objects):
        if obj.name.startswith('玄冥饰_') and not obj.name.startswith(('玄冥饰_玄水腰佩','玄冥饰_胸前寒璧')):
            bpy.data.objects.remove(obj,do_unlink=True)
            continue
        if obj.type=='MESH':
            obj.name=obj.name.replace('玄冥衣_','句芒衣_').replace('玄冥履_','句芒履_').replace('玄冥发_','句芒发_').replace('玄冥饰_','句芒饰_').replace('玄水腰佩','春水腰佩').replace('胸前寒璧','胸前春璧')
    old=bpy.data.collections['GOD_XM_AWK']
    for obj in list(old.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.collections.remove(old)
    for bone in rig.data.bones:
        if bone.name.startswith('ice_shoulder'):
            bone.name=bone.name.replace('ice_shoulder','leaf_shoulder')
    for action in list(bpy.data.actions):
        label=action.name.rsplit('_',1)[1]
        if label in ['冰封','寒潮','冰狱']:
            bpy.data.actions.remove(action)
            continue
        action.name=rig.name+'_'+label
        action.use_fake_user=True
    bpy.context.view_layer.update()
    return scene,c,rig,crown,shoulders


def identity(c):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    points=np.asarray([v.co[:] for v in body.data.vertices])
    x,y,z=points.T
    jaw=np.exp(-((z-1.605)/.025)**2)*np.clip((abs(x)-.025)/.035,0,1)*np.clip((-.075-y)/.035,0,1)
    for field in [np.maximum((abs(x)-.050)/.012,(abs(z-1.620)-.028)/.012),
                  np.maximum((abs(abs(x)-.033)-.028)/.010,(abs(z-1.7025)-.031)/.012)]:
        t=np.clip(field,0,1)
        jaw*=t*t*(3-2*t)
    shift=np.column_stack((np.sign(x)*.0015*jaw,-.00045*jaw,np.zeros(len(points))))
    for key in body.data.shape_keys.key_blocks:
        values=np.asarray([v.co[:] for v in key.data])
        key.data.foreach_set('co',(values+shift).astype(np.float32).ravel())
    body.data.vertices.foreach_set('co',(points+shift).astype(np.float32).ravel())
    body.data.update()
    body.data.materials[0].name='句芒_春和肤色'
    for item in body.data.color_attributes['面部艺术色'].data:
        item.color=(*[v*f for v,f in zip(item.color[:3],(.98/.93,1/.95,.95))],1)
    eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
    eyes.data.materials[0].name='句芒_木碧眼球'
    image=eyes.data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
    pixels=np.asarray(image.pixels[:],dtype=np.float32).reshape(image.size[1],image.size[0],4)
    yy,xx=np.mgrid[:image.size[1],:image.size[0]]
    xx,yy=(xx+.5)/image.size[0],(yy+.5)/image.size[1]
    for cx,cy in [(.2915,.2915),(.7065,.7015)]:
        radius=np.sqrt((xx-cx)**2+(yy-cy)**2)/.101
        mask=(radius>.31)&(radius<.98)
        tone=pixels[mask,:3].mean(axis=1)
        pixels[mask,:3]=np.column_stack((.055+tone*.22,.09+tone*.44,.045+tone*.18))
    image.name='句芒_木碧虹膜'
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    processed=set()
    for name,label in [('玄冥_霜发','句芒_栗墨束发'),('玄冥_霜发绒层','句芒_发际绒层')]:
        mat=bpy.data.materials[name]
        mat.name=label
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=.55
        shader.inputs['Specular IOR Level'].default_value=.13
        image=shader.inputs['Base Color'].links[0].from_node.image
        if image in processed:
            continue
        pixels=np.asarray(image.pixels[:],dtype=np.float32).reshape(image.size[1],image.size[0],4)
        grain=np.clip(pixels[:,:,:3].mean(axis=2)/pixels[:,:,:3].mean(),.65,1.25)
        pixels[:,:,:3]=np.asarray((.035,.025,.013))*grain[:,:,None]
        image.name='句芒_栗墨发丝'
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        processed.add(image)
    eyebrow=bpy.data.materials['eyebrow'].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
    pixels=np.asarray(eyebrow.pixels[:],dtype=np.float32).reshape(eyebrow.size[1],eyebrow.size[0],4)
    grain=np.clip(pixels[:,:,:3].mean(axis=2)/pixels[:,:,:3].mean(),.7,1.2)
    pixels[:,:,:3]=np.asarray((.08,.07,.045))*grain[:,:,None]
    eyebrow.name='句芒_细眉图集'
    eyebrow.pixels.foreach_set(pixels.ravel())
    eyebrow.pack()
    for node in body.data.materials[0].node_tree.nodes:
        if node.type=='TEX_IMAGE' and node.image.name.startswith('玄冥_'):
            node.image.name=node.image.name.replace('玄冥_','句芒_')
    bpy.context.view_layer.update()


def actions(rig,scene):
    for action in list(bpy.data.actions):
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for bone in [b for b in rig.pose.bones if b.name.startswith('wing_')]:
            bone.rotation_mode='QUATERNION'
            bone.matrix_basis.identity()
            for frame in [1,25]:
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                bone.keyframe_insert('location',frame=frame,group=bone.name)
    for label in ['万木生','藤甲','枝缠']:
        rig.animation_data_clear()
        for frame in range(1,26):
            strength=math.sin((frame-1)/24*math.pi)**2
            for bone in rig.pose.bones:
                bone.matrix_basis.identity()
                bone.rotation_mode='QUATERNION'
            for side,sign in [('L',1),('R',-1)]:
                rotate_world(rig,'upperarm01.'+side,(0,1,0),sign*.314)
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.1)
                upper=-.30 if label=='万木生' else -.18 if label=='藤甲' else -.42 if side=='R' else -.12
                lower=-.60 if label=='万木生' else -.48 if label=='藤甲' else -.42 if side=='R' else -.30
                rotate_world(rig,'upperarm01.'+side,(1,0,0),upper*strength)
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),lower*strength)
                rotate_world(rig,'wrist.'+side,(0,0,1),sign*(.18 if label=='藤甲' else .10)*strength)
                rotate_world(rig,'wing_root.'+side,(0,0,1),sign*.10*strength)
                rotate_world(rig,'wing_arm.'+side,(0,0,1),-sign*.065*strength)
                rotate_world(rig,'wing_hand.'+side,(0,0,1),sign*.045*strength)
                rotate_world(rig,'wing_tip.'+side,(0,0,1),-sign*.035*strength)
            rotate_world(rig,'spine02',(0,0,1),(.025 if label=='枝缠' else 0)*strength)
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
    scene,c,rig,crown,shoulders=prepare()
    identity(c)
    mats=materials(c)
    ornaments(c,rig,mats,crown,shoulders)
    for obj in c.objects:
        if obj.type!='MESH':
            continue
        if obj.name.startswith(('句芒衣_交领上衣','句芒衣_双层交领','句芒衣_独立袍片_','句芒衣_双飘带','句芒冠_十五片春叶','句芒肩_十五片叠叶')):
            obj['运行时保留薄层']=True
        if obj.name.startswith(('句芒衣_春流绣_','句芒履_纳底针脚','句芒履_拼缝针脚','句芒履_压边')):
            obj['远景移除']=True
        if obj.name.startswith(('句芒衣_袖口缉线','句芒衣_领边金线','句芒衣_袍片锁边','句芒衣_飘带缉线','句芒衣_束腰边嵌','句芒衣_春流绣_','句芒履_纳底针脚','句芒履_拼缝针脚')):
            obj['运行时整理线段']=True
    awakening=collection('GOD_JM_AWK')
    awakening['名称']='句芒·万木羽相'
    make_wings(awakening,rig)
    for obj in awakening.objects:
        obj.hide_set(True)
        obj.hide_render=True
    actions(rig,scene)
    for obj in list(scene.objects):
        if obj.type in ['CAMERA','LIGHT']:
            bpy.data.objects.remove(obj,do_unlink=True)
    camera('句芒编辑相机',(2.7,-5.8,2.8),(0,0,1.10),72)
    light('句芒柔光',(-2,-3,4),500,(1,.96,.85),2.5)
    light('句芒轮廓光',(2,2,3),550,(.70,.9,.78),2.5)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/灵脉纪_句芒.blend'),compress=True)
    catalog={'标识':'GOD_JM','名称':'句芒','属性':'木','定位':'治疗','获取':'主线C3神迹任务，五方神任选其一',
             '策划来源':'dijkstra402/xianxia-online@94c86439，原策划第1856及1884行',
             '造型选择':'春木神君、栗墨长发、双藤五枝冠、叠叶肩饰、松叶交领锦与春水碧玉佩',
             '神技动作':['万木生','藤甲','枝缠'],'觉醒':'万木羽相（美术命名），共享身体与八关节羽翼',
             '武器':None,'骨骼数':len(rig.data.bones),'基础网格数':sum(o.type=='MESH' for o in c.objects),
             '羽片数':192,'羽轴数':48,'状态':'待近景与动作美术验收'}
    (ROOT/'catalogs/jumang.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
    print('句芒完整人物、独立枝叶衣冠、三神技与八关节觉醒羽翼源文件已保存。',flush=True)


if __name__=='__main__':
    main()
