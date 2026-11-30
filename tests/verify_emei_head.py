"""检查眼睑遮挡、口腔关节、长发变形以及表情切换复位。"""
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from eye_surface import eye_sampler

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
scene=bpy.context.scene
c=bpy.data.collections['CHR_M01_EM01']
rig=next(o for o in c.objects if o.type=='ARMATURE')
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
assert len([a for a in bpy.data.actions if a.name.startswith(rig.name+'_')])==11,'缺少基础动作或三种表情'
assert len(rig.data.bones)==187,'发束关节不完整'
upper=bpy.data.objects['剑修口腔_上颌牙列']
lower=bpy.data.objects['剑修口腔_下颌牙列']
assert upper['牙齿数量']==16 and lower['牙齿数量']==16,'上下牙列不完整'
for name in ['剑修口腔_上颌牙龈','剑修口腔_下颌牙龈']:
    mesh=bmesh.new()
    mesh.from_mesh(bpy.data.objects[name].data)
    assert mesh.calc_volume(signed=True)>0,name+'表面法线朝内'
    mesh.free()
assert all(p.normal.y<0 for p in bpy.data.objects['剑修眉形_底色'].data.polygons),'眉形表面法线没有朝向脸部外侧'
eyebrow=bpy.data.materials['eyebrow']
assert eyebrow['透明方式']=='MASK','眉毛底卡没有使用眉丝裁切'
brow_image=bpy.data.images['剑修_眉丝底色与裁切']
assert tuple(brow_image.size)==(512,128) and brow_image.packed_file,'眉丝贴图没有轻量内嵌'
brow_alpha=np.array(brow_image.pixels[:]).reshape(128,512,4)[:,:,3]
core=float(np.mean(brow_alpha[32:96,8:]>.5))
assert .20<core<.90,'眉毛底卡是实心硬块或缺少可见眉丝'
assert float(np.mean(brow_alpha[-4:,8:]>.5))<core*.4,'眉毛边缘没有疏密过渡'
for obj in [o for o in c.objects if o.name.startswith(('剑修眉形_细丝','剑修眼睑_睫缘细丝'))]:
    assert obj.data.materials[0]==eyebrow,'实际眉丝或睫毛增加了重复材质'
    for data in obj.data.uv_layers.active.data:
        assert brow_alpha[int(data.uv.y*128),int(data.uv.x*512)]==1,'实际眉丝或睫毛被底卡裁切'
graph=bpy.context.evaluated_depsgraph_get()


def reset():
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.rotation_quaternion=(1,0,0,0)
        bone.location=(0,0,0)
    bpy.context.view_layer.update()


