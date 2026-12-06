"""核对成女原始底图、真实面部粗糙度与两种游戏通道。"""
import argparse
import hashlib
import json
import os
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from emei_skin import load_skin
from guardian_playback import lod_meshes
from runtime_emei import disconnect_fbx_bones

parser=argparse.ArgumentParser(description='成女与后土肤质实际回读')
parser.add_argument('--asset',choices=['female','houtu'],default='female')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
title='后土' if args.asset=='houtu' else '成女精修'
asset='GOD_HT' if args.asset=='houtu' else 'BODY_AdultFemaleRefined'
skin_name='后土_皮肤' if args.asset=='houtu' else '剑修_皮肤'
report={'角色':title,'格式':args.format,'面部分区':[]}
if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/('灵脉纪_'+title+'.blend')))
    bpy.context.window.scene=bpy.data.scenes[title+'_编辑']
    levels=[next(o for o in bpy.data.collections[asset].objects if o.name.startswith('连续人体_'))]
    for modifier in levels[0].modifiers:
        if modifier.type=='MASK':
            modifier.show_viewport=False
    record=json.loads((ROOT/'vendor/makehuman/female/皮肤来源.json').read_text())
    photo=bpy.data.images.get('成女_CC0青年皮肤')
    assert photo is not None and photo.packed_file,'成女仍未使用内嵌的青年女性底图'
    assert tuple(photo.size)==(2048,2048) and hashlib.sha256(photo.packed_file.data).hexdigest()==record['SHA256'],'源模型内嵌底图与已校验的原始女性图片不一致'
    assert tuple(load_skin(ROOT/'vendor/makehuman/female').size)==(2048,2048),'女性原始底图无法正常读取'
    with tempfile.TemporaryDirectory(prefix='lingmaiji-female-skin-') as directory:
        path=Path(directory)
        os.link(ROOT/'vendor/makehuman/female'/record['文件'],path/record['文件'])
        (path/'皮肤来源.json').write_text(json.dumps(dict(record,SHA256='0'*64),ensure_ascii=False))
        with unittest.TestCase().assertRaisesRegex(ValueError,re.escape(record['文件'])):
            load_skin(path)
    assert tuple(load_skin(ROOT/'vendor/makehuman/female').size)==(2048,2048),'源数据损坏拒绝后未恢复正常读取'
    report['原始女性底图SHA256']=record['SHA256']
    report['源数据损坏拒绝与恢复']='通过'
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.format=='glb':
        path=ROOT/'assets/runtime'/('gods' if args.asset=='houtu' else 'characters')/(asset+'.glb')
        raw=path.read_bytes()
        document=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
        material=next(m for m in document['materials'] if m['name']==skin_name)['pbrMetallicRoughness']
        assert material.get('roughnessFactor',1)==1 and 'metallicRoughnessTexture' in material,'GLB缺少实际肤质图或重复缩放粗糙度'
        bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True)
    if args.format=='fbx':
        bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports'/asset/(asset+'.fbx')))
    scene=bpy.data.scenes.new('成女肤质实际回读')
    for obj in [o for o in bpy.data.objects if o.type in ['ARMATURE','MESH']]:
        scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
    levels=lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,asset)
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
shader=(levels[0].data.materials[0] if args.format=='source' else bpy.data.materials[skin_name]).node_tree.nodes.get('Principled BSDF')
if args.format in ['source','glb']:
    assert not shader.inputs['Normal'].is_linked,'成女皮肤不能把照片明暗转作几何法线'
    socket=shader.inputs['Roughness']
    assert socket.is_linked,'成女皮肤仍使用均一粗糙度'
    node=socket.links[0].from_node
    image=node.image if node.type=='TEX_IMAGE' else node.inputs[0].links[0].from_node.image
    channel=0 if node.type=='TEX_IMAGE' else ['Red','Green','Blue'].index(socket.links[0].from_socket.name)
    assert image.colorspace_settings.name=='Non-Color','肤质图被按颜色解码'
