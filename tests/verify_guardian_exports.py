"""实际回读神将与长戟，验证共用外观、距离层级、蒙皮、动作和单位。"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from runtime_emei import disconnect_fbx_bones

parser=argparse.ArgumentParser(description='神将实际游戏文件回读')
parser.add_argument('--format',choices=['glb','fbx'],default='glb')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
catalog=json.loads((ROOT/'catalogs/guardian.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_镇脉神将.blend'))
bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
source_rig=bpy.data.objects['GOD_ZM_Rig']
for obj in bpy.data.objects:
    if obj.type=='MESH':
        obj.hide_viewport=True
probe_bones=['garment_shoulder.L','garment_shoulder.R','orbicularis03.L','orbicularis03.R']
probes={name:source_rig.matrix_world@(source_rig.data.bones[name].head_local+Vector((.07,.05,.08))) for name in probe_bones}
shoulders={}
for label in ['行走','奔跑','挥剑','关节检查','守关','眨眼']:
    action=bpy.data.actions[source_rig.name+'_'+label]
    source_rig.animation_data.action=action
    source_rig.animation_data.action_slot=action.slots[0]
    for frame in [1,7,13,19,25]:
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        for name in probe_bones:
            bone=source_rig.pose.bones[name]
            shoulders[label,frame,name]=source_rig.matrix_world@bone.matrix@bone.bone.matrix_local.inverted()@source_rig.matrix_world.inverted()@probes[name]
reports=[]
for asset,folder,skinned in [('GOD_ZM','gods',True),('WPN_JI_ZM01','weapons',False)]:
    path=ROOT/'assets/runtime'/folder/(asset+'.glb') if args.format=='glb' else ROOT/'exports'/asset/(asset+'.fbx')
    assert path.is_file(),'缺少游戏文件：'+asset
    if args.format=='glb':
        raw=path.read_bytes()
        assert raw[:4]==b'glTF','文件不是有效 GLB'
        length=struct.unpack_from('<I',raw,12)[0]
        data=json.loads(raw[20:20+length])
        normals={p['attributes']['NORMAL'] for mesh in data['meshes'] for p in mesh['primitives']}
        for index,accessor in enumerate(data['accessors']):
            if accessor['componentType']!=5126:
                continue
            width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT2':4,'MAT3':9,'MAT4':16}[accessor['type']]
            view=data['bufferViews'][accessor['bufferView']]
            offset=28+length+view.get('byteOffset',0)+accessor.get('byteOffset',0)
            values=np.ndarray((accessor['count'],width),dtype='<f4',buffer=raw,offset=offset,strides=(view.get('byteStride',width*4),4))
            assert np.all(np.isfinite(values)),'几何、权重或动画含非有限数值'
            if index in normals:
                assert np.max(abs(np.linalg.norm(values,axis=1)-1))<.0005,'GLB 法线不是单位向量'
        assert all('bufferView' in image for image in data.get('images',[])),'游戏图片没有内嵌'
        if skinned:
            skin=next(m for m in data['materials'] if m['name']=='镇脉_皮肤')
            assert 'normalTexture' in skin and abs(skin['normalTexture'].get('scale',1)-1)<.0001,'神将肌理法线没有保留到 GLB'
            assert len(data['skins'])==1 and len(data['skins'][0]['joints'])==catalog['骨骼数'],'正常与觉醒没有共用完整骨架'
            assert len(data['scenes'])==6 and data['scene']==0,'正常与觉醒的三级场景不完整'
            assert len(data['animations'])==14,'缺少基础、表情或神技动作'
            mesh_nodes=[i for i,node in enumerate(data['nodes']) if 'mesh' in node]
            assert len(mesh_nodes)==4 and all(data['nodes'][i]['skin']==0 for i in mesh_nodes),'距离层级或觉醒重复了身体和骨架'
            for level in range(3):
                normal=set(data['scenes'][level]['nodes'])
                awakened=set(data['scenes'][level+3]['nodes'])
                assert normal<awakened and len(awakened-normal)==1,'觉醒没有仅增加一个共享附加网格'
                assert sum('mesh' in data['nodes'][i] for i in normal)==1,'正常场景叠加了多个距离模型'
                assert data['nodes'][next(iter(awakened-normal))]['name']=='GOD_ZM_AWKFX','觉醒附加网格不一致'
        if not skinned:
            assert not data.get('skins') and not data.get('animations'),'独立长戟包含人物骨架或动画'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.format=='glb':
        bpy.ops.import_scene.gltf(filepath=str(path))
    if args.format=='fbx':
        spec=json.loads((path.parent/'materials.json').read_text())
        if skinned:
            skin=next(m for m in spec['materials'] if m['name']=='镇脉_皮肤')
            assert skin['normalTexture'] and abs(skin['normalScale']-1)<.0001,'神将肌理法线没有保留到 FBX 材质说明'
        for record in spec['materials']:
            for key in ['texture','normalTexture']:
                if record[key]:
                    assert (path.parent/'textures'/record[key]).is_file(),'FBX 独立图片缺失'
        bpy.ops.import_scene.fbx(filepath=str(path))
    bone_shapes={bone.custom_shape for obj in bpy.data.objects if obj.type=='ARMATURE' for bone in obj.pose.bones}
    meshes=[o for o in bpy.data.objects if o.type=='MESH' and o not in bone_shapes]
    assert meshes,'实际回读没有网格'
    for obj in meshes:
        obj.data.calc_loop_triangles()
        assert obj.data.uv_layers and obj.data.materials,obj.name+'丢失 UV 或材质'
        assert all(t.area>0 for t in obj.data.loop_triangles),obj.name+'含零面积面'
        assert all(abs(n.vector.length-1)<.0005 for n in obj.data.corner_normals),obj.name+'回读后法线失效'
        assert all(math.isfinite(value) for v in obj.data.vertices for value in v.co),obj.name+'回读后出现无效坐标'
    if not skinned:
        assert not any(o.type=='ARMATURE' for o in bpy.data.objects),'独立长戟混入人物骨架'
        assert all(o.name.startswith('镇关戟_') for o in meshes),'独立武器混入其他角色部件'
        points=[o.matrix_world@v.co for o in meshes for v in o.data.vertices]
        height=max(p.z for p in points)-min(p.z for p in points)
        assert abs(height-2.675)<.001,'长戟米制长度不正确'
        reports.append({'标识':asset,'网格数':len(meshes),'长度米':round(height,6),'结果':'通过'})
        continue
    assert len(meshes)==4,'神将应有三个距离网格和一个觉醒附加网格'
    skin=bpy.data.materials['镇脉_皮肤'].node_tree.nodes.get('Principled BSDF')
    normal=skin.inputs['Normal'].links[0].from_node
    assert normal.type=='NORMAL_MAP' and tuple(normal.inputs['Color'].links[0].from_node.image.size)==(2048,2048),'实际游戏回读丢失二千像素肤质法线'
    rigs=[o for o in bpy.data.objects if o.type=='ARMATURE']
    assert len(rigs)==1 and len(rigs[0].data.bones)==catalog['骨骼数'],'实际回读骨架不完整或重复'
    rig=rigs[0]
    if args.format=='fbx':
        disconnect_fbx_bones(rig)
    scene=bpy.data.scenes.new('神将实际蒙皮检查')
    scene.collection.objects.link(rig)
    for obj in meshes:
        scene.collection.objects.link(obj)
        for vertex in obj.data.vertices:
            assert 1<=len(vertex.groups)<=4 and abs(sum(g.weight for g in vertex.groups)-1)<.0002,'游戏蒙皮超出四影响或未归一化'
    bpy.context.window.scene=scene
    for track in rig.animation_data.nla_tracks:
        track.mute=True
    graph=bpy.context.evaluated_depsgraph_get()
    levels=[next(o for o in meshes if o.name=='GOD_ZM_LOD'+str(level)) for level in range(3)]
    triangles=[len(o.data.loop_triangles) for o in levels]
    assert triangles==catalog['运行时']['层级三角面'],'实际距离模型与制作目录不一致'
    assert triangles[0]>triangles[1]>triangles[2],'距离层级没有实际减少几何'
    shoulder_error=0
    for label in ['行走','奔跑','挥剑','关节检查','守关','眨眼']:
        action=next(a for a in bpy.data.actions if a.name.endswith('_'+label))
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            for name in probe_bones:
                bone=rig.pose.bones[name]
                actual=rig.matrix_world@bone.matrix@bone.bone.matrix_local.inverted()@rig.matrix_world.inverted()@probes[name]
                shoulder_error=max(shoulder_error,(actual-shoulders[label,frame,name]).length)
    assert shoulder_error<.00005,'实际游戏文件丢失或改变了肩部或眼睑动作：'+str(shoulder_error)
    movements={}
    for label in ['破阵','军魂','守关','关节检查','眨眼']:
        action=next(a for a in bpy.data.actions if a.name.endswith('_'+label))
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for obj in levels:
            samples=[]
            for frame in [action.frame_range[0],sum(action.frame_range)/2,action.frame_range[1]]:
                scene.frame_set(round(frame))
                evaluated=obj.evaluated_get(graph)
                mesh=evaluated.to_mesh()
                samples.append(np.array([(obj.matrix_world@v.co)[:] for v in mesh.vertices]))
                evaluated.to_mesh_clear()
            delta=float(np.max(np.linalg.norm(samples[1]-samples[0],axis=1)))
            assert delta>.0005,obj.name+'的'+label+'没有驱动实际网格'
            assert np.max(abs(samples[2]-samples[0]))<.00005,obj.name+'的'+label+'没有恢复'
            movements[obj.name+'_'+label]=round(delta,6)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    evaluated=levels[0].evaluated_get(graph)
    mesh=evaluated.to_mesh()
    head=[(levels[0].matrix_world@v.co).z for v in mesh.vertices if abs(v.co.x)<.25 and 1.80<v.co.z<2.3]
    assert 2.0<max(head)<2.3,'神将头盔缨穗米制尺寸不正确'
    evaluated.to_mesh_clear()
    reports.append({'标识':asset,'骨骼数':len(rig.data.bones),'层级三角面':triangles,'肩骨与眼睑回读最大误差米':shoulder_error,'回读动作位移米':movements,'结果':'通过'})
(ROOT/'docs'/('镇脉神将导出检查.json' if args.format=='glb' else '镇脉神将FBX检查.json')).write_text(json.dumps({'格式':args.format,'资产':reports,'结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('神将与长戟的'+args.format+'实际蒙皮、动作、材质、距离层级和米制检查通过。')
