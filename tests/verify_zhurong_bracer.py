"""实测护臂薄壁、真实扣孔、闭合部件及三级游戏动作。"""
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

parser=argparse.ArgumentParser(description='祝融护臂实物与游戏回读')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
c=bpy.data.collections['GOD_ZR']
probes={side:{'厚度':np.asarray(c.objects['火祭饰_铜护臂.'+side]['壁厚探针']),
              '扣孔':np.asarray(c.objects['火祭饰_护臂革衬.'+side]['扣带孔探针'])} for side in ['L','R']}
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/'assets/runtime/gods/GOD_ZR.glb' if args.format=='glb' else ROOT/'exports/GOD_ZR/GOD_ZR.fbx'
    bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(path))
    scene=bpy.data.scenes.new('护臂游戏回读')
    bpy.context.window.scene=scene
    for obj in [o for o in bpy.data.objects if o.type in ['ARMATURE','MESH']]:
        scene.collection.objects.link(obj)
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
if args.format=='source':
    parts=[o for o in c.objects if o.name.startswith(('火祭饰_铜护臂.','火祭饰_护臂焰铭.','火祭饰_护臂革衬.','火祭饰_护臂双扣.'))]
    assert len(parts)==8,'双侧护臂的甲、焰纹、革衬与双扣不完整'
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    levels=[(body,parts)]
if args.format!='source':
    levels=[(o,[o]) for o in lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,'GOD_ZR')]
graph=bpy.context.evaluated_depsgraph_get()


def extract(selections):
    points,faces=[],[]
    for obj,triangles in selections:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        ids=sorted({i for face in triangles for i in face})
        remap={v:len(points)+i for i,v in enumerate(ids)}
        points.extend(obj.matrix_world@mesh.vertices[i].co for i in ids)
        faces.extend(tuple(remap[i] for i in face) for face in triangles)
        evaluated.to_mesh_clear()
    assert all(np.isfinite(p).all() for p in points),'护臂实际变形坐标失效'
    return points,faces


def holes(tree,values):
    for point,direction in values:
        direction=Vector(direction)
        assert tree.ray_cast(Vector(point)+direction*.006,-direction,.012)[0] is None,'护臂的扣孔或背侧开口被堵住'


def topology(points,faces,expected):
    mesh=bpy.data.meshes.new('护臂结构实测')
    mesh.from_pydata(points,[],faces)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
    assert all(e.is_manifold for e in bm.edges),'护臂薄壁或扣件有破口'
    assert bm.calc_volume(signed=True)>0,'护臂部件没有外向体积'
    assert len(bm.verts)-len(bm.edges)+len(bm.faces)==expected,'护臂扣孔或镂空焰纹拓扑丢失'
    unseen=set(bm.verts)
    components={}
    count=0
    while unseen:
        seed=unseen.pop()
        stack=[seed]
        components[seed]=count
        while stack:
            vertex=stack.pop()
            for edge in vertex.link_edges:
                other=edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other)
                    components[other]=count
                    stack.append(other)
        count+=1
    bm.verts.index_update()
    membership={v.index:components[v] for v in bm.verts}
    bm.to_mesh(mesh)
    bm.free()
    mesh.calc_loop_triangles()
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    assert all(t.area>0 for t in mesh.loop_triangles),'护臂实体有零面积面'
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],triangles,all_triangles=True)
    intersections=sum(a<b and membership[triangles[a][0]]==membership[triangles[b][0]] and set(triangles[a]).isdisjoint(triangles[b]) for a,b in tree.overlap(tree))
    assert intersections==0,f'护臂连通部件内部反折：{intersections}处'
    bpy.data.meshes.remove(mesh)
    return count


