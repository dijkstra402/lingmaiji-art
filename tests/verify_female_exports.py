"""实际回读成女三级GLB，核对稀疏合睑、材质、嘴唇和表情复位。"""
import argparse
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

parser=argparse.ArgumentParser(description='成女与后土三级游戏回读')
parser.add_argument('--asset',choices=['female','houtu'],default='female')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
is_houtu=args.asset=='houtu'
asset='GOD_HT' if is_houtu else 'BODY_AdultFemaleRefined'
path=ROOT/'assets/runtime'/('gods' if is_houtu else 'characters')/(asset+'.glb')
raw=path.read_bytes()
length=struct.unpack_from('<I',raw,12)[0]
data=json.loads(raw[20:20+length])
assert len(data['skins'][0]['joints'])==(204 if is_houtu else 187) and len(data['animations'])==(14 if is_houtu else 11),'成女游戏骨架与动作不完整'
assert len(data['scenes'])==(6 if is_houtu else 3) and len(data['meshes'])==(4 if is_houtu else 3),'成女三级网格或独立距离场景缺失'
assert all('bufferView' in image for image in data['images']),'成女贴图没有内嵌'
if is_houtu:
    assert len(raw)<100*1024*1024,'后土游戏文件超过单文件存储上限'
    contents={}
    for view in data['bufferViews']:
        start=view.get('byteOffset',0)
        assert start%4==0 and start+view['byteLength']<=data['buffers'][0]['byteLength'],'后土共享缓冲区偏移越界或未对齐'
        content=raw[28+length+start:28+length+start+view['byteLength']]
        assert content not in contents or contents[content]==start,'后土逐帧修形仍有重复存储'
        contents[content]=start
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
cloth_refs={}
if is_houtu:
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_后土.blend'))
    source_rig=bpy.data.objects['GOD_HT_Rig']
    skirt=bpy.data.objects['后土衣_地母长褶裙']
    for label,frame in [('行走',7),('奔跑',7),('关节检查',13),('倒地',19)]:
        play_action(source_rig,[],label,'source')
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        points=np.array([skirt.matrix_world@v.co for v in skirt.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices])
        cloth_refs[label]=(frame,np.array([points.min(axis=0),points.max(axis=0)]))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(path))
scene=bpy.data.scenes.new('成女三级实际回读')
for obj in bpy.data.objects:
    if obj.type in ['ARMATURE','MESH']:
        scene.collection.objects.link(obj)
