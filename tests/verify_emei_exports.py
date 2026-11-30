"""实际回读峨嵋角色及独立长剑，检查动作、蒙皮和脱离角色使用。"""
import json
import math
import struct
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
reports=[]
for relative,skinned in [('characters/CHR_M01_EM01.glb',True),('weapons/WPN_SW_EM01.glb',False)]:
    path=ROOT/'assets/runtime'/relative
    raw=path.read_bytes()
    assert raw[:4]==b'glTF','游戏文件不是有效 GLB'
    length=struct.unpack_from('<I',raw,12)[0]
    data=json.loads(raw[20:20+length])
    normal_accessors={p['attributes']['NORMAL'] for mesh in data['meshes'] for p in mesh['primitives']}
    for index,accessor in enumerate(data['accessors']):
        if accessor['componentType']!=5126:
            continue
        view=data['bufferViews'][accessor['bufferView']]
        size={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT2':4,'MAT3':9,'MAT4':16}[accessor['type']]
        offset=28+length+view.get('byteOffset',0)+accessor.get('byteOffset',0)
        for i in range(accessor['count']):
            values=struct.unpack_from('<'+str(size)+'f',raw,offset+i*view.get('byteStride',size*4))
            assert all(math.isfinite(value) for value in values),'游戏文件含非有限的几何、蒙皮或动作数值'
            if index in normal_accessors:
                assert abs(sum(value*value for value in values)-1)<.0005,'游戏文件角点法线没有保持单位长度'
    assert all('bufferView' in image for image in data.get('images',[])),'导出贴图没有内嵌'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    nodes=[n for n in data['nodes'] if 'mesh' in n]
    if skinned:
        assert len(data['skins'][0]['joints'])==187,'角色导出缺少完整关节'
        assert len(data.get('animations',[]))==11,'角色导出缺少基础动作或三种表情'
        assert all(any(label in a['name'] for a in data['animations']) for label in ['眨眼','微笑','凝神']),'表情动作名称与交付不一致'
        skin=next(m for m in data['materials'] if m['name']=='剑修_皮肤')
        hair=next(m for m in data['materials'] if m['name']=='hair')
        assert 'normalTexture' in hair,'游戏文件丢失方向发纹法线'
        for name in ['hair','墨发_发际绒层']:
            images={node.image for node in bpy.data.materials[name].node_tree.nodes if node.type=='TEX_IMAGE'}
            assert len(images)==2 and all(tuple(image.size)==(1024,512) for image in images),'游戏文件丢失双区发际图集或法线：'+name
        fabric_images=[]
        for name,roughness,strength in [('峨嵋_月白绢',.48,.38),('峨嵋_青黛绫',.62,.50),('峨嵋_墨青内衫',.76,.58)]:
            fabric=next(m for m in data['materials'] if m['name']==name)
            assert abs(fabric['pbrMetallicRoughness']['roughnessFactor']-roughness)<.00001,'游戏端丢失织物粗糙度差异'
            assert 'normalTexture' in fabric and abs(fabric['normalTexture']['scale']-strength)<.00001,'游戏端丢失织物法线与强度'
            texture=data['textures'][fabric['normalTexture']['index']]
            sampler=data['samplers'][texture['sampler']]
            assert sampler.get('wrapS',10497)==10497 and sampler.get('wrapT',10497)==10497,'织物纹理没有重复采样'
            fabric_images.append(texture['source'])
        assert fabric_images[0]==fabric_images[2] and fabric_images[0]!=fabric_images[1],'游戏包没有共享平纹法线或混淆了组织'
        feather=next(m for m in data['materials'] if m['name']=='墨发_发际绒层')
        assert feather['alphaMode']=='MASK' and feather.get('alphaCutoff',.5)==.5,'发际裁切模式丢失'
        assert data['textures'][hair['normalTexture']['index']]['source']==data['textures'][feather['normalTexture']['index']]['source'],'不透明头发与碎发重复保存了法线'
        assert data['textures'][hair['pbrMetallicRoughness']['baseColorTexture']['index']]['source']==data['textures'][feather['pbrMetallicRoughness']['baseColorTexture']['index']]['source'],'不透明头发与碎发重复保存了底色图集'
        eyebrow=next(m for m in data['materials'] if m['name']=='eyebrow')
        assert eyebrow['alphaMode']=='MASK' and eyebrow.get('alphaCutoff',.5)==.5,'游戏端丢失眉丝裁切'
        assert 'baseColorTexture' in skin['pbrMetallicRoughness'],'面部绘色没有烘焙为运行时贴图'
        skin_material=bpy.data.materials['剑修_皮肤']
        skin_image=next(n.image for n in skin_material.node_tree.nodes if n.type=='TEX_IMAGE')
        assert tuple(skin_image.size)==(2048,2048),'游戏端丢失近景青年皮肤的纹理分辨率'
        assert not any(i.get('name')=='剑修_CC0青年皮肤' for i in data['images']),'游戏包重复内嵌未合成的皮肤原图'
        assert len(nodes)==3 and len(data['scenes'])==3,'三级距离网格或场景缺失'
        assert len(data['skins'])==1 and all(n['skin']==0 for n in nodes),'三级网格没有共享同一骨架'
        assert data['scene']==0,'默认展示场景不是近景模型'
        triangles=[]
        for level,node in enumerate(nodes):
            scene=data['scenes'][level]
            assert sum('mesh' in data['nodes'][i] for i in scene['nodes'])==1,'距离场景同时叠加多个模型'
            assert next(i for i in scene['nodes'] if 'mesh' in data['nodes'][i])==data['nodes'].index(node),'距离场景与网格不匹配'
            primitives=data['meshes'][node['mesh']]['primitives']
            triangles.append(sum(data['accessors'][p['indices']]['count']//3 for p in primitives))
        assert triangles[0]==321316,'近景层级丢失分层腰带、飘带、衣褶、精细发束、肩袖或没有清除零面积面'
        assert triangles==json.loads((ROOT/'catalogs/emei.json').read_text())['运行时']['层级三角面'],'GLB 实际网格与目录记录不一致'
        assert triangles[1]<triangles[0]*.55 and triangles[2]<triangles[0]*.25,'远景面数没有达到预算'
        assert all('skin' in node for node in nodes),'角色部件没有蒙皮'
        assert next(m for m in data['materials'] if m['name']=='棕色眼球_CC0')['alphaMode']=='BLEND','眼球透明材质丢失'
        for node in nodes:
            obj=bpy.data.objects[node['name']]
            assert any(m.type=='ARMATURE' for m in obj.modifiers),'回读后骨骼绑定丢失'
            obj.data.calc_loop_triangles()
            assert all(t.area>0 for t in obj.data.loop_triangles),'游戏网格含零面积三角面'
            for vertex in obj.data.vertices:
                assert 1<=len(vertex.groups)<=4,'回读蒙皮影响超出预算'
                assert abs(sum(g.weight for g in vertex.groups)-1)<.0002,'回读权重未归一化'
        rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
        scene=bpy.data.scenes.new('三级蒙皮回读检查')
        scene.collection.objects.link(rig)
        for node in nodes:
            scene.collection.objects.link(bpy.data.objects[node['name']])
        bpy.context.window.scene=scene
        graph=bpy.context.evaluated_depsgraph_get()
        action=next(a for a in bpy.data.actions if '关节检查' in a.name)
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        bpy.context.scene.frame_set(13)
        support=rig.pose.bones['sleeve_elbow.L']
        elbow=rig.pose.bones['lowerarm01.L']
        parent=elbow.parent
        expected=(parent.matrix@parent.bone.matrix_local.inverted()).to_quaternion().slerp((elbow.matrix@elbow.bone.matrix_local.inverted()).to_quaternion(),.5)
        actual=(support.matrix@support.bone.matrix_local.inverted()).to_quaternion()
        assert abs(expected.dot(actual))>.99999,'GLB 没有烘焙袖肘支撑约束'
        assert (support.head-elbow.head).length<.0001,'GLB 袖肘支撑位置偏离关节'
        swing=next(a for a in bpy.data.actions if '挥剑' in a.name)
        rig.animation_data.action=swing
        rig.animation_data.action_slot=swing.slots[0]
        bpy.context.scene.frame_set(round(sum(swing.frame_range)/2))
        shoulder=rig.matrix_world@rig.pose.bones['upperarm01.R'].head
        elbow=rig.matrix_world@rig.pose.bones['lowerarm01.R'].head
        assert (elbow.x-shoulder.x)*shoulder.x>0 and elbow.z>shoulder.z,'GLB 挥剑动作把右上臂转向胸部'
        expression_deltas={}
        for level,node in enumerate(nodes):
            body=bpy.data.objects[node['name']]
            skin_slot=next(i for i,m in enumerate(body.data.materials) if m.name=='剑修_皮肤')
            face=sorted({i for p in body.data.polygons if p.material_index==skin_slot for i in p.vertices if body.data.vertices[i].co.z>1.6})
            assert len(face)>100,'距离模型缺少可变形的面部皮肤'
            for label in ['眨眼','微笑','凝神']:
                action=next(a for a in bpy.data.actions if label in a.name)
                rig.animation_data.action=action
                rig.animation_data.action_slot=action.slots[0]
                coordinates=[]
                for frame in [action.frame_range[0],sum(action.frame_range)/2,action.frame_range[1]]:
                    bpy.context.scene.frame_set(round(frame))
                    evaluated=body.evaluated_get(graph)
                    mesh=evaluated.to_mesh()
                    coordinates.append(np.array([mesh.vertices[i].co[:] for i in face]))
                    evaluated.to_mesh_clear()
                delta=float(np.max(np.linalg.norm(coordinates[1]-coordinates[0],axis=1)))
                assert delta>.0005,'LOD'+str(level)+'回读后'+label+'没有驱动面部网格'
                assert np.max(np.abs(coordinates[2]-coordinates[0]))<.00001,'回读后'+label+'没有恢复中性表情'
                expression_deltas['LOD'+str(level)+'_'+label]=round(delta,6)
        rig.animation_data_clear()
        for bone in rig.pose.bones:
            bone.matrix_basis.identity()
        graph.update()
        for node in nodes:
            body=bpy.data.objects[node['name']]
            evaluated=body.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            skin_slot=next(i for i,m in enumerate(body.data.materials) if m.name=='剑修_皮肤')
            oral_slots={i for i,m in enumerate(body.data.materials) if m.name in ['剑修_tooth','剑修_gum','剑修_tongue']}
            skin_tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles if mesh.polygons[t.polygon_index].material_index==skin_slot],all_triangles=True)
            oral_tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles if mesh.polygons[t.polygon_index].material_index in oral_slots],all_triangles=True)
            evaluated.to_mesh_clear()
            for x_slope,z_slope in [(0,0),(-.15,0),(.15,0),(0,-.15),(0,.15)]:
                direction=Vector((x_slope,1,z_slope)).normalized()
                for j in range(61):
                    for i in range(65):
                        origin=Vector((-.030+.060*i/64,-.16,1.588+.050*j/60))-direction*.25
                        skin_hit=skin_tree.ray_cast(origin,direction,.7)
                        oral_hit=oral_tree.ray_cast(origin,direction,.7)
                        assert oral_hit[0] is None or (skin_hit[0] is not None and skin_hit[3]<oral_hit[3]),node['name']+'游戏回读后中立口部露齿'
    if not skinned:
        assert all(n['name'].startswith('云岫剑_') for n in nodes),'独立武器导出混入了角色网格'
        assert not data.get('skins') and not data.get('animations'),'独立武器混入了角色骨架或动作'
        assert not any(o.type=='ARMATURE' for o in bpy.context.scene.objects),'独立武器回读依赖骨架'
        assert any('四面开刃' in n['name'] for n in nodes),'独立武器缺少剑刃'
    reports.append({'文件':relative,'大小字节':len(raw),'回读网格数':len(nodes),'浮点数据':'全部有限','法线数据':'全部单位向量','检查结果':'通过'})
    if skinned:
        reports[-1]['表情回读位移米']=expression_deltas
        reports[-1]['三级三角面']=triangles
        reports[-1]['材质分段']=[len(m['primitives']) for m in data['meshes']]
        reports[-1]['中立口腔遮挡']='三级网格、五个观察方向均通过'
        reports[-1]['挥剑方向']='右肘从肩外侧抬起'
(ROOT/'docs/峨嵋导出检查.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')
print('峨嵋角色蒙皮、十一种动作与表情、独立长剑实际回读检查通过。')
