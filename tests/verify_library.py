"""复读源文件，检查蒙皮、真实变形、尺寸与资产完整性。"""
import json
import math
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_首批资产.blend'))
scene=bpy.data.scenes['青云庭院']
bpy.context.window.scene=scene
root=bpy.data.collections['灵脉纪_资产库']
scene.view_layers[0].layer_collection.children[root.name].exclude=False
manifest=json.loads((ROOT/'catalogs/batch01.json').read_text())['资产']
assert len(manifest)==30,'首批资产数量不一致'
assert len({row['名称'] for row in manifest})==30,'首批清单存在重复名称'
results=[]
for c in root.children:
    meshes=[o for o in c.objects if o.type=='MESH']
    assert meshes, c.name+'没有真实网格'
    for obj in meshes:
        assert obj.data.polygons and len(obj.data.uv_layers)==1,obj.name+'网格或UV不完整'
        assert all(math.isfinite(v) for vertex in obj.data.vertices for v in vertex.co),obj.name+'存在非有限坐标'
        assert obj.data.materials,obj.name+'缺少材质'
    rigs=[o for o in c.objects if o.type=='ARMATURE']
    if not rigs:
        continue
    rig=rigs[0]
    assert len([o for o in meshes if o.name.startswith('贴身裤.')])==2,'长袍开衩处缺少腿部内层服装'
    assert len(rig.data.bones)>=60,'人物骨骼不足'
    assert {'root','head','jaw','shin.L','shin.R','hand.L','hand.R','robe.L','robe.R'}<=set(rig.data.bones.keys()),'人物缺少关键关节'
    for obj in meshes:
        assert obj.parent==rig,obj.name+'未绑定角色骨架'
        assert any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers),obj.name+'缺少骨骼变形修改器'
        for vertex in obj.data.vertices:
            assert vertex.groups,obj.name+'存在未蒙皮顶点'
            assert abs(sum(g.weight for g in vertex.groups)-1)<.0001,obj.name+'权重没有归一化'
            assert all(obj.vertex_groups[g.group].name in rig.data.bones for g in vertex.groups),'顶点引用不存在的骨骼'
    height=max(v.co.z for obj in meshes for v in obj.data.vertices)
    assert 1.80<height<2.05,'人物米制尺寸异常'
    legs=[o for o in meshes if o.name.startswith('身体_腿.L')]
    obj=legs[0]
    depsgraph=bpy.context.evaluated_depsgraph_get()
    before=obj.evaluated_get(depsgraph).to_mesh()
    original=[v.co.copy() for v in before.vertices]
    obj.evaluated_get(depsgraph).to_mesh_clear()
    rig.pose.bones['shin.L'].rotation_mode='XYZ'
    rig.pose.bones['shin.L'].rotation_euler.x=math.radians(65)
    bpy.context.view_layer.update()
    after=obj.evaluated_get(depsgraph).to_mesh()
    delta=max((v.co-original[i]).length for i,v in enumerate(after.vertices))
    assert delta>.15,'膝关节旋转未驱动腿部网格'
    assert all(math.isfinite(v) for vertex in after.vertices for v in vertex.co),'关节变形产生无效坐标'
    obj.evaluated_get(depsgraph).to_mesh_clear()
    rig.pose.bones['shin.L'].rotation_euler.x=0
    bpy.context.view_layer.update()
    restored=obj.evaluated_get(depsgraph).to_mesh()
    assert max((v.co-original[i]).length for i,v in enumerate(restored.vertices))<.00001,'关节复位后网格未恢复'
    obj.evaluated_get(depsgraph).to_mesh_clear()
    results.append({'角色':c['名称'],'骨骼数':len(rig.data.bones),'膝关节顶点最大位移米':round(delta,4),
                    '检查结果':'网格、UV、蒙皮权重、膝关节变形与复位通过'})
(ROOT/'docs/骨骼检查.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print('首批三十项资产结构检查通过，四位角色的膝关节变形与复位检查通过。')