bpy.context.window.scene=scene
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
meshes=lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],'glb',asset)
report={'三级三角面':[],'表情采样姿态':0,'中立口部采样':0}
cloth_error=0.
for mesh in meshes:
    mesh.data.calc_loop_triangles()
    report['三级三角面'].append(len(mesh.data.loop_triangles))
    assert all(t.area>0 for t in mesh.data.loop_triangles),'成女游戏网格有退化面'
    if mesh==meshes[0]:
        image=next(m for m in mesh.data.materials if m.name=='eyebrow').node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
        eye=rig.data.bones['eye.L'].head_local.z
        brow_uv=np.asarray([mesh.data.uv_layers.active.data[i].uv[:] for face in mesh.data.polygons if mesh.data.materials[face.material_index].name=='eyebrow' and all(eye+.016<mesh.data.vertices[v].co.z<eye+.042 for v in face.vertices) for i in face.loop_indices])*np.asarray(image.size)
        brow_uv=brow_uv[brow_uv[:,1]<16]
        assert len(brow_uv)==38016,'近景实体眉丝三角角点缺失或混入眉底裁切区'
        assert np.allclose(brow_uv.min(axis=0),(.5,.5),atol=.0001) and np.allclose(brow_uv.max(axis=0),(2,2.5),atol=.0001),'游戏导出仍保留错误的实体眉丝UV尺度'
        alpha=np.asarray(image.pixels[:]).reshape(image.size[1],image.size[0],4)[:,:,3]
        assert np.all(alpha[np.floor(brow_uv[:,1]).astype(int),np.floor(brow_uv[:,0]).astype(int)]>.99),'实际游戏实体眉丝被图集裁切'
        report['近景眉丝实色区像素范围']=[brow_uv.min(axis=0).tolist(),brow_uv.max(axis=0).tolist()]
    assert len(mesh.data.shape_keys.key_blocks)==(89 if is_houtu else 2),'合睑或后土逐帧布料修形未完整回读'
    for vertex in mesh.data.vertices:
        row=[g.weight for g in vertex.groups if g.weight>0]
        assert 1<=len(row)<=4 and abs(sum(row)-1)<.0002,'成女游戏蒙皮超出四影响或未归一化'
    if is_houtu:
        for label in ['行走','奔跑','关节检查','倒地']:
            play_action(rig,meshes,label,'glb')
            for frame in range(1,26):
                scene.frame_set(frame)
                bpy.context.view_layer.update()
                active='裙态_'+label+'_'+str(min(frame,19) if label=='倒地' else frame)
                assert all(abs(key.value-float(key.name==active))<.00001 for key in mesh.data.shape_keys.key_blocks if key.name.startswith('裙态_')),'游戏布面修形通道与动作帧不符：'+str((mesh.name,label,frame))
            frame,reference=cloth_refs[label]
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            surface=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            slot=next(i for i,m in enumerate(mesh.data.materials) if m.name=='后土_赤褐长绫')
            ids={i for face in surface.polygons if face.material_index==slot for i in face.vertices}
            points=np.array([mesh.matrix_world@surface.vertices[i].co for i in ids])
            cloth_error=max(cloth_error,abs(np.array([points.min(axis=0),points.max(axis=0)])-reference).max())
        assert cloth_error<.0001,'游戏布面轮廓与源文件不一致：'+str(cloth_error)
        play_action(rig,meshes,'站立','glb')
        scene.frame_set(1)
        bpy.context.view_layer.update()
        assert all(abs(key.value)<.00001 for key in mesh.data.shape_keys.key_blocks if key.name.startswith('裙态_')),'游戏布面切回站立后没有复位'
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
    skin_slot=next(i for i,m in enumerate(mesh.data.materials) if m.name==('后土_皮肤' if is_houtu else '剑修_皮肤'))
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
catalog=json.loads((ROOT/'catalogs'/('houtu.json' if is_houtu else 'female.json')).read_text())
if is_houtu:
    aura=next(o for o in bpy.data.objects if o.type=='MESH' and o.name=='GOD_HT_AWKFX')
    assert next(m for m in aura.modifiers if m.type=='ARMATURE').object==rig,'后土觉醒没有共享实际骨架'
    refs=json.loads((ROOT/'docs/后土检查.json').read_text())['神技关节峰值']
    maximum=0.
    for label in ['厚德','地动','归土']:
        play_action(rig,meshes,label,'glb')
        poses=[]
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            points=np.array([v.co[:] for v in aura.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices])
            assert np.isfinite(points).all(),'后土游戏觉醒坐标无效'
            poses.append(points)
            if frame==13:
                maximum=max(maximum,max(((rig.matrix_world@rig.pose.bones[name].head)-Vector(point)).length for name,point in refs[label].items()))
        assert max(abs(p-poses[0]).max() for p in poses)>.0003,'后土游戏觉醒没有实际运动：'+label
        assert abs(poses[-1]-poses[0]).max()<.00001,'后土游戏觉醒神技没有复位：'+label
    assert maximum<.0001,'后土游戏神技关节与源文件不一致：'+str(maximum)
    report['三种神技与觉醒实际运动']='通过'
    report['神技关节源文件最大误差毫米']=maximum*1000
assert report['三级三角面']==catalog['运行时']['层级三角面'],'成女游戏面数与目录不一致'
assert report['三级三角面'][0]>report['三级三角面'][1]>report['三级三角面'][2],'成女距离面数没有下降'
report['检查结果']='通过'
if is_houtu:
    report['逐帧布面播放及切换复位']='通过'
    report['三级布面轮廓源文件最大误差毫米']=cloth_error*1000
(ROOT/'docs'/('后土导出检查.json' if is_houtu else '成女精修导出检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)
