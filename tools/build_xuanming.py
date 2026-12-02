"""制作水系控制神玄冥、独立寒衣冠饰与共享身体的沧溟寒轮。"""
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
from build_library import camera,light
from geometry import collection
from guardian_tailoring import bake_shoulders
from xuanming_costume import adornments,awakening,clothe,materials


def prepare():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.data.scenes['祝融_编辑']
    scene.name='玄冥_编辑'
    bpy.context.window.scene=scene
    c=bpy.data.collections['GOD_ZR']
    c.name='GOD_XM'
    c['名称']='玄冥'
    c['类型']='水系控制神灵'
    c['状态']='待近景与动作美术验收'
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.name='GOD_XM_Rig'
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    keep=('连续人体_','双眼_','剑修口腔_','剑修眉形_','剑修眼睑_','分层束发_','训练内衫与长裤_','火祭履_')
    for obj in list(c.objects):
        if obj.type=='MESH' and not obj.name.startswith(keep):
            bpy.data.objects.remove(obj,do_unlink=True)
    old=bpy.data.collections['GOD_ZR_AWK']
    for obj in list(old.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.collections.remove(old)
    for action in list(bpy.data.actions):
        if action.name.startswith('GOD_ZR_Rig_'):
            label=action.name.rsplit('_',1)[1]
            if label in ['炎爆','火环','焚天']:
                bpy.data.actions.remove(action)
                continue
            action.name=rig.name+'_'+label
            action.use_fake_user=True
    excluded=('守脉袍_双层交领','守脉袍_领边金线','守脉袍_交领上衣','守脉袍_宽袖.','守脉袍_后肩覆片','守脉袍_云肩缉边','守脉袍_云履','守脉袍_护山剑纹','守脉袍_门徽金绣','守脉袍_胸前卷云绣','守脉袍_云山织锦底','守脉袍_云山绣纹',
              '守脉袍_山形腰牌','守脉袍_腰牌玉心','守脉袍_腰结垂绦','守脉袍_叠叶肩甲','守脉袍_肩甲包边')
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_峨嵋剑修.blend')) as (source,target):
        target.objects=[n for n in source.objects if (n.startswith('守脉袍_') or n in ['剑修束发_分束长发','剑修束发_汇束发根','剑修束发_缚尾绦']) and not n.startswith(excluded)]
    imported=list(target.objects)
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_镇脉神将.blend')) as (source,target):
        target.objects=['守脉袍_交领上衣','神将袍_贴合圆领','神将袍_领口缉线']
    imported.extend(target.objects)
    for obj in imported:
        c.objects.link(obj)
        obj.parent=rig
        for modifier in obj.modifiers:
            if modifier.type=='ARMATURE':
                modifier.object=rig
        triangulate=obj.modifiers.new('静止衣发分面','TRIANGULATE')
        triangulate.quad_method='SHORTEST_DIAGONAL'
        armature=next(m for m in obj.modifiers if m.type=='ARMATURE')
        bpy.context.view_layer.objects.active=obj
        while obj.modifiers.find(armature.name)<len(obj.modifiers)-1:
            bpy.ops.object.modifier_move_down(modifier=armature.name)
        if obj.name.startswith('守脉袍_'):
            obj.name=obj.name.replace('守脉袍_','玄冥衣_')
        if obj.name.startswith('神将袍_'):
            obj.name=obj.name.replace('神将袍_','玄冥衣_')
        if obj.name.startswith('剑修束发_'):
            obj.name=obj.name.replace('剑修束发_','玄冥发_')
    for obj in list(bpy.data.objects):
        if obj.type=='ARMATURE' and obj!=rig:
            bpy.data.objects.remove(obj,do_unlink=True)
    for action in list(bpy.data.actions):
        if not action.name.startswith(rig.name+'_'):
            bpy.data.actions.remove(action)
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    for obj in c.objects:
        if obj.name.startswith('火祭履_'):
            obj.name=obj.name.replace('火祭履_','玄冥履_')
    for modifier in list(body.modifiers):
        if modifier.type=='MASK':
            body.modifiers.remove(modifier)
    bpy.context.view_layer.update()
    return scene,c,rig,body


def identity(c,rig,body):
    mesh=body.data
    points=np.asarray([v.co[:] for v in mesh.vertices])
    x,y,z=points.T
    ax=abs(x)
    region=np.ones(len(points))
    for field in [(-.075-y)/.045,(z-1.575)/.025,(1.755-z)/.020,
                  np.maximum((abs(ax-.033)-.028)/.010,(abs(z-1.7025)-.031)/.012),
                  np.maximum((ax-.044)/.012,(abs(z-1.620)-.027)/.012)]:
        t=np.clip(field,0,1)
        region*=t*t*(3-2*t)
    jaw=np.exp(-((z-1.600)/.030)**2)*np.clip((ax-.020)/.035,0,1)
    cheek=np.exp(-((ax-.060)/.020)**2-((z-1.660)/.023)**2)
    shift=np.column_stack((-np.sign(x)*.0025*jaw,.0011*cheek,-.0004*jaw))*region[:,None]
    for key in mesh.shape_keys.key_blocks:
        values=np.asarray([v.co[:] for v in key.data])
        key.data.foreach_set('co',(values+shift).astype(np.float32).ravel())
    mesh.vertices.foreach_set('co',(points+shift).astype(np.float32).ravel())
    mesh.update()
    for value in mesh.color_attributes['面部艺术色'].data:
        value.color=(*[v*f for v,f in zip(value.color[:3],(.93/.88,.95/.78,1/.66))],1)
    material=mesh.materials[0]
    material.name='玄冥_清寒肤色'
    nodes,links=material.node_tree.nodes,material.node_tree.links
    shader=nodes.get('Principled BSDF')
    fire=shader.inputs['Base Color'].links[0].from_node
    links.new(fire.inputs[1].links[0].from_socket,shader.inputs['Base Color'])
    used=set()
    pending=[next(n for n in nodes if n.type=='OUTPUT_MATERIAL')]
    while pending:
        node=pending.pop()
        if node in used:
            continue
        used.add(node)
        pending.extend(link.from_node for socket in node.inputs for link in socket.links)
    for node in list(nodes):
        if node not in used:
            nodes.remove(node)
    mesh.attributes.remove(mesh.attributes['火纹静止坐标'])
    for node in nodes:
        if node.type=='TEX_IMAGE' and node.image.name.startswith('祝融_'):
            node.image.name=node.image.name.replace('祝融_','玄冥_')
    eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
    eye=eyes.data.materials[0]
    eye.name='玄冥_冰蓝眼球'
    image=eye.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
    pixels=np.asarray(image.pixels[:],dtype=np.float32).reshape(image.size[1],image.size[0],4)
    yy,xx=np.mgrid[:image.size[1],:image.size[0]]
    xx=(xx+.5)/image.size[0]
    yy=(yy+.5)/image.size[1]
    for cx,cy in [(.2915,.2915),(.7065,.7015)]:
        radius=np.sqrt((xx-cx)**2+(yy-cy)**2)/.101
        mask=(radius>.31)&(radius<.98)
        tone=pixels[mask,:3].mean(axis=1)
        pixels[mask,:3]=np.column_stack((.045+tone*.28,.11+tone*.72,.16+tone*.95))
    image.name='玄冥_冰蓝虹膜'
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    frost=bpy.data.materials['hair']
    fringe=bpy.data.materials['墨发_发际绒层']
    processed=set()
    for mat in [frost,fringe]:
        shader=mat.node_tree.nodes.get('Principled BSDF')
        image=shader.inputs['Base Color'].links[0].from_node.image
        if image not in processed:
            pixels=np.asarray(image.pixels[:],dtype=np.float32).reshape(image.size[1],image.size[0],4)
            grain=pixels[:,:,:3].mean(axis=2)
            grain=np.clip(grain/grain.mean(),.65,1.25)
            pixels[:,:,:3]=np.asarray((.66,.71,.74))*grain[:,:,None]
            image.name='玄冥_霜白发丝底色'
            image.pixels.foreach_set(pixels.ravel())
            image.pack()
            processed.add(image)
        shader.inputs['Roughness'].default_value=.46
        shader.inputs['Specular IOR Level'].default_value=.22
    frost.name='玄冥_霜发'
    fringe.name='玄冥_霜发绒层'
    for obj in c.objects:
        if obj.name.startswith('玄冥发_分束长发'):
            for v in obj.data.vertices:
                t=np.clip((1.825-v.co.z)/.56,0,1)
                v.co.x*=1.3
                v.co.y+=.014*math.sin(t*math.pi)
            obj.data.update()
        if obj.name.startswith(('玄冥发_分束长发','玄冥发_汇束发根')):
            obj.data.materials[0]=frost
    eyebrow=bpy.data.materials['eyebrow']
    brow=eyebrow.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
    pixels=np.asarray(brow.pixels[:],dtype=np.float32).reshape(brow.size[1],brow.size[0],4)
    grain=np.clip(pixels[:,:,:3].mean(axis=2)/.11,.7,1.2)
    pixels[:,:,:3]=np.asarray((.37,.42,.45))*grain[:,:,None]
    brow.name='玄冥_霜眉图集'
    brow.pixels.foreach_set(pixels.ravel())
    brow.pack()
    body['头脸造型']='收敛下颌、冷峻颧颊与清寒肤色，眼口核心及单合睑差量保留'
    bpy.context.view_layer.update()


def actions(rig,scene):
    for label in ['冰封','寒潮','冰狱']:
        rig.animation_data_clear()
        for frame in range(1,26):
            strength=math.sin((frame-1)/24*math.pi)**2
            for bone in rig.pose.bones:
                bone.matrix_basis.identity()
                bone.rotation_mode='QUATERNION'
            for side,sign in [('L',1),('R',-1)]:
                rotate_world(rig,'upperarm01.'+side,(0,1,0),sign*.314)
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.1)
                if label=='冰封':
                    rotate_world(rig,'upperarm01.'+side,(1,0,0),(-.52 if side=='R' else -.15)*strength)
                    rotate_world(rig,'lowerarm01.'+side,(1,0,0),(-.48 if side=='R' else -.25)*strength)
                if label=='寒潮':
                    rotate_world(rig,'upperarm01.'+side,(0,1,0),-sign*.32*strength)
                    rotate_world(rig,'upperarm01.'+side,(1,0,0),-.30*strength)
                    rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.40*strength)
                if label=='冰狱':
                    rotate_world(rig,'upperarm01.'+side,(1,0,0),-.45*strength)
                    rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.68*strength)
                    rotate_world(rig,'wrist.'+side,(0,0,1),sign*.24*strength)
            rotate_world(rig,'spine02',(0,0,1),(.035 if label=='冰封' else 0)*strength)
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
    scene,c,rig,body=prepare()
    identity(c,rig,body)
    mats=materials()
    clothe(c,rig,body,mats)
    adornments(c,rig,mats)
    aw=collection('GOD_XM_AWK')
    aw['名称']='玄冥·沧溟寒轮'
    awakening(aw,rig,mats)
    for obj in aw.objects:
        obj.hide_render=True
        obj.hide_set(True)
    actions(rig,scene)
    for obj in list(scene.objects):
        if obj.type in ['CAMERA','LIGHT']:
            bpy.data.objects.remove(obj,do_unlink=True)
    camera('玄冥编辑相机',(2.7,-5.8,2.8),(0,0,1.08),72)
    light('玄冥主光',(-2,-3,4),500,(.82,.90,1),2.5)
    light('玄冥轮廓光',(2,2,3),550,(.55,.78,1),2.5)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/灵脉纪_玄冥.blend'),compress=True)
    catalog={'标识':'GOD_XM','名称':'玄冥','属性':'水','定位':'控制','获取':'主线C3神迹任务，五方神任选其一',
             '策划来源':'dijkstra402/xianxia-online@94c86439，原策划第1855及1884行',
             '造型选择':'冷峻男神、霜白长发、玄青层袍、银冰冠肩饰与水滴青玉腰佩',
             '神技动作':['冰封','寒潮','冰狱'],'觉醒':'沧溟寒轮（美术命名），共享身体','武器':None,
             '骨骼数':len(rig.data.bones),'基础网格数':sum(o.type=='MESH' for o in c.objects),
             '状态':'待近景与动作美术验收'}
    (ROOT/'catalogs/xuanming.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
    print('玄冥完整骨架、玄寒层袍、三种神技与共享身体觉醒源文件已保存。',flush=True)


if __name__=='__main__':
    main()
