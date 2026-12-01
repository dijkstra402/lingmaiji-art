"""实测束腰叠层、穿孔、带钩、闭合部件和实际衣肤分层。"""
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
from guardian_playback import lod_meshes,play_action
from runtime_emei import disconnect_fbx_bones

parser=argparse.ArgumentParser(description='祝融束腰实物与游戏分层检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
c=bpy.data.collections['GOD_ZR']
probes={key:np.asarray(c.objects['火祭衣_束腰'][key]) for key in ['叠合穿孔探针','壁厚探针','叠合间隙探针']}
contact=Vector(c.objects['火祭饰_焰形带扣']['带钩接触探针'])
names=['火祭衣_束腰','火祭衣_束腰鞍缝','火祭衣_束腰革袢','火祭饰_焰形带扣','火祭饰_带钩金错纹']
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/'assets/runtime/gods/GOD_ZR.glb' if args.format=='glb' else ROOT/'exports/GOD_ZR/GOD_ZR.fbx'
    bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(path))
    scene=bpy.data.scenes.new('束腰游戏回读')
    bpy.context.window.scene=scene
    for obj in [o for o in bpy.data.objects if o.type in ['ARMATURE','MESH']]:
        scene.collection.objects.link(obj)
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
if args.format=='source':
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    for modifier in list(body.modifiers):
        if modifier.type=='MASK':
            body.modifiers.remove(modifier)
    parts=[c.objects[name] for name in names]
    clothes=[o for o in c.objects if o.name in ['火祭衣_前斜帛','火祭衣_背斜帛'] or o.name.startswith(('火祭衣_裙片_','训练内衫与长裤_'))]
    levels=[(body,parts,clothes)]
if args.format!='source':
    levels=[(o,[o],[o]) for o in lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,'GOD_ZR')]
graph=bpy.context.evaluated_depsgraph_get()


def extract(selections):
    points,faces=[],[]
    for obj,triangles in selections:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        if args.format=='source' and (obj==body or obj in clothes):
            # 源裁片可能重选对角线，游戏文件的三角面已在导出时固化。
            mesh.calc_loop_triangles()
            triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
        ids=sorted({i for t in triangles for i in t})
        remap={v:len(points)+i for i,v in enumerate(ids)}
        points.extend(obj.matrix_world@mesh.vertices[i].co for i in ids)
        faces.extend(tuple(remap[i] for i in tri) for tri in triangles)
        evaluated.to_mesh_clear()
    assert all(np.isfinite(p).all() for p in points),'束腰实际变形坐标失效'
    return points,faces


def components(objects,material):
    points,faces,origins=[],[],[]
    for obj in objects:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        selected=[tuple(t.vertices) for t in mesh.loop_triangles if mesh.materials[t.material_index].name.split('.')[0]==material]
        ids=sorted({i for face in selected for i in face})
        remap={v:len(points)+i for i,v in enumerate(ids)}
        points.extend(obj.matrix_world@mesh.vertices[i].co for i in ids)
        faces.extend(tuple(remap[i] for i in face) for face in selected)
        origins.extend((obj,face) for face in selected)
        evaluated.to_mesh_clear()
    data=bpy.data.meshes.new('束腰连通实测')
    data.from_pydata(points,[],faces)
    bm=bmesh.new()
    bm.from_mesh(data)
    source=bm.faces.layers.int.new('来源面')
    for i,face in enumerate(bm.faces):
        face[source]=i
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
    unseen=set(bm.verts)
    results=[]
    while unseen:
        seed=unseen.pop()
        group={seed}
        stack=[seed]
        while stack:
            vertex=stack.pop()
            for edge in vertex.link_edges:
                other=edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other)
                    group.add(other)
                    stack.append(other)
        edges={e for v in group for e in v.link_edges}
        polygons={f for v in group for f in v.link_faces}
        area=sum(f.calc_area() for f in polygons)
        assert area>0,'束腰部件有无面积孤立数据'
        center=sum((f.calc_center_median()*f.calc_area() for f in polygons),Vector())/area
        if not .990<center.z<1.085:
            continue
        assert all(e.is_manifold for e in edges),f'{material} 束腰或扣合件有真实破口：{sum(not e.is_manifold for e in edges)}条边'
        selections={}
        for face in polygons:
            obj,triangle=origins[face[source]]
            selections.setdefault(obj,[]).append(triangle)
        selections=list(selections.items())
        vertices=list(group)
        remap={v:i for i,v in enumerate(vertices)}
        triangles=[tuple(remap[v] for v in face.verts) for face in polygons]
        tree=BVHTree.FromPolygons([v.co for v in vertices],triangles,all_triangles=True)
        intersections=sum(a<b and set(triangles[a]).isdisjoint(triangles[b]) for a,b in tree.overlap(tree))
        assert intersections==0,f'{material} 连通部件内部反折：{intersections}处'
        for obj,selection in selections:
            for i in {i for face in selection for i in face}:
                weights=[(obj.vertex_groups[g.group].name,g.weight) for g in obj.data.vertices[i].groups if g.weight>0]
                assert len(weights)==1 and weights[0][0]=='root' and abs(weights[0][1]-1)<.0001,'束腰没有统一腰骨承托'
        results.append({'选择':selections,'Euler':len(group)-len(edges)+len(polygons)})
    bm.free()
    bpy.data.meshes.remove(data)
    return results


def holes(tree):
    for point,direction in probes['叠合穿孔探针']:
        direction=Vector(direction)
        assert tree.ray_cast(Vector(point)+direction*.009,-direction,.030)[0] is None,'叠合带端的真实穿孔被堵住'


