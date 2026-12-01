"""实测六瓣布帽的纤维尺度、展开接缝和内外双层厚度。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from bpy_extras.mesh_utils import mesh_linked_uv_islands
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description='布帽裁片和织纹实物检查')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_行脚土地.blend')
parser.add_argument('--report',type=Path,default=ROOT/'docs/行脚土地布帽检查.json')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(args.source))
bpy.context.window.scene=bpy.data.scenes['行脚土地_编辑']
cap=bpy.data.objects['行脚物_旧布小帽']
band=bpy.data.objects['行脚物_帽口压边']
shader=cap.data.materials[0].node_tree.nodes.get('Principled BSDF')
normal=shader.inputs['Normal'].links[0].from_node.inputs['Color'].links[0].from_node.image
pixels=np.empty(normal.size[0]*normal.size[1]*4,dtype=np.float32)
normal.pixels.foreach_get(pixels)
rgb=pixels.reshape(normal.size[1],normal.size[0],4)[:,:,:2]
spectrum=np.abs(np.fft.fft2(rgb-rgb.mean(axis=(0,1)),axes=(0,1))).sum(axis=2)
row,column=np.unravel_index(np.argmax(spectrum),spectrum.shape)
frequencies=np.array([abs(np.fft.fftfreq(normal.size[0])[column]*normal.size[0]),abs(np.fft.fftfreq(normal.size[1])[row]*normal.size[1])])
assert np.allclose(frequencies,(92,91)),'实际法线图的纤维频率与织物设定不符'
assert shader.inputs['Roughness'].default_value>=.85,'布帽反光不符合旧布表面'

def pitches(obj):
    mesh=obj.data
    mesh.calc_loop_triangles()
    values=[]
    for tri in mesh.loop_triangles:
        a,b,c=[mesh.uv_layers.active.data[i].uv.copy() for i in tri.loops]
        p,q,r=[mesh.vertices[i].co.copy() for i in tri.vertices]
        uv_matrix=np.array([[b.x-a.x,c.x-a.x],[b.y-a.y,c.y-a.y]])
        assert abs(np.linalg.det(uv_matrix))>1e-14,'布帽包含退化UV三角面'
        tangent=np.column_stack((q-p,r-p))@np.linalg.inv(uv_matrix)
        values.append((*((np.linalg.norm(tangent,axis=0)/frequencies)*1000),tri.area))
    values=np.asarray(values)
    result=[]
    for axis in (0,1):
        ordered=values[np.argsort(values[:,axis])]
        weights=np.cumsum(ordered[:,2])/ordered[:,2].sum()
        result.append([float(ordered[np.searchsorted(weights,fraction),axis]) for fraction in (.1,.5,.9)])
    return np.array(result)

report={}
for obj,expected_islands in [(cap,7),(band,1)]:
    assert len(mesh_linked_uv_islands(obj.data))==expected_islands,'六瓣或帽顶接缝未独立展开'
    measured=pitches(obj)
    assert np.all(abs(measured[:,1]-np.array([.55,.60]))<.035),'布帽实际纤维中位间距错误'
    assert np.all(measured[:,0]>.30) and np.all(measured[:,2]<.95),'布帽织纹局部拉伸过大'
    original=np.array([v.uv[:] for v in obj.data.uv_layers.active.data])
    for uv in obj.data.uv_layers.active.data:
        uv.uv.x*=.2
    wrong=pitches(obj)
    assert wrong[0,1]>2,'检查未检出实际UV横向拉伸'
    for uv,value in zip(obj.data.uv_layers.active.data,original):
        uv.uv=value
    assert np.array_equal(np.array([uv.uv[:] for uv in obj.data.uv_layers.active.data]),original),'错误UV复位后仍有残留'
    graph=bpy.context.evaluated_depsgraph_get()
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    faces=[tuple(t.vertices) for t in mesh.loop_triangles]
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    volume=bmesh.new()
    volume.from_mesh(mesh)
    assert all(edge.is_manifold for edge in volume.edges) and volume.calc_volume(signed=True)>0,'帽片未形成正向闭合薄壳'
    volume.free()
    center_y=(max(p.y for p in points)+min(p.y for p in points))/2
    thickness=[]
    for offset in (-.025,0,.025):
        origin=Vector((offset,center_y,max(p.z for p in points)+.02))
        direction=Vector((0,0,-1))
        if obj==band:
            origin=Vector((0,center_y,(min(p.z for p in points)+max(p.z for p in points))/2+offset*.10))
            direction=Vector((1,0,0))
        first=tree.ray_cast(origin,direction,.4)[0]
        assert first is not None,'帽片实物外层未命中'
        second=tree.ray_cast(first+direction*.00001,direction,.4)[0]
        assert second is not None,'帽片没有可实测的内层'
        thickness.append((second-first).length*1000)
    assert min(thickness)>.8 and max(thickness)<3.5,'帽片实体厚度偏离布层'
    evaluated.to_mesh_clear()
    report[obj.name]={'UV裁片数':expected_islands,'实际经纬间距十分位中位九十分位毫米':measured.round(4).tolist(),
                     '实测内外层间距毫米':[round(t,4) for t in thickness],'错误UV拒绝与恢复':'通过','闭合薄壳':'通过'}
report['法线图实际纤维频率']=frequencies.astype(int).tolist()
report['结果']='通过'
args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)
