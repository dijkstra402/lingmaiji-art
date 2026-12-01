"""检查山石实体、独立烘焙图集、UV 恢复及洞口通行空间。"""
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
from natural_rocks import ROCK_ASSETS


def overlapping_uvs(meshes):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.context.scene.tool_settings.use_uv_select_sync=False
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='DESELECT')
    bpy.ops.uv.select_overlap(extend=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    return sum(loop.select for obj in meshes for loop in obj.data.uv_layers.active.data)


bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_首批资产.blend'))
bpy.context.window.scene=bpy.data.scenes['青云庭院']
root=bpy.data.collections['灵脉纪_资产库']
bpy.context.scene.view_layers[0].layer_collection.children[root.name].exclude=False
bpy.context.view_layer.update()
assert bpy.context.scene.cycles.samples==32,'离线烘焙改变了庭院正式预览的采样数'
results=[]
all_images=set()
total=0
for key in ROCK_ASSETS:
    c=bpy.data.collections[key]
    meshes=[o for o in c.objects if o.type=='MESH']
    assert not overlapping_uvs(meshes),c['名称']+'存在重叠 UV，不能共用图集烘焙'
    materials={mat for obj in meshes for mat in obj.data.materials}
    assert len(materials)==1,c['名称']+'没有在模块内共用山石材质'
    material=materials.pop()
    assert not any(n.type in ['BUMP','TEX_NOISE','VALTORGB'] for n in material.node_tree.nodes),'游戏材质仍依赖未烘焙的节点'
    shader=material.node_tree.nodes.get('Principled BSDF')
    color=shader.inputs['Base Color'].links[0].from_node.image
    normal=shader.inputs['Normal'].links[0].from_node.inputs['Color'].links[0].from_node.image
    assert tuple(color.size)==(c['岩石图集尺寸'],)*2 and tuple(normal.size)==(1024,1024),'山石图集尺寸不一致'
    assert color.packed_file and normal.packed_file and normal.colorspace_settings.name=='Non-Color','底色或法线未正确内嵌'
    assert color not in all_images and normal not in all_images,'不同模块错误地覆盖了同一烘焙图集'
    all_images.update([color,normal])
    pixels={}
    for name,image in [('底色',color),('法线',normal)]:
        values=np.empty(image.size[0]*image.size[1]*4,dtype=np.float32)
        image.pixels.foreach_get(values)
        assert np.all(np.isfinite(values)),name+'出现非有限像素'
        pixels[name]=values.reshape(image.size[1],image.size[0],4)
    records=[]
    slopes=[]
    colors=[]
    vectors=[]
    for obj in meshes:
        assert 2000<len(obj.data.vertices)<30000,obj.name+'雕刻网格密度异常'
        mesh=bmesh.new()
        mesh.from_mesh(obj.data)
        assert all(edge.is_manifold for edge in mesh.edges),obj.name+'出现非流形边或开口'
        assert mesh.calc_volume(signed=True)>.1*math.prod(obj['目标尺寸米']),obj.name+'失去正常实体体积'
        mesh.free()
        for axis in range(3):
            low=min(v.co[axis] for v in obj.data.vertices)
            high=max(v.co[axis] for v in obj.data.vertices)
            assert abs(high-low-obj['目标尺寸米'][axis])<1e-5,obj.name+'尺寸偏离指定模块'
            assert abs(low if axis==2 else (low+high)/2)<1e-5,obj.name+'局部编辑原点偏移'
        assert max(abs(obj.location[axis]-obj['基准点米'][axis]) for axis in range(2))<1e-5,obj.name+'水平基准点偏移'
        assert abs(min((obj.matrix_world@v.co).z for v in obj.data.vertices)-obj['基准点米'][2])<1e-5,obj.name+'倾斜后没有落在基准高度'
        obj.data.calc_loop_triangles()
        triangles=[tuple(t.vertices) for t in obj.data.loop_triangles]
        assert all(t.area>0 for t in obj.data.loop_triangles),obj.name+'含零面积三角面'
        tree=BVHTree.FromPolygons([v.co for v in obj.data.vertices],triangles,all_triangles=True)
        pairs=[(a,b) for a,b in tree.overlap(tree) if a<b and set(triangles[a]).isdisjoint(triangles[b])]
        assert not pairs,obj.name+'出现非邻面自交：'+str(len(pairs))
        uv=obj.data.uv_layers.active.data
        for triangle in obj.data.loop_triangles:
            points=[uv[i].uv for i in triangle.loops]
            assert all(0<=v.x<=1 and 0<=v.y<=1 for v in points),'UV 超出图集边界'
            assert abs((points[1]-points[0]).cross(points[2]-points[0]))>1e-12,'UV 三角面被压扁'
            center=sum(points,Vector((0,0)))/3
            color_sample=pixels['底色'][min(color.size[1]-1,int(center.y*color.size[1])),min(color.size[0]-1,int(center.x*color.size[0])),:3]
            normal_sample=pixels['法线'][min(normal.size[1]-1,int(center.y*normal.size[1])),min(normal.size[0]-1,int(center.x*normal.size[0])),:3]*2-1
            assert min(color_sample)>.015,obj.name+'的三角面'+str(triangle.index)+'出现未烘焙黑像素'
            assert abs(np.linalg.norm(normal_sample)-1)<.02,obj.name+'的三角面'+str(triangle.index)+'法线不是有效单位方向'
            slopes.append((obj.matrix_world.to_3x3()@triangle.normal).normalized().z)
            colors.append(color_sample)
            vectors.append(normal_sample)
        records.append({'名称':obj.name,'顶点数':len(obj.data.vertices),'三角面':len(triangles),'自交数':len(pairs),'实体':'闭合且体积为正'})
    colors=np.array(colors)
    vectors=np.array(vectors)
    slopes=np.array(slopes)
    assert colors.std()>.025 and vectors[:,:2].std()>.02,'烘焙图集没有保留矿物色差或微表面'
    green=colors[:,1]/colors[:,0]
    assert green[slopes>.6].mean()>green[slopes<.1].mean()+.02,'苔藓没有优先分布在向上表面'
    total+=len(meshes)
    results.append({'标识':key,'名称':c['名称'],'岩石':records,'底色尺寸':list(color.size),'法线尺寸':list(normal.size),'UV重叠数':0,'图集检查':'通过'})
assert total==26 and len(all_images)==12,'山石数量或独立图集数量不一致'
obj=bpy.data.collections['SM_RockLarge'].objects[0]
faces=[face for face in obj.data.polygons if len(face.loop_indices)==4]
target=next(face for face in reversed(faces) if set(face.vertices).isdisjoint(faces[0].vertices))
uv=obj.data.uv_layers.active.data
original=[uv[i].uv.copy() for i in target.loop_indices]
for index,source in zip(target.loop_indices,faces[0].loop_indices):
    uv[index].uv=uv[source].uv
assert overlapping_uvs([obj])>0,'UV 重叠检查没有识别实际错误'
uv=obj.data.uv_layers.active.data
for index,value in zip(target.loop_indices,original):
    uv[index].uv=value
assert overlapping_uvs([obj])==0,'UV 复位后没有恢复无重叠状态'
for obj in bpy.data.collections['SM_Cave'].objects:
    points=[obj.matrix_world@Vector(corner) for corner in obj.bound_box]
    low=[min(p[axis] for p in points) for axis in range(3)]
    high=[max(p[axis] for p in points) for axis in range(3)]
    assert any(high[axis]<start or low[axis]>end for axis,(start,end) in enumerate([(-.8,.8),(-1.2,1.2),(0,2.1)])),'洞口保守包围盒侵占人物通行净空'
report={'资产':results,'岩石总数':total,'图集数量':len(all_images),'洞口保守净空米':[1.6,2.4,2.1],'UV错误识别与恢复':'通过','结果':'通过'}
(ROOT/'docs/青云山石检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('二十六块山石的实体、自交、图集、UV 恢复与洞口通行检查通过。')