def coordinates(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    result=np.array([v.co[:] for v in mesh.vertices])
    evaluated.to_mesh_clear()
    return result


def visible_eyes():
    sample_eye=eye_sampler(eyes,graph)
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    skin_tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    evaluated.to_mesh_clear()
    result={}
    for side in ['L','R']:
        eye=rig.data.bones['eye.'+side].head_local
        visible=0
        for j in range(25):
            for i in range(41):
                origin=Vector((eye.x-.022+.044*i/40,-.35,eye.z-.018+.034*j/24))
                skin,normal,index,distance=skin_tree.ray_cast(origin,Vector((0,1,0)),.6)
                hit=sample_eye(origin)
                visible+=hit is not None and (skin is None or hit.y<skin.y-.0001)
        result[side]=visible
    return result


def visible_oral():
    trees={}
    for obj in [body,*[o for o in c.objects if o.name.startswith('剑修口腔_')]]:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        trees[obj.name]=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
        evaluated.to_mesh_clear()
    visible=0
    for x_slope,z_slope in [(0,0),(-.15,0),(.15,0),(0,-.15),(0,.15)]:
        direction=Vector((x_slope,1,z_slope)).normalized()
        for j in range(61):
            for i in range(65):
                origin=Vector((-.030+.060*i/64,-.16,1.588+.050*j/60))-direction*.25
                hits=[]
                for name,tree in trees.items():
                    point,normal,index,distance=tree.ray_cast(origin,direction,.7)
                    if point is not None:
                        hits.append((distance,name))
                visible+=bool(hits) and min(hits)[1]!=body.name
    return visible


oral_samples={}
for mode,volume in [('源文件',True),('线性蒙皮',False)]:
    next(m for m in body.modifiers if m.type=='ARMATURE').use_deform_preserve_volume=volume
    reset()
    closed=visible_oral()
    assert closed==0,mode+'中立口部露出牙齿、牙龈或舌部：'+str(closed)
    rotate_world(rig,'jaw',(1,0,0),math.radians(10))
    bpy.context.view_layer.update()
    opened=visible_oral()
    assert opened>20,mode+'张嘴时口腔未正常显露'
    oral_samples[mode]={'中立露出口腔采样':closed,'张嘴可见口腔采样':opened,'观察方向':5}
next(m for m in body.modifiers if m.type=='ARMATURE').use_deform_preserve_volume=True
reset()
evaluated=body.evaluated_get(graph)
mesh=evaluated.to_mesh()
mesh.calc_loop_triangles()
neck_tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
for x in [-.02,0,.02]:
    assert neck_tree.ray_cast(Vector((x,-.35,rig.data.bones['neck01'].head_local.z-.002)),Vector((0,1,0)),.6)[0] is not None,'领口内的颈部皮肤被遮挡裁切，留下空洞'
evaluated.to_mesh_clear()
original_upper=coordinates(upper)
original_lower=coordinates(lower)
rotate_world(rig,'jaw',(1,0,0),math.radians(10))
bpy.context.view_layer.update()
assert np.max(np.abs(coordinates(upper)-original_upper))<.00001,'下颌动作错误带动上牙列'
lower_delta=float(np.max(np.linalg.norm(coordinates(lower)-original_lower,axis=1)))
assert lower_delta>.008,'下牙列没有跟随下颌动作'
reset()
assert np.max(np.abs(coordinates(lower)-original_lower))<.00001,'下牙列复位不完整'
hair_motion={}
for name,mesh_name in [('hair_tail1','剑修束发_分束长发'),('hair_fringe0.L','剑修束发_侧扫前发')]:
    obj=bpy.data.objects[mesh_name]
    original=coordinates(obj)
    rotate_world(rig,name,(1,0,0),math.radians(15))
    bpy.context.view_layer.update()
    changed=coordinates(obj)
    delta=float(np.max(np.linalg.norm(changed-original,axis=1)))
    assert delta>.008,name+'未驱动对应发束'
    assert np.all(np.isfinite(changed)),name+'变形产生无效坐标'
    reset()
    assert np.max(np.abs(coordinates(obj)-original))<.00001,name+'复位不完整'
    hair_motion[name]=round(delta,6)
band=bpy.data.objects['剑修束发_缚尾绦']
root=bpy.data.objects['剑修束发_汇束发根']
mesh=bmesh.new()
mesh.from_mesh(root.data)
assert not any(edge.is_boundary for edge in mesh.edges) and mesh.calc_volume(signed=True)>0,'汇束发根没有形成朝外的闭合发量，束绦内会露空'
mesh.free()
root.data.calc_loop_triangles()
root_tree=BVHTree.FromPolygons([v.co for v in root.data.vertices],[tuple(t.vertices) for t in root.data.loop_triangles],all_triangles=True)
direction=(rig.data.bones['hair_tail0'].tail_local-rig.data.bones['hair_tail0'].head_local).normalized()
u=direction.cross(Vector((0,0,1))).normalized()
v=direction.cross(u)
for j in range(16):
    origin=rig.data.bones['hair_tail0'].head_local+(u*math.cos(j*math.tau/16)+v*math.sin(j*math.tau/16))*.0175
    assert all(root_tree.ray_cast(origin,direction*sign,.1)[0] is not None for sign in [-1,1]),'发根内部存在穿透空洞'
mesh=bmesh.new()
mesh.from_mesh(band.data)
assert sum(edge.is_boundary for edge in mesh.edges)==64 and all(len(face.verts)==4 for face in mesh.faces),'束发绦不是开放薄环，封盖会横穿发束'
mesh.free()
thickness=next(m for m in band.modifiers if m.type=='SOLIDIFY')
assert thickness.offset==-1 and thickness.thickness<.001,'束发绦内衬过厚或朝外'
original=coordinates(band)
rotate_world(rig,'hair_tail0',(1,0,0),math.radians(12))
bpy.context.view_layer.update()
transform=rig.pose.bones['hair_tail0'].matrix@rig.data.bones['hair_tail0'].matrix_local.inverted()
assert np.max(np.abs(coordinates(band)-np.array([(transform@Vector(p))[:] for p in original])))<.00001,'束发绦没有完整跟随发根关节'
reset()
assert np.max(np.abs(coordinates(band)-original))<.00001,'束发绦复位不完整'

expressions={}
eye_samples={}
for label in ['眨眼','微笑','凝神']:
    action=bpy.data.actions[rig.name+'_'+label]
    rig.animation_data_create()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    scene.frame_set(1)
    original=coordinates(body)
    opened=visible_eyes() if label=='眨眼' else {}
    scene.frame_set(13)
    changed=coordinates(body)
    delta=float(np.max(np.linalg.norm(changed-original,axis=1)))
    assert np.all(np.isfinite(changed)),label+'产生无效数值'
    assert delta>.0005,label+'没有产生可见面部变化'
    if label=='眨眼':
        closed=visible_eyes()
        assert all(opened[side]>60 for side in ['L','R']),'睁眼时眼球已被遮住，闭合检查失去意义'
        assert all(closed[side]/opened[side]<.10 for side in ['L','R']),'闭眼时仍露出过多眼球'
        eye_samples={'睁眼':opened,'闭眼':closed}
    oral_trees=[]
    for obj in [body,*[o for o in c.objects if o.name.startswith('剑修口腔_')]]:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        oral_trees.append((obj.name,BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)))
        evaluated.to_mesh_clear()
    for j in range(12):
        for i in range(17):
            origin=Vector((-.02+.04*i/16,-.4,1.59+.021*j/11))
            hits=[]
            for name,tree in oral_trees:
                point,normal,index,distance=tree.ray_cast(origin,Vector((0,1,0)),.8)
                if point is not None:
                    hits.append((distance,name))
            assert min(hits)[1]==body.name,label+'时口腔组件从下唇或下巴穿出'
    scene.frame_set(25)
    assert np.max(np.abs(coordinates(body)-original))<.00001,label+'结束时没有恢复'
    scene.frame_set(13)
    rig.animation_data.action=bpy.data.actions[rig.name+'_站立']
    rig.animation_data.action_slot=rig.animation_data.action.slots[0]
    scene.frame_set(1)
    assert np.max(np.abs(coordinates(body)-original))<.00001,'切回站立后残留了'+label+'表情'
    expressions[label]=round(delta,6)
report={'骨骼数':187,'下牙列位移米':round(lower_delta,6),'发束位移米':hair_motion,'束发绦':'开放薄环，随发根关节变形与复位','汇束发根':'闭合外向体积，十六向内部覆盖','表情位移米':expressions,
        '眼球可见采样数':eye_samples,'中立与张嘴口腔可见性':oral_samples,'眉丝底卡中心覆盖率':round(core,4),
        '下唇与下巴口腔遮挡':'三种表情均通过','检查结果':'通过','美术状态':'待继续打磨'}
(ROOT/'docs/峨嵋头脸检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('口腔、发束、三种表情、闭眼遮挡与切换复位检查通过。')
