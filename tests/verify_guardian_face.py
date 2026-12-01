"""核对神将连续头脸、眉须蒙皮、肌理法线和表情切换恢复。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from eye_surface import eye_sampler
from runtime_emei import apply_surface_modifiers,restore_blink

parser=argparse.ArgumentParser(description='检查神将头脸与肤质')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_镇脉神将.blend')
parser.add_argument('--report',type=Path,default=ROOT/'docs/镇脉神将头脸检查.json')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
reference=next(o for o in bpy.data.collections['CHR_M01_EM01'].objects if o.name.startswith('连续人体_'))
original=np.array([v.co[:] for v in reference.data.vertices])
uv=np.array([loop.uv[:] for loop in reference.data.uv_layers.active.data])
polygons=[tuple(p.vertices) for p in reference.data.polygons]
brow_reference=np.asarray(bpy.data.images['剑修_眉丝底色与裁切'].pixels[:],dtype=np.float32).reshape(128,512,4)
bpy.ops.wm.open_mainfile(filepath=str(args.source))
bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_ZM']
rig=next(o for o in c.objects if o.type=='ARMATURE')
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
points=np.array([v.co[:] for v in body.data.vertices])
assert points.shape==(13380,3) and polygons==[tuple(p.vertices) for p in body.data.polygons],'头脸破坏了原始可编辑拓扑'
assert np.array_equal(uv,np.array([loop.uv[:] for loop in body.data.uv_layers.active.data])),'头脸改变了原始皮肤 UV'
assert np.array_equal(points[original[:,2]<=1.58],original[original[:,2]<=1.58]),'头脸塑形改动了颈部和服装基型'
mouth=(abs(original[:,0])<.037)&(original[:,2]>1.595)&(original[:,2]<1.644)
assert np.array_equal(points[mouth],original[mouth]),'口唇核心边界未保持'
delta=np.linalg.norm(points-original,axis=1)
assert .002<float(delta.max())<.01 and int((delta>.0001).sum())>200,'神将骨相没有实际细化或形变过量'
assert len(rig.data.bones)==209,'头脸擅自替换了完整骨架'
for modifier in list(body.modifiers):
    if modifier.type=='MASK':
        body.modifiers.remove(modifier)
shader=body.data.materials[0].node_tree.nodes.get('Principled BSDF')
normal=shader.inputs['Normal'].links[0].from_node
image=normal.inputs['Color'].links[0].from_node.image
assert normal.type=='NORMAL_MAP' and image.packed_file and tuple(image.size)==(2048,2048),'肌理法线未实际烘焙和内嵌'
assert image.colorspace_settings.name=='Non-Color' and normal.inputs['Strength'].default_value==1,'肌理法线色彩空间或强度错误'
pixels=np.empty(2048*2048*4,dtype=np.float32)
image.pixels.foreach_get(pixels)
pixels=pixels.reshape(-1,4)[:,:3]
assert np.all(np.isfinite(pixels)),'肌理法线出现非有限值'
vectors=pixels*2-1
assert float(np.max(abs(np.linalg.norm(vectors,axis=1)-1)))<.02,'肌理法线未保持量化后的单位方向'
variation=float(pixels[:,:2].std())
assert .001<variation<.04,'肌理法线为空白或凹凸过强'
assert not any(n.type in ['BUMP','TEX_NOISE','ATTRIBUTE'] for n in body.data.materials[0].node_tree.nodes),'肤质遗留不能导出的临时程序节点'
assert '神将肤质静态坐标' not in body.data.attributes,'肤质遗留重复位置数据'
cards=bpy.data.objects['神将须_毛簇卡片']
mesh=bmesh.new()
mesh.from_mesh(cards.data)
unseen=set(mesh.verts)
components=0
while unseen:
    stack=[unseen.pop()]
    components+=1
    while stack:
        for edge in stack.pop().link_edges:
            for vertex in edge.verts:
                if vertex in unseen:
                    unseen.remove(vertex)
                    stack.append(vertex)
assert components==3 and all(len(f.verts)==4 for f in mesh.faces),'短须不是三片连续曲面'
mesh.free()
hair=[o for o in c.objects if o.name.startswith(('剑修眉形_','剑修眼睑_','神将须_'))]
material=hair[0].data.materials[0]
assert material['透明方式']=='MASK' and all(o.data.materials[0]==material for o in hair),'眉须没有复用同一裁切材质'
atlas=material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
assert atlas.packed_file and tuple(atlas.size)==(512,512),'眉须图集缺失或未内嵌'
groom=np.empty((512,512,4),dtype=np.float32)
atlas.pixels.foreach_get(groom.ravel())
assert np.allclose(groom[:128],brow_reference,atol=1/255),'神将图集改变了原眉毛的细丝裁切'
for bottom in (144,328):
    panel=groom[bottom:bottom+176]
    coverage=(panel[:,:,3]>.5)
    assert .12<coverage.mean()<.78 and not coverage[0].any() and not coverage[-1].any(),'须根须梢缺少分缕或图集边缘串色'
    assert coverage[65:100].mean()>coverage[:15].mean() and coverage[65:100].mean()>coverage[-15:].mean(),'须束边缘没有渐细'
    assert np.ptp(panel[:,:,0][coverage])>.06,'须丝色泽没有层次'
for obj in hair:
    tex=np.array([loop.uv[:] for loop in obj.data.uv_layers.active.data])
    if obj.name.startswith(('剑修眉形_','剑修眼睑_')):
        assert tex[:,1].max()<=.25,'眉毛或睫毛采到了须束图块'
    if obj==cards:
        assert np.all(((tex[:,1]>144/512)&(tex[:,1]<320/512))|((tex[:,1]>328/512)&(tex[:,1]<504/512))),'髭须或颏须跨越图集边界'
    if obj.name=='神将须_近景细丝':
        assert len(np.unique(tex[:,0]))==5 and np.allclose(tex[:,1],135/512),'近景须丝取色与图集色样不一致'

for obj in hair:
    if obj==cards or obj.name.endswith('底色'):
        assert all(p.normal.y<0 for p in obj.data.polygons),'眉须曲面背向脸外'
    for vertex in obj.data.vertices:
        assert 1<=len(vertex.groups)<=4 and abs(sum(g.weight for g in vertex.groups)-1)<.0001,'眉须实际权重未归一化'
    obj.data.calc_loop_triangles()
    assert all(t.area>0 for t in obj.data.loop_triangles),'眉须含零面积三角面'
graph=bpy.context.evaluated_depsgraph_get()


def coordinates(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    result=np.array([v.co[:] for v in mesh.vertices])
    evaluated.to_mesh_clear()
    return result


def tree(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    result=BVHTree.FromPolygons([v.co for v in mesh.vertices],triangles,all_triangles=True)
    evaluated.to_mesh_clear()
    return result,triangles


def visible_eyes(dense=False):
    sample=eye_sampler(eyes,graph)
    skin,_=tree(body)
    counts={}
    samples=[]
    for side in ['L','R']:
        eye=rig.data.bones['eye.'+side].head_local
        visible=0
        xs=np.linspace(-.014,.014,57) if dense else np.linspace(-.022,.022,41)
        zs=np.linspace(-.008,.006,113) if dense else np.linspace(-.018,.016,25)
        for z in zs:
            for x in xs:
                origin=Vector((eye.x+x,-.35,eye.z+z))
                hit=sample(origin)
                flesh,_,_,_=skin.ray_cast(origin,Vector((0,1,0)),.6)
                if hit is not None and (flesh is None or hit.y<flesh.y-.0001):
                    visible+=1
                    samples.append((origin,hit))
        counts[side]=visible
    return counts,samples


def oral_samples():
    surfaces=[(o.name,tree(o)[0]) for o in [body,*[o for o in c.objects if o.name.startswith('剑修口腔_')]]]
    visible=0
    for x,z in [(0,0),(-.15,0),(.15,0),(0,-.15),(0,.15)]:
        direction=Vector((x,1,z)).normalized()
        for j in range(61):
            for i in range(65):
                origin=Vector((-.030+.060*i/64,-.16,1.588+.050*j/60))-direction*.25
                hits=[]
                for name,surface in surfaces:
                    point,_,_,distance=surface.ray_cast(origin,direction,.7)
                    if point is not None:
                        hits.append((distance,name))
                visible+=bool(hits) and min(hits)[1]!=body.name
    return visible


reports=[]
blink=[]
lid_motion={}
for linear in [False,True]:
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    if linear:
        for modifier in list(body.modifiers):
            if modifier.type=='ARMATURE':
                body.modifiers.remove(modifier)
        bpy.context.view_layer.objects.active=body
        apply_surface_modifiers(body)
        restore_blink(body,rig)
        for group in list(body.vertex_groups):
            if group.name not in rig.data.bones:
                body.vertex_groups.remove(group)
        for vertex in body.data.vertices:
            row=sorted([(g.group,g.weight) for g in vertex.groups if g.weight>0],key=lambda p:p[1],reverse=True)
            total=sum(w for _,w in row[:4])
            for index,_ in row[4:]:
                body.vertex_groups[index].remove([vertex.index])
            for index,weight in row[:4]:
                body.vertex_groups[index].add([vertex.index],weight/total,'REPLACE')
        modifier=body.modifiers.new('实际游戏线性蒙皮','ARMATURE')
        modifier.object=rig
    for obj in [body,*hair]:
        for modifier in obj.modifiers:
            if modifier.type=='ARMATURE':
                modifier.use_deform_preserve_volume=not linear
    bpy.context.view_layer.update()
    closed=oral_samples()
    assert closed==0,'中立口部露出口腔：'+str(closed)
    rotate_world(rig,'jaw',(1,0,0),.174532925)
    bpy.context.view_layer.update()
    opened=oral_samples()
    assert opened>20,'张嘴后口腔未正常显露'
    rig.pose.bones['jaw'].matrix_basis.identity()
    for label in ['眨眼','微笑','凝神']:
        rig.animation_data_create()
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        scene.frame_set(1)
        start=coordinates(body)
        hair_start={o.name:coordinates(o) for o in hair}
        head_start=rig.pose.bones['head'].matrix.copy()
        eye_open,eye_samples=visible_eyes() if label=='眨眼' else ({},[])
        if label=='眨眼':
            dense_open,_=visible_eyes(dense=True)
        scene.frame_set(13)
        peak=coordinates(body)
        assert np.max(np.linalg.norm(peak-start,axis=1))>.0005,'表情未驱动真实头脸'
        skin,_=tree(body)
        for obj in hair:
            surface,triangles=tree(obj)
            assert not surface.overlap(skin),'眉须穿入皮肤：'+label+'，'+obj.name
            if obj==cards:
                assert not any(a<b and set(triangles[a]).isdisjoint(triangles[b]) for a,b in surface.overlap(surface)),'连续短须曲面自交'
        if label=='眨眼':
            eye_closed,_=visible_eyes()
            dense_closed,_=visible_eyes(dense=True)
            assert all(dense_open[s]>1000 and dense_closed[s]/dense_open[s]<.015 for s in ('L','R')),'眼角显露超过中立眼裂的百分之一点五'
            for name in ('orbicularis03.L','orbicularis03.R','orbicularis04.L','orbicularis04.R'):
                bone=rig.pose.bones[name]
                lid_motion[name]={'局部转角度':float(np.rad2deg(bone.rotation_quaternion.angle)),'轴心位移米':bone.location.length}
            neutral_from_peak=np.array(head_start@rig.pose.bones['head'].matrix.inverted())
            brow_travel=max(float(np.linalg.norm(coordinates(o)@neutral_from_peak[:3,:3].T+neutral_from_peak[:3,3]-hair_start[o.name],axis=1).max()) for o in hair if o.name.startswith('剑修眉形_'))
            assert brow_travel<.0005,'眨眼牵动眉骨上的眉毛：'+str(brow_travel)
            assert all(eye_open[s]>60 and eye_closed[s]<=2 for s in ['L','R']),'闭眼后眼角仍显露'
            region=(abs(abs(start[:,0])-.033)<.026)&(start[:,1]<-.117)&(start[:,2]>1.674)&(start[:,2]<1.731)
            _,body_tris=tree(body)
            orbital=[t for t in body_tris if all(region[i] for i in t)]
            assert len(orbital)>9000,'未取到双眼完整前侧眼眶'
            crossings={}
            for frame in (1,10,11,12,13,14,15,16,25):
                scene.frame_set(frame)
                orbit=BVHTree.FromPolygons(coordinates(body),orbital,all_triangles=True)
                crossings[str(frame)]=sum(a<b and set(orbital[a]).isdisjoint(orbital[b]) for a,b in orbit.overlap(orbit))
                assert crossings[str(frame)]==0,'眼睑在闭合或回张时自交：'+str((linear,frame,crossings))
            scene.frame_set(13)
            cornea,_=tree(eyes)
            protrusion=[]
            physical=[]
            for origin,globe in eye_samples:
                flesh,_,_,_=skin.ray_cast(origin,Vector((0,1,0)),.6)
                if flesh is not None:
                    protrusion.append(globe.y-flesh.y)
                    shell,_,_,_=cornea.ray_cast(origin,Vector((0,1,0)),.6)
                    physical.append(shell.y-flesh.y)
            assert max(protrusion)<.007 and sum(protrusion)/len(protrusion)<.003,'眨眼时眼睑过度前伸：'+str({'线性':linear,'最大米':max(protrusion),'平均米':sum(protrusion)/len(protrusion)})
            blink.append({'蒙皮':'实际游戏四影响线性' if linear else '源文件保体积','中立可见采样':eye_open,'闭眼可见采样':eye_closed,'眉毛最大位移米':brow_travel,'眼眶三角面':len(orbital),'逐帧非邻面交面':crossings,
                          '密网中立可见':dense_open,'密网闭眼可见':dense_closed,'角膜外壳平均间距米':sum(physical)/len(physical),'角膜外壳最大间距米':max(physical),'眼中区最大前伸米':max(protrusion),'眼中区平均前伸米':sum(protrusion)/len(protrusion)})
        scene.frame_set(25)
        assert np.max(abs(coordinates(body)-start))<.00001,'表情首尾没有复位'
        for obj in hair:
            assert np.max(abs(coordinates(obj)-hair_start[obj.name]))<.00001,'眉须首尾没有复位'
        scene.frame_set(13)
        standing=bpy.data.actions[rig.name+'_站立']
        rig.animation_data.action=standing
        rig.animation_data.action_slot=standing.slots[0]
        scene.frame_set(1)
        assert np.max(abs(coordinates(body)-start))<.00001,'切回站立残留表情'
        reports.append({'表情':label,'蒙皮':'实际游戏四影响线性' if linear else '源文件保体积','口腔中立采样':closed,'张嘴可见采样':opened,'眉须穿肤交面':0,'切换复位':'通过'})
before=coordinates(body)
for value in [0,1]:
    normal.inputs['Strength'].default_value=value
    bpy.context.view_layer.update()
    assert np.array_equal(before,coordinates(body)),'切换肤质法线改变了实际几何'
assert shader.inputs['Normal'].links[0].from_node==normal and normal.inputs['Color'].links[0].from_node.image==image,'恢复肤质后丢失实际连接'
args.report.write_text(json.dumps({'原始顶点':len(original),'面部变化顶点':int((delta>.0001).sum()),'最大骨相位移米':float(delta.max()),
    '保留':'原始拓扑、UV、颈部和口唇核心','短须连续片数':components,'眉须共用图集像素':list(atlas.size),'肤质法线像素':[2048,2048],'法线切线分量标准差':variation,
    '法线开关恢复':'图像连接恢复且几何不变','眼睑闭合与前伸':blink,'眨眼关节峰值':lid_motion,'动作':reports,'检查结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('神将连续头脸、肌理烘焙、眉须蒙皮、口腔、眼睑与表情恢复检查通过。')
