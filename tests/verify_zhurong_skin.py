"""在真实皮肤UV上量测分区粗糙度，回读游戏通道并验证损坏恢复。"""
import argparse
import json
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import lod_meshes
from runtime_emei import disconnect_fbx_bones

parser=argparse.ArgumentParser(description='祝融分区肤质实物检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
report={'格式':args.format,'皮肤分区':[]}
if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
    bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
    body=next(o for o in bpy.data.collections['GOD_ZR'].objects if o.name.startswith('连续人体_'))
    levels=[body]
    for modifier in body.modifiers:
        if modifier.type=='MASK':
            modifier.show_viewport=False
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.format=='glb':
        path=ROOT/'assets/runtime/gods/GOD_ZR.glb'
        raw=path.read_bytes()
        length=struct.unpack_from('<I',raw,12)[0]
        document=json.loads(raw[20:20+length])
        skin=next(m for m in document['materials'] if m['name']=='祝融_皮肤')['pbrMetallicRoughness']
        assert abs(skin.get('roughnessFactor',1)-1)<1e-6 and 'metallicRoughnessTexture' in skin,'GLB缺少真实粗糙度图或受到重复系数缩放'
        bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True)
    if args.format=='fbx':
        bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports/GOD_ZR/GOD_ZR.fbx'))
    scene=bpy.data.scenes.new('祝融肤质游戏回读')
    for obj in bpy.data.objects:
        if obj.type in ['ARMATURE','MESH']:
            scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
    levels=lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,'GOD_ZR')
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
material=levels[0].data.materials[0] if args.format=='source' else bpy.data.materials['祝融_皮肤']
shader=material.node_tree.nodes.get('Principled BSDF')
if args.format in ['source','glb']:
    socket=shader.inputs['Roughness']
    assert socket.is_linked,'皮肤没有实际分区粗糙度'
    node=socket.links[0].from_node
    assert node.type in ['TEX_IMAGE','SEPARATE_COLOR'],'实际粗糙度连接不是标准贴图通道'
    image=node.image if node.type=='TEX_IMAGE' else node.inputs[0].links[0].from_node.image
    channel=0 if node.type=='TEX_IMAGE' else ['Red','Green','Blue'].index(socket.links[0].from_socket.name)
    assert image.colorspace_settings.name=='Non-Color','粗糙度被按颜色解码'
    if args.format=='source':
        assert abs(socket.default_value-1)<1e-6,'源粗糙度图未保留完整强度'
if args.format=='fbx':
    records=json.loads((ROOT/'exports/GOD_ZR/materials.json').read_text())['materials']
    record=next(r for r in records if r['name']=='祝融_皮肤')
    assert record['surfaceTexture'] and abs(record['specular']-.32)<1e-6,'FBX没有皮肤表面图或反射参数不符'
    image=bpy.data.images.load(str(ROOT/'exports/GOD_ZR/textures'/record['surfaceTexture']))
    image.colorspace_settings.name='Non-Color'
    channel=3
assert tuple(image.size)==(1024,1024),'肤质图未控制在一千像素'
if args.format=='source':
    assert image.packed_file and not any(a.name.startswith('祝融皮肤分区') for a in levels[0].data.attributes),'源图缺失或离线属性残留'
pixels=np.empty((1024,1024,4),dtype=np.float32)
image.pixels.foreach_get(pixels.ravel())
assert np.isfinite(pixels).all(),'表面图包含无效像素'
if args.format=='fbx':
    assert np.max(abs(pixels[:,:,:3]-.08*.32))<1/255,'皮肤表面图RGB没有保存线性反射率'
graph=bpy.context.evaluated_depsgraph_get()


def regions(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    triangles=[t for t in mesh.loop_triangles if args.format=='source' or mesh.materials[t.material_index].name=='祝融_皮肤']
    tree=BVHTree.FromPolygons(points,[tuple(t.vertices) for t in triangles],all_triangles=True)
    result={}
    for label,x,z in [('额部',0,1.743),('鼻梁',0,1.673),('脸颊',.055,1.664),('眼周',.033,1.708),('下唇',0,1.615),('颈部',0,1.565)]:
        samples=[]
        for dx in np.linspace(-.001,.001,9):
            for dz in np.linspace(-.001,.001,9):
                hit,_,index,_=tree.ray_cast((x+dx,-.35,z+dz),(0,1,0),.6)
                assert hit is not None,'肤质采样缺少真实皮肤：'+label
                tri=triangles[index]
                a,b,c=[points[i] for i in tri.vertices]
                uv=barycentric_transform(hit-a,Vector(),b-a,c-a,*[Vector((*mesh.uv_layers.active.data[i].uv,0)) for i in tri.loops])
                u,v=uv.x*1024-.5,uv.y*1024-.5
                left,bottom=int(np.floor(u)),int(np.floor(v))
                u,v=u-left,v-bottom
                value=sum(pixels[(bottom+j)%1024,(left+i)%1024,channel]*sx*sy for i,sx in [(0,1-u),(1,u)] for j,sy in [(0,1-v),(1,v)])
                samples.append(1-value if args.format=='fbx' else value)
        result[label]=round(float(np.median(samples)),4)
    evaluated.to_mesh_clear()
    assert .48<result['额部']<.59 and .43<result['鼻梁']<.55,'额鼻皮脂分区缺失'
    assert .61<result['脸颊']<.70 and .61<result['颈部']<.70,'脸颊或颈部粗糙度过低'
    assert .53<result['眼周']<.64 and .36<result['下唇']<.47,'眼周或唇部质感分区缺失'
    assert result['脸颊']-result['鼻梁']>.08 and result['脸颊']-result['下唇']>.15,'皮肤仍使用统一粗糙度'
    return result


for level,obj in enumerate(levels):
    report['皮肤分区'].append({'距离层级':level,'粗糙度中位数':regions(obj)})
if args.format=='source':
    saved=pixels.copy()
    pixels[:,:,:3]=.60
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image.pixels.foreach_get(pixels.ravel())
    rejected=False
    try:
        regions(levels[0])
    except AssertionError as error:
        rejected='分区' in str(error)
    pixels[:]=saved
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image.pixels.foreach_get(pixels.ravel())
    assert rejected,'统一粗糙度的真实图像数据没有被拒绝'
    regions(levels[0])
    report['损坏分区拒绝与恢复']='通过'
report['结果']='通过'
(ROOT/'docs'/('祝融肤质'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('祝融真实UV分区肤质、图像通道与损坏恢复检查通过。',flush=True)
