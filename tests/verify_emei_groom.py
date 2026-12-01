"""核对前发实体尺寸、实际图集、发丝法线和两种蒙皮的穿肤与复位。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import play_action
from runtime_emei import apply_surface_modifiers

parser=argparse.ArgumentParser(description='验收峨嵋前发与发际')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
    bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
    objects=bpy.data.collections['CHR_M01_EM01'].objects
    body=next(o for o in objects if o.name.startswith('连续人体_'))
    fringe=objects['剑修束发_侧扫前发']
    fibers=objects['剑修束发_前发散丝']
    meshes=[body,fringe,fibers]
    for modifier in list(body.modifiers):
        if modifier.type=='MASK':
            body.modifiers.remove(modifier)
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.format=='glb':
        bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime/characters/CHR_M01_EM01.glb'))
    if args.format=='fbx':
        bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports/CHR_M01_EM01/CHR_M01_EM01.fbx'))
    objects=bpy.data.objects
    meshes=[objects['CHR_M01_EM01_LOD'+str(i)] for i in range(3)]
    scene=bpy.data.scenes.new('前发游戏回读')
    bpy.context.window.scene=scene
    for obj in [*meshes,*[o for o in objects if o.type=='ARMATURE']]:
        scene.collection.objects.link(obj)
rig=next(o for o in objects if o.type=='ARMATURE')
scene=bpy.context.scene
graph=bpy.context.evaluated_depsgraph_get()
hair=bpy.data.materials['hair'].node_tree.nodes.get('Principled BSDF')
assert abs(hair.inputs['Roughness'].default_value-.67)<.00001,'头发粗糙度丢失'
assert abs(hair.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value-.28)<.00001,'头发细丝法线强度丢失'
material=bpy.data.materials['墨发_发际绒层']
image=material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
pixels=np.empty((512,1024,4),dtype=np.float32)
image.pixels.foreach_get(pixels.ravel())
alpha=pixels[:,:,3]
assert np.mean(alpha[96:220,520:550])<.45,'前发侧缘仍是过窄的实心硬边'
assert np.min(alpha[96:220,730:810])>.99,'发束中心失去连续承托'
assert not np.any(alpha[0,512:]>.5) and np.ptp(np.argmax(alpha[:96,512:]>.5,axis=0))>15,'发根仍是齐头的实心硬边'
assert np.count_nonzero(alpha[480,512:]>.5)>20 and not np.any(alpha[-1,512:]>.5),'错长细梢裁切丢失'


def coordinates(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    points=np.empty((len(mesh.vertices),3),dtype=np.float32)
    mesh.vertices.foreach_get('co',points.ravel())
    transform=np.asarray(obj.matrix_world)
    points=np.einsum('ij,kj->ik',points,transform[:3,:3])+transform[:3,3]
    assert np.all(np.isfinite(points)),'头发变形出现无效坐标'
    evaluated.to_mesh_clear()
    return points


def topology(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    faces=np.array([tuple(t.vertices) for t in mesh.loop_triangles])
    materials=np.array([t.material_index for t in mesh.loop_triangles])
    evaluated.to_mesh_clear()
    return faces,materials


def reset():
    motion=rig.animation_data_create()
    motion.action=None
    for track in motion.nla_tracks:
        track.mute=True
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()


details={}
if args.format=='source':
    cards=np.array([v.co[:] for v in fringe.data.vertices]).reshape(-1,33,5,3)
    widths=np.linalg.norm(cards[:,:,0]-cards[:,:,-1],axis=2)
    assert len(cards)==fringe['发束数量']==26 and .004<widths.max()<.0065,'窄发束数量或实际宽度错误'
    assert widths[:,-1].max()<.00015 and np.ptp(cards[:,-1,:,2].mean(axis=1))>.025,'前发没有错长和逐束收尖'
    for obj in [fringe,fibers]:
        obj.data.calc_loop_triangles()
        uv=obj.data.uv_layers.active.data
        for tri in obj.data.loop_triangles:
            a,b,c=[uv[i].uv for i in tri.loops]
            assert abs((b-a).cross(c-a))>1.e-10,'前发或散丝含退化的实际 UV'
        for vertex in obj.data.vertices:
            assert 1<=len(vertex.groups)<=3 and abs(sum(g.weight for g in vertex.groups)-1)<.0001,'前发没有归一化地绑定原有关节'
    bm=bmesh.new()
    bm.from_mesh(fibers.data)
    assert all(edge.is_manifold for edge in bm.edges) and bm.calc_volume(signed=True)>0,'散丝没有形成闭合外向体积'
    bm.free()
    fringe.data.calc_loop_triangles()
    front_tree=BVHTree.FromPolygons([v.co for v in fringe.data.vertices],[tuple(t.vertices) for t in fringe.data.loop_triangles],all_triangles=True)
    for name in ['分层束发_底发_剑修','分层束发_梳理发束_剑修']:
        layer=objects[name].data
        layer.calc_loop_triangles()
        tree=BVHTree.FromPolygons([v.co for v in layer.vertices],[tuple(t.vertices) for t in layer.loop_triangles],all_triangles=True)
        assert not front_tree.overlap(tree),'前发与承托发层相交形成可见接缝：'+name
    details={'前发束数':len(cards),'最大宽度毫米':round(float(widths.max())*1000,4),
             '梢端最大宽度微米':round(float(widths[:,-1].max())*1.e6,3),
             '梢端高度跨度毫米':round(float(np.ptp(cards[:,-1,:,2].mean(axis=1)))*1000,3)}

reports=[]
for mode in (['源文件保体积','实际四影响线性'] if args.format=='source' else ['实际'+args.format.upper()]):
    reset()
    if mode=='实际四影响线性':
        for obj in meshes:
            for modifier in list(obj.modifiers):
                if modifier.type=='ARMATURE':
                    obj.modifiers.remove(modifier)
            bpy.context.view_layer.objects.active=obj
            apply_surface_modifiers(obj)
            for group in list(obj.vertex_groups):
                if group.name not in rig.data.bones:
                    obj.vertex_groups.remove(group)
            for vertex in obj.data.vertices:
                weights=sorted([(g.group,g.weight) for g in vertex.groups if g.weight>0],key=lambda row:-row[1])
                for index,_ in weights[4:]:
                    obj.vertex_groups[index].remove([vertex.index])
                total=sum(weight for _,weight in weights[:4])
                for index,weight in weights[:4]:
                    obj.vertex_groups[index].add([vertex.index],weight/total,'REPLACE')
            obj.modifiers.new('实际四影响线性','ARMATURE').object=rig
        bpy.context.view_layer.update()
    for level,obj in enumerate([body] if args.format=='source' else meshes):
        reset()
        neutral=coordinates(obj)
        faces,materials=topology(obj)
        roi=neutral[:,2]>1.62
        skin_faces=faces[np.all(roi[faces],axis=1)]
        if args.format!='source':
            slot=list(obj.data.materials).index(bpy.data.materials['剑修_皮肤'])
            skin_faces=faces[(materials==slot)&np.all(roi[faces],axis=1)]
            groups={g.index for g in obj.vertex_groups if g.name.startswith('hair_fringe')}
            moving=np.array([any(g.group in groups and g.weight>.01 for g in v.groups) for v in obj.data.vertices])
            slots=[list(obj.data.materials).index(mat) for mat in [material,bpy.data.materials['hair']]]
            hair_faces=faces[np.isin(materials,slots)&np.any(moving[faces],axis=1)]
            assert len(hair_faces)>200,'游戏层级缺少真实的带关节前发'
        skin_ids,skin_local=np.unique(skin_faces,return_inverse=True)
        skin_local=skin_local.reshape(-1,3)
        if args.format=='source':
            front_faces=topology(fringe)[0]
            fiber_faces=topology(fibers)[0]
        if args.format!='source':
            hair_ids,hair_local=np.unique(hair_faces,return_inverse=True)
            hair_local=hair_local.reshape(-1,3)
        rows=[]
        for label in ['站立','行走','奔跑','挥剑','受击','握拳','关节检查','倒地','眨眼','微笑','凝神']:
            play_action(rig,meshes,label,args.format)
            counts=[]
            for frame in [1,7,13,19,25]:
                scene.frame_set(frame)
                bpy.context.view_layer.update()
                points=coordinates(obj)
                skin=BVHTree.FromPolygons(points[skin_ids],skin_local,all_triangles=True)
                front=coordinates(fringe) if args.format=='source' else points[hair_ids]
                front_tree=BVHTree.FromPolygons(front,front_faces if args.format=='source' else hair_local,all_triangles=True)
                count=len(front_tree.overlap(skin))
                if args.format=='source':
                    count+=len(BVHTree.FromPolygons(coordinates(fibers),fiber_faces,all_triangles=True).overlap(skin))
                counts.append(count)
            assert max(counts)==0,'前发穿入头皮：'+str((mode,level,label,counts))
            rows.append({'动作':label,'五帧穿肤交面':counts})
        reset()
        assert np.max(abs(coordinates(obj)-neutral))<.00001,'前发动作切换后没有复位'
        reports.append({'蒙皮':mode,'层级':level,'动作':rows,'复位':'通过'})
path=ROOT/'docs/峨嵋前发检查.json'
data=json.loads(path.read_text()) if path.exists() else {}
data[args.format]={'检查结果':'通过','前发尺寸':details,'变形':reports}
path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
print('峨嵋前发尺寸、裁切、法线、真实蒙皮与动作检查通过。')
