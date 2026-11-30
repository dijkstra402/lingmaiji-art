"""实际回读峨嵋角色及独立长剑，检查动作、蒙皮和脱离角色使用。"""
import json
import math
import struct
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
reports=[]
for relative,skinned in [('characters/CHR_M01_EM01.glb',True),('weapons/WPN_SW_EM01.glb',False)]:
    path=ROOT/'assets/runtime'/relative
    raw=path.read_bytes()
    assert raw[:4]==b'glTF','游戏文件不是有效 GLB'
    length=struct.unpack_from('<I',raw,12)[0]
    data=json.loads(raw[20:20+length])
    for accessor in data['accessors']:
        if accessor['componentType']!=5126:
            continue
        view=data['bufferViews'][accessor['bufferView']]
        size={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT2':4,'MAT3':9,'MAT4':16}[accessor['type']]
        offset=28+length+view.get('byteOffset',0)+accessor.get('byteOffset',0)
        for i in range(accessor['count']):
            values=struct.unpack_from('<'+str(size)+'f',raw,offset+i*view.get('byteStride',size*4))
            assert all(math.isfinite(value) for value in values),'游戏文件含非有限的几何、蒙皮或动作数值'
    assert all('bufferView' in image for image in data.get('images',[])),'导出贴图没有内嵌'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    nodes=[n for n in data['nodes'] if 'mesh' in n]
    if skinned:
        assert len(data['skins'][0]['joints'])==178,'角色导出缺少完整关节'
        assert len(data.get('animations',[]))==8,'角色导出缺少八种动作'
        assert any('COLOR_0' in p['attributes'] for m in data['meshes'] for p in m['primitives']),'角色面部绘色丢失'
        assert all('skin' in node for node in nodes),'角色部件没有蒙皮'
        assert next(m for m in data['materials'] if m['name']=='棕色眼球_CC0')['alphaMode']=='BLEND','眼球透明材质丢失'
        for node in nodes:
            obj=bpy.data.objects[node['name']]
            assert any(m.type=='ARMATURE' for m in obj.modifiers),'回读后骨骼绑定丢失'
            for vertex in obj.data.vertices:
                assert 1<=len(vertex.groups)<=4,'回读蒙皮影响超出预算'
                assert abs(sum(g.weight for g in vertex.groups)-1)<.0002,'回读权重未归一化'
    if not skinned:
        assert all(n['name'].startswith('云岫剑_') for n in nodes),'独立武器导出混入了角色网格'
        assert not data.get('skins') and not data.get('animations'),'独立武器混入了角色骨架或动作'
        assert not any(o.type=='ARMATURE' for o in bpy.context.scene.objects),'独立武器回读依赖骨架'
        assert any('四面开刃' in n['name'] for n in nodes),'独立武器缺少剑刃'
    reports.append({'文件':relative,'大小字节':len(raw),'回读网格数':len(nodes),'浮点数据':'全部有限','检查结果':'通过'})
(ROOT/'docs/峨嵋导出检查.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')
print('峨嵋角色蒙皮、八种动作与独立长剑实际回读检查通过。')
