"""检查草木闭合叶片、真实叶柄连接、共享图片与连接错误恢复。"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from foliage import PLANT_ASSETS


def embedded(tree,point):
    direction=Vector((.317,.609,.728)).normalized()
    position,normal,_,distance=tree.ray_cast(point,direction,.025)
    return position is not None and normal.dot(direction)>0 and distance<.025


parser=argparse.ArgumentParser(description='检查草木网格与叶柄连接')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_首批资产.blend')
parser.add_argument('--report',type=Path,default=ROOT/'docs/青云草木检查.json')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(args.source))
for layer in bpy.context.view_layer.layer_collection.children:
    layer.exclude=False
bpy.context.view_layer.update()
images=set()
for label,size in [('青云_草木叶脉',1024),('青云_枝干木皮',512),('青云_竹青纤维',512)]:
    material=bpy.data.materials[label]
    assert not any(n.type in ['BUMP','TEX_NOISE'] for n in material.node_tree.nodes),'草木依赖不可导出的程序凹凸'
    shader=material.node_tree.nodes.get('Principled BSDF')
    assert shader.inputs['Alpha'].default_value==1,'闭合叶片不应依赖透明裁切'
    color=shader.inputs['Base Color'].links[0].from_node.image
    normal=shader.inputs['Normal'].links[0].from_node.inputs['Color'].links[0].from_node.image
    for image in [color,normal]:
        assert image.packed_file and tuple(image.size)==(size,size),'草木图片尺寸或内嵌状态不正确'
        images.add(image)
    assert normal.colorspace_settings.name=='Non-Color','切线法线错误使用颜色转换'
    values=np.array(normal.pixels[:]).reshape(size,size,4)[:,:,:3]*2-1
    assert np.all(np.isfinite(values)) and np.max(abs(np.linalg.norm(values,axis=2)-1))<.007,'草木法线包含无效方向'
    assert np.std(values[:,:,:2])>.01,'草木表面没有保留叶脉或纤维细节'
results=[]
for key in PLANT_ASSETS:
    c=bpy.data.collections[key]
    leaves=next(o for o in c.objects if o.name.startswith('草木_闭合叶片'))
    roots=set(leaves['叶片根索引'])
    tips=set(leaves['叶片尖索引'])
    assert all(abs(n.vector.length-1)<.0005 for n in leaves.data.corner_normals),'叶片方向法线不是单位向量'
    if key=='SM_Grass':
        assert all(not p.use_smooth for p in leaves.data.polygons if set(p.vertices)&roots),'落地草叶根部须保留面法线，避免回读退化'
    if key!='SM_Grass':
        assert all(p.use_smooth for p in leaves.data.polygons),'竹叶与阔叶须保持连续光顺，避免尖端折面'
    assert len(roots)==len(tips)==c['叶片数'],'叶片端点与实际数量不一致'
    mesh=bmesh.new()
    mesh.from_mesh(leaves.data)
    mesh.verts.ensure_lookup_table()
    assert all(edge.is_manifold for edge in mesh.edges),'叶片存在破口或非流形边'
    remaining=set(mesh.verts)
    volumes=[]
    while remaining:
        pending=[remaining.pop()]
        component=set(pending)
        while pending:
            for edge in pending.pop().link_edges:
                for vertex in edge.verts:
                    if vertex not in remaining:
                        continue
                    remaining.remove(vertex)
                    component.add(vertex)
                    pending.append(vertex)
        indices={v.index for v in component}
        assert len(indices&roots)==len(indices&tips)==1,'独立叶片缺少唯一叶根或叶尖'
        origin=mesh.verts[next(iter(indices&roots))].co
        faces={face for vertex in component for face in vertex.link_faces}
        volume=sum((face.verts[0].co-origin).dot((face.verts[i].co-origin).cross(face.verts[i+1].co-origin))/6 for face in faces for i in range(1,len(face.verts)-1))
        assert volume>1e-11,'叶片没有正向实体厚度'
        volumes.append(volume)
        vertices=list(component)
        mapping={v.index:i for i,v in enumerate(vertices)}
        triangles=[tuple(mapping[face.verts[j].index] for j in [0,i,i+1]) for face in faces for i in range(1,len(face.verts)-1)]
        tree=BVHTree.FromPolygons([v.co for v in vertices],triangles,all_triangles=True)
        assert not any(a<b and set(triangles[a]).isdisjoint(triangles[b]) for a,b in tree.overlap(tree)),'独立叶片发生自交'
    assert len(volumes)==c['叶片数'],'闭合叶片实体数量与清单不一致'
    mesh.free()
    leaves.data.calc_loop_triangles()
    uv=leaves.data.uv_layers.active.data
    species=leaves['叶型编号']
    for triangle in leaves.data.loop_triangles:
        points=[uv[index].uv for index in triangle.loops]
        assert all(species/4<v.x<(species+1)/4 and 0<v.y<1 for v in points),'叶片 UV 越过自身叶型图集'
        assert abs((points[1]-points[0]).cross(points[2]-points[0]))>1e-12,'叶片 UV 三角面退化'
    wood=[o for o in c.objects if o.type=='MESH' and o!=leaves]
    if wood:
        vertices=[]
        triangles=[]
        for obj in wood:
            obj.data.calc_loop_triangles()
            uv=obj.data.uv_layers.active.data
            for triangle in obj.data.loop_triangles:
                points=[uv[index].uv for index in triangle.loops]
                assert abs((points[1]-points[0]).cross(points[2]-points[0]))>1e-12,'枝干端面 UV 退化，无法正确使用切线法线'
            base=len(vertices)
            vertices.extend(obj.matrix_world@v.co for v in obj.data.vertices)
            triangles.extend(tuple(base+i for i in t.vertices) for t in obj.data.loop_triangles)
            bm=bmesh.new()
            bm.from_mesh(obj.data)
            assert all(edge.is_manifold for edge in bm.edges),'枝干存在开口或非流形边'
            bm.free()
        tree=BVHTree.FromPolygons(vertices,triangles,all_triangles=True)
        assert all(embedded(tree,leaves.matrix_world@leaves.data.vertices[index].co) for index in roots),c['名称']+'存在悬空叶根'
    points=[obj.matrix_world@v.co for obj in c.objects if obj.type=='MESH' for v in obj.data.vertices]
    assert all(math.isfinite(n) for p in points for n in p),'草木出现非有限坐标'
    assert abs(min(p.z for p in points))<1e-6,'草木基部没有落地'
    if key=='SM_Grass':
        assert all(abs(leaves.data.vertices[index].co.z)<1e-6 for index in roots),'草叶根部悬空'
    height=max(p.z for p in points)
    low,high={'SM_Grass':(.15,.5),'SM_Shrub':(.3,.9),'SM_BambooA':(2,4.3),'SM_BambooB':(2,4.3),'SM_Tree':(4,6.8)}[key]
    assert low<height<high,'草木高度超出米制范围'
    if key=='SM_Tree':
        core=next(o for o in wood if o.name.startswith('草木_连续主枝'))
        bm=bmesh.new()
        bm.from_mesh(core.data)
        assert bm.calc_volume(signed=True)>.05,'乔木主枝体积或面方向不正确'
        bm.free()
        base=[v.co for v in core.data.vertices if v.co.z<1e-5]
        assert max(v.x for v in base)-min(v.x for v in base)>.3,'乔木根颈没有平整扩展的落地面'
        neighbors=[set() for _ in core.data.vertices]
        for edge in core.data.edges:
            a,b=edge.vertices
            neighbors[a].add(b)
            neighbors[b].add(a)
        seen={0}
        pending=[0]
        while pending:
            for vertex in neighbors[pending.pop()]-seen:
                seen.add(vertex)
                pending.append(vertex)
        assert len(seen)==len(core.data.vertices),'乔木主枝没有形成连续网格'
        core.data.calc_loop_triangles()
        triangles=[tuple(t.vertices) for t in core.data.loop_triangles]
        tree=BVHTree.FromPolygons([v.co for v in core.data.vertices],triangles,all_triangles=True)
        assert not any(a<b and set(triangles[a]).isdisjoint(triangles[b]) for a,b in tree.overlap(tree)),'乔木连续主枝发生非邻面自交'
    triangles=sum(len(o.data.loop_triangles) for o in c.objects if o.type=='MESH')
    results.append({'标识':key,'名称':c['名称'],'叶片数':len(volumes),'最小叶片体积立方米':min(volumes),'叶根连接':'落地' if not wood else '叶根位于实体叶柄内','三角面':triangles,'高度米':round(height,4),'结果':'通过'})
c=bpy.data.collections['SM_Shrub']
leaf=next(o for o in c.objects if o.name.startswith('草木_闭合叶片'))
wood=next(o for o in c.objects if o.type=='MESH' and o!=leaf)
tree=BVHTree.FromPolygons([wood.matrix_world@v.co for v in wood.data.vertices],[tuple(t.vertices) for t in wood.data.loop_triangles],all_triangles=True)
vertex=leaf.data.vertices[leaf['叶片根索引'][0]]
original=vertex.co.copy()
vertex.co.z+=2
assert not embedded(tree,leaf.matrix_world@vertex.co),'连接检查没有识别实际悬空叶根'
vertex.co=original
assert embedded(tree,leaf.matrix_world@vertex.co),'叶根复位后没有恢复连接'
assert len(images)==6,'草木没有共用六张图片'
args.report.write_text(json.dumps({'草木':results,'共享图片数':len(images),'独立叶片非邻面自交数':0,'连续主枝非邻面自交数':0,'悬空叶根错误识别与恢复':'通过','结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('五类草木的闭合叶片、叶柄连接、共享图片与错误恢复检查通过。')
