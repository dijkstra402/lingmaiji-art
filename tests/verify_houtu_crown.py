"""实际检查后土五岳山冠的通孔、薄壁、镶托、头骨跟随和三级回读。"""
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

parser=argparse.ArgumentParser(description='后土五岳山冠实物与游戏回读')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_后土.blend'))
bpy.context.window.scene=bpy.data.scenes['后土_编辑']
c=bpy.data.collections['GOD_HT']
rig=c.objects['GOD_HT_Rig']
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
names=['后土冠_曲面鎏金冠座','后土冠_五岳镂空山片','后土冠_五岳温玉','后土冠_包金镶托与双铆']
holes=np.asarray(c.objects[names[1]]['通孔探针'])
walls=np.asarray(c.objects[names[1]]['壁厚探针'])
roots=[Vector(p) for p in c.objects[names[1]]['承托根部']]
gem_probes=np.asarray(c.objects[names[2]]['玉心探针'])
graph=bpy.context.evaluated_depsgraph_get()


def geometry(obj,selection=None):
    mesh=obj.evaluated_get(graph).data
    mesh.calc_loop_triangles()
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles] if selection is None else selection
    ids=sorted({i for face in triangles for i in face})
    remap={index:i for i,index in enumerate(ids)}
    return [obj.matrix_world@mesh.vertices[i].co for i in ids],[tuple(remap[i] for i in face) for face in triangles]


def topology(points,faces):
    data=bpy.data.meshes.new('山冠实物检查')
    data.from_pydata(points,[],faces)
    mesh=bmesh.new()
    mesh.from_mesh(data)
    bmesh.ops.remove_doubles(mesh,verts=list(mesh.verts),dist=.0000001)
    assert all(e.is_manifold for e in mesh.edges),'山冠实体有实际破口'
    assert mesh.calc_volume(signed=True)>0,'山冠实体体积反向'
    unseen=set(mesh.verts)
    eulers=[]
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
        membership.update((v,len(eulers)) for v in component)
        eulers.append(len(component)-len({e for v in component for e in v.link_edges})+len({f for v in component for f in v.link_faces}))
    groups=[membership[v] for v in mesh.verts]
    mesh.to_mesh(data)
    data.calc_loop_triangles()
    polygons=[tuple(t.vertices) for t in data.loop_triangles]
    assert all(t.area>0 for t in data.loop_triangles),'山冠存在退化面'
    tree=BVHTree.FromPolygons([v.co for v in data.vertices],polygons,all_triangles=True)
    crossings=sum(a<b and set(polygons[a]).isdisjoint(polygons[b]) and groups[polygons[a][0]]==groups[polygons[b][0]] for a,b in tree.overlap(tree))
    components=[]
    for group,euler in enumerate(eulers):
        triangles=[f for f in polygons if groups[f[0]]==group]
        ids=sorted({i for face in triangles for i in face})
        remap={index:i for i,index in enumerate(ids)}
        vertices=[data.vertices[i].co.copy() for i in ids]
        surface=BVHTree.FromPolygons(vertices,[tuple(remap[i] for i in face) for face in triangles],all_triangles=True)
        components.append((euler,len(ids),vertices,surface))
    mesh.free()
    bpy.data.meshes.remove(data)
    assert crossings==0,'山冠单个实体自身交面：'+str(crossings)
    return sorted(eulers),tree,components


refs={name:geometry(c.objects[name]) for name in names}
if args.format=='source':
    levels=[[(c.objects[name],None) for name in names]]
    body=c.objects['连续人体_成女精修']
    for modifier in body.modifiers:
        if modifier.type=='MASK':
            modifier.show_viewport=False
    bpy.context.view_layer.update()
    head_parts=[o for o in c.objects if o.type=='MESH' and (o==body or o.name.startswith('分层束发_'))]
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/'assets/runtime/gods/GOD_HT.glb' if args.format=='glb' else ROOT/'exports/GOD_HT/GOD_HT.fbx'
    bpy.ops.import_scene.gltf(filepath=str(path)) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(path))
    scene=bpy.data.scenes.new('后土山冠实际回读')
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
        selections=[]
        for name,(points,faces) in refs.items():
            tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
            ids={v.index for v in obj.data.vertices if tree.find_nearest(obj.matrix_world@v.co)[3]<.00001}
            triangles=[tuple(t.vertices) for t in obj.data.loop_triangles if all(i in ids for i in t.vertices)]
            assert len(triangles)==len(faces),'山冠实际距离网格丢失薄壁或镶口：'+name
            selections.append((obj,triangles))
        levels.append(selections)

