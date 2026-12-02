"""实测肩甲分层、叠层通孔、实体铆扣与三级游戏回读。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import lod_meshes

parser=argparse.ArgumentParser(description='检查蓐收肩甲实物装配')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_蓐收.blend'))
bpy.context.window.scene=bpy.data.scenes['蓐收_编辑']
rig=bpy.data.objects['GOD_RS_Rig']
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
c=bpy.data.collections['GOD_RS']
probes={side:[list(p) for p in c['肩甲穿孔轴.'+side]] for side in ['L','R']}
expected={side:[2-2*c.objects['蓐收甲_叠片肩甲_'+side+'_'+str(i)]['设计通孔数'] for i in range(3)] for side in ['L','R']}


def geometry(obj):
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    faces=[tuple(t.vertices) for t in mesh.loop_triangles]
    assert all(t.area>0 for t in mesh.loop_triangles),obj.name+'包含退化面'
    assert all(abs(n.vector.length-1)<.0005 for n in mesh.corner_normals),obj.name+'法线失效'
    evaluated.to_mesh_clear()
    return points,faces


def topology(points,faces,name):
    mesh=bpy.data.meshes.new('肩甲实际连通检查')
    mesh.from_pydata(points,[],faces)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-7)
    assert all(e.is_manifold for e in bm.edges),name+'有破口或非流形接缝'
    assert all(v.is_manifold for v in bm.verts),name+'有相互捏合的非流形顶点'
    assert bm.calc_volume(signed=True)>0,name+'体积或内外朝向失效'
    unseen=set(bm.verts)
    euler=[]
    while unseen:
        stack=[unseen.pop()]
        group=set(stack)
        while stack:
            for edge in stack.pop().link_edges:
                for v in edge.verts:
                    if v in unseen:
                        unseen.remove(v)
                        group.add(v)
                        stack.append(v)
        euler.append(len(group)-len({e for v in group for e in v.link_edges})+len({f for v in group for f in v.link_faces}))
    bm.free()
    bpy.data.meshes.remove(mesh)
    return sorted(euler)


def clear_holes(tree,side):
    for p in probes[side]:
        assert tree.ray_cast(Vector(p[:3]),Vector(p[3:6]),p[6])[0] is None,side+'实际叠层铆孔被封堵'


records=[]
if args.format=='source':
    for side in ['L','R']:
        trees=[]
        points=[]
        faces=[]
        for layer in range(3):
            obj=c.objects['蓐收甲_叠片肩甲_'+side+'_'+str(layer)]
            assert all(len(v.groups)==1 and obj.vertex_groups[v.groups[0].group].name=='upperarm01.'+side and abs(v.groups[0].weight-1)<.0001 for v in obj.data.vertices),obj.name+'布尔新顶点没有统一绑定肩甲关节'
            p,f=geometry(obj)
            actual=topology(p,f,obj.name)
            assert actual==[expected[side][layer]],obj.name+f'实际通孔数量不符：{actual}，预期{expected[side][layer]}'
            trees.append(BVHTree.FromPolygons(p,f,all_triangles=True))
            faces.extend(tuple(len(points)+v for v in face) for face in f)
            points.extend(p)
            pins=c.objects['蓐收甲_肩缘铆钉_'+side+'_'+str(layer)]
            p,f=geometry(pins)
            assert topology(p,f,pins.name)==[2]*5,pins.name+'不是五枚闭合铆扣'
        assert all(not trees[a].overlap(trees[b]) for a,b in [(0,1),(1,2),(0,2)]),side+'肩甲实体相互穿插'
        clear_holes(BVHTree.FromPolygons(points,faces,all_triangles=True),side)
        records.append({'侧':side,'板件Euler':sorted(expected[side]),'贯穿叠层孔轴数':len(probes[side]),'铆扣数':15,'相邻板件交面':0})
    original=c.objects['蓐收甲_叠片肩甲_L_0']
    damaged=original.copy()
    damaged.data=original.data.copy()
    c.objects.link(damaged)
    bm=bmesh.new()
    bm.from_mesh(damaged.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[bm.faces[0]],context='FACES')
    bm.to_mesh(damaged.data)
    bm.free()
    rejected=False
    try:
        topology(*geometry(damaged),damaged.name)
    except AssertionError:
        rejected=True
    assert rejected,'真实破损肩甲没有被拒绝'
    data=damaged.data
    bpy.data.objects.remove(damaged,do_unlink=True)
    bpy.data.meshes.remove(data)
    assert topology(*geometry(original),original.name)==[expected['L'][0]],'恢复后肩甲未通过'
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.format=='glb':
        bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime/gods/GOD_RS.glb'),disable_bone_shape=True)
    if args.format=='fbx':
        bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports/GOD_RS/GOD_RS.fbx'))
    for obj in lod_meshes(list(bpy.data.objects),args.format,'GOD_RS'):
        obj.data.calc_loop_triangles()
        for side in ['L','R']:
            driven={v.index for v in obj.data.vertices if any(obj.vertex_groups[g.group].name=='upperarm01.'+side and g.weight>.999 for g in v.groups)}
            selected=[tuple(t.vertices) for t in obj.data.loop_triangles if all(v in driven for v in t.vertices) and obj.data.materials[t.material_index].name.split('.')[0]=='蓐收_锻金甲']
            ids=sorted({i for face in selected for i in face})
            indices={v:i for i,v in enumerate(ids)}
            points=[obj.matrix_world@obj.data.vertices[i].co for i in ids]
            faces=[tuple(indices[v] for v in face) for face in selected]
            actual=topology(points,faces,obj.name+side)
            assert actual==sorted(expected[side]),obj.name+side+'肩甲距离整理破坏实体或孔洞'
            clear_holes(BVHTree.FromPolygons(points,faces,all_triangles=True),side)
            records.append({'网格':obj.name,'侧':side,'板件Euler':actual,'贯穿叠层孔轴数':len(probes[side])})
suffix={'source':'源','glb':'GLB','fbx':'FBX'}[args.format]
(ROOT/'docs'/('蓐收肩甲'+suffix+'检查.json')).write_text(json.dumps({'格式':args.format,'板件与铆孔':records,'真实破损拒绝与恢复':'通过' if args.format=='source' else '源检查单独验证','美术状态':'整体仍待继续精修'},ensure_ascii=False,indent=2)+'\n')
print('肩甲分层、真实通孔、实体铆扣与实际回读检查通过。',flush=True)
