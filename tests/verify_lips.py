"""检查真实源网格和游戏网格的唇内返折、微笑抬升与动作复位。"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from guardian_playback import lod_meshes,play_action
from runtime_emei import apply_surface_modifiers,disconnect_fbx_bones,restore_blink

parser=argparse.ArgumentParser(description='检查人物口唇的实际变形')
parser.add_argument('--asset',choices=['emei','guardian','earthgod','zhurong'],required=True)
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
title,asset,skin={'emei':('峨嵋剑修','CHR_M01_EM01','剑修_皮肤'),
                  'guardian':('镇脉神将','GOD_ZM','镇脉_皮肤'),
                  'earthgod':('行脚土地','GOD_TD','行脚_皮肤'),
                  'zhurong':('祝融','GOD_ZR','祝融_皮肤')}[args.asset]
if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/('灵脉纪_'+title+'.blend')))
    bpy.context.window.scene=bpy.data.scenes[title+'_编辑']
    objects=bpy.data.collections[asset].objects
    meshes=[next(o for o in objects if o.name.startswith('连续人体_'))]
    for modifier in list(meshes[0].modifiers):
        if modifier.type=='MASK':
            meshes[0].modifiers.remove(modifier)
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.format=='glb':
        bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime'/('characters' if args.asset=='emei' else 'gods')/(asset+'.glb')))
    if args.format=='fbx':
        bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports'/asset/(asset+'.fbx')))
    objects=bpy.data.objects
    meshes=[objects[asset+'_LOD'+str(level)] for level in range(3)] if args.asset=='emei' else lod_meshes(objects,args.format,asset)
    scene=bpy.data.scenes.new('口唇游戏回读')
    bpy.context.window.scene=scene
    for obj in [*meshes,*[o for o in objects if o.type=='ARMATURE']]:
        scene.collection.objects.link(obj)
rig=next(o for o in objects if o.type=='ARMATURE')
if args.format=='source':
    for vertex in meshes[0].data.vertices:
        weights=[g.weight for g in vertex.groups if meshes[0].vertex_groups[g.group].name in rig.data.bones]
        assert 1<=len(weights)<=4 and abs(sum(weights)-1)<.0001,'源人体没有保持归一化四影响'
if args.format=='fbx':
    disconnect_fbx_bones(rig)
scene=bpy.context.scene
graph=bpy.context.evaluated_depsgraph_get()


def reset():
    motion=rig.animation_data_create()
    motion.action=None
    for track in motion.nla_tracks:
        track.mute=True
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    if args.format!='source':
        for obj in meshes:
            keys=obj.data.shape_keys
            if not keys:
                continue
            keys.animation_data.action=None
            for track in keys.animation_data.nla_tracks:
                track.mute=True
            keys.key_blocks['合睑贴合'].value=0
    bpy.context.view_layer.update()


def surface(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=np.empty((len(mesh.vertices),3),dtype=np.float32)
    mesh.vertices.foreach_get('co',points.ravel())
    transform=np.asarray(obj.matrix_world)
    points=np.einsum('ij,kj->ik',points,transform[:3,:3])+transform[:3,3]
    assert np.all(np.isfinite(points)),'实际变形表面含无效坐标'
    faces=np.array([tuple(t.vertices) for t in mesh.loop_triangles
                    if args.format=='source' or mesh.materials[t.material_index].name==skin])
    evaluated.to_mesh_clear()
    return points,faces


reports=[]
for mode in (['源文件保体积','实际游戏四影响线性'] if args.format=='source' else ['实际'+args.format.upper()]):
    reset()
    if mode=='实际游戏四影响线性':
        body=meshes[0]
        for modifier in list(body.modifiers):
            if modifier.type=='ARMATURE':
                body.modifiers.remove(modifier)
        bpy.context.view_layer.objects.active=body
        apply_surface_modifiers(body)
        for group in list(body.vertex_groups):
            if group.name not in rig.data.bones:
                body.vertex_groups.remove(group)
        for vertex in body.data.vertices:
            weights=sorted([(g.group,g.weight) for g in vertex.groups if g.weight>0],key=lambda item:-item[1])
            for index,_ in weights[4:]:
                body.vertex_groups[index].remove([vertex.index])
            total=sum(weight for _,weight in weights[:4])
            for index,weight in weights[:4]:
                body.vertex_groups[index].add([vertex.index],weight/total,'REPLACE')
        restore_blink(body,rig)
        body.modifiers.new('实际四影响线性','ARMATURE').object=rig
        bpy.context.view_layer.update()
    for level,obj in enumerate(meshes):
        reset()
        rest,faces=surface(obj)
        roi=(abs(rest[:,0])<.044)&(rest[:,1]<-.126)&(rest[:,2]>1.596)&(rest[:,2]<1.644)
        faces=faces[np.all(roi[faces],axis=1)]
        assert len(faces)>300,'口唇内外层采样不完整'
        # glTF 在材质和 UV 接缝处拆点，同位置接缝仍是相邻面。
        _,weld=np.unique(np.round(rest,7),axis=0,return_inverse=True)
        neighbours=[set(row) for row in weld[faces]]
        def crossing(points):
            tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
            return sum(a<b and neighbours[a].isdisjoint(neighbours[b]) for a,b in tree.overlap(tree))
        assert crossing(rest)==0,'中立唇内返折自交'
        jaw=[]
        for angle in [3,6,10]:
            reset()
            rotate_world(rig,'jaw',(1,0,0),math.radians(angle))
            bpy.context.view_layer.update()
            jaw.append(crossing(surface(obj)[0]))
        assert max(jaw)==0,'下颌张口时唇面相交：'+str(jaw)
        reset()
        assert np.max(abs(surface(obj)[0]-rest))<.00001,'张口后没有恢复'
        expressions={}
        for label in ['微笑','凝神','眨眼']:
            action=play_action(rig,meshes,label,args.format)
            samples=[]
            heads=[]
            for frame in [1,7,13,19,25]:
                scene.frame_set(frame)
                bpy.context.view_layer.update()
                samples.append(surface(obj)[0])
                heads.append((rig.matrix_world@rig.pose.bones['head'].matrix).copy())
            counts=[crossing(sample) for sample in samples]
            assert max(counts)==0,'唇面表情自交：'+str((mode,level,label,counts))
            assert np.max(abs(samples[0]-samples[-1]))<.00001,'表情结束未恢复'
            expressions[label]={'首帧过渡峰值过渡尾帧交面':counts}
            if label=='微笑':
                corners=(abs(abs(rest[:,0])-.022)<.003)&(abs(rest[:,2]-1.619)<.004)&(rest[:,1]<-.126)&np.isin(np.arange(len(rest)),np.unique(faces))
                assert np.count_nonzero(corners)>=4,'嘴角取样不完整'
                transform=np.asarray(heads[0]@heads[2].inverted())
                aligned=np.einsum('ij,kj->ik',samples[2][corners],transform[:3,:3])+transform[:3,3]
                assert np.all(np.isfinite(aligned)),'嘴角头骨对齐坐标无效'
                lift=float(np.median(aligned[:,2]-samples[0][corners,2]))
                assert lift>.0017,'微笑没有真正抬升嘴角：'+str(lift)
                expressions[label]['嘴角抬升毫米']=round(lift*1000,4)
        reports.append({'蒙皮':mode,'层级':level,'口唇三角面':len(faces),'中立交面':0,
                        '张口三六十度交面':jaw,'表情':expressions,'复位':'通过'})
report=ROOT/'docs'/(title+'口唇检查.json')
data=json.loads(report.read_text()) if report.exists() else {'资产':title}
data[args.format]={'检查结果':'通过','检查项':reports}
report.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
print(title+args.format+'口唇返折、下颌、微笑与复位检查通过。')
