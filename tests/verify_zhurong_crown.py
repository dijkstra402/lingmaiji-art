"""实测七焰冠通孔、薄壁、镶口和实际游戏绑定，并验证损坏输入恢复。"""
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
from guardian_playback import lod_meshes
from runtime_emei import disconnect_fbx_bones

parser=argparse.ArgumentParser(description='祝融冠饰实物与游戏回读检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
c=bpy.data.collections['GOD_ZR']
crown=c.objects['火祭饰_七焰祭冠']
holes=np.asarray(crown['通孔探针'],dtype=float).reshape(7,5,3)
roots=np.asarray(crown['承托根部'],dtype=float).reshape(7,3)
rig=bpy.data.objects['GOD_ZR_Rig']
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
objects=[c.objects[name] for name in ['火祭饰_七焰祭冠','火祭饰_束发冠箍','火祭饰_冠箍鎏钉','火祭饰_额心丹焰','火祭饰_冠焰鎏脉']]
expected=[[0]*7,[0],[2]*12,[2],[0]*3+[2]*14]
if args.format!='source':
    path=ROOT/'assets/runtime/gods/GOD_ZR.glb' if args.format=='glb' else ROOT/'exports/GOD_ZR/GOD_ZR.fbx'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(path))
    rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
    if args.format=='fbx':
        disconnect_fbx_bones(rig)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    objects=lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,'GOD_ZR')
    scene=bpy.data.scenes.new('冠饰实际回读检查')
    scene.collection.objects.link(rig)
    for obj in objects:
        scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
selections={}


def surface(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    all_points=[obj.matrix_world@v.co for v in mesh.vertices]
    if obj not in selections:
        indices=[t for t in mesh.loop_triangles if args.format=='source' or mesh.materials[t.material_index].name in ['祝融_赤铜','祝融_鎏线','祝融_丹髓'] and all(all_points[i].z>1.75 for i in t.vertices)]
        ids=sorted({i for t in indices for i in t.vertices})
        remap={v:i for i,v in enumerate(ids)}
        selections[obj]=(ids,[tuple(remap[i] for i in t.vertices) for t in indices])
    ids,faces=selections[obj]
    points=[all_points[i] for i in ids]
    assert all(abs(n.vector.length-1)<.0005 for n in mesh.corner_normals),'冠饰实际角点法线无效'
    evaluated.to_mesh_clear()
    return points,faces


def topology(points,faces):
    mesh=bpy.data.meshes.new('冠饰拓扑实测')
    mesh.from_pydata(points,[],faces)
    volume=bmesh.new()
    volume.from_mesh(mesh)
    bmesh.ops.remove_doubles(volume,verts=list(volume.verts),dist=.000001)
    assert all(edge.is_manifold for edge in volume.edges),'冠饰实物有破口或非流形接缝'
    assert volume.calc_volume(signed=True)>0,'冠饰实物朝向反转'
    unseen=set(volume.verts)
    values=[]
    membership={}
    while unseen:
        seed=unseen.pop()
        component={seed}
        stack=[seed]
        while stack:
            vertex=stack.pop()
            for edge in vertex.link_edges:
                other=edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other)
                    component.add(other)
                    stack.append(other)
        membership.update((v,len(values)) for v in component)
        values.append(len(component)-len({e for v in component for e in v.link_edges})+len({f for v in component for f in v.link_faces}))
    groups=[membership[v] for v in volume.verts]
    volume.to_mesh(mesh)
    mesh.calc_loop_triangles()
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    assert all(t.area>0 for t in mesh.loop_triangles),'冠饰实物含退化面'
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],triangles,all_triangles=True)
    neighbours=[set(t) for t in triangles]
    crossings=sum(a<b and neighbours[a].isdisjoint(neighbours[b]) and (args.format=='source' or groups[triangles[a][0]]==groups[triangles[b][0]]) for a,b in tree.overlap(tree))
    volume.free()
    bpy.data.meshes.remove(mesh)
    return sorted(values),tree,crossings


def blocked(tree):
    return sum(tree.ray_cast(Vector(p)+Vector((0,-.04,0)),Vector((0,1,0)),.08)[0] is not None for p in holes.reshape(-1,3))


