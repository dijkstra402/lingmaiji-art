"""实际回读四体型游戏文件，验证完整骨骼、动作与面部绘色。"""
import json
import struct
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
paths=sorted((ROOT/'assets/runtime/bodies').glob('*.glb'))
assert len(paths)==4,'四体型游戏文件不完整'
reports=[]
for path in paths:
    raw=path.read_bytes()
    assert raw[:4]==b'glTF','游戏文件格式不正确'
    length=struct.unpack_from('<I',raw,12)[0]
    data=json.loads(raw[20:20+length])
    assert len(data['skins'])==1 and len(data['skins'][0]['joints'])==164,'游戏文件缺少完整骨骼'
    assert len(data.get('animations',[]))==8,'游戏文件缺少基础动作'
    stand=next(a for a in data['animations'] if a['name'].endswith('站立'))
    targets={data['nodes'][channel['target']['node']]['name'] for channel in stand['channels']}
    assert {'upperleg01.L','upperleg01.R','jaw','root_motion'}<=targets,'站立导出缺少姿态复位通道'
    assert any('COLOR_0' in p['attributes'] for m in data['meshes'] for p in m['primitives']),'面部绘色未导出'
    assert data.get('images') and all('bufferView' in image for image in data['images']),'游戏贴图没有内嵌'
    eye_material=next(m for m in data['materials'] if m['name']=='棕色眼球_CC0')
    assert eye_material.get('alphaMode')=='BLEND','导出丢失眼球透明通道，角膜会遮住眼白'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    assert len(rig.data.bones)==164,'回读后骨骼数量不一致'
    action=next(a for a in bpy.data.actions if '挥剑' in a.name)
    rig.animation_data_create()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    bpy.context.scene.frame_set(round(sum(action.frame_range)/2))
    shoulder=rig.matrix_world@rig.pose.bones['upperarm01.R'].head
    elbow=rig.matrix_world@rig.pose.bones['lowerarm01.R'].head
    assert (elbow.x-shoulder.x)*shoulder.x>0 and elbow.z>shoulder.z,'游戏回读的挥剑动作把右上臂转向胸部'
    nodes=[n for n in data['nodes'] if 'mesh' in n]
    assert all('skin' in n for n in nodes),'导出网格没有蒙皮'
    for node in nodes:
        obj=bpy.data.objects[node['name']]
        assert obj.data.polygons,'回读后网格为空'
        assert any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers),'回读后蒙皮绑定丢失'
        for v in obj.data.vertices:
            assert v.groups and len(v.groups)<=4,'回读后顶点超出四影响预算或丢失权重'
            assert abs(sum(g.weight for g in v.groups)-1)<.0002,'回读后的权重没有归一化'
    reports.append({'文件':path.name,'大小字节':len(raw),'骨骼数':164,'基础动作':8,'挥剑方向':'右肘从肩外侧抬起','面部绘色':'保留','蒙皮回读':'通过'})
(ROOT/'docs/四体型导出检查.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')
print('四体型 GLB 实际回读、164 根骨骼、八种动作、面部绘色及四影响权重检查通过。')