report={'格式':args.format,'实测通孔数':15,'壁厚探针数':30,'检查':[]}
for level,parts in enumerate(levels):
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    trees=[]
    solids=[]
    eulers=[]
    points=[]
    faces=[]
    for obj,selection in parts:
        p,f=geometry(obj,selection)
        print('检查山冠实体：'+obj.name,flush=True)
        euler,tree,components=topology(p,f)
        eulers.append(euler)
        trees.append(tree)
        solids.append(components)
        faces.extend(tuple(i+len(points) for i in face) for face in f)
        points.extend(p)
        ids={i for face in (selection or [tuple(f.vertices) for f in obj.data.polygons]) for i in face}
        for index in ids:
            row=[(obj.vertex_groups[g.group].name,g.weight) for g in obj.data.vertices[index].groups if g.weight>0]
            assert row==[('head',1.0)],'山冠没有完整刚性绑定头骨'
    assert eulers==[[2],[0]*5,[2]*5,[0]*5+[2]*20],'五岳、玉心或真实镶口的闭合部件不完整：'+str(eulers)
    bezels=[surface for euler,count,vertices,surface in solids[3] if euler==0]
    rods=[surface for euler,count,vertices,surface in solids[3] if euler==2 and count==24]
    assert len(rods)==10 and all(rod.overlap(trees[1]) and any(rod.overlap(bezel) for bezel in bezels) for rod in rods),'玉心承托杆未同时连接山片与镶口'
    for euler,count,vertices,gem in solids[2]:
        assert min(bezel.find_nearest(p)[3] for bezel in bezels for p in vertices)<.00025,'玉心与镶口之间缺少实际承托'
    assembly=BVHTree.FromPolygons(points,faces,all_triangles=True)
    assert all(assembly.ray_cast(Vector(point)+Vector(normal)*.008,-Vector(normal),.016)[0] is None for point,normal in holes),'五岳实际通孔被封住'
    thickness=[]
    for point,normal in walls:
        direction=Vector(normal)
        front=trees[1].ray_cast(Vector(point)+direction*.006,-direction,.012)[0]
        assert front is not None,'山片壁厚探针没有命中正面'
        back=trees[1].ray_cast(front-direction*.00001,-direction,.010)[0]
        assert back is not None,'山片没有实体背壁'
        thickness.append((front-back).length*1000)
    assert 1.25<min(thickness)<=max(thickness)<1.55,'山片真实壁厚偏离1.4毫米'
    assert all(trees[0].find_nearest(root)[3]<.0001 for root in roots),'山片根部未接入曲面冠座'
    for row in gem_probes:
        origin=Vector(row[:3])+Vector(row[3:6])*.010
        hit=trees[2].ray_cast(origin,-Vector(row[3:6]),.020)[0]
        assert hit is not None and (origin-hit).length<.009,'镶托中缺少实际弧面玉心'
    before=np.asarray(points)
    head=rig.pose.bones['head']
    neutral=(rig.matrix_world@head.matrix@head.bone.matrix_local.inverted()).copy()
    error=0.
    for angle in [-.35,.35]:
        rig.pose.bones['head'].matrix_basis.identity()
        rotate_world(rig,'head',(0,0,1),angle)
        bpy.context.view_layer.update()
        after=np.asarray([p for obj,selection in parts for p in geometry(obj,selection)[0]])
        transform=np.asarray((rig.matrix_world@head.matrix@head.bone.matrix_local.inverted())@neutral.inverted())
        expected=np.einsum('ij,kj->ki',transform[:3,:3],before)+transform[:3,3]
        assert np.isfinite(after).all() and np.isfinite(expected).all(),'山冠转头坐标出现无效数值'
        error=max(error,float(np.linalg.norm(after-expected,axis=1).max()))
        assert np.linalg.norm(after-before,axis=1).max()>.01 and error<.00002,'山冠实际转头跟随异常'
        if args.format=='source':
            for obj,selection in parts:
                tree=BVHTree.FromPolygons(*geometry(obj,selection),all_triangles=True)
                assert all(not tree.overlap(BVHTree.FromObject(part,graph)) for part in head_parts),'山冠转头时穿入头部皮肤或发束'
    rig.pose.bones['head'].matrix_basis.identity()
    bpy.context.view_layer.update()
    assert abs(np.asarray([p for obj,selection in parts for p in geometry(obj,selection)[0]])-before).max()<.000001,'山冠转头未复位'
    report['检查'].append({'层级':level,'实体部件数':sum(map(len,eulers)),'壁厚毫米':[min(thickness),max(thickness)],'转头最大误差米':error})
    print('后土山冠实体与转头通过：'+args.format+' 层级'+str(level),flush=True)
if args.format=='source':
    points,faces=refs[names[1]]
    mesh=bpy.data.meshes.new('真实封孔检查')
    mesh.from_pydata(points,[],faces)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    # 在独立副本上封住第一座山窗，原始网格保持可重验。
    center,normal=holes[0]
    normal=Vector(normal)
    across=Vector((0,0,1)).cross(normal).normalized()
    up=normal.cross(across).normalized()
    bm.faces.new([bm.verts.new(Vector(center)+across*x+up*z) for x,z in [(-.01,-.01),(.01,-.01),(.01,.01),(-.01,.01)]])
    bm.to_mesh(mesh)
    bm.free()
    mesh.calc_loop_triangles()
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    assert tree.ray_cast(Vector(center)+normal*.008,-normal,.016)[0] is not None,'真实封孔未被检出'
    bpy.data.meshes.remove(mesh)
    original=BVHTree.FromPolygons(points,faces,all_triangles=True)
    assert original.ray_cast(Vector(center)+normal*.008,-normal,.016)[0] is None,'封孔检查影响了原始资产'
    report['实际封孔拒绝与恢复']='通过'
    from houtu_crown import make_crown
    samples={name:np.asarray(geometry(c.objects[name])[0]) for name in names+['后土冠_山脊细金线']}
    for name in samples:
        bpy.data.objects.remove(c.objects[name],do_unlink=True)
    make_crown(c,rig,{'gold':bpy.data.materials['后土_哑鎏金'],'jade':bpy.data.materials['后土_温润黄玉']})
    bpy.context.view_layer.update()
    for name,before in samples.items():
        after=np.asarray(geometry(c.objects[name])[0])
        assert before.shape==after.shape and abs(before-after).max()<.000001,'山冠重复重建改变了实际几何：'+name
    report['重复重建及头发皮肤间隙']='通过'
report['实际镶托与山片连接']='通过'
report['检查结果']='通过'
label={'source':'源','glb':'GLB','fbx':'FBX'}[args.format]
(ROOT/'docs'/('后土山冠'+label+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
