"""实际回读成女三级GLB，核对稀疏合睑、材质、嘴唇和表情复位。"""
import json
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import lod_meshes,play_action

path=ROOT/'assets/runtime/characters/BODY_AdultFemaleRefined.glb'
raw=path.read_bytes()
length=struct.unpack_from('<I',raw,12)[0]
data=json.loads(raw[20:20+length])
assert len(data['skins'][0]['joints'])==187 and len(data['animations'])==11,'成女游戏骨架与动作不完整'
assert len(data['scenes'])==3 and len(data['meshes'])==3,'成女三级网格或独立距离场景缺失'
assert all('bufferView' in image for image in data['images']),'成女贴图没有内嵌'
normals={p['attributes']['NORMAL'] for m in data['meshes'] for p in m['primitives']}
for index,accessor in enumerate(data['accessors']):
    if accessor['componentType']!=5126:
        continue
    width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[accessor['type']]
    blocks=[]
    if 'bufferView' in accessor:
        blocks.append((accessor['bufferView'],accessor['count'],accessor.get('byteOffset',0)))
    if 'sparse' in accessor:
        sparse=accessor['sparse']
        blocks.append((sparse['values']['bufferView'],sparse['count'],sparse['values'].get('byteOffset',0)))
    for block,count,offset in blocks:
        view=data['bufferViews'][block]
        values=np.ndarray((count,width),dtype='<f4',buffer=raw,offset=28+length+view.get('byteOffset',0)+offset,strides=(view.get('byteStride',width*4),4))
        assert np.isfinite(values).all(),'成女几何或稀疏合睑包含无效数值'
        if index in normals:
            assert abs(np.linalg.norm(values,axis=1)-1).max()<.0005,'成女游戏法线不是单位方向'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(path))
scene=bpy.data.scenes.new('成女三级实际回读')
for obj in bpy.data.objects:
    if obj.type in ['ARMATURE','MESH']:
        scene.collection.objects.link(obj)
bpy.context.window.scene=scene
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
meshes=lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],'glb','BODY_AdultFemaleRefined')
report={'三级三角面':[],'表情采样姿态':0,'中立口部采样':0}
for mesh in meshes:
    mesh.data.calc_loop_triangles()
    report['三级三角面'].append(len(mesh.data.loop_triangles))
    assert all(t.area>0 for t in mesh.data.loop_triangles),'成女游戏网格有退化面'
    assert len(mesh.data.shape_keys.key_blocks)==2,'成女稀疏合睑键未正确回读'
    for vertex in mesh.data.vertices:
        row=[g.weight for g in vertex.groups if g.weight>0]
        assert 1<=len(row)<=4 and abs(sum(row)-1)<.0002,'成女游戏蒙皮超出四影响或未归一化'
    for label in ['眨眼','微笑','凝神','关节检查','行走','奔跑']:
        action=play_action(rig,meshes,label,'glb')
        poses=[]
        for frame in [1,7,13,19,25]:
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            points=np.array([v.co[:] for v in mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices])
            assert np.isfinite(points).all(),'成女回读动作有无效坐标'
            poses.append(points)
            report['表情采样姿态']+=1
        assert max(np.linalg.norm(p-poses[0],axis=1).max() for p in poses)>.0003,'成女回读动作没有实际变形：'+label
        assert abs(poses[-1]-poses[0]).max()<.0001,'成女回读动作没有复位：'+label
    play_action(rig,meshes,'站立','glb')
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    evaluated=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
    surface=evaluated.to_mesh()
    surface.calc_loop_triangles()
    skin_slot=next(i for i,m in enumerate(mesh.data.materials) if m.name=='剑修_皮肤')
    oral_slots={i for i,m in enumerate(mesh.data.materials) if m.name in ['剑修_tooth','剑修_gum','剑修_tongue']}
    points=[v.co.copy() for v in surface.vertices]
    skin=BVHTree.FromPolygons(points,[tuple(t.vertices) for t in surface.loop_triangles if surface.polygons[t.polygon_index].material_index==skin_slot],all_triangles=True)
    oral_faces=[tuple(t.vertices) for t in surface.loop_triangles if surface.polygons[t.polygon_index].material_index in oral_slots]
    if oral_faces:
        oral=BVHTree.FromPolygons(points,oral_faces,all_triangles=True)
        mouth=(rig.pose.bones['oris01'].head+rig.pose.bones['oris05'].head)/2
        for sx,sz in [(0,0),(-.15,0),(.15,0),(0,-.15),(0,.15)]:
            direction=Vector((sx,1,sz)).normalized()
            for x in np.linspace(-.033,.033,49):
                for z in np.linspace(mouth.z-.025,mouth.z+.025,41):
                    origin=Vector((x,-.35,z))
                    tooth=oral.ray_cast(origin,direction,.6)
                    flesh=skin.ray_cast(origin,direction,.6)
                    assert tooth[0] is None or flesh[0] is not None and flesh[3]<tooth[3],mesh.name+'游戏回读后中立露齿'
                    report['中立口部采样']+=1
    evaluated.to_mesh_clear()
catalog=json.loads((ROOT/'catalogs/female.json').read_text())
assert report['三级三角面']==catalog['运行时']['层级三角面'],'成女游戏面数与目录不一致'
assert report['三级三角面'][0]>report['三级三角面'][1]>report['三级三角面'][2],'成女距离面数没有下降'
report['检查结果']='通过'
(ROOT/'docs/成女精修导出检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)