report={'格式':args.format,'结构检查':[],'动作检查':[]}
for level,(body,parts) in enumerate(levels):
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    selections={(side,name):[] for side in ['L','R'] for name in ['祝融_赤铜','祝融_鎏线','祝融_革']}
    skin_faces=[]
    for obj in {body,*parts}:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        for side in ['L','R']:
            bound={v.index for v in mesh.vertices if any(obj.vertex_groups[g.group].name=='lowerarm02.'+side and g.weight>.999 for g in v.groups)}
            for name in ['祝融_赤铜','祝融_鎏线','祝融_革']:
                faces=[tuple(t.vertices) for t in mesh.loop_triangles if mesh.materials[t.material_index].name.split('.')[0]==name and all(i in bound for i in t.vertices)]
                if faces:
                    selections[side,name].append((obj,faces))
        if obj==body:
            skin_faces=[tuple(t.vertices) for t in mesh.loop_triangles if args.format=='source' or mesh.materials[t.material_index].name=='祝融_皮肤']
        assert all(abs(n.vector.length-1)<.0005 for n in mesh.corner_normals),'护臂实际角点法线失效'
        evaluated.to_mesh_clear()
    assert skin_faces and all(selections.values()),'实际回读未找到完整皮肤和双侧护臂'
    for side in ['L','R']:
        components={}
        trees={}
        for name,expected in [('祝融_赤铜',2),('祝融_鎏线',16),('祝融_革',-14)]:
            points,faces=extract(selections[side,name])
            components[name]=topology(points,faces,expected)
            trees[name]=BVHTree.FromPolygons(points,faces,all_triangles=True)
        holes(trees['祝融_革'],probes[side]['扣孔'])
        holes(trees['祝融_赤铜'],probes[side]['扣孔'][:1])
        widths=[]
        for point,direction in probes[side]['厚度']:
            direction=Vector(direction)
            first=trees['祝融_赤铜'].ray_cast(Vector(point)+direction*.010,-direction,.020)[0]
            assert first is not None,f'{args.format} 层级{level} {side} 的实际护臂甲面未命中：{point.tolist()}'
            second=trees['祝融_赤铜'].ray_cast(first-direction*.000005,-direction,.005)[0]
            assert second is not None,'护臂没有真实内壁'
            widths.append((first-second).length)
        assert .0012<min(widths) and max(widths)<.0024,'实际护臂厚度偏离薄甲尺寸'
        report['结构检查'].append({'距离层级':level,'侧别':side,'闭合连通部件数':components,'贯通扣孔':8,'部件内部自交':0,'壁厚毫米':[round(min(widths)*1000,4),round(max(widths)*1000,4)]})
        print('已完成护臂结构检查',report['结构检查'][-1],flush=True)
    if args.format=='source':
        original=c.objects['火祭饰_护臂革衬.R']
        damaged=original.copy()
        damaged.data=original.data.copy()
        c.objects.link(damaged)
        point,direction=[Vector(p) for p in probes['R']['扣孔'][0]]
        across=direction.cross(Vector((0,0,1))).normalized()*.0015
        along=direction.cross(across).normalized()*.0015
        bm=bmesh.new()
        bm.from_mesh(damaged.data)
        bm.faces.new([bm.verts.new(point+across*a+along*b) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]])
        bm.to_mesh(damaged.data)
        bm.free()
        bpy.context.view_layer.update()
        rejected=False
        try:
            holes(BVHTree.FromObject(damaged,graph),probes['R']['扣孔'])
        except AssertionError:
            rejected=True
        data=damaged.data
        bpy.data.objects.remove(damaged,do_unlink=True)
        bpy.data.meshes.remove(data)
        assert rejected,'真实封孔损坏没有被检出'
        holes(trees['祝融_革'],probes['R']['扣孔'])
        report['真实封孔拒绝及恢复']='通过'
    if args.format!='source':
        all_selections=[item for values in selections.values() for item in values]
        checked=0
        for label in ['握拳','关节检查','炎爆','火环','焚天']:
            play_action(rig,[o for o in bpy.data.objects if o.type=='MESH'],label,args.format)
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            baseline=np.asarray(extract(all_selections)[0])
            for frame in [1,7,13,19,25]:
                bpy.context.scene.frame_set(frame)
                bpy.context.view_layer.update()
                skin=BVHTree.FromPolygons(*extract([(body,skin_faces)]),all_triangles=True)
                tree=BVHTree.FromPolygons(*extract(all_selections),all_triangles=True)
                overlaps=skin.overlap(tree)
                assert not overlaps,f'{args.format} {level} {label} {frame} 护臂穿肤：{len(overlaps)}处'
                checked+=1
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            assert np.max(abs(np.asarray(extract(all_selections)[0])-baseline))<1e-6,'护臂动作切回后没有复位'
        report['动作检查'].append({'距离层级':level,'实际姿态数':checked,'完整皮肤交面':0,'复位':'通过'})
path=ROOT/'docs'/('祝融护臂'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')
path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('祝融护臂薄壁、镂空、扣孔及所选格式的实际检查通过。',flush=True)
