"""检查织物的真实经纬密度、环缝连续性与可导出法线。"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from emei_fabrics import fit_fabric_uv

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
flat=bpy.data.meshes.new('平布边界')
flat.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0)],[],[(0,1,2,3)])
flat.materials.append(bpy.data.materials['峨嵋_月白绢'])
uv=flat.uv_layers.new()
for data,point in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]):
    data.uv=point
fixture=bpy.data.collections.new('平布边界检查')
fixture.objects.link(bpy.data.objects.new('平布边界',flat))
fit_fabric_uv(fixture,{key:bpy.data.materials[name] for key,name in [('moon_silk','峨嵋_月白绢'),('mountain_blue','峨嵋_青黛绫'),('ink_cloth','峨嵋_墨青内衫')]})
assert max(v.uv.x for v in uv.data)-min(v.uv.x for v in uv.data)>1,'完整平布被误判为环缝并压扁 UV'
assert len(flat.vertices)==4 and len(flat.polygons)==1,'织纹调整修改了平布几何'
c=bpy.data.collections['CHR_M01_EM01']
records={}
normal_images=[]
for name in ['峨嵋_月白绢','峨嵋_青黛绫','峨嵋_墨青内衫']:
    material=bpy.data.materials[name]
    shader=material.node_tree.nodes.get('Principled BSDF')
    assert not any(n.type in ['BUMP','TEX_NOISE'] for n in material.node_tree.nodes),'织物依赖不会保留的程序凹凸'
    normal=shader.inputs['Normal'].links[0].from_node
    assert normal.type=='NORMAL_MAP','织物没有使用标准切线法线'
    image=normal.inputs['Color'].links[0].from_node.image
    normal_images.append(image)
    assert tuple(image.size)==(512,512) and image.packed_file,'织物法线缺少完整内嵌图像'
    assert image.colorspace_settings.name=='Non-Color','织物法线被当作颜色'
    vectors=np.array(image.pixels[:]).reshape(512,512,4)[:,:,:3]*2-1
    assert np.all(np.isfinite(vectors)) and np.max(np.abs(np.linalg.norm(vectors,axis=2)-1))<.007,'织物法线量化后没有保持单位方向'
    assert np.std(vectors[:,:,0])>.025 and np.std(vectors[:,:,1])>.025,'织物缺少双向经纬结构'
    records[name]={'组织':material['织物组织'],'粗糙度':round(shader.inputs['Roughness'].default_value,2),'法线强度':round(normal.inputs['Strength'].default_value,2)}
assert normal_images[0]==normal_images[2] and normal_images[0]!=normal_images[1],'平纹没有共享或斜纹使用了错误组织'
assert records['峨嵋_月白绢']['粗糙度']<records['峨嵋_青黛绫']['粗糙度']<records['峨嵋_墨青内衫']['粗糙度'],'绢、绫和内衫没有区分表面质感'
pitch=[]
for side in ['L','R']:
    sleeve=bpy.data.objects['守脉袍_宽袖.'+side]
    uv=sleeve.data.uv_layers.active.data
    for j in [10,20,30]:
        seam=sleeve.data.polygons[j*64+63]
        adjacent=sleeve.data.polygons[j*64+62]
        widths=[max(uv[i].uv.x for i in p.loop_indices)-min(uv[i].uv.x for i in p.loop_indices) for p in [seam,adjacent]]
        assert .95<widths[0]/widths[1]<1.05,'袖筒环缝横跨整张 UV，织纹会在接缝处压缩'
        polygon=sleeve.data.polygons[j*64+16]
        a,b,d=polygon.loop_indices[:3]
        for first,second in [(a,b),(b,d)]:
            distance=(sleeve.data.vertices[sleeve.data.loops[first].vertex_index].co-sleeve.data.vertices[sleeve.data.loops[second].vertex_index].co).length
            period=distance/(uv[first].uv-uv[second].uv).length/64
            pitch.append(period)
            assert .00018<period<.00034,'袖面经纬间距脱离近景织物尺度：'+str(period)
    assert abs(sleeve['织纹UV比例'][0]-round(sleeve['织纹UV比例'][0]))<.00001,'环缝两侧的织纹相位不连续'
report={'织物材质':records,'共享法线图':2,'经纬间距抽样米':[round(min(pitch),7),round(max(pitch),7)],'袖筒环缝':'跨度与相位连续','检查结果':'通过'}
(ROOT/'docs/峨嵋织物检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('织物组织、共享切线法线、经纬密度与袖筒环缝检查通过。')