report={'格式':args.format,'结构检查':[],'动作检查':[]}
for level,(body,parts,clothes) in enumerate(levels):
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    groups={name:components(parts,name) for name in ['祝融_革','祝融_赤铜','祝融_鎏线','祝融_麻缝']}
    expected={'祝融_革':(-12,2),'祝融_赤铜':(4,3),'祝融_鎏线':(0,0) if level==2 else (4,2),'祝融_麻缝':(0,0) if level==2 else (760,380)}
    for name,(euler,count) in expected.items():
        assert len(groups[name])==count and sum(g['Euler'] for g in groups[name])==euler,f'{name} 的叠层孔、带钩或细节拓扑丢失'
    selected={}
    for values in groups.values():
        for group in values:
            for obj,faces in group['选择']:
                selected.setdefault(obj,[]).extend(faces)
    selections=list(selected.items())
    leather=[item for group in groups['祝融_革'] for item in group['选择']]
    tree=BVHTree.FromPolygons(*extract(leather),all_triangles=True)
    holes(tree)
    widths=[]
    for point,direction in probes['壁厚探针']:
        direction=Vector(direction)
        first=tree.ray_cast(Vector(point)+direction*.015,-direction,.030)[0]
        assert first is not None,'束腰外表面缺失'
        second=tree.ray_cast(first-direction*.000005,-direction,.007)[0]
        assert second is not None,'束腰没有真实内壁'
        widths.append((first-second).length)
    assert .0030<min(widths) and max(widths)<.0039,'束腰厚度偏离鞣革尺寸'
    point,direction=[Vector(p) for p in probes['叠合间隙探针']]
    cursor=point+direction*.020
    hits=[]
    for _ in range(4):
        hit=tree.ray_cast(cursor,-direction,.040)[0]
        assert hit is not None,'带端未形成真实双层叠合'
        hits.append(hit)
        cursor=hit-direction*.000005
    gap=(hits[1]-hits[2]).length
    assert .00008<gap<.0012,'带端重叠穿插或悬空'
    distance=tree.find_nearest(contact)[3]
    assert distance<.0010,'钩首没有接触穿孔背面的带身'
    report['结构检查'].append({'距离层级':level,'贯穿双层孔轴':4,'壁厚毫米':[round(min(widths)*1000,4),round(max(widths)*1000,4)],'叠层间隙毫米':round(gap*1000,4),'钩首距革面毫米':round(distance*1000,4),'部件内部自交':0})
    print('已完成束腰结构检查',report['结构检查'][-1],flush=True)
    if args.format=='source':
        original=c.objects['火祭衣_束腰']
        damaged=original.copy()
        damaged.data=original.data.copy()
        c.objects.link(damaged)
        point,direction=[Vector(p) for p in probes['叠合穿孔探针'][0]]
        across=direction.cross(Vector((0,0,1))).normalized()*.0025
        along=direction.cross(across).normalized()*.0025
        bm=bmesh.new()
        bm.from_mesh(damaged.data)
        bm.faces.new([bm.verts.new(point+across*a+along*b) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]])
        bm.to_mesh(damaged.data)
        bm.free()
        bpy.context.view_layer.update()
        rejected=False
        try:
            holes(BVHTree.FromObject(damaged,graph))
        except AssertionError:
            rejected=True
        data=damaged.data
        bpy.data.objects.remove(damaged,do_unlink=True)
        bpy.data.meshes.remove(data)
        assert rejected,'真实封孔没有被检查拒绝'
        holes(tree)
        report['真实封孔拒绝与恢复']='通过'
    flesh,cloth=[],[]
    for obj in {body,*clothes}:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        skin_triangles=[]
        cloth_triangles=[]
        for tri in mesh.loop_triangles:
            material=mesh.materials[tri.material_index].name
            if obj==body and (args.format=='source' or material=='祝融_皮肤'):
                skin_triangles.append(tuple(tri.vertices))
            if obj in clothes and (args.format=='source' or material in ['祝融_朱绢','祝融_炭布']):
                cloth_triangles.append(tuple(tri.vertices))
        evaluated.to_mesh_clear()
        if skin_triangles:
            flesh.append((obj,skin_triangles))
        if cloth_triangles:
            cloth.append((obj,cloth_triangles))
    assert flesh and cloth,'束腰检查未找到完整腰部皮肤与衣料'
    checked=0
    for label in ['奔跑','关节检查','炎爆','火环','焚天']:
        play_action(rig,[o for o in bpy.data.objects if o.type=='MESH'],label,args.format)
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        baseline=np.asarray(extract(selections)[0])
        for frame in [1,7,13,19,25]:
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            belt=BVHTree.FromPolygons(*extract(selections),all_triangles=True)
            for title,items in [('皮肤',flesh),('衣料',cloth)]:
                target=BVHTree.FromPolygons(*extract(items),all_triangles=True)
                pairs=belt.overlap(target)
                assert not pairs,f'{args.format} 层级{level} {label} 第{frame}帧束腰穿入{title}：{len(pairs)}处'
            checked+=1
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        assert np.max(abs(np.asarray(extract(selections)[0])-baseline))<1e-6,'束腰动作切回后未复位'
    report['动作检查'].append({'距离层级':level,'实际姿态数':checked,'完整皮肤与衣料交面':0,'复位':'通过'})
path=ROOT/'docs'/('祝融束腰'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')
path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('祝融束腰真实孔壁、叠合、钩首、错误恢复与衣肤分层检查通过。',flush=True)
