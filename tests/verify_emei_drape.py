"""检查离线衣褶的重放、输入错误恢复及两种蒙皮下的裁片贴合。"""
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import intersect_point_line

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from emei_drape import coat_signature,drape_coat,load_drape
from sculpt_emei_coat import reference_coat

_,_,reference=reference_coat()
base,signature=coat_signature(reference)
with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_四体型.blend')) as (source,target):
    target.collections=['BODY_AdultMale']
raw=next(o for o in target.collections[0].objects if o.name.startswith('训练服_交领上衣'))
rings=np.array([v.co[:] for v in raw.data.vertices]).reshape(-1,64,3)
# 相对极点承担同相位的竖纹位移，差值可恢复未起纹的椭圆半径。
rx=float(np.interp(.985,rings[:,0,2],rings[:,0,0]))
ry=float(np.interp(.985,rings[:,0,2],(rings[:,16,1]-rings[:,48,1])/2))
cy=float(np.interp(.985,rings[:,0,2],rings[:,:,1].mean(axis=1)))
outline=[Vector((rx*math.cos(k/64*math.tau),cy+ry*math.sin(k/64*math.tau),.985)) for k in range(64)]
boundary=[v.co.copy() for v in reference.data.vertices if abs(v.co.z-.985)<.00001]
assert len(boundary)==128,'腰口没有保持一圈完整细分边界'
outline_error=max(min((point-first.lerp(second,max(0,min(1,intersect_point_line(point,first,second)[1])))).length
                      for first,second in zip(outline,outline[1:]+outline[:1])) for point in boundary)
assert outline_error<.00001,'腰口偏离原始裁片轮廓，旧竖纹或裁切编号影响了边界：'+str(outline_error)
points,metadata=load_drape()
assert signature==metadata['基础SHA256'],'塑形与原始裁片不一致'
assert len(points)==3968 and len(reference.data.polygons)==3840,'上衣缺少连续四边面'
fixed=np.array([v[2]<=1.060 or v[2]>=1.300 or
                (v[1]<-.04 and abs(v[0]-(.085-.177*(1.507-v[2])/.486))<.028) for v in base])
assert np.array_equal(points[fixed],base[fixed]),'领肩、腰口或交领固定区发生漂移'
assert .005<float(np.linalg.norm(points-base,axis=1).max())<.05,'胸腰衣褶没有实际塑形或偏离裁片过远'
with tempfile.TemporaryDirectory(prefix='灵脉纪衣褶检查-') as directory:
    for case in ['坏结果校验','非有限坐标','错基础裁片']:
        candidate=points.copy()
        record=dict(metadata)
        if case=='坏结果校验':
            record['结果SHA256']='0'*64
        if case=='非有限坐标':
            candidate[0,0]=np.nan
            record['结果SHA256']=hashlib.sha256(candidate.tobytes()).hexdigest()
        if case=='错基础裁片':
            record['基础SHA256']='0'*64
        path=Path(directory)/(case+'.npz')
        np.savez_compressed(path,positions=candidate,metadata=np.array(json.dumps(record,ensure_ascii=False)))
        rejected=False
        try:
            drape_coat(reference,path)
        except ValueError:
            rejected=True
        assert rejected,'无效塑形没有被拒绝：'+case
        assert np.array_equal(coat_signature(reference)[0],base),'拒绝输入后裁片被部分修改'
drape_coat(reference)
assert np.array_equal(coat_signature(reference)[0],points),'错误恢复后不能重放正确衣褶'

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
scene=bpy.context.scene
c=bpy.data.collections['CHR_M01_EM01']
rig=next(o for o in c.objects if o.type=='ARMATURE')
coat=bpy.data.objects['守脉袍_交领上衣']
assert np.array_equal(coat_signature(coat)[0],points),'最终源文件没有使用已验证的塑形'
assert not any(m.type=='CLOTH' for o in c.objects for m in o.modifiers),'源文件遗留运行时布料求解'
mesh=bmesh.new()
mesh.from_mesh(coat.data)
assert sum(e.is_boundary for e in mesh.edges)==256,'衣领和腰口没有保持开放'
mesh.free()
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
next(m for m in body.modifiers if m.type=='MASK').show_viewport=False
for obj in [coat,bpy.data.objects['守脉袍_双层交领']]:
    for modifier in obj.modifiers:
        if modifier.type=='SOLIDIFY':
            modifier.show_viewport=False
