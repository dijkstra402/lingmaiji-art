"""检查 GLB 内容并实际回读骨骼和蒙皮，防止仅保存成功却无法使用。"""
import json
import struct
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
paths=sorted((ROOT/'assets/runtime').glob('*.glb'))
assert len(paths)==4,'首批应有四个角色的游戏导出'
results=[]
for path in paths:
    raw=path.read_bytes()
    assert raw[:4]==b'glTF','导出文件缺少 GLB 文件头'
    size,kind=struct.unpack_from('<II',raw,12)
    data=json.loads(raw[20:20+size])
    assert len(data['skins'])==1 and len(data['skins'][0]['joints'])==61,'游戏导出的骨架不完整'
    assert len(data.get('animations',[]))==3,'应保留关节、握剑、迈步三种检查动作'
    assert data.get('images') and all('bufferView' in i for i in data['images']),'材质贴图没有打包进 GLB'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    rigs=[o for o in bpy.context.scene.objects if o.type=='ARMATURE']
    assert len(rigs)==1 and len(rigs[0].data.bones)==61,'GLB 回读后缺少骨骼'
    # 导入器会生成骨骼控制形状，验收范围由文件里的真实网格节点确定。
    nodes=[n for n in data['nodes'] if 'mesh' in n]
    assert all('skin' in n for n in nodes),'文件中的角色网格缺少蒙皮引用'
    meshes=[bpy.data.objects[n['name']] for n in nodes]
    assert meshes,'GLB 回读没有网格'
    assert all(any(m.type=='ARMATURE' and m.object==rigs[0] for m in obj.modifiers) for obj in meshes),'回读后蒙皮绑定丢失'
    results.append({'文件':path.name,'骨骼数':61,'检查动作':3,'嵌入贴图数':len(data['images']),
                    '大小字节':len(raw),'结果':'实际回读检查通过'})
(ROOT/'docs/导出检查.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print('四个角色的 GLB 实际回读、骨骼、蒙皮、动作与内嵌贴图检查通过。')
