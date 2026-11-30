"""检查皮肤源数据恢复、原始编辑结构和细分开关后的实际曲面。"""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

import bpy
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from emei_skin import load_skin

source=ROOT/'vendor/makehuman'
record=json.loads((source/'皮肤来源.json').read_text())
assert tuple(load_skin().size)==(2048,2048),'青年皮肤源图分辨率不一致'
with tempfile.TemporaryDirectory(prefix='lingmaiji-skin-check-') as directory:
    bad=Path(directory)
    os.link(source/record['文件'],bad/record['文件'])
    invalid=dict(record,SHA256='0'*64)
    (bad/'皮肤来源.json').write_text(json.dumps(invalid,ensure_ascii=False))
    with unittest.TestCase().assertRaisesRegex(ValueError,re.escape(record['文件'])):
        load_skin(bad)
assert tuple(load_skin().size)==(2048,2048),'拒绝错误皮肤后无法恢复读取'

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
c=bpy.data.collections['CHR_M01_EM01']
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
assert len(body.data.vertices)==13380 and len(body.data.polygons)==13378,'细分破坏了原始编辑拓扑'
assert len(body.data.uv_layers)==1,'原始皮肤 UV 丢失'
image=bpy.data.images['剑修_CC0青年皮肤']
assert image.packed_file and tuple(image.size)==(2048,2048),'源文件没有内嵌匹配 UV 的原图'
pixels=np.array(image.pixels[:],dtype=np.float32).reshape(2048,2048,4)
assert np.all(np.isfinite(pixels)) and float(pixels[:,:,:3].std())>.04,'皮肤缺少实际色彩细节'
modifier=body.modifiers['近景皮肤曲面']
assert modifier.type=='SUBSURF' and modifier.levels==1 and modifier.render_levels==1,'皮肤曲面层级不符合预算'
assert list(body.modifiers).index(modifier)<next(i for i,m in enumerate(body.modifiers) if m.type=='ARMATURE'),'细分没有位于骨骼变形之前'
graph=bpy.context.evaluated_depsgraph_get()
coordinates=[]
counts=[]
for enabled in [True,False,True]:
    modifier.show_viewport=enabled
    graph.update()
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    coordinates.append(np.array([v.co[:] for v in mesh.vertices]))
    counts.append(len(mesh.vertices))
    evaluated.to_mesh_clear()
assert counts[0]>counts[1]*3,'皮肤曲面没有实际细化可见轮廓'
assert np.array_equal(coordinates[0],coordinates[2]),'恢复曲面后网格发生不可逆变化'
shader=body.data.materials[0].node_tree.nodes.get('Principled BSDF')
assert shader.inputs['Base Color'].is_linked and not shader.inputs['Normal'].is_linked,'皮肤没有使用底色或把照片明暗误作几何法线'
report={'皮肤源图':record['文件'],'来源校验':'正常、篡改拒绝、恢复读取通过','源图像素':[2048,2048],
        '原始人体顶点':13380,'曲面可见顶点':counts[0],'关闭曲面可见顶点':counts[1],
        '原始拓扑与UV':'保留','曲面开关恢复':'通过','检查结果':'通过'}
(ROOT/'docs/峨嵋皮肤检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('皮肤源数据恢复、原始 UV 与编辑拓扑、可逆曲面细分检查通过。')
