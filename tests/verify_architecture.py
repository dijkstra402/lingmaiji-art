"""检查分片屋瓦的真实厚度、闭合拓扑、尺寸与共享材质。"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from architecture import roof
from geometry import collection

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_首批资产.blend'))
bpy.context.window.scene=bpy.data.scenes['青云庭院']
root=bpy.data.collections['灵脉纪_资产库']
bpy.context.scene.view_layers[0].layer_collection.children[root.name].exclude=False
bpy.context.view_layer.update()
materials={key:bpy.data.materials[label] for key,label in [('tile_ceramic','青云_青灰陶瓦'),('beam_wood','青云_老榆木')]}
for material in materials.values():
    assert not any(n.type in ['BUMP','TEX_NOISE'] for n in material.node_tree.nodes),'建筑材质依赖不可导出的程序凹凸'
    shader=material.node_tree.nodes.get('Principled BSDF')
    assert .7<shader.inputs['Roughness'].default_value<.85,'陶瓦与老木的粗糙度异常'
    normal=shader.inputs['Normal'].links[0].from_node
    assert normal.type=='NORMAL_MAP','建筑材质没有标准切线法线'
    image=normal.inputs['Color'].links[0].from_node.image
    assert image.packed_file and tuple(image.size)==(512,512) and image.colorspace_settings.name=='Non-Color','建筑法线没有正确内嵌'
    values=np.array(image.pixels[:]).reshape(512,512,4)[:,:,:3]*2-1
    assert np.all(np.isfinite(values)) and np.max(abs(np.linalg.norm(values,axis=2)-1))<.007,'建筑法线出现无效方向'
    assert np.std(values[:,:,0])>.02 and np.std(values[:,:,1])>.01,'建筑法线没有保留表面细节'
    image=shader.inputs['Base Color'].links[0].from_node.image
    assert tuple(image.size)==(512,512) and image.packed_file,'建筑底色缺失'
results=[]
for key in ['SM_Roof','SM_Gate','SM_Pavilion','SM_Lantern']:
    c=bpy.data.collections[key]
    rows,columns=c['屋面分片行列']
    checks={}
    for prefix,expected in [('青云瓦面_搭接板瓦',c['板瓦片数']),('青云瓦面_分节筒瓦',c['筒瓦片数']),('青云檐端_滴水',c['滴水数']),('青云檐端_圆瓦当',c['瓦当数'])]:
        obj=next(o for o in c.objects if o.name.startswith(prefix))
        mesh=bmesh.new()
        mesh.from_mesh(obj.data)
        assert all(e.is_manifold for e in mesh.edges),obj.name+'出现破口或非流形边'
        remaining=set(mesh.verts)
        volumes=[]
        while remaining:
            pending=[remaining.pop()]
            component=set(pending)
            while pending:
                for edge in pending.pop().link_edges:
                    for v in edge.verts:
                        if v not in remaining:
                            continue
                        remaining.remove(v)
                        component.add(v)
                        pending.append(v)
            faces={f for v in component for f in v.link_faces}
            volume=sum(f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i+1].co))/6 for f in faces for i in range(1,len(f.verts)-1))
            assert volume>1e-10,obj.name+'有反向面或失去真实厚度'
            volumes.append(volume)
        assert len(volumes)==expected,obj.name+'的独立构件数量不一致'
        mesh.free()
        obj.data.calc_loop_triangles()
        triangles=[tuple(t.vertices) for t in obj.data.loop_triangles]
        tree=BVHTree.FromPolygons([v.co for v in obj.data.vertices],triangles,all_triangles=True)
        pairs=[(a,b) for a,b in tree.overlap(tree) if a<b and set(triangles[a]).isdisjoint(triangles[b])]
        assert not pairs,obj.name+'出现非邻面自交：'+str(len(pairs))
        checks[prefix]={'独立片数':len(volumes),'最小体积立方米':round(min(volumes),10),'闭合边界':'通过','非邻面自交数':len(pairs)}
    assert c['板瓦片数']==2*columns*rows and c['筒瓦片数']==2*(columns+1)*rows,'瓦片排布缺少半坡或檐边'
    meshes=[o for o in c.objects if o.type=='MESH']
    assert not any(o.name.startswith(('筒瓦垄','歇山瓦面')) for o in meshes),'旧长条瓦面没有移除'
    assert any(o.name.startswith('青云木构_檐椽') for o in meshes) and any(o.name.startswith('青云木构_檩木') for o in meshes),'屋瓦缺少椽檩承托'
    graph=bpy.context.evaluated_depsgraph_get()
    triangles=0
    points=[]
    for obj in meshes:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        triangles+=len(mesh.loop_triangles)
        assert all(math.isfinite(n) for v in mesh.vertices for n in v.co),'建筑网格出现非有限坐标'
        points.extend(obj.matrix_world@v.co for v in mesh.vertices)
        evaluated.to_mesh_clear()
    assert triangles<230000,'单模块面数超出本批近景预算'
    top=max(p.z for p in points)
    if key=='SM_Lantern':
        assert 1.25<top<1.4,'小石灯屋顶没有按比例缩放'
        assert triangles<40000,'小石灯的铺瓦密度超出近景预算'
    assert sum(o.name.startswith('青云木构_') for o in meshes)==4,'椽檩应按构件合并，避免每根木条单独绘制'
    results.append({'标识':key,'名称':c['名称'],'分片检查':checks,'三角面':triangles,'顶高米':round(top,4),'结果':'通过'})
fixture=collection('石灯比例边界检查')
roof(fixture,materials,0,.38,.31)
assert .12<max(v.co.z for o in fixture.objects for v in o.data.vertices)<.14,'十分之一宽屋顶的脊饰比例失真'
assert fixture['板瓦片数']>0 and fixture['滴水数']>0,'小屋顶丢失结构细节'
(ROOT/'docs/青云建筑检查.json').write_text(json.dumps({'建筑':results,'共享图片':4,'小比例边界':'通过','结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('四项建筑分片瓦的闭合拓扑、正向体积、比例边界与共享图片检查通过。')