free_ids=np.flatnonzero((base[:,2]>1.075)&(base[:,2]<1.295)).tolist()
reports={}
failures=[]
graph=bpy.context.evaluated_depsgraph_get()
for mode,volume in [('源文件',True),('游戏线性蒙皮',False)]:
    if not volume:
        bpy.context.view_layer.objects.active=body
        bpy.ops.object.modifier_apply(modifier='近景皮肤曲面')
        for vertex in body.data.vertices:
            weights=sorted([(g.group,g.weight) for g in vertex.groups if body.vertex_groups[g.group].name in rig.data.bones],key=lambda row:row[1],reverse=True)
            total=sum(w for _,w in weights[:4])
            for rank,(index,weight) in enumerate(weights):
                body.vertex_groups[index].add([vertex.index],weight/total if rank<4 else 0,'REPLACE')
    for obj in c.objects:
        for modifier in obj.modifiers:
            if modifier.type=='ARMATURE':
                modifier.use_deform_preserve_volume=volume
    reports[mode]={}
    for label in ['站立','行走','奔跑','挥剑','受击','握拳','关节检查','倒地']:
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        skin_gaps=[]
        layer_gaps={name:[] for name in ['双层交领','胸前卷云绣','束腰']}
        intersections=0
        layer_intersections={name:0 for name in ['双层交领','胸前卷云绣']}
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            evaluated=body.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            skin=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
            evaluated.to_mesh_clear()
            evaluated=coat.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
            ids=[set(t) for t in triangles]
            surface=BVHTree.FromPolygons([v.co for v in mesh.vertices],triangles,all_triangles=True)
            intersections+=sum(a<b and ids[a].isdisjoint(ids[b]) for a,b in surface.overlap(surface))
            for index in free_ids:
                vertex=mesh.vertices[index].co
                point,normal,_,_=skin.find_nearest(vertex)
                skin_gaps.append((vertex-point).dot(normal))
            evaluated.to_mesh_clear()
            for name,gaps in layer_gaps.items():
                evaluated=bpy.data.objects['守脉袍_'+name].evaluated_get(graph)
                mesh=evaluated.to_mesh()
                mesh.calc_loop_triangles()
                for vertex in mesh.vertices:
                    point,normal,_,_=surface.find_nearest(vertex.co)
                    gaps.append((vertex.co-point).dot(normal))
                if name in layer_intersections:
                    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
                    layer_intersections[name]+=len(surface.overlap(tree))
                evaluated.to_mesh_clear()
        if intersections or min(skin_gaps)<=.002:
            failures.append(mode+label+'衣面自交或人体间距异常：'+str([intersections,min(skin_gaps)]))
        for name,gaps in layer_gaps.items():
            if min(gaps)<=.0005 or max(gaps)>=.020:
                failures.append(mode+label+name+'贴合异常：'+str([min(gaps),max(gaps)]))
        if any(layer_intersections.values()):
            failures.append(mode+label+'衣面与装饰交面：'+str(layer_intersections))
        reports[mode][label]={'衣面自交':intersections,'胸腰到皮肤最小间距米':round(min(skin_gaps),6),
                             '外层间距米':{name:[round(min(gaps),6),round(max(gaps),6)] for name,gaps in layer_gaps.items()},'装饰交面':layer_intersections}
        print(mode+label+'：'+json.dumps(reports[mode][label],ensure_ascii=False),flush=True)
assert not failures,'\n'.join(failures)
report={'塑形来源':metadata,'固定区':'领肩、腰口及交领，坐标不变','错误恢复':'坏校验、非有限坐标、错基础裁片均先拒绝且不修改网格；恢复正确文件可重放',
        '开口边数':256,'腰口基型最大轮廓误差米':round(outline_error,9),'运行时布料求解':False,'关键帧检查':reports,'范围说明':'两种蒙皮、八动作各五个关键帧；不代表连续时间全部姿态的证明','检查结果':'通过','美术状态':'待继续打磨'}
(ROOT/'docs/峨嵋衣褶检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('衣褶重放、错误恢复、开放裁片与八十个关键姿态检查通过。')