if args.format=='fbx':
    record=next(r for r in json.loads((ROOT/'exports'/asset/'materials.json').read_text())['materials'] if r['name']==skin_name)
    assert not record['normalTexture'] and not any(node.type=='NORMAL_MAP' and node.inputs['Color'].is_linked for node in bpy.data.materials[skin_name].node_tree.nodes),'FBX成女皮肤意外接入法线图片'
    assert record['surfaceTexture'] and abs(record['specular']-.30)<1e-6,'FBX缺少肤质表面图或反射参数错误'
    image=bpy.data.images.load(str(ROOT/'exports'/asset/'textures'/record['surfaceTexture']))
    image.colorspace_settings.name='Non-Color'
    channel=3
assert tuple(image.size)==(1024,1024),'肤质图尺寸超出既定预算'
pixels=np.empty((1024,1024,4),dtype=np.float32)
image.pixels.foreach_get(pixels.ravel())
if args.format=='fbx':
    assert abs(pixels[:,:,:3]-.024).max()<1/255,'FBX没有保留线性反射率'
if args.format=='source':
    assert image.packed_file and not any(a.name.startswith('成女肤质分区') for a in levels[0].data.attributes),'肤质图未内嵌或离线属性残留'
    assert shader.inputs['Base Color'].links[0].from_node.inputs[1].links[0].from_node.image==photo,'已校验的女性底图没有参与实际皮肤着色'
eye=rig.matrix_world@rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)
mouth=rig.matrix_world@rig.data.bones['oris01'].head_local.lerp(rig.data.bones['oris05'].head_local,.5)
graph=bpy.context.evaluated_depsgraph_get()


def regions(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    triangles=[t for t in mesh.loop_triangles if args.format=='source' or mesh.materials[t.material_index].name==skin_name]
    tree=BVHTree.FromPolygons(points,[tuple(t.vertices) for t in triangles],all_triangles=True)
    result={}
    probes=[('额部',0,eye.z+.043),('鼻梁',0,eye.z-.025),('脸颊',.052,eye.z-.028),('眼周',.031,eye.z+.009),('下唇',0,mouth.z-.006)]
    # 成女参照服在游戏导出时裁掉领内颈前；后土领口露出该处，必须实际回读覆盖。
    if args.format=='source' or args.asset=='houtu':
        probes.append(('颈前',0,eye.z-.150))
    for label,x,z in probes:
        values=[]
        for dx in np.linspace(-.001,.001,7):
            for dz in np.linspace(-.001,.001,7):
                hit,_,index,_=tree.ray_cast((x+dx,-.35,z+dz),(0,1,0),.6)
                assert hit is not None,'缺少真实面部采样：'+label
                tri=triangles[index]
                a,b,c=[points[i] for i in tri.vertices]
                uv=barycentric_transform(hit-a,Vector(),b-a,c-a,*[Vector((*mesh.uv_layers.active.data[i].uv,0)) for i in tri.loops])
                value=float(pixels[int(uv.y%1*1024),int(uv.x%1*1024),channel])
                values.append(1-value if args.format=='fbx' else value)
        result[label]=round(float(np.median(values)),4)
    evaluated.to_mesh_clear()
    assert .47<result['额部']<.59 and .40<result['鼻梁']<.54,'额鼻皮脂分区缺失：'+str(result)
    assert .57<result['脸颊']<.66 and .53<result['眼周']<.64,'脸颊或眼周反射失去分区：'+str(result)
    assert .32<result['下唇']<.50 and result['脸颊']-result['下唇']>.10,'唇部仍与脸颊使用同一反射：'+str(result)
    if args.format=='source' or args.asset=='houtu':
        assert .60<result['颈前']<.67,'完整颈前皮肤没有烘焙覆盖：'+str(result)
    return result


for obj in levels:
    report['面部分区'].append({'层级':obj.name,'粗糙度':regions(obj)})
if args.format=='source':
    saved=pixels.copy()
    pixels[:,:,:3]=.62
    image.pixels.foreach_set(pixels.ravel())
    image.pixels.foreach_get(pixels.ravel())
    with unittest.TestCase().assertRaisesRegex(AssertionError,'分区缺失'):
        regions(levels[0])
    image.pixels.foreach_set(saved.ravel())
    image.pixels.foreach_get(pixels.ravel())
    regions(levels[0])
    report['真实分区破坏拒绝与恢复']='通过'
report['检查结果']='通过'
(ROOT/'docs'/(title+'肤质'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(title+'女性底图与实际肤质通道检查通过：'+args.format,flush=True)