records=[]
for index,obj in enumerate(objects):
    points,faces=surface(obj)
    values,tree,crossings=topology(points,faces)
    assert values==sorted(expected[index] if args.format=='source' else [0]*11+[2]*27),'冠饰通孔、镶边或刻面部件拓扑不符：'+str((obj.name,values))
    assert not crossings,'冠饰薄壁或镶边自交：'+str((obj.name,crossings))
    if args.format!='source' or index==0:
        assert blocked(tree)==0,'实际焰片通孔被封住或距离简化后消失'
    selected=set(selections[obj][0])
    for vertex in obj.data.vertices:
        if args.format!='source' and vertex.index not in selected:
            continue
        assert len(vertex.groups)==1 and obj.vertex_groups[vertex.groups[0].group].name=='head' and abs(vertex.groups[0].weight-1)<.00001,'冠饰没有完整刚性绑定头骨'
    before=np.asarray([list(p) for p in points])
    head=rig.pose.bones['head']
    old=(rig.matrix_world@head.matrix@head.bone.matrix_local.inverted()).copy()
    rotate_world(rig,'head',(0,0,1),.35)
    bpy.context.view_layer.update()
    after=np.asarray([list(p) for p in surface(obj)[0]])
    transform=np.asarray((rig.matrix_world@head.matrix@head.bone.matrix_local.inverted())@old.inverted())
    error=float(np.max(np.linalg.norm(after-(np.einsum('ij,kj->ik',before,transform[:3,:3])+transform[:3,3]),axis=1)))
    assert error<.00002 and float(np.linalg.norm(after-before,axis=1).max())>.01,'冠饰转头跟随有误'
    head.matrix_basis.identity()
    bpy.context.view_layer.update()
    assert np.max(abs(np.asarray([list(p) for p in surface(obj)[0]])-before))<.000001,'冠饰转头未能复位'
    records.append({'名称':obj.name,'闭合部件数':len(values),'闭合环状部件数':values.count(0),'转头误差米':error,'三角面数':len(faces),'自交对数':crossings})

if args.format=='source':
    points,faces=surface(crown)
    _,tree,_=topology(points,faces)
    thickness=[]
    for index in (part*320+edge*4 for part in range(7) for edge in range(0,80,4)):
        face=crown.data.polygons[index]
        center=sum((crown.data.vertices[i].co for i in face.vertices),Vector())/len(face.vertices)
        first=tree.ray_cast(center+Vector((0,-.01,0)),Vector((0,1,0)),.02)[0]
        second=tree.ray_cast(first+Vector((0,.00001,0)),Vector((0,1,0)),.02)[0]
        thickness.append((second-first).length*1000)
    assert .9<min(thickness)<=max(thickness)<1.3,'真实焰片厚度偏离薄壁工艺'
    damaged=crown.copy()
    damaged.data=crown.data.copy()
    c.objects.link(damaged)
    mesh=bmesh.new()
    mesh.from_mesh(damaged.data)
    mesh.verts.ensure_lookup_table()
    mesh.faces.new(tuple(mesh.verts[i] for i in range(80,160)))
    mesh.to_mesh(damaged.data)
    mesh.free()
    p,f=surface(damaged)
    filled=BVHTree.FromPolygons(p,f,all_triangles=True)
    assert blocked(filled)>0,'真实封孔未被通孔检查检出'
    data=damaged.data
    bpy.data.objects.remove(damaged,do_unlink=True)
    bpy.data.meshes.remove(data)
    assert blocked(tree)==0,'封孔检查影响原始冠饰'
    _,band,_=topology(*surface(objects[1]))
    assert all(band.find_nearest(Vector(root))[3]<.0005 for root in roots),'焰片根部没有接入冠箍'
    records.append({'实测焰片厚度毫米':[min(thickness),max(thickness)],'实际封孔拒绝与恢复':'通过','根部承托':'通过'})
title='源' if args.format=='source' else args.format.upper()
(ROOT/'docs'/('祝融冠饰'+title+'检查.json')).write_text(json.dumps({'格式':args.format,'实测通孔采样数':35,'实测':records,'结果':'通过','整体美术':'待继续打磨'},ensure_ascii=False,indent=2)+'\n')
print('祝融'+title+'冠饰通孔、闭合薄壁、镶口和转头复位检查通过。',flush=True)
