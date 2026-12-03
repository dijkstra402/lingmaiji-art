"""实际回读神将与长戟，验证共用外观、距离层级、蒙皮、动作和单位。"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from runtime_emei import disconnect_fbx_bones
from guardian_playback import lod_meshes,play_action
from god_assets import GODS

parser=argparse.ArgumentParser(description='成男神灵实际回读；后土使用 verify_female_exports.py --asset houtu 和本机Unity检查')
parser.add_argument('--asset',choices=[name for name in GODS if name!='houtu'],default='guardian')
parser.add_argument('--format',choices=['glb','fbx'],default='glb')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
earth=args.asset=='earthgod'
god=GODS[args.asset]
asset_id=god['id']
title=god['title']
weapon_id=god['weapon'][0] if god['weapon'] else None
catalog=json.loads((ROOT/'catalogs'/(args.asset+'.json')).read_text())
labels=god['skills']
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/('灵脉纪_'+title+'.blend')))
bpy.context.window.scene=bpy.data.scenes[title+'_编辑']
source_rig=bpy.data.objects[asset_id+'_Rig']
source_rig.animation_data_clear()
for bone in source_rig.pose.bones:
    bone.matrix_basis.identity()
source_rig['合睑贴合']=0.0
bpy.context.view_layer.update()
source_top=0.0
source_graph=bpy.context.evaluated_depsgraph_get()
for obj in bpy.data.collections[asset_id].objects:
    if obj.type!='MESH':
        continue
    evaluated=obj.evaluated_get(source_graph)
    mesh=evaluated.to_mesh()
    source_top=max(source_top,max(((obj.matrix_world@v.co).z for v in mesh.vertices if abs((obj.matrix_world@v.co).x)<.25),default=0))
    evaluated.to_mesh_clear()

source_rig.animation_data_create()
for obj in bpy.data.objects:
    if obj.type=='MESH':
        obj.hide_viewport=True
probe_bones=['garment_shoulder.L','garment_shoulder.R','orbicularis03.L','orbicularis03.R','orbicularis04.L','orbicularis04.R']
if args.asset in ['zhurong','xuanming','jumang','rushou']:
    probe_bones.extend(['fx_palm.L','fx_palm.R'])
if args.asset=='xuanming':
    probe_bones.extend('ice_shoulder'+str(i)+'.'+side for side in ['L','R'] for i in range(3))
if args.asset=='jumang':
    probe_bones.extend('leaf_shoulder'+str(i)+'.'+side for side in ['L','R'] for i in range(3))
    probe_bones.extend('wing_'+part+'.'+side for side in ['L','R'] for part in ['root','arm','hand','tip'])
if args.asset=='rushou':
    probe_bones.extend(['shield_mount.L','balance_beam','balance_pan.L','balance_pan.R'])
    probe_bones.extend(b.name for b in source_rig.data.bones if b.name.startswith('armor_waist_'))
probe_labels=['行走','奔跑',god['attack'],'关节检查',*(labels if args.asset in ['jumang','rushou'] else [labels[2]]),'眨眼']
probes={name:source_rig.matrix_world@(source_rig.data.bones[name].head_local+Vector((.07,.05,.08))) for name in probe_bones}
shoulders={}
for label in probe_labels:
    action=bpy.data.actions[source_rig.name+'_'+label]
    source_rig.animation_data.action=action
    source_rig.animation_data.action_slot=action.slots[0]
    for frame in [1,7,13,19,25]:
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        for name in probe_bones:
            bone=source_rig.pose.bones[name]
            shoulders[label,frame,name]=source_rig.matrix_world@bone.matrix@bone.bone.matrix_local.inverted()@source_rig.matrix_world.inverted()@probes[name]
def surface_crossings(rest,faces,samples):
    ids,inverse=np.unique(faces,return_inverse=True)
    # 游戏网格在 UV 与硬边处拆点，按中立几何焊接后判定真实非邻面。
    _,source,weld=np.unique(np.round(rest[ids],7),axis=0,return_index=True,return_inverse=True)
    triangles=weld[inverse].reshape(-1,3).tolist()
    counts=[]
    for coords in samples:
        assert np.all(np.isfinite(coords)),'实际蒙皮后的检查坐标含非有限数值'
        tree=BVHTree.FromPolygons(coords[ids[source]],triangles,all_triangles=True)
        counts.append(sum(a<b and set(triangles[a]).isdisjoint(triangles[b]) for a,b in tree.overlap(tree)))
    return counts


def skirt_panels(obj):
    faces=np.asarray([tuple(t.vertices) for t in obj.data.loop_triangles if obj.data.materials[t.material_index].name in ['祝融_朱绢','祝融_炭布']])
    data=bpy.data.meshes.new('裙片回读连通面')
    data.from_pydata([v.co[:] for v in obj.data.vertices],[],faces.tolist())
    bm=bmesh.new()
    bm.from_mesh(data)
    source=bm.faces.layers.int.new('来源面')
    for i,face in enumerate(bm.faces):
        face[source]=i
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0000001)
    driven={v.index for v in obj.data.vertices if any(obj.vertex_groups[g.group].name.startswith('cloth_') and g.weight>0 for g in v.groups)}
    unseen={v for v in bm.verts if v.link_faces}
    panels=[]
    while unseen:
        seed=unseen.pop()
        group={seed}
        stack=[seed]
        while stack:
            vertex=stack.pop()
            for edge in vertex.link_edges:
                other=edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other)
                    group.add(other)
                    stack.append(other)
        actual=faces[[f[source] for f in {f for v in group for f in v.link_faces}]]
        if any(i in driven for triangle in actual for i in triangle):
            panels.append(actual)
    bm.free()
    bpy.data.meshes.remove(data)
    assert len(panels)==4,'实际游戏文件未恢复四片完整双层裙面'
    return panels


reports=[]
for asset,folder,skinned in [(asset_id,'gods',True)]+([(weapon_id,'weapons',False)] if weapon_id else []):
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
            view=data['bufferViews'][accessor['bufferView']] if 'bufferView' in accessor else None
            values=(np.ndarray((accessor['count'],width),dtype='<f4',buffer=raw,
                               offset=28+length+view.get('byteOffset',0)+accessor.get('byteOffset',0),
                               strides=(view.get('byteStride',width*4),4)) if view else
                    np.zeros((accessor['count'],width),dtype='<f4'))
            if 'sparse' in accessor:
                sparse=accessor['sparse']
                ids=sparse['indices']
                index_view=data['bufferViews'][ids['bufferView']]
                dtype={5121:'u1',5123:'<u2',5125:'<u4'}[ids['componentType']]
                indices=np.frombuffer(raw,dtype=dtype,count=sparse['count'],offset=28+length+index_view.get('byteOffset',0)+ids.get('byteOffset',0))
                change=sparse['values']
                change_view=data['bufferViews'][change['bufferView']]
                data_offset=28+length+change_view.get('byteOffset',0)+change.get('byteOffset',0)
                values=values.copy()
                values[indices]=np.frombuffer(raw,dtype='<f4',count=sparse['count']*width,offset=data_offset).reshape(-1,width)
            assert np.all(np.isfinite(values)),'几何、权重或动画含非有限数值'
            if index in normals:
                assert np.max(abs(np.linalg.norm(values,axis=1)-1))<.0005,'GLB 法线不是单位向量'
        assert all('bufferView' in image for image in data.get('images',[])),'游戏图片没有内嵌'
        if skinned:
            brow=next(m for m in data['materials'] if m['name']==('行脚_霜眉银须' if earth else 'eyebrow'))
            assert brow.get('alphaMode')=='MASK' and 'baseColorTexture' in brow['pbrMetallicRoughness'],'游戏眉须图集丢失裁切'
            skin=next(m for m in data['materials'] if m['name']==(god['skin']+'_皮肤'))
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
                visible=[data['nodes'][i] for i in normal if 'mesh' in data['nodes'][i]]
                assert len(visible)==1,'正常场景叠加了多个距离模型'
                name=asset_id+'_LOD'+str(level)
                assert visible[0]['name']==name and data['meshes'][visible[0]['mesh']]['name']==name,'场景节点与动画网格的距离层级不对应'
                assert data['nodes'][next(iter(awakened-normal))]['name']==asset_id+'_AWKFX','觉醒附加网格不一致'
        if not skinned:
            assert not data.get('skins') and not data.get('animations'),'独立长戟包含人物骨架或动画'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.format=='glb':
        bpy.ops.import_scene.gltf(filepath=str(path))
    if args.format=='fbx':
        spec=json.loads((path.parent/'materials.json').read_text())
        if skinned:
            brow=next(m for m in spec['materials'] if m['name']==('行脚_霜眉银须' if earth else 'eyebrow'))
            assert brow['texture'] and brow['alphaMode']=='MASK','眉须未写入 FBX 裁切材质说明'
            skin=next(m for m in spec['materials'] if m['name']==(god['skin']+'_皮肤'))
            assert skin['normalTexture'] and abs(skin['normalScale']-1)<.0001,'神将肌理法线没有保留到 FBX 材质说明'
        for record in spec['materials']:
            for key in ['texture','normalTexture','surfaceTexture']:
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
        assert all(o.name.startswith('山枣杖_' if earth else '守衡盾_' if args.asset=='rushou' else '镇关戟_') for o in meshes),'独立武器混入其他角色部件'
        points=[o.matrix_world@v.co for o in meshes for v in o.data.vertices]
        height=max(p.z for p in points)-min(p.z for p in points)
        assert abs(height-(1.75-.012 if earth else .68 if args.asset=='rushou' else 2.675))<.001,'独立武器米制长度不正确'
        reports.append({'标识':asset,'网格数':len(meshes),'长度米':round(height,6),'结果':'通过'})
        continue
    assert len(meshes)==4,'神将应有三个距离网格和一个觉醒附加网格'
    groom=bpy.data.materials['行脚_霜眉银须' if earth else 'eyebrow'].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
    assert tuple(groom.size)==((1024,512) if args.asset=='rushou' else (512,256) if args.asset in ['zhurong','xuanming','jumang'] else (512,512)),'眉须回读图集尺寸不符'
    skin=bpy.data.materials[(god['skin']+'_皮肤')].node_tree.nodes.get('Principled BSDF')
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
    levels=lod_meshes(meshes,args.format,asset_id)
    triangles=[len(o.data.loop_triangles) for o in levels]
    expected_counts=catalog['运行时']['层级三角面'] if args.format=='glb' else spec['lodTriangleCounts']
    assert triangles==expected_counts,'实际距离模型与交付清单不一致'
    assert triangles[0]>triangles[1]>triangles[2],'距离层级没有实际减少几何'
    if args.asset=='rushou':
        waist_topology=[]
        for obj in levels:
            selected=[tuple(t.vertices) for t in obj.data.loop_triangles if obj.data.materials[t.material_index].name.split('.')[0]=='蓐收_深棕鞣革']
            ids=sorted({i for face in selected for i in face})
            remap={old:new for new,old in enumerate(ids)}
            data=bpy.data.meshes.new('实际游戏革鞓叠层孔实测')
            data.from_pydata([obj.matrix_world@obj.data.vertices[i].co for i in ids],[],[tuple(remap[i] for i in face) for face in selected])
            volume=bmesh.new()
            volume.from_mesh(data)
            bmesh.ops.remove_doubles(volume,verts=list(volume.verts),dist=.0000001)
            unseen={v for v in volume.verts if v.link_faces}
            euler=[]
            while unseen:
                stack=[unseen.pop()]
                group=set(stack)
                while stack:
                    for edge in stack.pop().link_edges:
                        other=[v for v in edge.verts if v in unseen]
                        for v in other:
                            unseen.remove(v)
                            group.add(v)
                            stack.append(v)
                if min(v.co.z for v in group)<1.020 or max(v.co.z for v in group)>1.080:
                    continue
                edges={e for v in group for e in v.link_edges}
                faces={f for v in group for f in v.link_faces}
                assert all(e.is_manifold for e in edges),'实际游戏革鞓或革袢有破口'
                assert sum(f.calc_center_median().dot(f.normal)*f.calc_area()/3 for f in faces)>0,'实际游戏腰带实体朝向反转'
                euler.append(len(group)-len(edges)+len(faces))
            volume.free()
            bpy.data.meshes.remove(data)
            assert sorted(euler)==[-10,2],'实际游戏三级未保留三组贯穿叠层孔和贴缝革袢：'+str(euler)
            waist_topology.append({'层级':obj.name,'闭合部件':2,'Euler':sorted(euler),'贯穿双层孔组数':3})
    if args.asset=='jumang':
        for obj in levels:
            leaf_faces=[tuple(t.vertices) for t in obj.data.loop_triangles if obj.data.materials[t.material_index].name=='句芒_春叶叶脉']
            ids=sorted({i for face in leaf_faces for i in face})
            remap={old:new for new,old in enumerate(ids)}
            data=bpy.data.meshes.new('实际游戏春叶实测')
            data.from_pydata([obj.data.vertices[i].co for i in ids],[],[tuple(remap[i] for i in face) for face in leaf_faces])
            volume=bmesh.new()
            volume.from_mesh(data)
            bmesh.ops.remove_doubles(volume,verts=list(volume.verts),dist=.0000001)
            assert all(edge.is_manifold for edge in volume.edges),'实际游戏叶片有破口或简化塌缩'
            assert volume.calc_volume(signed=True)>0,'实际游戏春叶内外朝向反转'
            unseen=set(volume.verts)
            euler=[]
            while unseen:
                stack=[unseen.pop()]
                group=set(stack)
                while stack:
                    for edge in stack.pop().link_edges:
                        for vertex in edge.verts:
                            if vertex in unseen:
                                unseen.remove(vertex)
                                group.add(vertex)
                                stack.append(vertex)
                euler.append(len(group)-len({e for v in group for e in v.link_edges})+len({f for v in group for f in v.link_faces}))
            assert euler==[2]*45,'实际游戏文件没有保留四十五片完整闭合春叶'
            volume.free()
            bpy.data.meshes.remove(data)
    shoulder_error=0
    for label in probe_labels:
        action=play_action(rig,levels,label,args.format)
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            for name in probe_bones:
                bone=rig.pose.bones[name]
                actual=rig.matrix_world@bone.matrix@bone.bone.matrix_local.inverted()@rig.matrix_world.inverted()@probes[name]
                shoulder_error=max(shoulder_error,(actual-shoulders[label,frame,name]).length)
    assert shoulder_error<.00005,'实际游戏文件丢失或改变了肩部或眼睑动作：'+str(shoulder_error)
    movements={}
    eye_intersections={}
    blink_weights={}
    smile_lift={}
    lip_intersections={}
    cloth_intersections={}
    for label in [*labels,'关节检查','眨眼','微笑','凝神']:
        action=play_action(rig,levels,label,args.format)
        for level,obj in enumerate(levels):
            name=asset_id+'_LOD'+str(level)
            samples=[]
            heads=[]
            for frame in [action.frame_range[0],sum(action.frame_range)/2,action.frame_range[1]]:
                scene.frame_set(round(frame))
                key=obj.data.shape_keys.key_blocks['合睑贴合']
                expected=1 if label=='眨眼' and round(frame)==13 else 0
                assert abs(key.value-expected)<.0001,'实际游戏动作丢失眼睑矫正或切换后残留：'+str((obj.name,label,frame,key.value))
                evaluated=obj.evaluated_get(graph)
                mesh=evaluated.to_mesh()
                samples.append(np.array([(obj.matrix_world@v.co)[:] for v in mesh.vertices]))
                evaluated.to_mesh_clear()
                if earth and label=='微笑':
                    heads.append((rig.matrix_world@rig.pose.bones['head'].matrix).copy())
            delta=float(np.max(np.linalg.norm(samples[1]-samples[0],axis=1)))
            assert delta>.0005,obj.name+'的'+label+'没有驱动实际网格'
            assert np.max(abs(samples[2]-samples[0]))<.00005,obj.name+'的'+label+'没有恢复'
            movements[name+'_'+label]=round(delta,6)
            if args.asset=='zhurong' and label in labels:
                material=list(obj.data.materials).index(bpy.data.materials['祝融_朱绢'])
                faces=np.asarray([tuple(t.vertices) for t in obj.data.loop_triangles if t.material_index==material and all(samples[0][i,2]>1.08 for i in t.vertices)])
                assert len(faces)>7000,'实际距离模型缺少腰带以上的完整斜帛'
                ids,inverse=np.unique(faces,return_inverse=True)
                cloth_samples=[]
                transform=np.asarray(obj.matrix_world)
                for frame in range(1,26):
                    scene.frame_set(frame)
                    bpy.context.view_layer.update()
                    evaluated=obj.evaluated_get(graph)
                    mesh=evaluated.to_mesh()
                    points=np.empty((len(mesh.vertices),3),dtype=np.float32)
                    mesh.vertices.foreach_get('co',points.ravel())
                    cloth_samples.append(np.einsum('ij,kj->ik',points[ids],transform[:3,:3])+transform[:3,3])
                    evaluated.to_mesh_clear()
                counts=surface_crossings(samples[0][ids],inverse.reshape(-1,3),cloth_samples)
                assert max(counts)==0,'实际距离模型斜帛内外层自交：'+str((name,label,counts))
                cloth_intersections[name+'_'+label]=counts
            if earth and label=='微笑':
                face_material=list(obj.data.materials).index(bpy.data.materials['行脚_皮肤'])
                skin_vertices=np.unique([i for tri in obj.data.loop_triangles if tri.material_index==face_material for i in tri.vertices])
                rest=samples[0][skin_vertices]
                region=(abs(abs(rest[:,0])-.022)<.003)&(abs(rest[:,2]-1.619)<.004)&(rest[:,1]<-.126)
                corners=skin_vertices[region]
                assert len(corners)>=4,'实际距离模型缺少嘴角取样点'
                transform=np.asarray(heads[0]@heads[1].inverted())
                aligned=samples[1][corners]@transform[:3,:3].T+transform[:3,3]
                lift=float(np.median(aligned[:,2]-samples[0][corners,2]))
                assert lift>.0017,'实际游戏微笑未抬升嘴角：'+str((name,lift))
                smile_lift[name]=round(lift*1000,4)

            if label=='眨眼':
                weights=[]
                for frame in range(9,18):
                    scene.frame_set(frame)
                    bpy.context.view_layer.update()
                    value=float(obj.data.shape_keys.key_blocks['合睑贴合'].value)
                    assert abs(value-max(0.,1-abs(frame-13)/4))<.0001,'实际游戏文件合睑中间帧被取整：'+str((name,frame,value))
                    weights.append(value)
                blink_weights[name]=weights
                rest=samples[0]
                region=(abs(abs(rest[:,0])-.033)<.026)&(rest[:,1]<-.117)&(rest[:,2]>1.674)&(rest[:,2]<1.731)
                face_material=list(obj.data.materials).index(bpy.data.materials[(god['skin']+'_皮肤')])
                faces=np.asarray([tuple(t.vertices) for t in obj.data.loop_triangles if t.material_index==face_material and all(region[i] for i in t.vertices)])
                assert len(faces)>1000,'实际导出缺少完整眼眶'
                counts=surface_crossings(rest,faces,samples)
                assert max(counts)==0,'实际距离模型出现眼睑自交：'+str((obj.name,counts))
                eye_intersections[name]=counts
            if label in ['微笑','凝神','关节检查','眨眼']:
                rest=samples[0]
                region=(abs(rest[:,0])<.044)&(rest[:,1]<-.126)&(rest[:,2]>1.596)&(rest[:,2]<1.644)
                face_material=list(obj.data.materials).index(bpy.data.materials[god['skin']+'_皮肤'])
                faces=np.asarray([tuple(t.vertices) for t in obj.data.loop_triangles if t.material_index==face_material and all(region[i] for i in t.vertices)])
                assert len(faces)>80,'实际距离模型缺少完整口唇'
                counts=surface_crossings(rest,faces,samples)
                assert max(counts)==0,'实际游戏口唇内外层自交：'+str((name,label,counts))
                lip_intersections[name+'_'+label]=counts

    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    skirt_intersections={}
    if args.asset=='zhurong':
        for obj in levels:
            panels=skirt_panels(obj)
            rest=np.asarray([(obj.matrix_world@v.co)[:] for v in obj.data.vertices])
            for label in ['行走','奔跑','倒地','关节检查']:
                play_action(rig,levels,label,args.format)
                samples=[]
                for frame in [1,7,13,19,25]:
                    scene.frame_set(frame)
                    bpy.context.view_layer.update()
                    evaluated=obj.evaluated_get(graph)
                    mesh=evaluated.to_mesh()
                    samples.append(np.asarray([(obj.matrix_world@v.co)[:] for v in mesh.vertices]))
                    evaluated.to_mesh_clear()
                counts=[surface_crossings(rest,faces,samples) for faces in panels]
                assert max(max(row) for row in counts)==0,'实际距离模型裙面反折：'+str((obj.name,label,counts))
                skirt_intersections[obj.name+'_'+label]=counts
        rig.animation_data_clear()
        for bone in rig.pose.bones:
            bone.matrix_basis.identity()
        bpy.context.view_layer.update()
    evaluated=levels[0].evaluated_get(graph)
    mesh=evaluated.to_mesh()
    head=[(levels[0].matrix_world@v.co).z for v in mesh.vertices if abs((levels[0].matrix_world@v.co).x)<.25]
    assert abs(max(head)-source_top)<.00005,'角色米制高度偏离实际源文件：'+str((max(head),source_top))
    evaluated.to_mesh_clear()
    reports.append({'标识':asset,'骨骼数':len(rig.data.bones),'层级三角面':triangles,'肩骨与眼睑回读最大误差米':shoulder_error,'回读动作位移米':movements,'眼眶首帧峰值尾帧交面':eye_intersections,'合睑中间帧权重':blink_weights,'微笑嘴角抬升毫米':smile_lift,'口唇首帧峰值尾帧交面':lip_intersections,'腰带以上斜帛逐帧自交':cloth_intersections,'裙片关键姿态自交':skirt_intersections,'结果':'通过'})
    if args.asset=='rushou':
        reports[-1]['腰带叠层孔实体']=waist_topology
(ROOT/'docs'/(title+('导出检查.json' if args.format=='glb' else 'FBX检查.json'))).write_text(json.dumps({'格式':args.format,'资产':reports,'结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print(title+('与独立武器' if god['weapon'] else '')+'的'+args.format+'实际蒙皮、动作、材质、距离层级和米制检查通过。')
