"""实际回读后土绢带与悬佩，检查衣裙互穿、闭合实体和动作复位。"""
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
from guardian_playback import lod_meshes,play_action
from runtime_emei import disconnect_fbx_bones

parser=argparse.ArgumentParser(description='后土绢带和悬佩实际分层验收')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_后土.blend'))
bpy.context.window.scene=bpy.data.scenes['后土_编辑']
c=bpy.data.collections['GOD_HT']
rig=c.objects['GOD_HT_Rig']
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
graph=bpy.context.evaluated_depsgraph_get()
bpy.context.view_layer.update()


def snapshot(obj,faces=None):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles] if faces is None else faces
    evaluated.to_mesh_clear()
    return points,triangles


def combined(selections):
    points,faces=[],[]
    for obj,selection in selections:
        coords,triangles=snapshot(obj,selection)
        faces.extend(tuple(len(points)+i for i in face) for face in triangles)
        points.extend(coords)
    assert faces,'实际衣装分面缺失'
    return points,faces


def closed(points,faces):
    mesh=bmesh.new()
    for point in points:
        mesh.verts.new(point)
    mesh.verts.ensure_lookup_table()
    for face in faces:
        mesh.faces.new([mesh.verts[i] for i in face])
    bmesh.ops.remove_doubles(mesh,verts=list(mesh.verts),dist=.000001)
    manifold=all(edge.is_manifold for edge in mesh.edges)
    volume=mesh.calc_volume(signed=True)
    mesh.verts.index_update()
    coords=[v.co.copy() for v in mesh.verts]
    polygons=[tuple(v.index for v in face.verts) for face in mesh.faces]
    mesh.free()
    assert manifold and volume>0,'后土绢带有实际破口或反向体积'
    tree=BVHTree.FromPolygons(coords,polygons,all_triangles=True)
    crossings=sum(a<b and set(polygons[a]).isdisjoint(polygons[b]) for a,b in tree.overlap(tree))
    assert crossings==0,'后土绢带自身反折：'+str(crossings)


reference=snapshot(c.objects['后土衣_玉组束腰'])
reference_tree=BVHTree.FromPolygons(*reference,all_triangles=True)
labels=[a.name.rsplit('_',1)[1] for a in bpy.data.actions if a.name.startswith(rig.name+'_')]
frames=[1,7,9,13,17,19,25]
if args.format=='source':
    clothes=[(obj,None) for obj in c.objects if obj.type=='MESH' and obj.name.startswith('后土衣_') and obj.name!='后土衣_玉组束腰']
    jade=[]
    for obj in [o for o in c.objects if o.name.startswith('后土佩_腰璧')]:
        points,faces=snapshot(obj)
        ids={v.index for v in obj.data.vertices if any(obj.vertex_groups[g.group].name.startswith('waist_jade.') and g.weight>.99 for g in v.groups)}
        # 佩钉由腰骨承托，链与玉环由悬佩关节承托；只检查实际悬垂部分。
        jade.append((obj,[face for face in faces if all(i in ids for i in face)]))
    levels=[([(c.objects['后土衣_玉组束腰'],None)],jade,clothes,[])]
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/'assets/runtime/gods/GOD_HT.glb' if args.format=='glb' else ROOT/'exports/GOD_HT/GOD_HT.fbx'
    bpy.ops.import_scene.gltf(filepath=str(path)) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(path))
    scene=bpy.data.scenes.new('后土腰部实际游戏回读')
    for obj in [o for o in bpy.data.objects if o.type in ['MESH','ARMATURE']]:
        scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
    rig=next(o for o in scene.objects if o.type=='ARMATURE')
    if args.format=='fbx':
        disconnect_fbx_bones(rig)
    graph=bpy.context.evaluated_depsgraph_get()
    levels=[]
    for obj in lod_meshes([o for o in scene.objects if o.type=='MESH'],args.format,'GOD_HT'):
        obj.data.calc_loop_triangles()
        points=[obj.matrix_world@v.co for v in obj.data.vertices]
        belt_ids={i for i,p in enumerate(points) if reference_tree.find_nearest(p)[3]<.00002}
        belt=[tuple(t.vertices) for t in obj.data.loop_triangles if all(i in belt_ids for i in t.vertices)]
        assert len(belt)==len(reference[1]),'实际游戏绢带没有保留完整薄层：'+obj.name
        belt_faces=set(belt)
        jade_ids={v.index for v in obj.data.vertices if any(obj.vertex_groups[g.group].name.startswith('waist_jade.') and g.weight>.99 for g in v.groups)}
        jade=[tuple(t.vertices) for t in obj.data.loop_triangles if all(i in jade_ids for i in t.vertices)]
        clothes=[tuple(t.vertices) for t in obj.data.loop_triangles if t.material_index in
                 {i for i,mat in enumerate(obj.data.materials) if mat.name in ['后土_赭金织锦','后土_月米素绢','后土_赤褐长绫','后土_深棕内衫']}
                 and tuple(t.vertices) not in belt_faces]
        levels.append(([(obj,belt)],[(obj,jade)],[(obj,clothes)],[obj]))

report={'格式':args.format,'绢带实体':'通过','真实破口拒绝及恢复':'通过','受检动作':labels,'采样帧':frames,'动作检查':[]}
for level,(belt,jade,clothes,meshes) in enumerate(levels):
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    points,faces=combined(belt)
    # 仅保留被选实物的顶点，合并游戏网格的其他部位不参加闭合性判断。
    ids=sorted({i for face in faces for i in face})
    remap={old:new for new,old in enumerate(ids)}
    points=[points[i] for i in ids]
    faces=[tuple(remap[i] for i in face) for face in faces]
    closed(points,faces)
    rejected=False
    try:
        closed(points,faces[:-1])
    except AssertionError:
        rejected=True
    assert rejected,'删除真实绢带三角面后未被拒绝'
    closed(points,faces)
    modes=[True,False] if args.format=='source' else [False]
    for preserve in modes:
        for obj in {o for selections in [belt,jade,clothes] for o,_ in selections}:
            for modifier in obj.modifiers:
                if modifier.type=='ARMATURE':
                    modifier.use_deform_preserve_volume=preserve
        poses=0
        for label in labels:
            play_action(rig,meshes,label,args.format)
            start=[]
            for frame in frames:
                bpy.context.scene.frame_set(frame)
                bpy.context.view_layer.update()
                clothing=BVHTree.FromPolygons(*combined(clothes),all_triangles=True)
                band=BVHTree.FromPolygons(*combined(belt),all_triangles=True)
                hanging=BVHTree.FromPolygons(*combined(jade),all_triangles=True)
                assert not band.overlap(clothing),'绢带与实际衣裙交面：'+str((args.format,level,preserve,label,frame))
                assert not hanging.overlap(clothing) and not hanging.overlap(band),'腰玉或金链被实际衣裙遮切：'+str((args.format,level,preserve,label,frame))
                points=np.asarray(combined(belt+jade)[0])
                assert np.isfinite(points).all(),'绢带悬佩出现无效坐标'
                if frame==1:
                    start=points
                if frame==25 and label!='倒地':
                    assert abs(points-start).max()<.0001,'绢带或悬佩切换未复位'
                poses+=1
            print('后土腰部关键帧分层通过：'+label+'，层级'+str(level)+'，保体积'+str(preserve),flush=True)
        report['动作检查'].append({'层级':level,'保体积':preserve,'姿态数':poses,'绢带及悬佩衣装交面':0})
    print('后土腰部实际分层通过：'+args.format+' 层级'+str(level),flush=True)
report['检查结果']='通过'
label={'source':'源','glb':'GLB','fbx':'FBX'}[args.format]
(ROOT/'docs'/('后土腰部'+label+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)
